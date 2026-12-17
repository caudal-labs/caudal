# /// script
# requires-python = ">=3.10"
# dependencies = ["caudal>=0.3.0", "langgraph>=1.0", "anthropic>=2.0"]
# ///
"""A LangGraph chat agent that uses Caudal to choose what goes into the prompt.

For each user message the graph runs three steps:

  observe   Claude Haiku 5.5 lists the entities the message refers to; Caudal records
            them (a stated choice counts double, "forget X" turns X down)
  recall    Caudal picks the item that matters now (among those the message names, or
            within the topic it names, or overall), then the turns about that item,
            plus the last 2 turns
  answer    Claude Opus 5.5 replies from those turns only, not the whole chat

Caudal runs embedded (no server): it saves to ~/.caudal/caudal.db, or CAUDAL_DB.
Set CAUDAL_URL to use a Caudal server instead; nothing else changes.

    uv run agent.py          # a scripted chat that switches topics and comes back
    uv run agent.py --chat   # talk to it yourself

Add --with-editable ./python, from the repository root, to use this checkout's
caudal package instead of the one on PyPI.
"""

from __future__ import annotations

import json
import operator
import sys
import uuid
from itertools import permutations
from typing import Annotated, Protocol, TypedDict

import caudal
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

USER = "user:me"
BUDGET = 6  # turns in the prompt, as in the benchmark
RECENT = 2  # always keep the last 2 turns
DROP = 0.05  # attention for something the user drops


class Turn(TypedDict):
    speaker: str  # "user" or "assistant"
    text: str
    entities: list[str]


class State(TypedDict):
    space: str
    message: str  # the new user message
    turns: Annotated[list[Turn], operator.add]  # every turn so far
    topics: list[str]  # topics the new message names, such as "going back to the strollers"
    context: list[Turn]  # the turns recall picked for the prompt
    reply: str


class Models(Protocol):
    def extract(self, text: str, previous: str | None, known: list[str]) -> dict: ...
    def answer(self, context: list[Turn], message: str) -> str: ...


# --- The graph ------------------------------------------------------------------------

def build(mem: caudal.Store | caudal.Server, models: Models):
    def observe(state: State) -> dict:
        known = [i["id"] for i in mem.focus(state["space"], k=50)]
        previous = state["turns"][-1]["text"] if state["turns"] else None
        out = models.extract(state["message"], previous, known)
        entities = out["entities"]
        strength = 2.0 if out["decision"] else 1.0
        record(mem, state["space"], USER, entities, strength)
        if out["drops"]:
            mem.modulate(state["space"], [{"entity": e, "attention": DROP} for e in out["drops"]])
        turn = Turn(speaker="user", text=state["message"], entities=entities)
        return {"turns": [turn], "topics": out["topics"]}

    def recall(state: State) -> dict:
        """The item that matters now. If the message names items, one of those. If it
        names a topic ("back to the strollers"), one the topic links to. Otherwise,
        the user's top item. Ties go to the higher topic score plus the user's own
        score, which is what makes a stated choice ("I like X best") win."""
        space = state["space"]
        named = [e for e in state["turns"][-1]["entities"] if not e.startswith("topic:")]
        if len(named) == 1:
            top = named[0]
        else:
            items = mem.recall(space, user=USER, topics=state["topics"], k=50)
            if not items and state["topics"]:
                items = mem.recall(space, user=USER, k=50)
            if named:
                # The user's own score counts for every named item, so one chosen
                # earlier isn't lost when it isn't linked to the topic named now.
                scores = {i["id"]: i["score"] for i in mem.recall(space, user=USER, k=50)}
                scores.update({i["id"]: i["score"] for i in items})
                top = max(named, key=lambda e: scores.get(e, 0.0))
            else:
                top = items[0]["id"] if items else None
        earlier = state["turns"][:-1]  # the new message goes into the prompt on its own
        return {"context": pick(earlier, top)}

    def answer(state: State) -> dict:
        reply = models.answer(state["context"], state["message"])
        out = models.extract(reply, state["message"], [i["id"] for i in mem.focus(state["space"], k=50)])
        record(mem, state["space"], USER, out["entities"], 0.5)  # the assistant's mentions count half
        return {"reply": reply, "turns": [Turn(speaker="assistant", text=reply, entities=out["entities"])]}

    graph = StateGraph(State)
    graph.add_node("observe", observe)
    graph.add_node("recall", recall)
    graph.add_node("answer", answer)
    graph.add_edge(START, "observe")
    graph.add_edge("observe", "recall")
    graph.add_edge("recall", "answer")
    graph.add_edge("answer", END)
    return graph.compile(checkpointer=InMemorySaver())


def record(mem, space: str, src: str, entities: list[str], strength: float) -> None:
    """An edge from the user to each entity, and between entities named together,
    so that next() from a topic reaches its items."""
    if not entities:
        return
    events = [{"src": src, "dst": e, "intensity": strength} for e in entities]
    events += [{"src": a, "dst": b, "intensity": strength} for a, b in permutations(entities, 2)]
    mem.events(space, events)


def pick(turns: list[Turn], item: str | None) -> list[Turn]:
    """The last 2 turns, then the most recent turns about `item`, up to BUDGET, in order."""
    chosen = set(range(max(0, len(turns) - RECENT), len(turns)))
    for i in range(len(turns) - RECENT - 1, -1, -1):
        if len(chosen) >= BUDGET:
            break
        if item and item in turns[i]["entities"]:
            chosen.add(i)
    return [turns[i] for i in sorted(chosen)]


# --- Claude ---------------------------------------------------------------------------

EXTRACT_SYSTEM = """You label chat turns for an attention memory.

"entities": the things the current turn refers to, by name, by a description
("the light one") or by a pronoun the previous turn makes clear. Use ids with a type
prefix, lowercase, such as topic:strollers or product:koala-trek. Reuse a known id
whenever the turn means the same thing. Include the topic when the turn names it or
its kind of thing.

"topics": the topic ids the turn names explicitly ("going back to the strollers").

"drops": ids the user says to forget or stop considering. A change of subject is
not a drop.

"decision": true only when the user states a choice or a preference ("I like X best")."""

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "entities": {"type": "array", "items": {"type": "string"}},
        "topics": {"type": "array", "items": {"type": "string"}},
        "drops": {"type": "array", "items": {"type": "string"}},
        "decision": {"type": "boolean"},
    },
    "required": ["entities", "topics", "drops", "decision"],
    "additionalProperties": False,
}

ANSWER_SYSTEM = """You are a helpful shopping assistant in a chat. You see some earlier
turns of the conversation, not all of them, then the user's new message. Answer in one
or two short sentences. Use only facts the turns state; if they don't, say so."""

NOTHING = {"entities": [], "topics": [], "drops": [], "decision": False}


class Claude:
    """Claude Haiku 5.5 extracts entities; Claude Opus 5.5 answers."""

    def __init__(self, extract_model: str = "claude-haiku-5-5", answer_model: str = "claude-opus-5-5"):
        import anthropic

        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY, or `ant auth login`
        self.extract_model = extract_model
        self.answer_model = answer_model

    def extract(self, text: str, previous: str | None, known: list[str]) -> dict:
        prompt = (f"Known ids: {', '.join(known) or '(none yet)'}\n\n"
                  f"Previous turn: {previous or '(none)'}\nCurrent turn: {text}")
        r = self.client.messages.create(
            model=self.extract_model, max_tokens=1000, system=EXTRACT_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": EXTRACT_SCHEMA}},
        )
        if r.stop_reason != "end_turn":  # a refusal or a cut-off answer: record nothing
            return NOTHING
        out = json.loads(next(b.text for b in r.content if b.type == "text"))
        return {k: [e.strip().lower() for e in out[k] if e.strip()] if k != "decision" else out[k]
                for k in NOTHING}

    def answer(self, context: list[Turn], message: str) -> str:
        lines = "\n".join(f"[{t['speaker']}] {t['text']}" for t in context)
        # Server-side fallback: if Opus declines for policy reasons, the API retries
        # on its default fallback model inside the same call.
        r = self.client.beta.messages.create(
            model=self.answer_model, max_tokens=2000, system=ANSWER_SYSTEM,
            messages=[{"role": "user", "content": f"Earlier turns:\n{lines}\n\nNew message: {message}"}],
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        )
        if r.stop_reason == "refusal":
            return "Sorry, I can't help with that."
        return "".join(b.text for b in r.content if b.type == "text").strip()


# --- Run it ---------------------------------------------------------------------------

SCRIPT = [
    "I need a stroller for city walks. I'm looking at the Koala Trek, it weighs 7.3 kg.",
    "There's also the Brisa Duo at 9.8 kg, it has a bigger basket.",
    "I like the Koala Trek best, lighter for the stairs.",
    "Different thing: we also need a family car. What about the Velora Sport?",
    "The Velora Sport has 5 seats and does 6.1 l/100 km. The Norte Max has 7 seats.",
    "Seven seats sounds useful. How big is the Norte Max's boot?",
    "Ok. Back to the strollers: how much did the one I liked weigh?",
]


def chat(app, space: str, message: str, show: bool = True) -> str:
    out = app.invoke({"space": space, "message": message},
                     {"configurable": {"thread_id": space}})
    if show:
        print(f"\nuser       {message}")
        print(f"prompt     {len(out['context'])} of {len(out['turns']) - 2} earlier turns: "
              + " | ".join(t["text"][:40] for t in out["context"]))
        print(f"assistant  {out['reply']}")
    return out["reply"]


def main() -> None:
    mem = caudal.connect()
    space = f"chat:{uuid.uuid4().hex[:8]}"
    app = build(mem, Claude())
    try:
        if "--chat" in sys.argv:
            print("Talk to the agent; an empty line ends the chat.")
            while message := input("> ").strip():
                chat(app, space, message)
        else:
            for message in SCRIPT:
                chat(app, space, message)
            print(f"\nwhat matters now: {mem.next(space, USER, k=4)}")
    finally:
        mem.delete(space)


if __name__ == "__main__":
    main()

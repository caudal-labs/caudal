# /// script
# requires-python = ">=3.11"
# dependencies = ["caudal==0.3.0", "openai-agents==0.30.0"]
# ///
"""Recall an earlier decision in the OpenAI Agents SDK. No API key or server."""

import argparse
import asyncio
import json
from pathlib import Path

import caudal
from agents import Agent, Model, ModelResponse, RunConfig, RunHooks, Runner, Usage
from agents.run_config import ModelInputData
from openai.types.responses import ResponseOutputMessage, ResponseOutputText

NOTES = [
    "For stock, price 300 units.",
    "I choose 300 units for stock.",
    "Also price 350 units for stock.",
    "For delivery, compare rail and road.",
    "I choose rail for delivery.",
]
QUESTION = "Back to stock. Which plan did I choose?"
ITEMS = {"stock": ("300 units", "350 units"), "delivery": ("rail", "road")}


def labels(text):
    """Extract only the two topics and four items used by this conversation."""
    for topic, items in ITEMS.items():
        if topic in text:
            return topic, [item for item in items if item in text]
    return None, []


class Memory(RunHooks[str]):
    def __init__(self, store, space, report=None):
        self.store = store
        self.space = space
        self.report = report

    async def on_agent_start(self, context, agent):
        """Observe the new turn once. Never reinforce a turn just for recalling it."""
        text = context.context
        topic, items = labels(text)
        if items:
            self.store.events(self.space, [
                {"src": topic, "dst": item, "intensity": 2 if text.startswith("I choose") else 1}
                for item in items
            ])

    def recall(self, call):
        """Filter the prompt at the SDK boundary, leaving the transcript intact."""
        *history, question = call.model_data.input
        topic, named = labels(question["content"])
        top = self.store.next(self.space, topic, k=1) if topic else []
        item = top[0]["id"] if top else None
        if len(named) == 1:
            item = named[0]
        turns = [m for m in history if item in labels(m["content"])[1]][-3:]
        if self.report is not None:
            turns.append({"role": "assistant", "content": forecast(self.report, item)})
        return ModelInputData(input=[*turns, question], instructions=call.model_data.instructions)


def forecast(report, item):
    """Only add a completed result for the selected stock count."""
    if not isinstance(report, dict) or not isinstance(report.get("result"), dict):
        raise ValueError("Supply one finished forecast with a result object.")
    stock, result = report.get("stock"), report["result"]
    count, trials = result.get("stockouts"), result.get("trials")
    if (
        report.get("state") != "succeeded"
        or type(stock) is not int
        or f"{stock} units" != item
        or type(count) is not int
        or type(trials) is not int
        or not 0 <= count <= trials
        or trials < 1
    ):
        raise ValueError("Check the finished forecast and the selected stock count.")
    return f"Stock ran out in {count:,} of {trials:,} simulations."


class QuoteModel(Model):
    """Offline stand-in. Quote only the evidence that reached the model."""

    async def get_response(self, system_instructions, input, *args, **kwargs):
        self.prompt = [turn["content"] for turn in input]
        evidence = [
            text for text in self.prompt[:-1]
            if text.startswith(("I choose", "Stock ran out"))
        ]
        answer = " ".join(evidence) if self.prompt[-1].endswith("?") else "Recorded."
        message = ResponseOutputMessage(
            id="msg_demo", role="assistant", type="message", status="completed",
            content=[ResponseOutputText(
                type="output_text", text=answer or "No choice found.", annotations=[]
            )],
        )
        return ModelResponse(output=[message], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise NotImplementedError("Use Runner.run for this example.")


async def answer(memory, history, message, model):
    agent = Agent(
        name="Shop", instructions="Quote the chosen plan and any matching forecast.", model=model
    )
    result = await Runner.run(
        agent, [{"role": "user", "content": text} for text in [*history, message]],
        context=message, hooks=memory,
        run_config=RunConfig(tracing_disabled=True, call_model_input_filter=memory.recall),
    )
    return result.final_output


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["remember", "ask"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    db = args.folder / "attention.sqlite"
    model = QuoteModel()
    if args.action == "remember":
        if args.report:
            parser.error("Use --report with ask.")
        try:
            args.folder.mkdir(mode=0o700)
        except FileExistsError:
            parser.error("That folder already exists. Use ask to reopen it or pick a new folder.")
        memory = Memory(caudal.Store(db), "shop")
        for i, note in enumerate(NOTES):
            await answer(memory, NOTES[:i], note, model)
        print("Recorded links from five notes. Ask about stock in a fresh process.")
    else:
        if not db.is_file():
            parser.error("Return to the folder created by remember.")
        try:
            report = json.loads(args.report.read_text(encoding="utf-8")) if args.report else None
            if args.report and report is None:
                parser.error("Supply a finished forecast instead of null.")
            memory = Memory(caudal.Store(db), "shop", report)
            reply = await answer(memory, NOTES, QUESTION, model)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        print("Prompt", *model.prompt, sep="\n  ")
        print("Answer", reply)


if __name__ == "__main__":
    asyncio.run(main())

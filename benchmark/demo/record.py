"""Record the README demo from a real Caudal server and Claude Sonnet 5.5.

A short chat: the user picks a stroller, switches to cars for a few minutes, then
asks "how much did the one I liked weigh?". The script:

1. Replays the chat into Caudal (the event rule from caudal_bench/events.py) once
   per frame, each time into a new space, with the timestamps shifted so that the
   frame's moment is "now". So the bars in the GIF are real scores, decay included.
2. Picks context for the question two ways, as the benchmark does: the last 6 turns
   (without Caudal), and the last 2 turns plus turns about the item Caudal ranks
   first from the cue topic:stroller (with Caudal).
3. Asks Claude Sonnet 5.5 the question with each context and saves the replies.

Needs Caudal on the event clock; each demo space gets a 2-minute half-life:
    ./scripts/caudal-up.sh
    uv run --extra llm python demo/record.py
Output: demo/demo.json, which demo/render.py turns into the GIF.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from caudal_bench.answer import SCHEMA, SYSTEM, render
from caudal_bench.client import Caudal
from caudal_bench.events import USER_NODE, turn_events
from caudal_bench.llm import Claude
from caudal_bench.model import Probe, Turn

HERE = Path(__file__).parent
STEP = 10  # seconds of chat time per frame

S, C = "topic:stroller", "topic:car"
KOALA, BRISA, NUVI = "stroller:koala-trek", "stroller:brisa-duo", "stroller:nuvi-glide"
VELORA, TAMARO = "car:velora-x3", "car:tamaro-gt"
ITEMS = {KOALA: "Koala Trek", BRISA: "Brisa Duo", NUVI: "Nuvi Glide",
         VELORA: "Velora X3", TAMARO: "Tamaro GT"}

CHAT = [  # (seconds, speaker, text, mentions, emphasis)
    (0, "user", "I'm shopping for a stroller. Any good ones?", (S,), 1.0),
    (20, "assistant", "Three to look at: the Koala Trek, the Brisa Duo and the Nuvi Glide.", (S, KOALA, BRISA, NUVI), 1.0),
    (60, "user", "How much do they weigh?", (KOALA, BRISA, NUVI), 1.0),
    (80, "assistant", "Koala Trek 7.3 kg, Brisa Duo 9.1 kg, Nuvi Glide 8.4 kg.", (KOALA, BRISA, NUVI), 1.0),
    (120, "user", "I like the Koala Trek stroller best.", (S, KOALA), 2.0),
    (140, "assistant", "Good choice, it also folds with one hand.", (KOALA,), 1.0),
    (180, "user", "Different subject: my car lease ends next month.", (C,), 1.0),
    (200, "assistant", "Two good EVs: the Velora X3 and the Tamaro GT.", (C, VELORA, TAMARO), 1.0),
    (240, "user", "What range do they have?", (VELORA, TAMARO), 1.0),
    (260, "assistant", "Velora X3: 480 km. Tamaro GT: 410 km.", (VELORA, TAMARO), 1.0),
    (300, "user", "And the charging time?", (VELORA, TAMARO), 1.0),
    (320, "assistant", "Velora X3: 35 minutes. Tamaro GT: 50 minutes.", (VELORA, TAMARO), 1.0),
    (360, "user", "OK, I'll think about the car later.", (C,), 1.0),
    (380, "assistant", "Sure, the car can wait.", (C,), 1.0),
]
QUESTION = (420, "Going back to the strollers: how much did the one I liked weigh?")
BUDGET, RECENT = 6, 2
HALF_LIFE = 120.0  # seconds: the half-life the benchmark found best for chat


def turns() -> list[Turn]:
    return [Turn(i, sp, text, float(t), tuple(m), (), emphasis=e)
            for i, (t, sp, text, m, e) in enumerate(CHAT)]


def replay(client: Caudal, upto: float) -> str:
    """Ingest every turn up to `upto` seconds into a new space where `upto` is now."""
    space = f"demo:{uuid.uuid4().hex[:8]}"
    client.set_half_life(space, HALF_LIFE)
    anchor = datetime.now(timezone.utc) - timedelta(seconds=upto)
    for turn in turns():
        if turn.t <= upto:
            client.ingest(space, turn_events(turn, turn.mentions, anchor))
    return space


def main() -> None:
    frames = []
    with Caudal("http://localhost:18080") as client:
        client.check_event_clock()
        for upto in range(0, QUESTION[0] + 1, STEP):
            space = replay(client, upto)
            mine = client.next(space, USER_NODE)
            frames.append({"t": upto, "scores": {i: mine.get(i, 0.0) for i in ITEMS}})
            client.delete_space(space)
        space = replay(client, QUESTION[0])
        from_cue = client.next(space, S)
        client.delete_space(space)

    history = turns()
    ranked = {i: from_cue.get(i, 0.0) for i in (KOALA, BRISA, NUVI)}
    top = max(ranked, key=ranked.get)
    picked = {t.idx: t for t in history[-RECENT:]}
    for t in reversed(history[:-RECENT]):
        if len(picked) >= BUDGET:
            break
        if top in t.mentions:
            picked[t.idx] = t
    contexts = {
        "without": history[-BUDGET:],
        "with": [picked[i] for i in sorted(picked)],
    }

    probe = Probe("demo", len(history) - 1, float(QUESTION[0]), QUESTION[1], (S,), KOALA, "weight", "7.3 kg")
    claude = Claude(HERE.parent / ".cache" / "llm")
    replies = {}
    for name, ctx in contexts.items():
        out = claude.answer(SYSTEM, render(tuple(ctx), probe), SCHEMA)
        replies[name] = {"turns": [t.idx for t in ctx], **out["json"]}
    print(claude.usage.summary() if hasattr(claude.usage, "summary") else claude.usage)

    data = {
        "step": STEP, "items": ITEMS,
        "chat": [{"t": t, "speaker": sp, "text": text} for t, sp, text, _, _ in CHAT],
        "question": {"t": QUESTION[0], "text": QUESTION[1]},
        "frames": frames, "from_cue": ranked, "replies": replies,
    }
    (HERE / "demo.json").write_text(json.dumps(data, indent=2))
    print(json.dumps({"from_cue": ranked, "replies": replies}, indent=2))


if __name__ == "__main__":
    main()

"""Render demo/demo.json (from demo/record.py) into the README GIF.

    uv run --with pillow python demo/render.py
Output: ../docs/assets/caudal-demo.gif. Needs ffmpeg.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE.parent.parent / "docs" / "assets" / "caudal-demo.gif"
W, H, FPS = 960, 540, 10

BG, PANEL, LINE = "#0f172a", "#1e293b", "#334155"
TEXT, MUTED = "#e2e8f0", "#94a3b8"
USER_BUBBLE, BOT_BUBBLE = "#2563eb", "#334155"
STROLLER, CAR = "#f59e0b", "#38bdf8"
GOOD, BAD = "#22c55e", "#ef4444"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path, index in (("/System/Library/Fonts/HelveticaNeue.ttc", 1 if bold else 0),
                        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                         else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0)):
        if Path(path).exists():
            return ImageFont.truetype(path, size, index=index)
    return ImageFont.load_default(size)


F = {n: font(s, b) for n, s, b in [("h1", 26, True), ("h2", 17, True), ("body", 15, False),
                                   ("small", 13, False), ("bold", 15, True), ("big", 44, True)]}


def mmss(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(text, width) or [""]


def header(d: ImageDraw.ImageDraw, title: str, clock: str | None = None) -> None:
    d.text((28, 20), title, font=F["h1"], fill=TEXT)
    if clock:
        d.text((W - 28, 26), clock, font=F["h2"], fill=MUTED, anchor="ra")


def chat_panel(d: ImageDraw.ImageDraw, messages: list[dict], box=(28, 70, 492, 512)) -> None:
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 14, fill=PANEL)
    d.text((x0 + 16, y0 + 12), "Chat", font=F["h2"], fill=MUTED)
    blocks = []
    for m in messages:
        lines = wrap(m["text"], 40)
        blocks.append((m, lines, 22 * len(lines) + 16))
    y = y1 - 14
    for m, lines, h in reversed(blocks):
        y -= h
        if y < y0 + 40:
            break
        bw = max(d.textlength(l, font=F["body"]) for l in lines) + 24
        if m["speaker"] == "user":
            bx = x1 - 16 - bw
            fill = m.get("color", USER_BUBBLE)
        else:
            bx, fill = x0 + 16, BOT_BUBBLE
        d.rounded_rectangle((bx, y, bx + bw, y + h - 6), 10, fill=fill)
        for i, l in enumerate(lines):
            d.text((bx + 12, y + 7 + 22 * i), l, font=F["body"], fill="white")
        y -= 4


def bars_panel(d, data, scores: dict, top: float, box=(512, 70, 932, 512)) -> None:
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 14, fill=PANEL)
    d.text((x0 + 18, y0 + 12), "What Caudal thinks the user cares about", font=F["h2"], fill=TEXT)
    d.text((x0 + 18, y0 + 36), "live scores from a real Caudal server  ·  half-life 2 min",
           font=F["small"], fill=MUTED)
    y = y0 + 80
    for item, name in data["items"].items():
        color = STROLLER if item.startswith("stroller") else CAR
        d.text((x0 + 18, y + 4), name, font=F["body"], fill=TEXT)
        bx0, bx1 = x0 + 130, x1 - 70
        d.rounded_rectangle((bx0, y, bx1, y + 26), 6, fill=BG)
        v = scores.get(item, 0.0)
        if v > 0:
            d.rounded_rectangle((bx0, y, bx0 + max(8, (bx1 - bx0) * v / top), y + 26), 6, fill=color)
        d.text((x1 - 18, y + 4), f"{v:.2f}", font=F["body"], fill=MUTED, anchor="ra")
        y += 52
    y += 6
    for color, label in ((STROLLER, "strollers"), (CAR, "cars")):
        d.rounded_rectangle((x0 + 18, y + 3, x0 + 32, y + 17), 3, fill=color)
        d.text((x0 + 40, y), label, font=F["small"], fill=MUTED)
        x0 += 110
    d.text((box[0] + 18, y1 - 58), "Each mention pushes a score up. Time pulls it down.",
           font=F["small"], fill=MUTED)
    d.text((box[0] + 18, y1 - 38), "The agent sends events and asks what matters now.",
           font=F["small"], fill=MUTED)


def compare(img, data) -> None:
    d = ImageDraw.Draw(img)
    header(d, "Same question, same model, 6 lines of context each")
    q = data["question"]["text"]
    d.rounded_rectangle((28, 66, 932, 104), 10, fill=USER_BUBBLE)
    d.text((44, 75), f"User: {q}", font=F["bold"], fill="white")
    chat = data["chat"]
    for i, (key, title, color) in enumerate((("without", "Without Caudal: the last 6 messages", BAD),
                                             ("with", "With Caudal: lines about what the user means", GOOD))):
        x0 = 28 + i * 462
        box = (x0, 118, x0 + 442, 512)
        d.rounded_rectangle(box, 14, fill=PANEL, outline=color, width=2)
        d.text((x0 + 16, 130), title, font=F["h2"], fill=TEXT)
        y = 162
        if key == "with":
            ranked = sorted(data["from_cue"].items(), key=lambda kv: -kv[1])
            txt = "Caudal, from \"strollers\": " + ", ".join(
                f"{data['items'][k]} {v:.2f}" for k, v in ranked)
            for l in wrap(txt, 52):
                d.text((x0 + 16, y), l, font=F["small"], fill=STROLLER)
                y += 18
            y += 4
        else:
            d.text((x0 + 16, y), "Recent messages are all about cars.", font=F["small"], fill=CAR)
            y += 22
        for idx in data["replies"][key]["turns"]:
            m = chat[idx]
            who = "User" if m["speaker"] == "user" else "Bot"
            for j, l in enumerate(wrap(f"{who}: {m['text']}", 54)):
                d.text((x0 + 16, y), l, font=F["small"], fill=MUTED if j or who == "Bot" else TEXT)
                y += 18
            y += 3
        y = 402
        d.line((x0 + 16, y - 8, x0 + 426, y - 8), fill=LINE)
        d.text((x0 + 16, y), "Claude Sonnet 5.5 answers:", font=F["small"], fill=MUTED)
        for j, l in enumerate(wrap(data["replies"][key]["answer"], 46)):
            d.text((x0 + 16, y + 22 + 21 * j), l, font=F["bold"], fill=color)
        mark(d, x0 + 410, 142, key == "with", color)


def mark(d: ImageDraw.ImageDraw, x: int, y: int, ok: bool, color: str) -> None:
    """A drawn check or cross, centred on (x, y): no font has to have the glyph."""
    if ok:
        d.line((x - 9, y, x - 3, y + 7, x + 10, y - 8), fill=color, width=4, joint="curve")
    else:
        d.line((x - 8, y - 8, x + 8, y + 8), fill=color, width=4)
        d.line((x - 8, y + 8, x + 8, y - 8), fill=color, width=4)


def end_card(img) -> None:
    d = ImageDraw.Draw(img)
    d.text((W // 2, 56), "Benchmark: 300 questions like this one", font=F["h1"], fill=TEXT, anchor="ma")
    d.text((W // 2, 94), "How often Claude Sonnet 5.5 finds the item the user means",
           font=F["body"], fill=MUTED, anchor="ma")
    rows = [("Last 6 messages", 0.50, "6 lines", BAD), ("Keyword search", 0.27, "6 lines", BAD),
            ("Caudal", 0.87, "5.6 lines", GOOD), ("Whole chat", 0.99, "24 lines", MUTED)]
    y = 148
    for name, v, ctx, color in rows:
        d.text((90, y + 8), name, font=F["h2"], fill=TEXT)
        bx0, bx1 = 280, 760
        d.rounded_rectangle((bx0, y, bx1, y + 40), 8, fill=PANEL)
        d.rounded_rectangle((bx0, y, bx0 + (bx1 - bx0) * v, y + 40), 8, fill=color)
        d.text((bx0 + 14, y + 9), f"{v:.0%}", font=F["h2"], fill="white" if color != MUTED else BG)
        d.text((780, y + 10), ctx, font=F["body"], fill=MUTED)
        y += 64
    d.text((W // 2, 430), "Caudal: what matters to your agent right now.", font=F["h1"], fill=TEXT, anchor="ma")
    d.text((W // 2, 470), "github.com/caudal-labs/caudal  ·  reproduce it: benchmark/RESULTS.md",
           font=F["body"], fill=MUTED, anchor="ma")


def main() -> None:
    data = json.loads((HERE / "demo.json").read_text())
    top = max(max(f["scores"].values()) for f in data["frames"])
    frames: list[tuple[Image.Image, float]] = []  # (image, seconds)
    shown = 0
    for f in data["frames"]:
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        header(d, "Caudal  ·  attention memory for AI agents", f"chat time {mmss(f['t'])}")
        msgs = [m for m in data["chat"] if m["t"] <= f["t"]]
        chat_panel(d, msgs)
        bars_panel(d, data, f["scores"], top)
        new = len(msgs) > shown
        shown = len(msgs)
        frames.append((img, 0.9 if new else 0.12))

    last = data["frames"][-1]
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, "Caudal  ·  attention memory for AI agents", f"chat time {mmss(data['question']['t'])}")
    chat_panel(d, data["chat"] + [{"speaker": "user", "text": data["question"]["text"], "color": "#7c3aed"}])
    bars_panel(d, data, last["scores"], top)
    frames.append((img, 2.6))

    img = Image.new("RGB", (W, H), BG)
    compare(img, data)
    frames.append((img, 7.0))
    img = Image.new("RGB", (W, H), BG)
    end_card(img)
    frames.append((img, 5.0))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    lines = []
    for i, (im, secs) in enumerate(frames):
        im.save(tmp / f"f{i:03d}.png")
        lines += [f"file 'f{i:03d}.png'", f"duration {secs}"]
    lines.append(f"file 'f{len(frames) - 1:03d}.png'")
    (tmp / "list.txt").write_text("\n".join(lines))
    frames[len(data["frames"]) + 1][0].save(OUT.with_name("caudal-compare.png"))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(tmp / "list.txt"), "-vf",
                    "split[a][b];[a]palettegen=max_colors=96:stats_mode=full[p];"
                    "[b][p]paletteuse=dither=none", "-loop", "0", str(OUT)], check=True)
    shutil.rmtree(tmp)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB, {sum(s for _, s in frames):.0f} s)")


if __name__ == "__main__":
    main()

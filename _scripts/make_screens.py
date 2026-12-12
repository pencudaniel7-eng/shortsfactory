#!/usr/bin/env python
"""
make_screens.py - draws screen b-roll for any kind of short.

    python make_screens.py              only what is missing
    python make_screens.py --all        redraws everything
    python make_screens.py shop_orders  that one scene only
    python make_screens.py --list       lists the scenes there are

A shop's orders coming in, a restaurant's bookings, a gym's classes, a budget,
a chat with a customer, a checklist ticking itself off. Nobody sells footage
of that - so these are drawn frame by frame and encoded straight to mp4.

Nine kinds: chat, checklist, stats, notifications, search, table, editor,
terminal and browser. What each scene shows is plain text in
_library\\screen_scenes.json - change a name, a number or a message there and
redraw that scene.

Output lands in Clips\\screen_recordings and gets tagged into the same
_tags.json the builder matches captions against, so a sentence about bookings
can pull the picture of a booking list.

Runs on whichever Python has Pillow - paths.py finds it, you do not choose.
"""

import json
import os
import re
import subprocess
import sys

import paths

ROOT = paths.ROOT
OUT_DIR = os.path.join(ROOT, "Clips", "screen_recordings")
TAGS = os.path.join(ROOT, "Clips", "temp_pexels", "_tags.json")
SCENES_FILE = os.path.join(ROOT, "_library", "screen_scenes.json")

FFMPEG = paths.ffmpeg()

WIDTH, HEIGHT, FPS = 1080, 1920, 24

MONO = r"C:\Windows\Fonts\consola.ttf"
MONO_BOLD = r"C:\Windows\Fonts\consolab.ttf"

# Segoe UI ships with every Windows 10 and 11, so the app-style screens can
# rely on it. Consolas stays for the code-style ones.
SANS = r"C:\Windows\Fonts\segoeui.ttf"
SANS_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
SANS_SEMI = r"C:\Windows\Fonts\seguisb.ttf"

ACCENT = (37, 99, 235)
BUBBLE = (48, 54, 66)

# a dark editor palette, high contrast so it survives the 20% tint on top
INK = {
    "bg": (13, 17, 23),
    "panel": (22, 27, 34),
    "chrome": (33, 38, 45),
    "text": (201, 209, 217),
    "dim": (110, 118, 129),
    "green": (63, 185, 80),
    "red": (248, 81, 73),
    "yellow": (210, 153, 34),
    "blue": (88, 166, 255),
    "purple": (188, 140, 255),
    "orange": (255, 166, 87),
}

KEYWORDS = ("const", "let", "var", "function", "return", "if", "else", "export",
            "import", "from", "await", "async", "new", "class", "public",
            "select", "where", "insert", "update", "delete", "true", "false",
            "null", "def", "for", "in", "not")


def say(message=""):
    print(message)
    sys.stdout.flush()


# ---------------------------------------------------------------- scenes


# the scenes themselves live next door - this file draws, that one
# decides what gets drawn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen_library import SCENES as DEFAULT_SCENES


def load_scenes():
    if os.path.isfile(SCENES_FILE):
        try:
            with open(SCENES_FILE, encoding="utf-8") as handle:
                stored = json.load(handle)
            if isinstance(stored, list) and stored:
                return stored
        except (ValueError, OSError):
            pass
    os.makedirs(os.path.dirname(SCENES_FILE), exist_ok=True)
    with open(SCENES_FILE, "w", encoding="utf-8") as handle:
        json.dump(DEFAULT_SCENES, handle, indent=2, ensure_ascii=False)
    return DEFAULT_SCENES


# ---------------------------------------------------------------- drawing


def colour_for(style):
    return {
        "danger": INK["red"],
        "good": INK["green"],
        "green": INK["green"],
        "comment": INK["dim"],
        "dim": INK["dim"],
        "text": INK["text"],
        "code": INK["text"],
    }.get(style, INK["text"])


def draw_window(draw, title, height, fonts):
    """
    A window with a title bar, so it reads as a screen and not a poster. It is
    centred on the frame: a short is watched on a phone held upright, and dead
    space top and bottom is where the captions and the hook card live.
    """
    top = max(220, (HEIGHT - height) // 2)
    left, right = 40, WIDTH - 40
    draw.rounded_rectangle([left, top, right, top + height], 18, fill=INK["panel"])
    draw.rounded_rectangle([left, top, right, top + 76], 18, fill=INK["chrome"])
    draw.rectangle([left, top + 58, right, top + 76], fill=INK["chrome"])
    for index, shade in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw.ellipse([left + 30 + index * 34, top + 28, left + 48 + index * 34,
                      top + 46], fill=shade)
    draw.text((left + 150, top + 24), title[:38], font=fonts["small"], fill=INK["dim"])
    return left, top + 76


def code_pieces(text, style):
    """Very small tokeniser - enough that code reads as code, not as prose."""
    if style in ("comment", "dim"):
        return [(text, INK["dim"])]
    if style == "danger":
        return [(text, INK["red"])]
    if style == "good":
        return [(text, INK["green"])]
    pieces, buffer = [], ""
    for token in re.split(r"(\s+|[(){}\[\],;:'\"`])", text):
        if not token:
            continue
        if token.strip() in KEYWORDS:
            if buffer:
                pieces.append((buffer, INK["text"]))
                buffer = ""
            pieces.append((token, INK["purple"]))
        elif token.startswith(("'", '"', "`")):
            if buffer:
                pieces.append((buffer, INK["text"]))
                buffer = ""
            pieces.append((token, INK["blue"]))
        else:
            buffer += token
    if buffer:
        pieces.append((buffer, INK["text"]))
    return pieces


def frames_editor(scene, fonts, total):
    from PIL import Image, ImageDraw
    lines = scene.get("lines") or []
    note = scene.get("note") or ""
    reveal_end = int(total * 0.62)
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, body = draw_window(draw, scene.get("title", "editor"),
                                 int(len(lines) * fonts['size'] * 1.75) + 200, fonts)
        shown = len(lines) if number >= reveal_end else \
            max(1, int(len(lines) * (number / float(max(1, reveal_end)))) + 1)
        y = body + 40
        for index, entry in enumerate(lines[:shown]):
            text, style = (entry + ["text"])[:2] if isinstance(entry, list) else (entry, "text")
            # the highlight goes down first, or it paints over the line number
            if style == "danger":
                draw.rectangle([left + 8, y - 10, WIDTH - 48, y + 62],
                               fill=(58, 22, 24))
                draw.rectangle([left + 8, y - 10, left + 16, y + 62], fill=INK["red"])
            draw.text((left + 40, y), "%2d" % (index + 1), font=fonts["small"],
                      fill=(96, 104, 116))
            x = left + 118
            for piece, shade in code_pieces(text, style):
                draw.text((x, y), piece, font=fonts["mono"], fill=shade)
                x += draw.textlength(piece, font=fonts["mono"])
            y += int(fonts['size'] * 1.75)
        # a cursor on the line being written
        if number < reveal_end and number % 12 < 7 and shown <= len(lines):
            draw.rectangle([left + 118, y - 66, left + 132, y - 12], fill=INK["text"])
        if note and number > total * 0.45:
            draw.text((left + 30, y + 24), "> " + note,
                      font=fonts["small_bold"], fill=INK["orange"])
        yield image


def frames_terminal(scene, fonts, total):
    from PIL import Image, ImageDraw
    command = scene.get("command") or ""
    output = scene.get("output") or []
    typed_end = int(total * 0.3)
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, body = draw_window(draw, scene.get("title", "bash"),
                                 int((len(output) + 3) * fonts['size'] * 1.62) + 170, fonts)
        y = body + 40
        draw.text((left + 40, y), "~/app $ ", font=fonts["mono_bold"], fill=INK["green"])
        prompt_width = draw.textlength("~/app $ ", font=fonts["mono_bold"])
        typed = command if number >= typed_end else \
            command[:int(len(command) * number / float(max(1, typed_end))) + 1]
        draw.text((left + 40 + prompt_width, y), typed, font=fonts["mono"],
                  fill=INK["text"])
        if number < typed_end and number % 10 < 6:
            draw.rectangle([left + 44 + prompt_width + draw.textlength(typed, font=fonts["mono"]),
                            y, left + 56 + prompt_width + draw.textlength(typed, font=fonts["mono"]),
                            y + 48], fill=INK["text"])
        y += 78
        if number > typed_end:
            # the last line is the punchline; get there early and hold it
            span = max(1, (total - typed_end) * 0.55)
            shown = min(len(output), int(len(output) * (number - typed_end) / float(span)) + 1)
            for entry in output[:shown]:
                text, style = (entry + ["text"])[:2] if isinstance(entry, list) else (entry, "text")
                draw.text((left + 40, y), text, font=fonts["mono"], fill=colour_for(style))
                y += int(fonts['size'] * 1.62)
        yield image


def frames_table(scene, fonts, total):
    from PIL import Image, ImageDraw
    columns = scene.get("columns") or []
    rows = scene.get("rows") or []
    badge = scene.get("badge") or ""
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, body = draw_window(draw, scene.get("title", "table"),
                                 len(rows) * 88 + 300, fonts)
        y = body + 36
        if badge:
            width = draw.textlength(badge, font=fonts["small_bold"]) + 44
            fill, edge = {"good": ((20, 60, 36), INK["green"]),
                          "danger": ((58, 22, 24), INK["red"])}.get(
                scene.get("badge_tone", "info"), ((18, 40, 72), INK["blue"]))
            draw.rounded_rectangle([WIDTH - 60 - width, y, WIDTH - 60, y + 52], 26,
                                   fill=fill, outline=edge, width=2)
            draw.text((WIDTH - 40 - width, y + 12), badge, font=fonts["small_bold"],
                      fill=edge)
        y += 74
        span = max(1, len(columns))
        # columns as wide as what goes in them: equal quarters put
        # contract_signed.pdf straight through the file size next to it
        widest = []
        for index in range(span):
            cells = [str(columns[index])] + [str(r[index]) for r in rows if len(r) > index]
            widest.append(max(len(c) for c in cells) + 2)
        room = WIDTH - 160
        scale = room / float(sum(widest))
        edges, cursor = [], left + 40
        for measure in widest:
            edges.append(cursor)
            cursor += measure * scale
        for index, column in enumerate(columns):
            draw.text((edges[index], y), column, font=fonts["small_bold"],
                      fill=INK["blue"])
        y += 56
        draw.line([left + 30, y, WIDTH - 70, y], fill=INK["chrome"], width=3)
        y += 18
        shown = min(len(rows), int(len(rows) * number / float(total * 0.55)) + 1)
        for row in rows[:shown]:
            for index, value in enumerate(row[:span]):
                draw.text((edges[index], y), str(value),
                          font=fonts["small"], fill=INK["text"])
            y += 88
        yield image


def frames_browser(scene, fonts, total):
    from PIL import Image, ImageDraw
    switch = int(total * 0.5)
    tone = INK["red"] if scene.get("tone") == "danger" else INK["green"]
    for number in range(total):
        after = number >= switch
        url = scene.get("url_after" if after else "url_before", "")
        body_lines = scene.get("body_after" if after else "body_before", [])
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, body = draw_window(draw, scene.get("title", "browser"),
                                 200 + 92 * max(3, len(body_lines)), fonts)
        draw.rounded_rectangle([left + 30, body + 24, WIDTH - 70, body + 96], 34,
                               fill=INK["bg"], outline=INK["chrome"], width=2)
        # the digit that changed is the whole point, so it is coloured
        head = re.sub(r"(\d+)$", "", url)
        tail = (re.search(r"(\d+)$", url) or [None, ""])[1] if re.search(r"\d+$", url) else ""
        draw.text((left + 70, body + 40), head, font=fonts["small"], fill=INK["dim"])
        draw.text((left + 70 + draw.textlength(head, font=fonts["small"]), body + 40),
                  tail, font=fonts["small_bold"],
                  fill=tone if after else INK["text"])
        y = body + 170
        for index, line in enumerate(body_lines):
            font = fonts["mono_bold"] if index == 0 else fonts["mono"]
            shade = (tone if after else INK["text"]) if index == 0 else INK["text"]
            draw.text((left + 60, y), str(line), font=font, fill=shade)
            y += 78
        yield image


# ------------------------------------------------------- app-style screens


def ease(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def wrap(draw, text, font, width):
    words, lines, line = str(text).split(), [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if not line or draw.textlength(trial, font=font) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines or [""]


def draw_phone(draw, title, fonts):
    """A phone-style panel: status bar, a title, a divider. Returns the content box."""
    left, top, right, bottom = 70, 230, WIDTH - 70, HEIGHT - 230
    draw.rounded_rectangle([left, top, right, bottom], 64, fill=INK["panel"],
                           outline=INK["chrome"], width=3)
    draw.text((left + 60, top + 36), "9:41", font=fonts["sans_small"], fill=INK["text"])
    battery = right - 124
    draw.rounded_rectangle([battery, top + 46, battery + 56, top + 74], 7,
                           outline=INK["dim"], width=3)
    draw.rectangle([battery + 7, top + 52, battery + 42, top + 68], fill=INK["green"])
    draw.rectangle([battery + 58, top + 55, battery + 63, top + 65], fill=INK["dim"])
    draw.text((left + 60, top + 104), str(title)[:26], font=fonts["sans_title"],
              fill=INK["text"])
    draw.line([left + 40, top + 196, right - 40, top + 196], fill=INK["chrome"], width=2)
    return left, top + 226, right, bottom


def frames_chat(scene, fonts, total):
    from PIL import Image, ImageDraw
    messages = scene.get("messages") or []
    count = max(1, len(messages))
    span = total * 0.8
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, top, right, bottom = draw_phone(draw, scene.get("title", "Messages"), fonts)
        shown = min(count, int(number / (span / count)) + 1)

        blocks = []
        for who, text in messages[:shown]:
            lines = wrap(draw, text, fonts["sans"], 600)
            blocks.append((who, lines, len(lines) * 54 + 44))
        needed = sum(height + 26 for _, _, height in blocks) + 90
        room = bottom - top - 40
        y = top + 20 - max(0, needed - room)

        for who, lines, height in blocks:
            widest = max(draw.textlength(line, font=fonts["sans"]) for line in lines)
            width = int(widest) + 58
            mine = who == "me"
            x = right - 50 - width if mine else left + 50
            if y + height > top:
                draw.rounded_rectangle([x, max(y, top), x + width, y + height], 30,
                                       fill=ACCENT if mine else BUBBLE)
                line_y = y + 20
                for line in lines:
                    if line_y >= top:
                        draw.text((x + 29, line_y), line, font=fonts["sans"],
                                  fill=(255, 255, 255) if mine else INK["text"])
                    line_y += 54
            y += height + 26

        # three dots while the next message is on its way
        if shown < count and number % 18 < 13 and y + 70 < bottom:
            mine = messages[shown][0] == "me"
            x = right - 190 if mine else left + 50
            draw.rounded_rectangle([x, y, x + 140, y + 64], 30, fill=BUBBLE)
            for dot in range(3):
                shade = INK["text"] if (number // 6) % 3 == dot else INK["dim"]
                draw.ellipse([x + 30 + dot * 32, y + 24, x + 46 + dot * 32, y + 40], fill=shade)
        yield image


def frames_checklist(scene, fonts, total):
    from PIL import Image, ImageDraw
    items = scene.get("items") or []
    count = max(1, len(items))
    start = total * 0.12
    step = (total * 0.62) / count
    note = scene.get("note") or ""
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, top, right, bottom = draw_phone(draw, scene.get("title", "Checklist"), fonts)
        ticked_count = 0
        y = top + 120
        for index, entry in enumerate(items):
            text, done = (list(entry) + [True])[:2] if isinstance(entry, (list, tuple)) else (entry, True)
            ticked = bool(done) and number >= start + step * (index + 1)
            if ticked:
                ticked_count += 1
            lines = wrap(draw, text, fonts["sans"], right - left - 240)
            cx, cy = left + 92, y + 28
            if ticked:
                draw.ellipse([cx - 27, cy - 27, cx + 27, cy + 27], fill=INK["green"])
                draw.line([(cx - 13, cy + 1), (cx - 3, cy + 12), (cx + 15, cy - 11)],
                          fill=INK["bg"], width=7, joint="curve")
            else:
                draw.ellipse([cx - 27, cy - 27, cx + 27, cy + 27], outline=INK["dim"], width=4)
            line_y = y
            for line in lines:
                draw.text((left + 152, line_y), line, font=fonts["sans"],
                          fill=INK["dim"] if ticked else INK["text"])
                if ticked:
                    length = draw.textlength(line, font=fonts["sans"])
                    draw.line([left + 152, line_y + 30, left + 152 + length, line_y + 30],
                              fill=INK["dim"], width=3)
                line_y += 54
            y = max(line_y, y + 64) + 38

        bar_left, bar_right, bar_y = left + 50, right - 50, top + 18
        draw.rounded_rectangle([bar_left, bar_y, bar_right, bar_y + 18], 9, fill=INK["chrome"])
        filled = bar_left + (bar_right - bar_left) * ticked_count / float(count)
        if filled > bar_left + 18:
            draw.rounded_rectangle([bar_left, bar_y, filled, bar_y + 18], 9, fill=INK["green"])
        draw.text((bar_left, bar_y + 34), "%d of %d done" % (ticked_count, len(items)),
                  font=fonts["sans_small"], fill=INK["dim"])
        if note and number > total * 0.7:
            draw.text((left + 60, bottom - 110), note, font=fonts["sans_bold"], fill=INK["orange"])
        yield image


def split_number(value):
    """'$3,240' -> ('$', 3240.0, '', 0, True). What counts up, and what stays."""
    found = re.search(r"\d[\d,]*(\.\d+)?", value)
    if not found:
        return value, None, "", 0, False
    raw = found.group(0)
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    return (value[:found.start()], float(raw.replace(",", "")), value[found.end():],
            decimals, "," in raw)


def frames_stats(scene, fonts, total):
    from PIL import Image, ImageDraw
    value = str(scene.get("value", ""))
    label = scene.get("label", "")
    delta = scene.get("delta", "")
    good = scene.get("tone", "good") != "danger"
    bars = scene.get("bars") or []
    prefix, target, suffix, decimals, commas = split_number(value)
    peak = max([float(bar[1]) for bar in bars] or [1.0]) or 1.0
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, top, right, bottom = draw_phone(draw, scene.get("title", "Stats"), fonts)
        middle = (left + right) / 2.0
        progress = ease(number / (total * 0.55))

        if target is None:
            shown = value
        else:
            pattern = "{:,.%df}" % decimals if commas else "{:.%df}" % decimals
            shown = prefix + pattern.format(target * progress) + suffix
        font = fonts["sans_huge"]
        while draw.textlength(shown, font=font) > right - left - 120 and font.size > 90:
            font = font.font_variant(size=font.size - 10)
        draw.text((middle - draw.textlength(shown, font=font) / 2, top + 30), shown,
                  font=font, fill=INK["text"])
        draw.text((middle - draw.textlength(label, font=fonts["sans"]) / 2, top + 270),
                  label, font=fonts["sans"], fill=INK["dim"])

        if delta and progress > 0.6:
            width = draw.textlength(delta, font=fonts["sans_bold"]) + 60
            fill, edge = ((20, 60, 36), INK["green"]) if good else ((58, 22, 24), INK["red"])
            draw.rounded_rectangle([middle - width / 2, top + 350, middle + width / 2, top + 426],
                                   38, fill=fill, outline=edge, width=2)
            draw.text((middle - width / 2 + 30, top + 364), delta, font=fonts["sans_bold"], fill=edge)

        if bars:
            base = bottom - 110
            ceiling = top + 500
            slot = (right - left - 120) / float(len(bars))
            bar_width = slot * 0.58
            for index, (name, amount) in enumerate(bars):
                grow = ease((number - total * 0.15 - index * 4) / (total * 0.4))
                height = (base - ceiling) * (float(amount) / peak) * grow
                x = left + 60 + index * slot + (slot - bar_width) / 2
                fill = INK["green"] if index == len(bars) - 1 else ACCENT
                if height > 14:
                    draw.rounded_rectangle([x, base - height, x + bar_width, base], 12, fill=fill)
                caption = str(name)
                draw.text((x + bar_width / 2 - draw.textlength(caption, font=fonts["sans_small"]) / 2,
                           base + 16), caption, font=fonts["sans_small"], fill=INK["dim"])
        yield image


def frames_notifications(scene, fonts, total):
    from PIL import Image, ImageDraw
    cards = scene.get("cards") or []
    count = max(1, len(cards))
    start = total * 0.1
    step = (total * 0.6) / count
    clock = scene.get("clock", "9:41")
    date = scene.get("date", "Tuesday, 14 May")

    backdrop = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
    shade = ImageDraw.Draw(backdrop)
    for row in range(0, HEIGHT, 4):
        mix = row / float(HEIGHT)
        colour = tuple(int(a + (b - a) * mix) for a, b in zip((22, 30, 54), (8, 9, 13)))
        shade.rectangle([0, row, WIDTH, row + 4], fill=colour)

    for number in range(total):
        image = backdrop.copy()
        draw = ImageDraw.Draw(image)
        draw.text((WIDTH / 2 - draw.textlength(clock, font=fonts["sans_huge"]) / 2, 250), clock,
                  font=fonts["sans_huge"], fill=INK["text"])
        draw.text((WIDTH / 2 - draw.textlength(date, font=fonts["sans"]) / 2, 500), date,
                  font=fonts["sans"], fill=INK["dim"])

        arrived = [index for index in range(len(cards)) if number >= start + step * index]
        y = 640
        for order, index in enumerate(reversed(arrived)):
            app, title, text, when = (list(cards[index]) + ["", "", "", ""])[:4]
            offset = 0
            if order == 0:
                offset = int((1 - ease((number - (start + step * index)) / 8.0)) * -70)
            lines = wrap(draw, text, fonts["sans"], WIDTH - 260)[:2]
            height = 150 + len(lines) * 52 + 26
            top = y + offset
            draw.rounded_rectangle([90, top, WIDTH - 90, top + height], 38, fill=(34, 39, 50))
            draw.rounded_rectangle([130, top + 32, 180, top + 82], 13, fill=ACCENT)
            initial = str(app)[:1].upper()
            draw.text((155 - draw.textlength(initial, font=fonts["sans_bold"]) / 2, top + 34),
                      initial, font=fonts["sans_bold"], fill=(255, 255, 255))
            draw.text((200, top + 40), str(app).upper(), font=fonts["sans_small"], fill=INK["dim"])
            draw.text((WIDTH - 130 - draw.textlength(when, font=fonts["sans_small"]), top + 40),
                      when, font=fonts["sans_small"], fill=INK["dim"])
            draw.text((130, top + 98), title, font=fonts["sans_bold"], fill=INK["text"])
            line_y = top + 152
            for line in lines:
                draw.text((130, line_y), line, font=fonts["sans"], fill=INK["text"])
                line_y += 52
            y += height + 24
            if y > HEIGHT - 220:
                break
        yield image


def frames_search(scene, fonts, total):
    from PIL import Image, ImageDraw
    query = scene.get("query", "")
    results = scene.get("results") or []
    typed_end = int(total * 0.35)
    for number in range(total):
        image = Image.new("RGB", (WIDTH, HEIGHT), INK["bg"])
        draw = ImageDraw.Draw(image)
        left, top, right, bottom = draw_phone(draw, scene.get("title", "Search"), fonts)
        draw.rounded_rectangle([left + 40, top + 10, right - 40, top + 112], 51,
                               fill=INK["bg"], outline=INK["chrome"], width=3)
        draw.ellipse([left + 84, top + 38, left + 124, top + 78], outline=INK["dim"], width=5)
        draw.line([left + 118, top + 72, left + 136, top + 90], fill=INK["dim"], width=6)
        typed = query if number >= typed_end else \
            query[:int(len(query) * number / float(max(1, typed_end))) + 1]
        draw.text((left + 160, top + 36), typed, font=fonts["sans"], fill=INK["text"])
        if number < typed_end and number % 10 < 6:
            x = left + 164 + draw.textlength(typed, font=fonts["sans"])
            draw.rectangle([x, top + 40, x + 5, top + 88], fill=INK["text"])
        if number > typed_end and results:
            per = (total * 0.5) / len(results)
            shown = min(len(results), int((number - typed_end) / per) + 1)
            y = top + 170
            for title, subtitle in results[:shown]:
                draw.text((left + 60, y), title, font=fonts["sans_bold"], fill=INK["blue"])
                line_y = y + 60
                for line in wrap(draw, subtitle, fonts["sans_small"], right - left - 120)[:2]:
                    draw.text((left + 60, line_y), line, font=fonts["sans_small"], fill=INK["dim"])
                    line_y += 44
                y = line_y + 30
                draw.line([left + 60, y - 14, right - 60, y - 14], fill=INK["chrome"], width=2)
        yield image


RENDERERS = {"editor": frames_editor, "terminal": frames_terminal,
             "table": frames_table, "browser": frames_browser,
             "chat": frames_chat, "checklist": frames_checklist, "stats": frames_stats,
             "notifications": frames_notifications, "search": frames_search}


TEXT_WIDTH = WIDTH - 220          # window, minus the gutter and both margins


def longest_line(scene):
    """The widest thing this scene has to fit, in characters."""
    widest = 0
    for key in ("lines", "output"):
        for entry in scene.get(key) or []:
            text = entry[0] if isinstance(entry, list) else entry
            widest = max(widest, len(str(text)))
    for key in ("command", "url_before", "url_after", "note"):
        widest = max(widest, len(str(scene.get(key) or "")))
    for row in scene.get("rows") or []:
        widest = max(widest, sum(len(str(c)) + 4 for c in row))
    for line in scene.get("body_before") or []:
        widest = max(widest, len(str(line)))
    return max(widest, 10)


def build_fonts(scene=None):
    """
    Consolas advances about 0.55 of its point size per character, so the size
    is worked back from the longest line. A scene you add later fits by itself
    instead of running off the edge the way the first drafts did.
    """
    from PIL import ImageFont
    size = 42
    if scene:
        size = int(TEXT_WIDTH / (0.55 * longest_line(scene)))
        size = max(24, min(42, size))
    small = max(22, int(size * 0.82))

    def sans(path, px):
        for candidate in (path, SANS, MONO):
            if os.path.isfile(candidate):
                return ImageFont.truetype(candidate, px)
        return ImageFont.load_default()

    return {
        "mono": ImageFont.truetype(MONO, size),
        "mono_bold": ImageFont.truetype(MONO_BOLD, size),
        "small": ImageFont.truetype(MONO, small),
        "small_bold": ImageFont.truetype(MONO_BOLD, small),
        "size": size,
        "sans": sans(SANS, 40),
        "sans_small": sans(SANS, 32),
        "sans_bold": sans(SANS_BOLD, 42),
        "sans_title": sans(SANS_BOLD, 52),
        "sans_big": sans(SANS_BOLD, 124),
        "sans_huge": sans(SANS_SEMI, 200),
    }


def render(scene, fonts):
    kind = scene.get("kind", "editor")
    maker = RENDERERS.get(kind)
    if not maker:
        return None, "unknown kind '%s'" % kind
    total = int(float(scene.get("seconds", 7)) * FPS)
    out_path = os.path.join(OUT_DIR, "screen_%s.mp4" % scene["name"])
    os.makedirs(OUT_DIR, exist_ok=True)

    # frames go straight down a pipe: no temp folder of a thousand PNGs
    process = subprocess.Popen(
        [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "%dx%d" % (WIDTH, HEIGHT), "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", out_path],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for image in maker(scene, fonts, total):
            process.stdin.write(image.tobytes())
        process.stdin.close()
        process.wait(timeout=600)
    except Exception as error:
        try:
            process.kill()
        except Exception:
            pass
        return None, str(error)
    if process.returncode != 0 or not os.path.isfile(out_path):
        return None, "ffmpeg failed"
    return out_path, ""


def write_tags(made):
    """
    Into the same index the pool uses, so a sentence about bookings can
    reach the picture of a booking list.
    """
    tags = {}
    if os.path.isfile(TAGS):
        try:
            with open(TAGS, encoding="utf-8") as handle:
                tags = json.load(handle)
        except (ValueError, OSError):
            tags = {}
    for scene, path in made:
        tags[os.path.basename(path)] = {
            "id": "",
            "words": list(scene.get("tags") or []),
            "query": [],
            "folder": "screen",
        }
    with open(TAGS, "w", encoding="utf-8") as handle:
        json.dump(tags, handle, indent=1, ensure_ascii=False)


def main():
    scenes = load_scenes()
    if "--list" in sys.argv:
        say("Scenes in %s:" % SCENES_FILE)
        for scene in scenes:
            say("  %-16s %-9s %s" % (scene["name"], scene.get("kind", "?"),
                                     " ".join((scene.get("tags") or [])[:6])))
        return
    if not os.path.isfile(FFMPEG):
        say("Cannot find ffmpeg.")
        return
    try:
        build_fonts()
    except Exception as error:
        say("Cannot load the fonts (%s)." % error)
        say("Runs on the Python that has Pillow.")
        return

    redo = "--all" in sys.argv
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")]
    made = []
    for scene in scenes:
        if wanted and scene["name"] not in wanted:
            continue
        out_path = os.path.join(OUT_DIR, "screen_%s.mp4" % scene["name"])
        if os.path.isfile(out_path) and not redo and not wanted:
            continue
        path, complaint = render(scene, build_fonts(scene))
        if path:
            say("  %-18s %4.1fs  %5.1f MB" % (scene["name"],
                                              float(scene.get("seconds", 7)),
                                              os.path.getsize(path) / 1e6))
            made.append((scene, path))
        else:
            say("  %-18s FAILED: %s" % (scene["name"], complaint))

    if made:
        write_tags(made)
        say()
        say("Made %d clips in %s" % (len(made), OUT_DIR))
        say("Tagged in _tags.json - the build can now match them to lines.")
    else:
        say("Nothing to do. --all redoes everything, --list shows the scenes.")


if __name__ == "__main__":
    main()

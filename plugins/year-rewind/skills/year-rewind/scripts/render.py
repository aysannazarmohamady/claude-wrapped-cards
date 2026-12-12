#!/usr/bin/env python3
"""
render.py — draw the Wrapped story cards (1080x1920 PNG) plus a story-size and a
square summary card, from stats.json (+ optional insights.json).

Usage:
  python3 render.py --out ./rewind [--private] [--only intro,topics]

Reads  <out>/stats.json and, if present, <out>/insights.json
Writes <out>/cards/NN_<id>.png, summary_story.png, summary_square.png,
       and contact_sheet.jpg (a small overview for checking the set by eye).

Needs only Pillow. Fonts are bundled in ../assets/fonts.
"""
import argparse, json, math, os, random, re, sys
from datetime import date, datetime
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "..", "assets", "fonts")
W, H = 1080, 1920
M = 84  # side margin

FONTS = {
    "black": "InterDisplay-Black.otf",
    "bold": "Inter-Bold.otf",
    "semi": "Inter-SemiBold.otf",
    "reg": "Inter-Regular.otf",
}
_font_cache = {}


def F(kind, size):
    key = (kind, int(size))
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(os.path.join(FONT_DIR, FONTS[kind]), int(size))
    return _font_cache[key]


THEMES = {
    "ink":    dict(bg="#111111", fg="#F6F1E7", a="#C8F53A", b="#FF5FA2"),
    "violet": dict(bg="#5A2DFF", fg="#FFFFFF", a="#FFB8E8", b="#C8F53A"),
    "coral":  dict(bg="#FF6A45", fg="#1C0E08", a="#FFE24D", b="#2A1BFF"),
    "cream":  dict(bg="#F3EDE1", fg="#191919", a="#FF5A2C", b="#2D68FF"),
    "mint":   dict(bg="#0D3A2D", fg="#EAFFEC", a="#7DFFB4", b="#FFD23F"),
    "pink":   dict(bg="#FF92CD", fg="#1F0B2C", a="#2C0E5E", b="#FFF35C"),
    "cobalt": dict(bg="#1531C9", fg="#FFFFFF", a="#FFD23F", b="#FF6A45"),
    "peach":  dict(bg="#FFD8C2", fg="#2A1022", a="#E8326B", b="#5A2DFF"),
    "sun":    dict(bg="#FFD23F", fg="#16120A", a="#E8326B", b="#1531C9"),
    "cinema": dict(bg="#14110F", fg="#F6F1E7", a="#F2C14E", b="#E8326B"),
    "lime":   dict(bg="#C8F53A", fg="#111111", a="#5A2DFF", b="#FF5FA2"),
}


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, t):
    c1, c2 = hex2rgb(c1) if isinstance(c1, str) else c1, hex2rgb(c2) if isinstance(c2, str) else c2
    return tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))


# ----------------------------------------------------------------------------
# text helpers
# ----------------------------------------------------------------------------

_EMOJI = re.compile("[\U0001F000-\U0001FFFF☀-➿️‍　-￿]")


def clean(s):
    return _EMOJI.sub("", str(s or "")).strip()


def tw(text, font):
    if not text:
        return 0
    b = font.getbbox(text)
    return b[2] - b[0]


def wrap(text, font, max_w):
    lines, line = [], ""
    for word in clean(text).split():
        trial = (line + " " + word).strip()
        if tw(trial, font) <= max_w or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit(text, kind, max_w, start, min_size=40):
    s = start
    while s > min_size and tw(text, F(kind, s)) > max_w:
        s -= 4
    return F(kind, s)


def ellip(text, font, max_w):
    text = clean(text)
    if tw(text, font) <= max_w:
        return text
    while text and tw(text + "…", font) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def fmt(n):
    n = float(n or 0)
    if n >= 1e6:
        return f"{n / 1e6:.1f}M".replace(".0M", "M")
    if n >= 1e5:
        return f"{n / 1e3:.0f}K"
    return f"{int(round(n)):,}"


def hour_label(h):
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"


def nice_date(iso):
    d = date.fromisoformat(iso[:10])
    return f"{d:%B} {d.day}"


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ----------------------------------------------------------------------------
# canvas
# ----------------------------------------------------------------------------

class Card:
    def __init__(self, theme, w=W, h=H, seed=0):
        self.t = THEMES[theme]
        self.w, self.h = w, h
        self.img = Image.new("RGB", (w, h), self.t["bg"])
        self.d = ImageDraw.Draw(self.img)
        self.rng = random.Random(seed)

    # colors
    @property
    def bg(self): return self.t["bg"]
    @property
    def fg(self): return self.t["fg"]
    @property
    def a(self): return self.t["a"]
    @property
    def b(self): return self.t["b"]
    def dim(self, t=0.45): return mix(self.t["fg"], self.t["bg"], t)

    # text
    def text(self, x, y, s, font, fill=None, anchor="la"):
        self.d.text((x, y), clean(s), font=font, fill=fill or self.fg, anchor=anchor)
        b = font.getbbox("Hg")
        return y + (b[3] - b[1])

    def para(self, x, y, s, font, fill=None, max_w=None, gap=1.25, align="left", max_lines=None):
        max_w = max_w or (self.w - x - M)
        lines = wrap(s, font, max_w)
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip(".,;: ") + "…"
        lh = int(font.size * gap)
        for i, ln in enumerate(lines):
            if align == "center":
                self.d.text((x + max_w / 2, y + i * lh), ln, font=font, fill=fill or self.fg, anchor="ma")
            else:
                self.d.text((x, y + i * lh), ln, font=font, fill=fill or self.fg)
        return y + lh * len(lines)

    def kicker(self, y, s, fill=None):
        f = F("bold", 34)
        x = M
        for ch in clean(s).upper():  # letter-spaced
            self.d.text((x, y), ch, font=f, fill=fill or self.a)
            x += tw(ch, f) + 5 if ch != " " else 16
        return y + 52

    def pill(self, x, y, s, font, fill, text_fill, pad=(26, 14), r=None):
        w = tw(s, font) + pad[0] * 2
        h = font.size + pad[1] * 2
        self.d.rounded_rectangle((x, y, x + w, y + h), radius=r or h // 2, fill=fill)
        self.d.text((x + pad[0], y + pad[1] + font.size * 0.02), clean(s), font=font, fill=text_fill, anchor="la")
        return x + w, y + h

    # decoration
    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        self.d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline, width=width)

    def blob(self, cx, cy, R, fill, wob=0.16, n=180):
        p1, p2 = self.rng.random() * 6.28, self.rng.random() * 6.28
        pts = []
        for i in range(n):
            th = 2 * math.pi * i / n
            r = R * (1 + wob * math.sin(3 * th + p1) + wob * 0.6 * math.sin(5 * th + p2))
            pts.append((cx + r * math.cos(th), cy + r * math.sin(th)))
        self.d.polygon(pts, fill=fill)

    def sparkle(self, cx, cy, r, fill):
        k = r * 0.22
        pts = [(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
               (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)]
        self.d.polygon(pts, fill=fill)

    def rings(self, cx, cy, r0, n, step, color, width=6):
        for i in range(n):
            self.circle(cx, cy, r0 + i * step, outline=color, width=width)

    def stripes(self, y0, y1, n, color, angle_px=0):
        h = (y1 - y0) / (2 * n)
        for i in range(n):
            y = y0 + i * 2 * h
            self.d.polygon([(0, y), (self.w, y - angle_px), (self.w, y - angle_px + h), (0, y + h)], fill=color)

    # chrome
    def chrome(self, idx, total, year, name=""):
        gap, x0 = 8, 48
        seg = (self.w - 2 * x0 - gap * (total - 1)) / total
        for i in range(total):
            x = x0 + i * (seg + gap)
            col = self.fg if i <= idx else self.dim(0.65)
            self.d.rounded_rectangle((x, 40, x + seg, 47), radius=4, fill=col)
        f = F("bold", 28)
        self.d.text((x0, 74), f"WRAPPED '{str(year)[2:]}", font=f, fill=self.fg)
        if name:
            self.d.text((self.w - x0, 74), clean(name), font=F("semi", 28), fill=self.dim(0.3), anchor="ra")

    def footer(self, s="your year with Claude · unofficial"):
        self.d.text((self.w / 2, self.h - 70), s, font=F("semi", 26), fill=self.dim(0.4), anchor="ma")

    def finish(self, grain=True):
        if grain:
            noise = Image.effect_noise((self.w // 2, self.h // 2), 64).resize((self.w, self.h)).convert("RGB")
            self.img = Image.blend(self.img, noise, 0.035)
        return self.img


# vertical balance: where a card's body ends well above the footer, centre the body in the free space
BALANCE_TOP = {"words": 300, "quiz": 880, "repeat": 540, "habits": 540, "making": 560,
               "moments": 300, "mistakes": 640, "learned": 680, "calendar": 0}


def balance(c, top, bottom=None, max_shift=230):
    bottom = bottom or c.h - 140
    strip = c.img.crop((0, top, c.w, bottom))
    bbox = ImageChops.difference(strip, Image.new("RGB", strip.size, c.bg)).getbbox()
    if not bbox:
        return
    free = strip.size[1] - bbox[3] - 60
    shift = min(max(free // 2, 0), max_shift)
    if shift < 20:
        return
    body = strip.crop((0, bbox[1], c.w, bbox[3]))
    c.img.paste(Image.new("RGB", (c.w, bbox[3] - bbox[1]), c.bg), (0, top + bbox[1]))
    c.img.paste(body, (0, top + bbox[1] + shift))
    c.d = ImageDraw.Draw(c.img)


# ----------------------------------------------------------------------------
# cards
# ----------------------------------------------------------------------------

class Ctx:
    def __init__(self, S, I, private):
        self.S, self.I = S, I
        self.private = private or bool(I.get("private"))
        self.year = S["meta"]["year"]
        self.name = I.get("display_name") or S["meta"].get("name") or ""
        self.copy = I.get("copy") or {}

    def c(self, card, key, default):
        """copy override: insights.copy[card][key]"""
        return (self.copy.get(card) or {}).get(key) or default

    def conv_label(self, ref):
        labels = self.I.get("conversation_labels") or {}
        lab = labels.get(str(ref["idx"]))
        if lab:
            return lab
        if self.private:
            topic = ((self.S.get("topics") or {}).get("labels") or {}).get(str(ref["idx"]))
            return f"A {topic.lower()} chat" if topic and topic != "Everything Else" else "A long conversation"
        return ref["title"]


def card_intro(x, k):
    c = Card("violet", seed=1)
    S = x.S
    c.blob(900, 360, 330, mix(c.bg, c.a, 0.35))
    c.rings(170, 1560, 90, 5, 55, mix(c.bg, c.fg, 0.25), 5)
    c.sparkle(880, 1250, 70, c.b)
    c.sparkle(780, 1380, 32, c.fg)
    c.kicker(330, x.c("intro", "kicker", "Your year in prompts"))
    f = fit(str(x.year), "black", W - 2 * M, 420)
    c.text(M - 10, 400, str(x.year), f)
    y = c.para(M, 830, x.c("intro", "title", "You and Claude had quite a year."), F("bold", 76), max_w=W - 2 * M, gap=1.1)
    t = S["totals"]
    sub = x.c("intro", "sub", f"{fmt(t['conversations'])} conversations. {fmt(t['prompts'])} prompts. "
                              f"Let's rewind it.")
    c.para(M, y + 40, sub, F("semi", 44), fill=mix(c.fg, c.bg, 0.15), max_w=W - 2 * M)
    return c


def card_time(x, k):
    c = Card("ink", seed=2)
    t, cm = x.S["totals"], x.S["comparisons"]
    days_in_year = x.S["meta"].get("days_in_year", 365)
    c.kicker(250, x.c("time", "kicker", "Time together"))
    hours = t["hours"]
    big = fmt(hours) if hours >= 10 else f"{hours:g}"
    f = fit(big, "black", 760, 330)
    c.text(M - 6, 320, big, f, fill=c.a)
    c.text(M, 320 + f.size * 0.98, "hours with Claude", F("bold", 64))
    line = x.c("time", "line", f"That's {cm['hours_as_movies']} movies back to back, "
                               f"or {cm['hours_as_workdays']:g} full workdays.")
    c.para(M, 320 + f.size + 110, line, F("reg", 42), fill=c.dim(0.25), max_w=W - 2 * M)
    # ring of days
    cx, cy, r = 540, 1330, 250
    share = t["active_days"] / days_in_year
    c.circle(cx, cy, r, outline=c.dim(0.75), width=34)
    c.d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * share, fill=c.b, width=34)
    c.text(cx, cy - 70, str(t["active_days"]), F("black", 150), anchor="ma")
    c.text(cx, cy + 92, f"of {days_in_year} days", F("semi", 40), fill=c.dim(0.3), anchor="ma")
    c.para(M, 1640, x.c("time", "days", f"You showed up on {t['active_days']} days this year."),
           F("bold", 44), max_w=W - 2 * M, align="center")
    return c


def card_words(x, k):
    c = Card("cream", seed=3)
    t, cm = x.S["totals"], x.S["comparisons"]
    c.kicker(250, x.c("words", "kicker", "The word count"))
    c.text(M, 330, "You wrote", F("bold", 56))
    f = fit(fmt(t["your_words"]), "black", W - 2 * M, 250)
    c.text(M - 6, 400, fmt(t["your_words"]), f, fill=c.a)
    c.text(M, 420 + f.size, "words.", F("bold", 56))
    y = 420 + f.size + 130
    c.text(M, y, "Claude wrote back", F("bold", 56))
    f2 = fit(fmt(t["claude_words"]), "black", W - 2 * M, 250)
    c.text(M - 6, y + 70, fmt(t["claude_words"]), f2, fill=c.b)
    y = y + 90 + f2.size
    # proportional bars
    tot = max(t["your_words"] + t["claude_words"], 1)
    bw = W - 2 * M
    yw = max(int(bw * t["your_words"] / tot), 14)
    c.d.rounded_rectangle((M, y + 40, M + yw, y + 100), radius=12, fill=c.a)
    c.d.rounded_rectangle((M + yw + 8, y + 40, W - M, y + 100), radius=12, fill=c.b)
    c.text(M, y + 115, "you", F("semi", 30), fill=c.dim(0.35))
    c.text(W - M, y + 115, "Claude", F("semi", 30), fill=c.dim(0.35), anchor="ra")
    nov = cm["claude_words_novels"]
    line = x.c("words", "line",
               f"Claude wrote {cm['claude_words_per_your_word']:g} words for every one of yours — "
               + (f"about {nov:g} novels' worth." if nov >= 1 else f"about {cm['your_words_pages'] or 1} pages from you."))
    c.para(M, y + 200, line, F("semi", 44), max_w=W - 2 * M)
    return c


def quiz_options(x):
    top = (x.S.get("topics") or {}).get("top") or []
    if len(top) < 3:
        return None
    opts = [top[0]["name"], top[1]["name"], top[2]["name"]]
    order = [1, 0, 2] if x.year % 2 else [2, 0, 1]
    return [opts[i] for i in order]


def card_quiz(x, k):
    c = Card("pink", seed=4)
    opts = quiz_options(x)
    c.circle(930, 330, 230, fill=mix(c.bg, c.b, 0.55))
    c.text(930, 190, "?", F("black", 300), fill=c.a, anchor="ma")
    c.kicker(330, "Quick quiz", fill=c.a)
    c.para(M, 420, x.c("quiz", "q", "What did you talk to Claude about most this year?"), F("black", 92),
           max_w=W - 2 * M - 40, gap=1.08)
    y = 900
    for i, o in enumerate(opts):
        c.d.rounded_rectangle((M, y, W - M, y + 170), radius=44, fill=c.fg if i == 0 else mix(c.fg, c.bg, 0.12))
        c.circle(M + 85, y + 85, 50, fill=c.b)
        c.text(M + 85, y + 54, "ABC"[i], F("black", 60), fill=c.a, anchor="ma")
        fo = fit(o, "bold", W - 2 * M - 220, 58, 30)
        c.text(M + 170, y + 85 - fo.size * 0.6, o, fo, fill=c.bg)
        y += 215
    c.text(W / 2, y + 60, "Answer on the next card  →", F("semi", 38), fill=c.a, anchor="ma")
    return c


def card_topics(x, k):
    c = Card("coral", seed=5)
    top = x.S["topics"]["top"]
    c.blob(1010, 200, 210, mix(c.bg, c.a, 0.5))
    c.kicker(250, x.c("topics", "kicker", "Your top topics"))
    c.text(M, 320, "#1", F("black", 120), fill=c.b)
    f = fit(top[0]["name"], "black", W - 2 * M, 130, 60)
    lines = wrap(top[0]["name"], F("black", 110), W - 2 * M)
    if len(lines) > 1:
        y = c.para(M, 460, top[0]["name"], F("black", 100), max_w=W - 2 * M, gap=1.02, max_lines=2)
    else:
        y = c.text(M, 460, top[0]["name"], f) + 10
    c.text(M, y + 20, f"{top[0]['share']:.0%} of everything you asked · {top[0]['conversations']} chats",
           F("semi", 38), fill=mix(c.fg, c.bg, 0.2))
    y += 150
    mx = top[0]["share"]
    for i, t in enumerate(top[1:5], start=2):
        c.text(M, y, str(i), F("black", 84), fill=c.b)
        fo = fit(t["name"], "bold", W - 2 * M - 120, 54, 30)
        c.text(M + 110, y + 4, t["name"], fo)
        bw = int((W - 2 * M - 110) * t["share"] / mx)
        c.d.rounded_rectangle((M + 110, y + 76, M + 110 + max(bw, 20), y + 96), radius=10, fill=c.fg)
        c.text(M + 110 + max(bw, 20) + 16, y + 68, f"{t['share']:.0%}", F("semi", 30), fill=c.fg)
        y += 170
    blurb = (x.I.get("topic_blurb") or "")
    if blurb:
        c.para(M, min(y + 20, 1690), blurb, F("semi", 38), max_w=W - 2 * M - 120, max_lines=3)
    return c


def card_eras(x, k):
    c = Card("mint", seed=6)
    eras = x.S["topics"]["eras"]
    names = x.I.get("era_names") or {}
    mc = x.S["time"]["month_counts"]
    c.kicker(220, x.c("eras", "kicker", f"Your {x.year} in eras"))
    c.para(M, 280, x.c("eras", "title", "Every month had a main character."), F("black", 64), max_w=W - 2 * M, gap=1.05)
    y, row = 470, 102
    mx = max(mc) or 1
    for m in range(1, 13):
        e = eras.get(str(m))
        c.text(M, y + 22, MONTHS[m - 1].upper(), F("black", 40), fill=c.a)
        bw = int(110 * mc[m - 1] / mx)
        c.d.rounded_rectangle((M + 120, y + 36, M + 120 + max(bw, 6), y + 52), radius=8, fill=mix(c.bg, c.a, 0.55))
        label = clean(names.get(str(m)) or (e["topic"] if e else "—  quiet month"))
        fo = fit(label, "bold", W - 2 * M - 270, 44, 26)
        c.text(M + 260, y + 20, label, fo, fill=c.fg if e else c.dim(0.5))
        c.d.line((M, y + row - 6, W - M, y + row - 6), fill=mix(c.bg, c.fg, 0.12), width=2)
        y += row
    const = x.S["topics"].get("constant")
    if const and const["months"] >= 4:
        c.para(M, y + 30, f"The constant: {const['topic']} showed up in {const['months']} of 12 months.",
               F("semi", 36), fill=c.b, max_w=W - 2 * M)
    return c


def card_repeat(x, k):
    c = Card("cobalt", seed=7)
    top = x.S["conversations"]["top_by_turns"]
    c.rings(980, 260, 60, 6, 48, mix(c.bg, c.fg, 0.18), 5)
    c.kicker(250, x.c("repeat", "kicker", "On repeat"))
    c.para(M, 310, x.c("repeat", "title", "The chats you just couldn't leave."), F("black", 76), max_w=W - 2 * M - 60, gap=1.05)
    y = 560
    for i, r in enumerate(top[:5], start=1):
        big = i == 1
        c.text(M, y, str(i), F("black", 120 if big else 90), fill=c.a)
        lf = F("bold", 62 if big else 52)
        yy = c.para(M + 130, y + 6, x.conv_label(r), lf, max_w=W - 2 * M - 140, gap=1.1, max_lines=2)
        c.text(M + 130, yy + 8, f"{r['turns']} messages from you · {nice_date(r['date'])}", F("semi", 34), fill=c.dim(0.3))
        y = yy + 110
    lr = x.S["conversations"].get("longest_running")
    if lr and lr["span_days"] >= 7 and y < 1650:
        c.para(M, max(y + 10, 1560), f"Longest-running: you kept coming back to “{x.conv_label(lr)}” for {lr['span_days']} days.",
               F("semi", 36), fill=c.b, max_w=W - 2 * M, max_lines=3)
    return c


def card_clock(x, k):
    c = Card("ink", seed=8)
    T = x.S["time"]
    hc = T["hour_counts"]
    c.kicker(250, x.c("clock", "kicker", "Your Claude clock"))
    c.para(M, 310, x.c("clock", "title", f"You're a {T['clock_type']}."), F("black", 88), max_w=W - 2 * M, gap=1.05)
    cx, cy, r0, L = 540, 1010, 150, 250
    mx = max(hc) or 1
    for h in range(24):
        a0 = math.radians(h * 15 - 90 - 5.5)
        a1 = math.radians(h * 15 - 90 + 5.5)
        rr = r0 + 14 + L * hc[h] / mx
        pts = [(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0)), (cx + rr * math.cos(a0), cy + rr * math.sin(a0)),
               (cx + rr * math.cos(a1), cy + rr * math.sin(a1)), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1))]
        c.d.polygon(pts, fill=c.b if h == T["peak_hour"] else (c.a if hc[h] else c.dim(0.8)))
    c.circle(cx, cy, r0 - 14, outline=c.dim(0.7), width=3)
    for h, lab in ((0, "12AM"), (6, "6AM"), (12, "12PM"), (18, "6PM")):
        ang = math.radians(h * 15 - 90)
        c.text(cx + (r0 - 60) * math.cos(ang), cy + (r0 - 60) * math.sin(ang) - 14, lab, F("bold", 26), fill=c.dim(0.4), anchor="ma")
    y = 1470
    c.text(M, y, "Peak hour", F("semi", 36), fill=c.dim(0.35))
    c.text(M, y + 50, hour_label(T["peak_hour"]), F("black", 96), fill=c.b)
    c.text(W - M, y, "Favorite day", F("semi", 36), fill=c.dim(0.35), anchor="ra")
    c.text(W - M, y + 50, WEEKDAYS[T["busiest_weekday"]][:3] + ".", F("black", 96), fill=c.a, anchor="ra")
    c.para(M, y + 190, x.c("clock", "line", f"{T['night_share']:.0%} of your prompts came after 10 PM. "
                                         f"{T['weekend_share']:.0%} on weekends."), F("semi", 36), fill=c.dim(0.2), max_w=W - 2 * M)
    return c


def card_calendar(x, k):
    c = Card("cream", seed=9)
    T = x.S["time"]
    cal = T["calendar"]
    c.kicker(250, x.c("calendar", "kicker", "Every day, mapped"))
    c.text(M, 320, str(T["longest_streak"]), F("black", 260), fill=c.a)
    c.text(M, 320 + 270, "day streak", F("black", 72))
    if T.get("streak_start"):
        c.text(M, 320 + 370, f"{nice_date(T['streak_start'])} → {nice_date(T['streak_end'])}", F("semi", 38), fill=c.dim(0.35))
    # month rows x day columns
    y0, cell, gap = 800, 22, 5
    x0 = M + 90
    mx = max(cal) or 1
    yr = x.year
    i = 0
    for m in range(12):
        dim = (date(yr + (m == 11), (m + 1) % 12 + 1, 1) - date(yr, m + 1, 1)).days
        yy = y0 + m * (cell + gap + 48)
        c.text(M, yy + 8, MONTHS[m], F("bold", 32), fill=c.dim(0.3))
        for dd in range(dim):
            v = cal[i] if i < len(cal) else 0
            i += 1
            xx = x0 + dd * (cell + gap)
            col = mix(c.bg, c.fg, 0.08) if v == 0 else mix(c.bg, c.a, 0.3 + 0.7 * min(v / mx, 1) ** 0.6)
            c.d.rounded_rectangle((xx, yy, xx + cell, yy + cell + 26), radius=6, fill=col)
    y = y0 + 12 * (cell + gap + 48) + 30
    c.para(M, y, x.c("calendar", "line", f"Busiest day: {nice_date(T['busiest_day'])}, with {T['busiest_day_prompts']} prompts. "
                                       f"Busiest month: {date(yr, T['busiest_month'], 1):%B}."),
           F("bold", 40), max_w=W - 2 * M)
    return c


def card_habits(x, k):
    c = Card("violet", seed=10)
    st = x.S["style"]
    cn = st["counts"]
    c.kicker(250, x.c("habits", "kicker", "Your chat habits"))
    c.para(M, 310, x.c("habits", "title", "The little things you said. A lot."), F("black", 76), max_w=W - 2 * M, gap=1.05)
    tiles = []
    if cn.get("please"): tiles.append((cn["please"], "times you said “please”"))
    if cn.get("thanks"): tiles.append((cn["thanks"], "thank-yous to Claude"))
    if cn.get("actually"): tiles.append((cn["actually"], "“actually…” pivots"))
    if st.get("questions"): tiles.append((st["questions"], "questions asked"))
    if cn.get("sorry"): tiles.append((cn["sorry"], "apologies (to an AI)"))
    if cn.get("laugh"): tiles.append((cn["laugh"], "lols & hahas"))
    if cn.get("wrong"): tiles.append((cn["wrong"], "times Claude got called out"))
    if cn.get("shorter"): tiles.append((cn["shorter"], "“make it shorter”s"))
    if st.get("shouting"): tiles.append((st["shouting"], "ALL-CAPS MOMENTS"))
    tiles = tiles[:6]
    cw, ch = (W - 2 * M - 30) / 2, 250
    y0 = 560
    colors = [c.fg, c.a, c.b, c.a, c.b, c.fg]
    for i, (n, lab) in enumerate(tiles):
        col, row = i % 2, i // 2
        xx, yy = M + col * (cw + 30), y0 + row * (ch + 30)
        bgc = colors[i]
        c.d.rounded_rectangle((xx, yy, xx + cw, yy + ch), radius=36, fill=bgc)
        txt = "#1A0F2E"
        c.text(xx + 36, yy + 26, fmt(n), fit(fmt(n), "black", cw - 72, 120), fill=txt)
        c.para(xx + 36, yy + 168, lab, F("bold", 32), fill=txt, max_w=cw - 72, gap=1.1, max_lines=2)
    y = y0 + ((len(tiles) + 1) // 2) * (ch + 30) + 30
    ow = st.get("top_one_word") or []
    sig = st.get("signature_phrases") or []
    if ow and ow[0][1] >= 3:
        c.para(M, y, f"Favorite one-word reply: “{ow[0][0]}” ({ow[0][1]}×)", F("bold", 40), max_w=W - 2 * M)
        y += 70
    if sig and not x.private:
        c.para(M, y, f"Signature phrase: “{sig[0][0]}”", F("bold", 40), fill=c.a, max_w=W - 2 * M, max_lines=2)
    return c


def card_making(x, k):
    c = Card("lime", seed=11)
    mk = x.S["making"]
    c.kicker(250, x.c("making", "kicker", "Things you made"), fill=c.a)
    c.para(M, 310, x.c("making", "title", "You didn't just chat. You built."), F("black", 80), max_w=W - 2 * M, gap=1.05)
    y = 580
    rows = []
    if mk["code_blocks"]: rows.append((mk["code_blocks"], "code blocks written"))
    for name, n in mk["tools"][:3]:
        rows.append((n, name))
    if mk["files_uploaded"]: rows.append((mk["files_uploaded"], "files you handed over"))
    for n, lab in rows[:4]:
        c.text(M, y, fmt(n), F("black", 140), fill=c.a)
        c.text(M + tw(fmt(n), F("black", 140)) + 30, y + 74, lab, F("bold", 42))
        y += 190
    langs = mk.get("top_languages") or []
    if langs:
        c.text(M, y + 20, "Top languages", F("bold", 36), fill=c.dim(0.3))
        xx, yy = M, y + 80
        for i, (lang, n) in enumerate(langs):
            f = F("bold", 40)
            if xx + tw(lang, f) + 60 > W - M:
                xx, yy = M, yy + 96
            xx, _ = c.pill(xx, yy, lang, f, c.a if i == 0 else c.fg, c.bg)
            xx += 18
    return c


def card_moments(x, k):
    c = Card("pink", seed=12)
    mo, I = x.S["moments"], x.I
    c.kicker(250, x.c("moments", "kicker", "Moments"), fill=c.a)
    y = 320
    blocks = []
    fp = mo.get("first_prompt")
    if fp:
        body = I.get("first_chat") or ("" if x.private else fp["snippet"])
        blocks.append(("Your first chat of the year", f"{nice_date(fp['when'])}, {hour_label(int(fp['when'][11:13]))}", body))
    ln = mo.get("latest_night")
    if ln:
        t = datetime.fromisoformat(ln["when"])
        body = I.get("latest_night") or ("" if x.private else ln["snippet"])
        blocks.append(("Latest-night chat", f"{t.hour % 12 or 12}:{t.minute:02d} AM, {nice_date(ln['when'])}", body))
    if I.get("weird_question"):
        blocks.append(("Most unexpected question", "", I["weird_question"]))
    if I.get("rabbit_hole"):
        blocks.append(("Rabbit hole of the year", "", I["rabbit_hole"]))
    for title, when, body in blocks[:4]:
        c.text(M, y, title.upper(), F("bold", 38), fill=c.a)
        y += 64
        if when:
            y = c.text(M, y, when, F("black", 96)) + 30
        if body:
            y = c.para(M, y, f"“{body}”" if not when or not I.get("first_chat") else body,
                       F("semi", 54), max_w=W - 2 * M, max_lines=3, fill=mix(c.fg, c.bg, 0.1)) + 10
        c.d.line((M, y + 30, W - M, y + 30), fill=mix(c.bg, c.fg, 0.25), width=3)
        y += 100
    return c


def card_learned(x, k):
    c = Card("mint", seed=13)
    items = x.I.get("learned") or []
    c.kicker(250, x.c("learned", "kicker", "Level ups"))
    c.para(M, 310, x.c("learned", "title", "Things you figured out this year."), F("black", 80), max_w=W - 2 * M, gap=1.05)
    y = 700
    for i, it in enumerate(items[:4]):
        c.circle(M + 56, y + 50, 56, fill=c.a if i % 2 == 0 else c.b)
        c.text(M + 56, y + 14, str(i + 1), F("black", 66), fill=c.bg, anchor="ma")
        y = c.para(M + 160, y, it, F("bold", 68), max_w=W - 2 * M - 160, gap=1.12, max_lines=3) + 120
    return c


def card_emotional(x, k):
    c = Card("peach", seed=15)
    E = x.I.get("emotional_moment") or {}
    c.blob(890, 1660, 190, mix(c.bg, c.a, 0.28), wob=0.2)
    c.sparkle(850, 1640, 70, c.a)
    c.sparkle(990, 1560, 30, c.b)
    c.sparkle(150, 1760, 26, c.a)
    c.kicker(250, x.c("emotional", "kicker", "The moment that mattered"), fill=c.a)
    y = 400
    if E.get("when"):
        y = c.text(M, y, E["when"], F("black", 120)) + 44
    if E.get("title"):
        y = c.para(M, y, E["title"], F("bold", 56), fill=c.dim(0.3), max_w=W - 2 * M, gap=1.15, max_lines=2) + 30
    y = c.para(M, max(y + 60, 720), f"“{clean(E.get('line', ''))}”", F("black", 92), max_w=W - 2 * M, gap=1.1, max_lines=6) + 70
    if E.get("claude"):
        c.d.rounded_rectangle((M, y, W - M, y + 6), radius=3, fill=c.a)
        c.text(M, y + 44, "CLAUDE SAID", F("bold", 38), fill=c.a)
        c.para(M, y + 108, clean(E["claude"]), F("semi", 60), max_w=W - 2 * M, gap=1.2, max_lines=4)
    return c


def card_mistakes(x, k):
    c = Card("sun", seed=16)
    ms = (x.S.get("mistakes") or [])[:3]
    c.rings(990, 250, 50, 6, 44, mix(c.bg, c.fg, 0.12), 5)
    c.kicker(250, x.c("mistakes", "kicker", "Prompting habits"), fill=c.a)
    c.para(M, 310, x.c("mistakes", "title", f"Your {len(ms)} classic chat habits." if len(ms) != 1 else "Your classic chat habit."),
           F("black", 80), max_w=W - 2 * M - 60, gap=1.05)
    c.text(M, 520, "Not mistakes, exactly. Just free upgrades.", F("semi", 38), fill=c.dim(0.3))
    y = 650
    for i, m in enumerate(ms, start=1):
        c.d.rounded_rectangle((M, y, W - M, y + 330), radius=40, fill=c.fg)
        c.text(M + 40, y + 24, fmt(m["count"]), F("black", 118), fill=c.a if i % 2 else c.b)
        lab = clean(m["label"])
        c.para(M + 40, y + 160, lab, F("bold", 38), fill=c.bg, max_w=W - 2 * M - 80, gap=1.1, max_lines=1)
        c.para(M + 40, y + 224, "Try: " + clean(m["fix"]), F("semi", 32), fill=mix(c.fg, c.bg, 0.78), max_w=W - 2 * M - 80, gap=1.2, max_lines=2)
        y += 370
    return c


def _vinyl(c, cx, cy, r):
    c.circle(cx, cy, r, fill=c.fg)
    for rr in range(int(r * 0.35), int(r * 0.97), 22):
        c.circle(cx, cy, rr, outline=mix(c.fg, c.bg, 0.14), width=3)
    c.circle(cx, cy, int(r * 0.3), fill=c.a)
    c.circle(cx, cy, 14, fill=c.fg)
    c.d.pieslice((cx - r, cy - r, cx + r, cy + r), -60, -35, fill=mix(c.fg, c.bg, 0.1))


def card_song(x, k):
    c = Card("ink", seed=17)
    S_ = x.I.get("song") or {}
    c.kicker(250, x.c("song", "kicker", "If your year were a song"))
    _vinyl(c, 540, 820, 330)
    y = 1240
    f = fit(clean(S_.get("title", "")), "black", W - 2 * M, 100, 54)
    y = c.para(M, y, S_.get("title", ""), f, max_w=W - 2 * M, gap=1.05, align="center", max_lines=2)
    if S_.get("artist"):
        y = c.text(W / 2, y + 12, "by " + clean(S_["artist"]), F("bold", 48), fill=c.a, anchor="ma") + 30
    if S_.get("why"):
        c.para(M, y + 20, S_["why"], F("semi", 42), fill=c.dim(0.2), max_w=W - 2 * M, align="center", max_lines=4)
    return c


def card_movie(x, k):
    c = Card("cinema", seed=18)
    Mv = x.I.get("movie") or {}
    gold = c.a
    c.d.rectangle((0, 330, W, 1590), fill="#1E1916")
    for i in range(10):  # film perforations
        c.d.rounded_rectangle((36, 360 + i * 124, 76, 420 + i * 124), radius=8, fill="#14110F")
        c.d.rounded_rectangle((W - 76, 360 + i * 124, W - 36, 420 + i * 124), radius=8, fill="#14110F")
    c.kicker(250, x.c("movie", "kicker", "If your year were a movie"), fill=gold)
    c.text(W / 2, 520, clean(Mv.get("genre", "")).upper(), F("bold", 38), fill=gold, anchor="ma")
    y = c.para(M + 40, 640, Mv.get("title", ""), F("black", 124), fill=c.fg, max_w=W - 2 * M - 80, gap=1.02, align="center", max_lines=3)
    if Mv.get("tagline"):
        y = c.para(M + 40, y + 50, "“" + clean(Mv["tagline"]) + "”", F("semi", 54), fill=gold, max_w=W - 2 * M - 80, align="center", max_lines=3)
    if Mv.get("why"):
        c.para(M + 40, y + 70, Mv["why"], F("semi", 44), fill="#CFC8BA", max_w=W - 2 * M - 80, align="center", max_lines=5)
    if Mv.get("cast"):
        c.text(W / 2, 1480, clean(Mv["cast"]), F("bold", 34), fill="#8E877B", anchor="ma")
    return c


def card_persona(x, k):
    c = Card("ink", seed=14)
    P = dict(x.S["personality"])
    P.update(x.I.get("personality") or {})
    c.blob(540, 790, 310, c.a, wob=0.2)
    c.blob(540, 790, 210, c.b, wob=0.25)
    c.sparkle(540, 790, 105, c.bg)
    c.sparkle(860, 470, 46, c.fg)
    c.sparkle(220, 1060, 30, c.fg)
    c.kicker(220, x.c("persona", "kicker", "Your Claude personality"))
    name = P["name"]
    lines = wrap(name, F("black", 112), W - 2 * M)
    size = 112 if len(lines) <= 2 else 88
    y = c.para(M, 1220, name, F("black", size), max_w=W - 2 * M, gap=1.02, align="center")
    y = c.para(M, y + 30, P.get("tagline", ""), F("semi", 44), fill=c.dim(0.2), max_w=W - 2 * M, align="center", max_lines=3)
    ev = P.get("evidence") or []
    if ev:
        yy = y + 50
        for e in ev[:3]:
            f = F("bold", 34)
            wpx = tw(clean(e), f) + 56
            c.pill((W - wpx) / 2, yy, e, f, mix(c.bg, c.fg, 0.12), c.fg)
            yy += 88
    return c


# ---------------- summary ----------------

def summary(x, square=False):
    th = "coral"
    if square:
        c = Card(th, w=1080, h=1080, seed=20)
    else:
        c = Card(th, seed=20)
    S, I = x.S, x.I
    t = S["totals"]
    P = dict(S["personality"]); P.update(I.get("personality") or {})
    top = (S.get("topics") or {}).get("top") or []
    reps = S["conversations"]["top_by_turns"]
    pad = 70
    if not square:
        c.blob(880, 330, 300, mix(c.bg, c.a, 0.55))
        c.sparkle(880, 330, 110, c.b)
        c.text(pad, 110, f"WRAPPED '{str(x.year)[2:]}", F("bold", 34))
        title = I.get("headline") or f"My {x.year} with Claude"
        y = c.para(pad, 210, title, F("black", 88), max_w=640, gap=1.04, max_lines=4)
        y = max(y + 60, 640)
    else:
        c.blob(960, 120, 200, mix(c.bg, c.a, 0.55))
        c.text(pad, 60, f"WRAPPED '{str(x.year)[2:]}  ·  MY YEAR WITH CLAUDE", F("bold", 30))
        y = 130
    colw = (c.w - 2 * pad - 40) / 2
    # columns: top topics | on repeat (or stats)
    def col(xx, yy, head, items, n=5, size=40, numbered=True):
        c.text(xx, yy, head, F("bold", 30), fill=mix(c.fg, c.bg, 0.25))
        yy += 52
        for i, s in enumerate(items[:n], start=1):
            txt = f"{i}  {s}" if numbered else s
            f = fit(clean(txt), "bold", colw, size, 34)
            c.text(xx, yy, ellip(txt, f, colw), f)
            yy += int(size * 1.45)
        return yy
    tops = [tt["name"] for tt in top] or ["—"]
    if not x.private:
        repl = [x.conv_label(r) for r in reps]
        head2 = "On repeat"
    else:
        repl = [f"{fmt(t['conversations'])} chats", f"{fmt(t['prompts'])} prompts", f"{fmt(t['your_words'])} words",
                f"{t['active_days']} active days"]
        head2 = "By the numbers"
    nrows = 4 if square else 5
    y1 = col(pad, y, "Top topics", tops, nrows, 38 if square else 40)
    y2 = col(pad + colw + 40, y, head2, repl, nrows, 38 if square else 40, numbered=not x.private)
    y = max(y1, y2) + (30 if square else 60)
    # stat blocks
    stats = [("Hours", fmt(t["hours"])), ("Chats", fmt(t["conversations"])),
             ("Streak", f"{S['time']['longest_streak']}d"), ("Peak hour", hour_label(S["time"]["peak_hour"]))]
    bw = (c.w - 2 * pad - 30) / 2
    bh = 176 if square else 190
    for i, (lab, val) in enumerate(stats):
        xx = pad + (i % 2) * (bw + 30)
        yy = y + (i // 2) * (bh + 26)
        c.d.rounded_rectangle((xx, yy, xx + bw, yy + bh), radius=34, fill=c.fg)
        c.text(xx + 34, yy + 22, lab, F("bold", 28), fill=mix(c.bg, c.fg, 0.1))
        c.text(xx + 34, yy + (68 if square else 60), val, fit(val, "black", bw - 68, 78 if square else 100), fill=c.a)
    y = y + 2 * (bh + 26) + (10 if square else 30)
    # personality band
    bandh = 150 if square else 200
    c.d.rounded_rectangle((pad, y, c.w - pad, y + bandh), radius=34, fill=c.b)
    c.text(pad + 34, y + 20, "Claude personality", F("bold", 28), fill=mix(c.b, "#FFFFFF", 0.6))
    c.text(pad + 34, y + (66 if square else 58), P["name"], fit(clean(P["name"]), "black", c.w - 2 * pad - 68, 64 if square else 76), fill="#FFFFFF")
    if not square:
        c.footer("DEMO DATA · not a real year" if S["meta"].get("demo") else "your year with Claude · unofficial · made with Claude Wrapped Cards")
    elif S["meta"].get("demo"):
        c.text(c.w - pad, 60, "DEMO DATA", F("bold", 30), anchor="ra")
    return c


CARDS = [
    ("intro", card_intro), ("time", card_time), ("words", card_words), ("quiz", card_quiz),
    ("topics", card_topics), ("eras", card_eras), ("repeat", card_repeat), ("clock", card_clock),
    ("calendar", card_calendar), ("habits", card_habits), ("making", card_making), ("moments", card_moments),
    ("emotional", card_emotional), ("mistakes", card_mistakes), ("learned", card_learned), ("song", card_song), ("movie", card_movie), ("persona", card_persona),
]


def available(x, cid):
    S, I = x.S, x.I
    if cid in (I.get("skip_cards") or []):
        return False
    if cid == "quiz":
        return quiz_options(x) is not None
    if cid in ("topics", "eras"):
        return bool((S.get("topics") or {}).get("top"))
    if cid == "repeat":
        return len(S["conversations"]["top_by_turns"]) >= 3
    if cid == "making":
        mk = S["making"]
        return mk["code_blocks"] >= 10 or mk["files_uploaded"] >= 10 or sum(n for _, n in mk["tools"]) >= 20
    if cid == "mistakes":
        return bool(S.get("mistakes"))
    if cid in ("song", "movie"):
        return bool((I.get(cid) or {}).get("title"))
    if cid == "emotional":
        return bool((I.get("emotional_moment") or {}).get("line")) and not x.private
    if cid == "learned":
        return bool(I.get("learned"))
    if cid == "habits":
        cn = S["style"]["counts"]
        return sum(1 for k in ("please", "thanks", "actually", "sorry", "laugh", "wrong", "shorter") if cn.get(k)) + (S["style"]["questions"] > 0) >= 2
    if cid == "moments":
        return bool(S["moments"].get("first_prompt"))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="rewind")
    ap.add_argument("--private", action="store_true", help="hide chat titles and quotes")
    ap.add_argument("--only", default="", help="comma list of card ids to (re)render")
    a = ap.parse_args()
    S = json.load(open(os.path.join(a.out, "stats.json"), encoding="utf-8"))
    ipath = os.path.join(a.out, "insights.json")
    I = json.load(open(ipath, encoding="utf-8")) if os.path.exists(ipath) else {}
    x = Ctx(S, I, a.private)
    cdir = os.path.join(a.out, "cards")
    os.makedirs(cdir, exist_ok=True)
    only = set(filter(None, a.only.split(",")))
    order = I.get("card_order") or [cid for cid, _ in CARDS]
    fns = dict(CARDS)
    seq = [cid for cid in order if cid in fns and available(x, cid)]
    total = len(seq) + 1
    for f in os.listdir(cdir):
        if f.endswith(".png") and not only:
            os.remove(os.path.join(cdir, f))
    paths = []
    for i, cid in enumerate(seq):
        p = os.path.join(cdir, f"{i + 1:02d}_{cid}.png")
        paths.append(p)
        if only and cid not in only:
            continue
        card = fns[cid](x, i)
        if BALANCE_TOP.get(cid):
            balance(card, BALANCE_TOP[cid])
        card.chrome(i, total, x.year, x.name)
        card.footer("DEMO DATA · not a real year · unofficial" if S["meta"].get("demo") else "your year with Claude · unofficial")
        card.finish().save(p, optimize=True)
    if not only or "summary" in only:
        s = summary(x)
        balance(s, 620, max_shift=120)
        p = os.path.join(cdir, f"{total:02d}_summary_story.png")
        s.finish().save(p, optimize=True)
        paths.append(p)
        sq = summary(x, square=True)
        sq.finish().save(os.path.join(cdir, "summary_square.png"), optimize=True)
    # contact sheet
    thumbs = [Image.open(p).resize((216, 384)) for p in paths if os.path.exists(p)]
    cols = 6
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 226 + 10, rows * 394 + 10), "#222222")
    for i, t in enumerate(thumbs):
        sheet.paste(t, (10 + (i % cols) * 226, 10 + (i // cols) * 394))
    sheet.save(os.path.join(a.out, "contact_sheet.jpg"), quality=85)
    print(f"rendered {len(seq)} story cards + 2 summary cards -> {cdir}")
    print("cards:", ", ".join(seq))


if __name__ == "__main__":
    main()

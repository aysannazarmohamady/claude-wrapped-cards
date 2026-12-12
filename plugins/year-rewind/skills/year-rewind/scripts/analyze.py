#!/usr/bin/env python3
"""
analyze.py — turn a claude.ai data export into year-in-review stats.

Usage:
  python3 analyze.py <export.zip | export_dir | conversations.json> \
      --year 2026 --tz Europe/London --out ./rewind

Writes into --out:
  stats.json          every number the cards need (no raw conversation text
                      except short, truncated "moment" snippets)
  conversations.jsonl one line per conversation of the year (idx, date, turns,
                      title, snippet) — input for classify.py and for Claude
  digest.txt          compact, human-readable list for Claude to read when
                      writing the qualitative insights

Only the Python standard library is used.
"""
import argparse, json, os, re, sys, zipfile, io, math
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta, date

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

# ----------------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------------

def load_export(path):
    """Return (conversations:list, projects:list|None)."""
    convs, projects = None, None
    if os.path.isdir(path):
        for root, _, files in os.walk(path):
            for f in files:
                p = os.path.join(root, f)
                if f == "conversations.json" and convs is None:
                    convs = json.load(open(p, encoding="utf-8"))
                elif f == "projects.json" and projects is None:
                    try:
                        projects = json.load(open(p, encoding="utf-8"))
                    except Exception:
                        pass
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                base = name.rsplit("/", 1)[-1]
                if base == "conversations.json" and convs is None:
                    convs = json.load(io.TextIOWrapper(z.open(name), encoding="utf-8"))
                elif base == "projects.json" and projects is None:
                    try:
                        projects = json.load(io.TextIOWrapper(z.open(name), encoding="utf-8"))
                    except Exception:
                        pass
    else:
        convs = json.load(open(path, encoding="utf-8"))
    if convs is None:
        sys.exit("ERROR: could not find conversations.json in " + path)
    if isinstance(convs, dict):  # defensive: {"conversations": [...]}
        convs = convs.get("conversations") or convs.get("data") or []
    return convs, projects


def parse_ts(s):
    if not s:
        return None
    try:
        s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def message_parts(msg):
    """Return (text, tool_names:list, n_thinking:int)."""
    tools, thinking, texts = [], 0, []
    content = msg.get("content")
    if isinstance(content, list) and content:
        for block in content:
            if not isinstance(block, dict):
                continue
            t = block.get("type")
            if t == "text" and block.get("text"):
                texts.append(block["text"])
            elif t == "tool_use":
                tools.append(str(block.get("name") or "tool"))
            elif t == "thinking":
                thinking += 1
    text = "\n".join(texts) if texts else (msg.get("text") or "")
    return text, tools, thinking


# ----------------------------------------------------------------------------
# Text helpers
# ----------------------------------------------------------------------------

STOP = set("""
a about above after again against all also am an and any are aren't as at be because been before being below
between both but by can can't cannot could couldn't did didn't do does doesn't doing don't down during each few
for from further get got had hadn't has hasn't have haven't having he he'd he'll he's her here here's hers herself
him himself his how how's i i'd i'll i'm i've if in into is isn't it it's its itself just let's like make me more
most mustn't my myself need no nor not now of off on once only or other ought our ours ourselves out over own
please same shan't she she'd she'll she's should shouldn't so some such than that that's the their theirs them
themselves then there there's these they they'd they'll they're they've this those through to too under until up
use using very want was wasn't we we'd we'll we're we've were weren't what what's when when's where where's which
while who who's whom why why's will with won't would wouldn't you you'd you'll you're you've your yours yourself
yourselves thanks thank yes yeah ok okay hi hello hey one two also really something thing things way know think
give write tell help would could should may might much many well good great new still even back see look
just sure right now let lets im ive dont doesnt cant wont didnt isnt thats whats youre theres
""".split())

FENCE_RE = re.compile(r"```.*?```", re.S)
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")
CODE_LANG_RE = re.compile(r"```([A-Za-z0-9_+#.\-]{1,20})[ \t]*\n")
CODE_FENCE_RE = re.compile(r"```")

PATTERNS = {
    "please":    r"\b(please|pls|plz)\b",
    "thanks":    r"\b(thanks|thank you|thank u|thx|ty|tysm|cheers)\b",
    "sorry":     r"\b(sorry|my bad|apologies)\b",
    "actually":  r"\bactually\b",
    "wait":      r"\bwait\b",
    "retry":     r"\b(try again|redo|one more time|regenerate|another version|again\?)",
    "shorter":   r"\b(shorter|more concise|too long|simplify|simpler|tl;?dr|shorten)\b",
    "laugh":     r"\b(lol|lmao|haha+|hehe+|rofl)\b",
    "eli5":      r"\b(eli5|like i'?m (5|five)|in simple terms|for dummies)\b",
    "wrong":     r"(that'?s (wrong|not right|incorrect)|not what i (meant|asked)|you'?re wrong|doesn'?t work|still (broken|not working|doesn'?t))",
    "love":      r"\b(you'?re (the best|amazing|awesome)|love (you|this|it)|perfect!|amazing!)",
}
PATTERNS = {k: re.compile(v, re.I) for k, v in PATTERNS.items()}


IMPERATIVE_RX = re.compile(r"\b(fix|explain|summari[sz]e|translate|rewrite|write|make|help|review|improve|convert|"
                           r"debug|why|how|what|can you|could you|please|check|find|add|remove|refactor|analy[sz]e)\b", re.I)

EMOTION_RX = re.compile(
    r"\b(thank you so much|thanks so much|means a lot|i'?m (?:so )?(?:anxious|nervous|scared|terrified|stressed|overwhelmed|exhausted|"
    r"proud|happy|excited|relieved|sad|lonely|worried|grateful|burn(?:ed|t) out)|i (?:feel|felt|cried|can'?t stop)|"
    r"i did it|i got (?:the job|in|accepted|promoted)|finally|so happy|so proud|crying|heartbroken|miss (?:him|her|them|you)|"
    r"i'?m (?:going to|gonna) cry|you(?:'| a)?re the best|life[- ]saver|saved me)\b", re.I)


def emotion_score(plain):
    hits = EMOTION_RX.findall(plain)
    if not hits:
        return 0
    w = len(plain.split())
    return len(set(h.lower() for h in hits)) * 3 + min(w, 120) / 40 + plain.count("!") * 0.3


def habit_mistakes(convs, prompts, vague, marathon, multi, paste, loops):
    """The three most common prompting habits that cost people good answers, ranked by how
    far each is above a rough 'normal' level. Each has a number computed from the data and a fix."""
    cands = []
    def add(key, n, base, total, label, fix):
        if total and n >= 3:
            cands.append({"key": key, "count": n, "share": round(n / total, 3), "ratio": round((n / total) / base, 2),
                          "label": label, "fix": fix})
    add("vague", vague, 0.12, convs, "chats opened with five words or fewer",
        "Add one line of context: who it's for, and what a good answer looks like.")
    add("marathon", marathon, 0.03, convs, "chats that ran 40+ messages",
        "Long chats drift. Start fresh and paste a two-line summary.")
    add("multi", multi, 0.03, prompts, "prompts with three or more questions at once",
        "One question per message gets one good answer, not three half ones.")
    add("paste", paste, 0.04, prompts, "pastes with no ask",
        "Say what you want done with it: fix, explain, shorten, review.")
    add("loops", loops, 0.04, convs, "chats stuck in a \"still wrong\" loop",
        "After two misses, say what's wrong and what you expected, or restart.")
    cands = [c for c in cands if c["ratio"] >= 0.3]
    cands.sort(key=lambda c: -c["ratio"])
    return cands[:3]


def strip_code(text):
    return FENCE_RE.sub(" ", text)


def words(text):
    return WORD_RE.findall(text)


def one_line(text, n):
    t = re.sub(r"\s+", " ", strip_code(text)).strip()
    return (t[: n - 1] + "…") if len(t) > n else t


def dedupe_phrases(items, keep=5):
    out = []
    for phrase, n in items:
        if n < 3:
            break
        ws = set(phrase.split())
        if any(len(ws & set(p.split())) >= 2 for p, _ in out):
            continue
        out.append((phrase, n))
        if len(out) == keep:
            break
    return out


def is_shouting(text):
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 10 or len(words(text)) < 3:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.85


# ----------------------------------------------------------------------------
# Main analysis
# ----------------------------------------------------------------------------

ARCHETYPES = [
    # key, name, adjective (used as modifier), threshold-feature
    ("night",      "The Night Owl",        "Nocturnal"),
    ("morning",    "The Early Bird",       "Sunrise"),
    ("marathon",   "The Marathoner",       "Relentless"),
    ("sniper",     "The Sniper",           "Laser-Focused"),
    ("novelist",   "The Novelist",         "Long-Form"),
    ("builder",    "The Builder",          "Hands-On"),
    ("perfection", "The Perfectionist",    "Detail-Obsessed"),
    ("diplomat",   "The Diplomat",         "Polite"),
    ("weekend",    "The Weekend Warrior",  "Weekend"),
    ("streak",     "The Daily Regular",    "Unstoppable"),
    ("curious",    "The Question Machine", "Curious"),
]
TAGLINES = {
    "night":      "Your best ideas showed up after dark.",
    "morning":    "You and Claude were up before the coffee was ready.",
    "marathon":   "You don't do small talk — you do deep dives.",
    "sniper":     "In, answer, out. Maximum efficiency.",
    "novelist":   "Context is king, and you brought the whole kingdom.",
    "builder":    "You came to make things, and you made a lot of them.",
    "perfection": "Good enough was never good enough.",
    "diplomat":   "Manners maketh the prompt.",
    "weekend":    "Weekdays are for work. Weekends are for Claude.",
    "streak":     "Showing up was your superpower.",
    "curious":    "So many questions. So little time.",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--tz", default="UTC", help="IANA timezone, e.g. America/New_York")
    ap.add_argument("--out", default="rewind")
    ap.add_argument("--gap-min", type=int, default=30, help="idle gap that ends a session")
    ap.add_argument("--name", default="", help="optional display name for the cards")
    ap.add_argument("--demo", action="store_true", help="mark the cards as made from demo data")
    a = ap.parse_args()

    try:
        tz = ZoneInfo(a.tz) if (ZoneInfo and a.tz) else timezone.utc
    except Exception:
        print(f"WARN: time zone '{a.tz}' not found (on Windows run: pip install tzdata); using UTC", file=sys.stderr)
        tz, a.tz = timezone.utc, "UTC"
    os.makedirs(a.out, exist_ok=True)
    convs, projects = load_export(a.src)

    Y = a.year
    all_ts = []                     # every message timestamp in year (local)
    human_ts = []                   # human prompt timestamps (local)
    day_counts = Counter()          # date -> prompts
    hour_counts = [0] * 24
    wday_counts = [0] * 7           # Mon..Sun
    month_counts = [0] * 12
    month_words = [0] * 12
    pat_counts = Counter()
    one_word = Counter()
    openers = Counter()
    trigrams = Counter()
    keywords = Counter()
    code_langs = Counter()
    tool_counts = Counter()
    file_exts = Counter()
    human_words = assistant_words = 0
    n_prompts = n_replies = n_questions = n_shout = n_thinking = 0
    code_blocks = 0
    longest_prompt = (0, None)      # (words, idx)
    prompt_word_list = []
    first_prompt = last_prompt = None
    late_night = []                 # (minutes after midnight, ts, idx, snippet)
    emotional = []                  # (score, ts, idx, snippet)
    mk_vague = mk_marathon = mk_multi = mk_paste = mk_loops = 0   # prompting-habit counters
    mk_convs = 0
    conv_rows = []

    for conv in convs:
        msgs = conv.get("chat_messages") or []
        title = (conv.get("name") or "").strip() or "Untitled chat"
        rows = []
        for m in msgs:
            ts = parse_ts(m.get("created_at")) or parse_ts(conv.get("created_at"))
            if ts is None:
                continue
            lt = ts.astimezone(tz)
            if lt.year != Y:
                continue
            text, tools, thinking = message_parts(m)
            rows.append((lt, (m.get("sender") or "").lower(), text, tools, thinking, m))
        humans = [r for r in rows if r[1] == "human"]
        if not humans:
            continue
        idx = len(conv_rows)
        rows.sort(key=lambda r: r[0])
        conv_has_code = False
        conv_first = humans[0]
        mk_convs += 1
        first_plain = strip_code(conv_first[2])
        if 0 < len(words(first_plain)) <= 5 and not conv_first[5].get("attachments"):
            mk_vague += 1
        if len(humans) >= 40:
            mk_marathon += 1
        if sum(1 for h in humans if PATTERNS["wrong"].search(strip_code(h[2]))) >= 3:
            mk_loops += 1
        for lt, sender, text, tools, thinking, m in rows:
            all_ts.append(lt)
            w = len(words(strip_code(text))) if sender == "human" else len(words(text))
            if sender == "human":
                n_prompts += 1
                human_ts.append(lt)
                human_words += w
                prompt_word_list.append(w)
                d = lt.date()
                day_counts[d] += 1
                hour_counts[lt.hour] += 1
                wday_counts[lt.weekday()] += 1
                month_counts[lt.month - 1] += 1
                month_words[lt.month - 1] += w
                if w > longest_prompt[0]:
                    longest_prompt = (w, idx)
                plain = strip_code(text)
                for k, rx in PATTERNS.items():
                    pat_counts[k] += len(rx.findall(plain))
                if "?" in plain:
                    n_questions += 1
                if plain.count("?") >= 3:
                    mk_multi += 1
                if (w >= 80 or CODE_FENCE_RE.search(text)) and "?" not in plain and not IMPERATIVE_RX.search(plain[:200]):
                    mk_paste += 1
                if is_shouting(plain):
                    n_shout += 1
                toks = [t.lower().strip("'-") for t in words(plain)]
                if len(toks) == 1:
                    one_word[toks[0]] += 1
                if len(toks) >= 2 and w <= 120:
                    openers[" ".join(toks[:2])] += 1
                if w <= 120:  # ignore big pastes for phrase/keyword stats
                    for t in toks:
                        if len(t) >= 4 and t not in STOP:
                            keywords[t] += 1
                    for i in range(len(toks) - 2):
                        tri = toks[i:i + 3]
                        if sum(t not in STOP for t in tri) >= 1 and len(set(tri)) == 3:
                            trigrams[" ".join(tri)] += 1
                for att in (m.get("attachments") or []) + (m.get("files") or []):
                    fn = (att.get("file_name") or att.get("name") or "") if isinstance(att, dict) else ""
                    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else (att.get("file_type") or "file" if isinstance(att, dict) else "file")
                    file_exts[ext[:8]] += 1
                snippet = one_line(text, 160)
                sc = emotion_score(plain)
                if sc >= 3:
                    emotional.append((sc, lt, idx, one_line(text, 260)))
                if first_prompt is None or lt < first_prompt[0]:
                    first_prompt = (lt, idx, snippet)
                if last_prompt is None or lt > last_prompt[0]:
                    last_prompt = (lt, idx, snippet)
                if lt.hour < 5:
                    late_night.append((lt.hour * 60 + lt.minute, lt, idx, snippet))
            elif sender == "assistant":
                n_replies += 1
                assistant_words += w
                n_thinking += thinking
                for t in tools:
                    tool_counts[t] += 1
                fences = len(CODE_FENCE_RE.findall(text)) // 2
                if fences:
                    conv_has_code = True
                    code_blocks += fences
                    for lang in CODE_LANG_RE.findall(text):
                        code_langs[lang.lower()] += 1
        first_lt, last_lt = humans[0][0], humans[-1][0]
        conv_rows.append({
            "idx": idx,
            "uuid": conv.get("uuid"),
            "date": first_lt.date().isoformat(),
            "month": first_lt.month,
            "turns": len(humans),
            "span_days": (last_lt.date() - first_lt.date()).days,
            "title": title[:120],
            "snippet": one_line(conv_first[2], 300),
            "has_code": conv_has_code,
            "hour": first_lt.hour,
        })

    if not conv_rows:
        sys.exit(f"ERROR: no messages found in {Y}. Check --year / the export file.")

    # ---------------- time & sessions ----------------
    all_ts.sort()
    gap = timedelta(minutes=a.gap_min)
    sessions, minutes = 0, 0.0
    prev = None
    for t in all_ts:
        if prev is None or t - prev > gap:
            sessions += 1
            minutes += 2  # base cost of reading/typing the first message
        else:
            minutes += (t - prev).total_seconds() / 60
        prev = t
    hours = minutes / 60

    days = sorted(day_counts)
    longest, cur, best_range, start = 0, 0, None, None
    for i, d in enumerate(days):
        if i and (d - days[i - 1]).days == 1:
            cur += 1
        else:
            cur, start = 1, d
        if cur > longest:
            longest, best_range = cur, (start, d)
    busiest_day, busiest_day_n = day_counts.most_common(1)[0]
    days_in_year = 366 if (Y % 4 == 0 and (Y % 100 or Y % 400 == 0)) else 365
    first_day = date(Y, 1, 1)
    calendar = [day_counts.get(first_day + timedelta(days=i), 0) for i in range(days_in_year)]

    night = sum(hour_counts[h] for h in (22, 23, 0, 1, 2, 3))
    morning = sum(hour_counts[h] for h in (5, 6, 7, 8))
    weekend = wday_counts[5] + wday_counts[6]
    peak_hour = max(range(24), key=lambda h: hour_counts[h])
    if night / n_prompts >= 0.25:
        clock_type = "Night Owl"
    elif morning / n_prompts >= 0.20:
        clock_type = "Early Bird"
    elif sum(hour_counts[9:18]) / n_prompts >= 0.6:
        clock_type = "Nine-to-Fiver"
    elif sum(hour_counts[18:22]) / n_prompts >= 0.35:
        clock_type = "Evening Thinker"
    else:
        clock_type = "Around-the-Clock"

    # ---------------- conversations ----------------
    n_convs = len(conv_rows)
    by_turns = sorted(conv_rows, key=lambda r: (-r["turns"], r["date"]))
    by_span = sorted(conv_rows, key=lambda r: (-r["span_days"], -r["turns"]))
    one_and_done = sum(1 for r in conv_rows if r["turns"] == 1)
    code_convs = sum(1 for r in conv_rows if r["has_code"])
    prompt_word_list.sort()
    median_prompt = prompt_word_list[len(prompt_word_list) // 2]

    late_night.sort(key=lambda x: -x[0])
    latest = late_night[0] if late_night else None

    # ---------------- personality ----------------
    p100 = 100 / n_prompts
    feats = {
        "night":      (night / n_prompts) / 0.30,
        "morning":    (morning / n_prompts) / 0.25,
        "marathon":   (n_prompts / n_convs) / 12,
        "sniper":     (one_and_done / n_convs) / 0.6 * (1 if median_prompt < 25 else 0.6),
        "novelist":   median_prompt / 60,
        "builder":    (code_convs / n_convs) / 0.4,
        "perfection": ((pat_counts["retry"] + pat_counts["shorter"] + pat_counts["actually"] + pat_counts["wrong"]) * p100) / 8,
        "diplomat":   ((pat_counts["please"] + pat_counts["thanks"]) * p100) / 25,
        "weekend":    (weekend / n_prompts) / 0.40,
        "streak":     longest / 30,
        "curious":    (n_questions / n_prompts) / 0.65,
    }
    ranked = sorted(feats.items(), key=lambda kv: -kv[1])
    meta = {k: (n, adj) for k, n, adj in ARCHETYPES}
    primary, secondary = ranked[0][0], ranked[1][0]
    if ranked[0][1] < 0.8:
        persona_name, persona_key = "The Explorer", "explorer"
        tagline = "A little bit of everything — and always curious."
    else:
        persona_key = primary
        base = meta[primary][0]
        if ranked[1][1] >= 0.8:
            persona_name = base.replace("The ", f"The {meta[secondary][1]} ", 1)
        else:
            persona_name = base
        tagline = TAGLINES[primary]

    # ---------------- comparisons ----------------
    NOVEL = 90_000  # words in a typical novel
    comparisons = {
        "your_words_pages": round(human_words / 300),
        "claude_words_novels": round(assistant_words / NOVEL, 1),
        "your_words_novels": round(human_words / NOVEL, 2),
        "claude_words_per_your_word": round(assistant_words / max(human_words, 1), 1),
        "hours_as_movies": round(hours / 2),
        "hours_as_workdays": round(hours / 8, 1),
    }

    def conv_ref(r):
        return {k: r[k] for k in ("idx", "title", "turns", "date", "span_days")}

    tools_clean = Counter()
    for k, v in tool_counts.items():
        kl = k.lower()
        if "search" in kl and "web" in kl or kl in ("web_search", "search"):
            tools_clean["web searches"] += v
        elif "fetch" in kl:
            tools_clean["pages read"] += v
        elif "artifact" in kl or "create_file" in kl or kl in ("str_replace", "write"):
            tools_clean["artifacts & files made"] += v
        elif "repl" in kl or "analysis" in kl or "bash" in kl or "code" in kl:
            tools_clean["code runs"] += v
        else:
            tools_clean[k] += v

    projects_in_year = 0
    if isinstance(projects, list):
        for p in projects:
            ts = parse_ts(p.get("created_at")) if isinstance(p, dict) else None
            if ts and ts.astimezone(tz).year == Y:
                projects_in_year += 1

    stats = {
        "meta": {"year": Y, "tz": a.tz, "name": a.name, "generated": datetime.now().isoformat(timespec="seconds"),
                 "days_in_year": days_in_year, "demo": bool(a.demo)},
        "totals": {
            "conversations": n_convs, "prompts": n_prompts, "replies": n_replies,
            "your_words": human_words, "claude_words": assistant_words,
            "hours": round(hours, 1), "sessions": sessions,
            "active_days": len(days), "projects_created": projects_in_year,
            "thinking_blocks": n_thinking,
        },
        "comparisons": comparisons,
        "time": {
            "hour_counts": hour_counts, "weekday_counts": wday_counts, "month_counts": month_counts,
            "month_words": month_words, "peak_hour": peak_hour, "clock_type": clock_type,
            "night_share": round(night / n_prompts, 3), "morning_share": round(morning / n_prompts, 3),
            "weekend_share": round(weekend / n_prompts, 3),
            "busiest_day": busiest_day.isoformat(), "busiest_day_prompts": busiest_day_n,
            "busiest_month": max(range(12), key=lambda i: month_counts[i]) + 1,
            "busiest_weekday": max(range(7), key=lambda i: wday_counts[i]),
            "longest_streak": longest,
            "streak_start": best_range[0].isoformat() if best_range else None,
            "streak_end": best_range[1].isoformat() if best_range else None,
            "calendar": calendar,
        },
        "conversations": {
            "avg_turns": round(n_prompts / n_convs, 1),
            "one_and_done_share": round(one_and_done / n_convs, 3),
            "top_by_turns": [conv_ref(r) for r in by_turns[:5]],
            "longest_running": conv_ref(by_span[0]) if by_span and by_span[0]["span_days"] > 0 else None,
            "code_share": round(code_convs / n_convs, 3),
        },
        "style": {
            "median_prompt_words": median_prompt,
            "avg_prompt_words": round(human_words / n_prompts, 1),
            "longest_prompt_words": longest_prompt[0],
            "question_share": round(n_questions / n_prompts, 3),
            "questions": n_questions,
            "shouting": n_shout,
            "counts": dict(pat_counts),
            "top_one_word": one_word.most_common(5),
            "top_openers": openers.most_common(5),
            "signature_phrases": dedupe_phrases(trigrams.most_common(30)),
            "top_keywords": keywords.most_common(15),
        },
        "making": {
            "code_blocks": code_blocks,
            "top_languages": [l for l in code_langs.most_common(6) if l[0] not in ("text", "plaintext", "output")][:5],
            "files_uploaded": sum(file_exts.values()),
            "top_file_types": file_exts.most_common(5),
            "tools": tools_clean.most_common(6),
        },
        "mistakes": habit_mistakes(mk_convs, n_prompts, mk_vague, mk_marathon, mk_multi, mk_paste, mk_loops),
        "moments": {
            "first_prompt": {"when": first_prompt[0].isoformat(timespec="minutes"), "idx": first_prompt[1],
                             "snippet": first_prompt[2]} if first_prompt else None,
            "last_prompt": {"when": last_prompt[0].isoformat(timespec="minutes"), "idx": last_prompt[1],
                            "snippet": last_prompt[2]} if last_prompt else None,
            "latest_night": {"when": latest[1].isoformat(timespec="minutes"), "idx": latest[2],
                             "snippet": latest[3]} if latest else None,
        },
        "personality": {"key": persona_key, "name": persona_name, "tagline": tagline,
                        "scores": {k: round(v, 2) for k, v in ranked}},
    }

    json.dump(stats, open(os.path.join(a.out, "stats.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(a.out, "conversations.jsonl"), "w", encoding="utf-8") as f:
        for r in conv_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # digest for Claude — compact, one line per conversation, grouped by month
    with open(os.path.join(a.out, "digest.txt"), "w", encoding="utf-8") as f:
        f.write(f"# {n_convs} conversations in {Y}. Format: #idx | date | turns | title | first prompt\n")
        cur_m = None
        snip_len = 110 if n_convs <= 600 else (60 if n_convs <= 1500 else 0)
        for r in sorted(conv_rows, key=lambda r: r["date"]):
            if r["month"] != cur_m:
                cur_m = r["month"]
                f.write(f"\n## {date(Y, cur_m, 1):%B}\n")
            snip = (" | " + r["snippet"][:snip_len]) if snip_len else ""
            f.write(f"#{r['idx']} | {r['date'][5:]} | {r['turns']} | {r['title'][:70]}{snip}\n")
        if late_night:
            f.write("\n## Late-night prompts (00:00–04:59)\n")
            for _, lt, idx, sn in late_night[:12]:
                f.write(f"#{idx} {lt:%m-%d %H:%M} | {sn[:140]}\n")

    # candidates for the "emotional moment" card; kept out of stats.json and the digest on purpose
    emotional.sort(key=lambda r: -r[0])
    with open(os.path.join(a.out, "emotional_candidates.txt"), "w", encoding="utf-8") as f:
        f.write("# Prompts with strong feeling words, best first. Format: #idx | date | text.\n"
                "# Private. Read, pick at most one, write a gentle paraphrase. Never copy this file onto a card.\n")
        for sc, lt, idx, sn in emotional[:10]:
            f.write(f"#{idx} | {lt:%Y-%m-%d} | {sn}\n")

    t = stats["totals"]
    print(f"OK  {Y}: {t['conversations']} conversations, {t['prompts']} prompts, "
          f"{t['hours']} h, {t['active_days']} active days, streak {longest}")
    print(f"    personality guess: {persona_name}  |  clock: {clock_type}")
    print(f"    wrote {a.out}/stats.json, conversations.jsonl, digest.txt "
          f"({os.path.getsize(os.path.join(a.out, 'digest.txt')) // 1024} KB)")


if __name__ == "__main__":
    main()

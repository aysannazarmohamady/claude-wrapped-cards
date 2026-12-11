#!/usr/bin/env python3
"""
classify.py — assign every conversation of the year to one of Claude's topics
and add topic stats (top topics, monthly "eras", quiz options) to stats.json.

Usage:
  python3 classify.py --out ./rewind --topics ./rewind/topics.json

topics.json (written by Claude after reading digest.txt):
{
  "topics": [
    {"name": "Code & Debugging", "keywords": ["python", "bug", "error", "react", "sql"]},
    {"name": "Travel Plans",     "keywords": ["trip", "flight", "itinerary", "visa"]}
  ],
  "assign": {"17": "Travel Plans", "204": "Code & Debugging"}   # optional, by #idx
}

Matching: explicit "assign" wins; otherwise keyword hits in title (x3) + first
prompt (x1); multi-word keywords match as phrases, short ones as whole words.
Unmatched conversations go to "Everything Else". Re-run after refining
keywords until coverage is >= 80 %.
"""
import argparse, json, os, re
from collections import Counter, defaultdict

OTHER = "Everything Else"


def compile_kw(kw):
    kw = kw.lower().strip()
    if not kw:
        return None
    return re.compile(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="rewind")
    ap.add_argument("--topics", default=None)
    a = ap.parse_args()
    tpath = a.topics or os.path.join(a.out, "topics.json")
    spec = json.load(open(tpath, encoding="utf-8"))
    topics = spec["topics"]
    assign = {str(k): v for k, v in (spec.get("assign") or {}).items()}
    compiled = [(t["name"], [c for c in map(compile_kw, t.get("keywords", [])) if c]) for t in topics]

    rows = [json.loads(l) for l in open(os.path.join(a.out, "conversations.jsonl"), encoding="utf-8")]
    label = {}
    for r in rows:
        if str(r["idx"]) in assign:
            label[r["idx"]] = assign[str(r["idx"])]
            continue
        title, snip = r["title"].lower(), r["snippet"].lower()
        best, best_score = OTHER, 0
        for name, pats in compiled:
            s = sum(3 * len(p.findall(title)) + len(p.findall(snip)) for p in pats)
            if s > best_score:
                best, best_score = name, s
        label[r["idx"]] = best

    conv_n, turn_n = Counter(), Counter()
    month_turns = defaultdict(Counter)
    for r in rows:
        t = label[r["idx"]]
        conv_n[t] += 1
        turn_n[t] += r["turns"]
        month_turns[r["month"]][t] += r["turns"]
    total_turns = sum(turn_n.values()) or 1
    total_convs = len(rows) or 1

    ranked = [t for t, _ in turn_n.most_common() if t != OTHER]
    top = [{"name": t, "share": round(turn_n[t] / total_turns, 3), "conversations": conv_n[t],
            "prompts": turn_n[t]} for t in ranked[:5]]
    eras = {}
    for m in range(1, 13):
        c = Counter({k: v for k, v in month_turns[m].items() if k != OTHER})
        if c:
            t, v = c.most_common(1)[0]
            eras[str(m)] = {"topic": t, "share": round(v / max(sum(month_turns[m].values()), 1), 2)}
    # topic that appeared in the most different months = "the constant"
    months_present = Counter()
    for m in month_turns:
        tot = sum(month_turns[m].values()) or 1
        for t, v in month_turns[m].items():
            if t != OTHER and v / tot >= 0.15:
                months_present[t] += 1
    constant = months_present.most_common(1)[0] if months_present else None

    stats_path = os.path.join(a.out, "stats.json")
    stats = json.load(open(stats_path, encoding="utf-8"))
    stats["topics"] = {
        "top": top,
        "n_topics_used": len([t for t in conv_n if t != OTHER]),
        "other_share": round(conv_n[OTHER] / total_convs, 3),
        "eras": eras,
        "constant": {"topic": constant[0], "months": constant[1]} if constant else None,
        "labels": {str(k): v for k, v in label.items()},
    }
    json.dump(stats, open(stats_path, "w"), indent=1, ensure_ascii=False)

    cov = 1 - conv_n[OTHER] / total_convs
    print(f"coverage {cov:.0%}  ({conv_n[OTHER]} of {total_convs} conversations unmatched)")
    for t in top:
        print(f"  {t['share']:6.1%}  {t['name']}  ({t['conversations']} chats)")
    if cov < 0.8:
        print("\nLargest unmatched conversations — add keywords or explicit assigns:")
        um = sorted((r for r in rows if label[r["idx"]] == OTHER), key=lambda r: -r["turns"])[:25]
        for r in um:
            print(f"  #{r['idx']} ({r['turns']} turns) {r['title'][:80]}")


if __name__ == "__main__":
    main()

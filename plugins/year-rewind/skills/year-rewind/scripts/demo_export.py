#!/usr/bin/env python3
"""
demo_export.py — write a FAKE claude.ai data export (made-up chats) so the whole
Year Rewind pipeline can be tried or tested without anyone's real data.

Usage:
  python3 demo_export.py --year 2026 --out rewind/demo_export.zip [--chats 420] [--seed 7]

The zip has the same layout as a real export (conversations.json, projects.json,
users.json). Nothing in it is real.
"""
import argparse, json, os, random, uuid, zipfile
from datetime import datetime, timedelta, timezone

TOPICS = {
    "code": (["Fix React useEffect loop", "Python script to rename files", "SQL query for monthly churn",
              "Debug Docker compose networking", "FastAPI auth middleware", "Regex for email validation",
              "Pandas groupby help"],
             ["why does this python code throw KeyError", "can you fix this react bug please",
              "write a sql query that counts users by month"]),
    "travel": (["Lisbon 5-day itinerary", "Cheap flights to Tokyo tips", "Packing list for Iceland",
                "Visa questions for Japan"],
               ["plan a 5 day trip to lisbon", "what should I pack for iceland in march?"]),
    "cooking": (["Sourdough starter rescue", "Weeknight pasta ideas", "Meal prep for the week"],
                ["my sourdough starter smells weird, help", "quick dinner ideas with chickpeas?"]),
    "career": (["Rewrite my resume summary", "Salary negotiation script", "Cover letter for PM role",
                "Interview prep: system design"],
               ["can you rewrite my resume summary please", "how do I negotiate a higher offer?"]),
    "fitness": (["Half marathon training plan", "Knee pain after running"],
                ["make me a 12 week half marathon plan"]),
    "learning": (["Explain transformers simply", "Spanish subjunctive practice", "How do vaccines work",
                  "Black holes ELI5"],
                 ["explain like i'm 5 how black holes work", "quiz me on spanish subjunctive"]),
    "writing": (["Short story about a lighthouse", "Wedding toast draft", "Newsletter intro edits"],
                ["make it shorter and funnier", "write a wedding toast for my brother"]),
}
WEIGHT = {"code": 9, "travel": 3, "cooking": 2, "career": 3, "fitness": 1.5, "learning": 3, "writing": 2}
SEASON = {"travel": [4, 5, 6, 7], "fitness": [1, 2, 3], "career": [9, 10], "cooking": [11, 12]}
EXTRA = ["please", "thanks!", "actually, wait", "thank you so much", "lol", "sorry, one more thing",
         "make it shorter", "continue", "ok", "that's wrong, try again"]
HOUR_W = [1, 1, .7, .4, .2, .1, .2, .5, 1, 2, 2.5, 2.5, 2, 2, 2.3, 2.3, 2, 2, 2.5, 3, 3.5, 3.5, 3, 2]


def iso(t):
    return t.isoformat().replace("+00:00", "Z")


def build(year, n_chats, seed):
    R = random.Random(seed)
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    convs = []
    for i in range(n_chats):
        day = R.randint(0, 340)
        month = (start + timedelta(days=day)).month
        w = {k: v * (3 if month in SEASON.get(k, []) else 1) for k, v in WEIGHT.items()}
        topic = R.choices(list(w), list(w.values()))[0]
        titles, prompts = TOPICS[topic]
        hour = R.choices(range(24), HOUR_W)[0]
        t = start + timedelta(days=day, hours=hour, minutes=R.randint(0, 59))
        turns = max(1, int(R.expovariate(1 / 6)))
        if i in (3, 77):
            turns = 64
        msgs = []
        for k in range(turns):
            p = R.choice(prompts) if k == 0 else R.choice(EXTRA + prompts)
            if R.random() < .3:
                p = "please " + p
            att = ([{"file_name": R.choice(["data.csv", "resume.pdf", "screenshot.png", "notes.txt"]),
                     "file_type": "x"}] if R.random() < .05 else [])
            msgs.append({"uuid": str(uuid.uuid4()), "sender": "human", "text": p, "created_at": iso(t),
                         "attachments": att, "files": []})
            t += timedelta(minutes=R.randint(1, 6))
            content = [{"type": "text", "text": "Sure! " + " ".join(["lorem"] * R.randint(80, 400))}]
            if topic == "code" and R.random() < .7:
                content.append({"type": "text",
                                "text": "```" + R.choice(["python", "python", "sql", "tsx", "bash"]) + "\nprint('hi')\n```"})
            if topic in ("travel", "learning") and R.random() < .3:
                content.insert(0, {"type": "tool_use", "name": "web_search", "input": {}})
            if topic in ("writing", "code") and R.random() < .2:
                content.append({"type": "tool_use", "name": "artifacts", "input": {}})
            msgs.append({"uuid": str(uuid.uuid4()), "sender": "assistant", "text": "", "content": content,
                         "created_at": iso(t)})
            t += timedelta(minutes=R.randint(1, 8)) if R.random() < .9 else timedelta(days=R.randint(1, 30))
        convs.append({"uuid": str(uuid.uuid4()), "name": R.choice(titles), "created_at": msgs[0]["created_at"],
                      "updated_at": msgs[-1]["created_at"], "chat_messages": msgs})
    return convs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--out", default="demo_export.zip")
    ap.add_argument("--chats", type=int, default=420)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    convs = build(a.year, a.chats, a.seed)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("conversations.json", json.dumps(convs))
        z.writestr("projects.json", json.dumps([{"uuid": "p1", "name": "Job hunt",
                                                 "created_at": f"{a.year}-09-02T10:00:00Z"}]))
        z.writestr("users.json", "[]")
    print(f"wrote {a.out}: {len(convs)} fake conversations for {a.year} (demo data, not real)")


if __name__ == "__main__":
    main()

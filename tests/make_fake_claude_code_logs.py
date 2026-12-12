#!/usr/bin/env python3
"""Write FAKE Claude Code session logs (same layout as ~/.claude/projects) for tests.

Usage: python3 tests/make_fake_claude_code_logs.py <out_dir> [year]
Includes the awkward cases the importer must handle: assistant messages split over
several lines, tool results, slash-command wrapper lines, sub-agent (sidechain)
lines, resumed sessions that repeat earlier lines, and non-message lines.
"""
import json, os, random, sys, uuid
from datetime import datetime, timedelta, timezone

out = sys.argv[1]
year = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
R = random.Random(11)
PROJECTS = {
    "shop-api": ("/home/dev/work/shop-api", ["fix the failing checkout test", "add pagination to the orders endpoint",
                 "refactor the payment service", "why does this sql query time out", "write tests for the cart module"],
                 ["py", "py", "sql"]),
    "dotfiles": ("/home/dev/dotfiles", ["clean up my zsh config", "add a git alias for pretty logs", "make the install script idempotent"],
                 ["sh", "sh"]),
    "blog": ("/home/dev/blog", ["add dark mode to the blog", "fix the broken rss feed", "write a post outline about caching"],
             ["ts", "css", "tsx"]),
}
HOUR_W = [2, 1.5, 1, .5, .2, .1, .2, .5, 1, 2, 2.5, 2.5, 2, 2, 2.3, 2.3, 2, 2, 2.5, 3, 3.5, 3.5, 3.5, 3]
start = datetime(year, 1, 1, tzinfo=timezone.utc)


def iso(t):
    return t.isoformat().replace("+00:00", "Z")


def line(**kw):
    kw.setdefault("uuid", str(uuid.uuid4()))
    return json.dumps(kw)


for si in range(260):
    proj = R.choice(list(PROJECTS))
    cwd, prompts, exts = PROJECTS[proj]
    sid = str(uuid.uuid4())
    t = start + timedelta(days=R.randint(0, 340), hours=R.choices(range(24), HOUR_W)[0], minutes=R.randint(0, 59))
    turns = max(1, int(R.expovariate(1 / 7)))
    lines = []
    common = dict(sessionId=sid, cwd=cwd, isSidechain=False, version="2.1.0")
    for k in range(turns):
        if k == 0 and R.random() < .2:  # slash command wrapper line, must be ignored
            lines.append(line(type="user", timestamp=iso(t), message={"role": "user", "content": "<command-name>/model</command-name>"}, **common))
        p = R.choice(prompts) if k == 0 else R.choice(["continue", "ok", "looks good, now the tests please", "that failed again", "thanks!", *prompts])
        if R.random() < .15:
            p = "please " + p
        lines.append(line(type="user", timestamp=iso(t), message={"role": "user", "content": p}, **common))
        t += timedelta(seconds=R.randint(5, 60))
        mid = "msg_" + uuid.uuid4().hex[:12]
        # one assistant message written as three lines
        lines.append(line(type="assistant", timestamp=iso(t), message={"id": mid, "role": "assistant", "content": [{"type": "thinking", "thinking": "..."}]}, **common))
        tool = R.choice(["Edit", "Write", "Bash", "Read", "Grep", "WebSearch"])
        inp = {"file_path": f"{cwd}/src/app.{R.choice(exts)}"} if tool in ("Edit", "Write") else {}
        lines.append(line(type="assistant", timestamp=iso(t), message={"id": mid, "role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": tool, "input": inp}]}, **common))
        lines.append(line(type="assistant", timestamp=iso(t), message={"id": mid, "role": "assistant", "content": [{"type": "text", "text": "Done. " + "word " * R.randint(30, 200)}]}, **common))
        lines.append(line(type="user", timestamp=iso(t), message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "output that must never be read"}]}, **common))
        lines.append(line(type="assistant", timestamp=iso(t), isSidechain=True, sessionId=sid, cwd=cwd, message={"id": "side", "role": "assistant", "content": [{"type": "text", "text": "subagent chatter"}]}))
        lines.append(json.dumps({"type": "queue-operation", "operation": "enqueue", "timestamp": iso(t), "sessionId": sid}))
        t += timedelta(minutes=R.randint(1, 8)) if R.random() < .9 else timedelta(days=R.randint(1, 10))
    d = os.path.join(out, "-" + cwd.strip("/").replace("/", "-"))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, sid + ".jsonl"), "w") as f:
        f.write("\n".join(lines) + "\n")
    if si % 20 == 0:  # a "resumed" copy repeating the same lines under a new file name
        with open(os.path.join(d, str(uuid.uuid4()) + ".jsonl"), "w") as f:
            f.write("\n".join(lines[:12]) + "\n")
print("wrote fake Claude Code logs to", out)

#!/usr/bin/env python3
"""
import_claude_code.py — turn Claude Code session logs into the same
conversations.json shape as a claude.ai export, so analyze.py, classify.py and
render.py work on them unchanged.

Usage:
  python3 import_claude_code.py --out rewind/claude_code.json
      [--src ~/.claude/projects] [--with <claude.ai export zip|json|dir>]

  --src   folder holding <project>/<session>.jsonl files (default ~/.claude/projects;
          repeat the flag for several folders, e.g. a backup)
  --with  also merge a claude.ai export, for one combined recap

What is read: your prompts, the assistant's text, tool names, file extensions of
edited files and timestamps. Tool results (file contents, command output) are
never read into the output. One session = one "conversation"; its title is
"<project folder> · <first prompt>".

Claude Code deletes transcripts older than `cleanupPeriodDays` (default 30), so
the logs often cover far less than a year. The script prints the coverage.
"""
import argparse, json, os, re, sys
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))

TOOL_NAMES = {
    "bash": "bash", "bashoutput": "bash", "killshell": "bash",
    "edit": "str_replace", "multiedit": "str_replace", "notebookedit": "str_replace",
    "write": "create_file",
    "websearch": "web_search", "webfetch": "web_fetch",
    "read": "files read", "grep": "repo searches", "glob": "repo searches",
    "task": "subagent runs", "todowrite": "todo lists",
}
EXT_LANG = {
    "py": "python", "js": "javascript", "mjs": "javascript", "ts": "typescript", "tsx": "tsx", "jsx": "jsx",
    "go": "go", "rs": "rust", "rb": "ruby", "java": "java", "kt": "kotlin", "swift": "swift", "c": "c",
    "h": "c", "cpp": "cpp", "cc": "cpp", "cs": "csharp", "php": "php", "sh": "bash", "sql": "sql",
    "html": "html", "css": "css", "scss": "css", "lua": "lua", "dart": "dart", "r": "r", "scala": "scala",
    "vue": "vue", "svelte": "svelte",
}
SKIP_PREFIXES = ("<command-name>", "<command-message>", "<command-args>", "<local-command", "Caveat:",
                 "[Request interrupted", "<user-prompt-submit-hook>", "<bash-input>", "<bash-stdout>",
                 "<bash-stderr>", "API Error")
STRIP_RES = [re.compile(p, re.S) for p in (
    r"<system-reminder>.*?</system-reminder>", r"<local-command-caveat>.*?</local-command-caveat>",
    r"<ide_[a-z_]+>.*?</ide_[a-z_]+>", r"<command-[a-z]+>.*?</command-[a-z]+>")]


def clean_prompt(text):
    t = (text or "").strip()
    if not t or t.startswith(SKIP_PREFIXES):
        return ""
    for rx in STRIP_RES:
        t = rx.sub("", t)
    return t.strip()


def parse_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


def find_logs(src):
    out = []
    for root, dirs, files in os.walk(os.path.expanduser(src)):
        if os.sep + "subagents" in root + os.sep or "tool-results" in root:
            continue
        for f in files:
            if f.endswith(".jsonl"):
                out.append(os.path.join(root, f))
    return sorted(out)


def convert(srcs):
    seen = set()
    sess = defaultdict(lambda: {"cwd": None, "humans": [], "asst": {}})
    n_lines = 0
    for src in srcs:
        for path in find_logs(src):
            stem = os.path.splitext(os.path.basename(path))[0]
            try:
                fh = open(path, encoding="utf-8", errors="replace")
            except OSError:
                continue
            with fh:
                for line in fh:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(o, dict) or o.get("isSidechain"):
                        continue
                    t = o.get("type")
                    if t not in ("user", "assistant") or o.get("isMeta"):
                        continue
                    uid = o.get("uuid")
                    if uid:
                        if uid in seen:
                            continue
                        seen.add(uid)
                    n_lines += 1
                    ts = o.get("timestamp")
                    if not parse_ts(ts):
                        continue
                    s = sess[o.get("sessionId") or stem]
                    if o.get("cwd") and not s["cwd"]:
                        s["cwd"] = o["cwd"]
                    m = o.get("message") or {}
                    content = m.get("content")
                    if t == "user":
                        texts, images = [], 0
                        if isinstance(content, str):
                            texts.append(content)
                        elif isinstance(content, list):
                            for b in content:
                                if not isinstance(b, dict):
                                    continue
                                if b.get("type") == "text":
                                    texts.append(b.get("text") or "")
                                elif b.get("type") == "image":
                                    images += 1
                        prompt = clean_prompt("\n".join(texts))
                        if prompt:  # tool results and wrapper lines leave no prompt
                            s["humans"].append({"ts": ts, "text": prompt, "images": images})
                    else:
                        mid = m.get("id") or uid
                        a = s["asst"].setdefault(mid, {"ts": ts, "texts": [], "tools": [], "langs": [], "thinking": 0})
                        if isinstance(content, list):
                            for b in content:
                                if not isinstance(b, dict):
                                    continue
                                bt = b.get("type")
                                if bt == "text" and b.get("text"):
                                    a["texts"].append(b["text"])
                                elif bt == "thinking":
                                    a["thinking"] += 1
                                elif bt == "tool_use":
                                    raw = str(b.get("name") or "tool")
                                    a["tools"].append(TOOL_NAMES.get(raw.lower(), raw))
                                    fp = (b.get("input") or {}).get("file_path") if isinstance(b.get("input"), dict) else None
                                    if fp and raw.lower() in ("edit", "multiedit", "write"):
                                        lang = EXT_LANG.get(fp.rsplit(".", 1)[-1].lower()) if "." in fp else None
                                        if lang:
                                            a["langs"].append(lang)
                        elif isinstance(content, str) and content:
                            a["texts"].append(content)

    convs = []
    for sid, s in sess.items():
        if not s["humans"]:
            continue
        s["humans"].sort(key=lambda h: h["ts"])
        project = os.path.basename((s["cwd"] or "").rstrip("/\\")) or "~"
        first = re.sub(r"\s+", " ", s["humans"][0]["text"])[:80]
        msgs = []
        for h in s["humans"]:
            msgs.append({"uuid": f"{sid}-h{len(msgs)}", "sender": "human", "text": h["text"],
                         "created_at": h["ts"],
                         "attachments": [{"file_name": "image.png", "file_type": "image"}] * h["images"],
                         "files": []})
        for mid, a in s["asst"].items():
            content = []
            body = "\n".join(a["texts"]).strip()
            if body:
                content.append({"type": "text", "text": body})
            for lang in a["langs"]:  # each code edit counts as one code block
                content.append({"type": "text", "text": f"```{lang}\n```"})
            content += [{"type": "tool_use", "name": n} for n in a["tools"]]
            content += [{"type": "thinking"}] * a["thinking"]
            if content:
                msgs.append({"uuid": f"{sid}-a{mid}", "sender": "assistant", "text": "", "content": content,
                             "created_at": a["ts"]})
        msgs.sort(key=lambda m: m["created_at"])
        convs.append({"uuid": sid, "name": f"{project} · {first}", "created_at": msgs[0]["created_at"],
                      "updated_at": msgs[-1]["created_at"], "chat_messages": msgs})
    return convs, n_lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", action="append", help="log folder (default ~/.claude/projects); repeatable")
    ap.add_argument("--with", dest="merge", default=None, help="merge a claude.ai export (zip, json or folder)")
    ap.add_argument("--out", default="rewind/claude_code.json")
    a = ap.parse_args()
    srcs = a.src or ["~/.claude/projects"]
    if not any(os.path.isdir(os.path.expanduser(s)) for s in srcs):
        sys.exit(f"ERROR: no log folder found at {', '.join(srcs)}. Claude Code keeps sessions in ~/.claude/projects.")
    convs, n = convert(srcs)
    if not convs:
        sys.exit("ERROR: no Claude Code sessions with prompts found (they may have been cleaned up).")
    stamps = sorted(m["created_at"] for c in convs for m in c["chat_messages"] if m["sender"] == "human")
    first, last = parse_ts(stamps[0]), parse_ts(stamps[-1])
    span = (last - first).days + 1
    prompts = len(stamps)
    if a.merge:
        sys.path.insert(0, HERE)
        from analyze import load_export
        other, _ = load_export(a.merge)
        convs = convs + other
        print(f"merged {len(other)} claude.ai conversations")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(convs, open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"OK  {len([c for c in convs if c.get('uuid')])} conversations -> {a.out}")
    print(f"    Claude Code: {prompts} prompts, first {first:%Y-%m-%d}, last {last:%Y-%m-%d}, covers {span} days")
    if span < 300:
        print(f"    NOTE: logs cover only {span} days. Claude Code deletes transcripts after 30 days by default "
              f"(setting cleanupPeriodDays), so this is not a full year.")


if __name__ == "__main__":
    main()

# Claude Wrapped Cards

**Your year with Claude, as shareable story cards.** Turn your claude.ai chat history into a set of bold, ready-to-post images: your top topics, your busiest months, the chats you couldn't leave, your Claude clock, your streak, and a personality like *The Polite Perfectionist*. Every card is a 1080×1920 PNG, plus a 9:16 and a 1:1 summary card, so each one can go wherever you like.

> Unofficial community project. Not affiliated with or endorsed by Anthropic. The images below are made from **synthetic demo data**.

![All cards](samples/overview.jpg)

| Summary (story) | Summary (square) | Your Claude clock |
|---|---|---|
| ![](samples/summary-story.jpg) | ![](samples/summary-square.jpg) | ![](samples/clock.jpg) |

## How is this different?

Other year-in-review tools exist: browser pages that compute stats from your export, and terminal tools for Claude Code logs. This project takes a different angle:

- **Claude writes the fun parts.** Scripts compute the exact numbers. Claude reads a compact list of your chat titles and writes the human parts: topic names, nicknames for your months, your weirdest question, the headline of your year.
- **It gets the data for you.** It looks for your export in Downloads and, with your permission, can request a new one and download it. In plain chat you just attach the zip.
- **Made to be posted.** Story-sized cards, a square summary, and a private mode that hides chat titles and quotes.
- **Runs inside Claude.** It is a skill and a Claude Code plugin, so there is nothing to host and no site to upload your file to.

## What you get

14 story cards (cards with too little data are skipped automatically) and two summary cards:
intro · hours together · word count · topic quiz · top topics · your year in eras · chats on repeat · Claude clock · day-by-day calendar and streak · chat habits · things you made · moments · things you learned · your Claude personality.
Every metric and how it is computed is in [`references/insights.md`](plugins/year-rewind/skills/year-rewind/references/insights.md).

## Install

### Claude Code (plugin)

```
/plugin marketplace add <your-username>/claude-wrapped-cards
/plugin install year-rewind@rewind-plugins
```

Then run `/year-rewind:wrapped` (add a year, or `demo`, if you like). Claude Code reads your export straight from `~/Downloads`; if there isn't one it can request a new one for you. Requirements: Python 3.9+ and `pip install pillow`.

### claude.ai (Claude chat and Claude Desktop)

1. Download `year-rewind.zip` from the [latest release](../../releases/latest) (or run `bash tools/build-skill-zip.sh`).
2. In Claude, go to **Customize → Skills → + → Upload a skill** and choose the zip. Code execution and file creation must be on (Settings → Capabilities).
3. In a new chat, attach your export zip and say **"make my Claude Wrapped"**. To try it without your data: **"make a Claude Wrapped demo"**.

### Manual (any Claude Code setup)

Copy `plugins/year-rewind/skills/year-rewind` to `~/.claude/skills/year-rewind`.

## Getting your data

The full export is the only source of exact numbers. On claude.ai or Claude Desktop (not the mobile apps): **Settings → Privacy → Export data**. A download link arrives by email and expires after 24 hours. When Claude has browser and file access (Claude Desktop, Claude Code), the skill can find the zip in your Downloads or request the export for you. The `/year-rewind:wrapped` command includes that permission; plain chat asks once before acting on your account.

## Test it yourself

1. **No Claude needed.** `bash tests/smoke.sh` builds a fake export, runs the whole pipeline and checks the image sizes, in normal and private mode. Open `tests/out/contact_sheet.jpg`.
2. **Claude Code.** From the repo root: `claude --plugin-dir ./plugins/year-rewind`, then `/year-rewind:wrapped demo`. You can also run `claude plugin validate .`.
3. **claude.ai.** Upload `dist/year-rewind.zip`, then say "make a Claude Wrapped demo".
4. **Real data.** Run `/year-rewind:wrapped` (or upload your export) and read the cards before posting them.

## Privacy

- The analysis runs where the skill runs (your machine in Claude Code, Anthropic's sandbox in chat). The scripts send nothing anywhere else.
- Claude reads a compact digest of your chat titles and first lines to write the fun parts, so that text is part of the conversation like anything else you share with Claude.
- Cards never show sensitive topics (health, relationships, money, legal, religion, politics, other people). Ask for the **private version** to hide chat titles and quotes before posting publicly.

## How it works

`analyze.py` (export → stats and digest) → Claude defines topics → `classify.py` (assigns every chat to a topic) → Claude writes `insights.json` → `render.py` (Pillow → PNGs). Standard library plus Pillow, Inter fonts bundled, no network access.

## Contributing

Ideas welcome: new cards, new personality types, themes. Please keep every number computed from the export and run `bash tests/smoke.sh` before opening a PR.

## License

MIT. The bundled Inter fonts are under the SIL Open Font License 1.1.

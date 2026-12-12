# Claude Wrapped Cards

**Your year with Claude, as shareable story cards.**

Claude Wrapped Cards turns your claude.ai chat history (and, optionally, your Claude Code sessions) into a set of bold, ready-to-post images: your top topics, the chats you couldn't leave, your Claude clock, your streak, your prompting habits, the one moment that mattered, and the song and movie your year would be. Every card is a 1080×1920 PNG (story size), plus a 9:16 and a 1:1 summary card, so each one can go wherever you like.

> Unofficial community project. Not affiliated with or endorsed by Anthropic. The images below are made from **synthetic demo data**.

## What is this?

It is a **Claude skill and Claude Code plugin**. You give Claude your data export, and it does the rest: scripts compute exact numbers (hours, streaks, word counts, your busiest hour), and Claude itself reads your chat titles to write the human parts (topic names, a nickname for each month, your weirdest question, the headline of your year). The result is a recap that feels written about *you*, not a generic stats page.

There is nothing to host and no site to upload your file to. It runs wherever your Claude runs.

![All cards](samples/overview.jpg)

| Summary (story) | Summary (square) | Your Claude clock |
|---|---|---|
| ![](samples/summary-story.jpg) | ![](samples/summary-square.jpg) | ![](samples/clock.jpg) |

## Why it is fun

- **It knows what you actually talked about.** Most recaps count messages. This one reads your titles and names your eras: "The Lisbon Era", "Job Hunt Mode", "Sourdough Winter".
- **It tells you things you didn't know.** Your Claude clock (are you a Night Owl?), your longest streak, the chat you couldn't leave for 114 days, how many times you said "please".
- **It is a little vulnerable, on your terms.** A card for the moment that mattered, and three gentle prompting habits with a one-line fix each.
- **It ends with a laugh.** If your year with Claude were a song, which one? If it were a movie, which one? Then a personality, computed from your real behaviour and shown with the numbers behind it.
- **It is made to be posted.** Story-sized cards, a square summary for X and LinkedIn, a **private mode** that hides titles and quotes, and a **demo mode** to try it with made-up data.
- **Almost no effort.** In Claude Code it finds your export in Downloads, or requests one for you. In chat you attach one file and say one sentence.

## How is this different?

Other year-in-review tools exist: browser pages that compute stats from your export, and terminal tools for Claude Code logs. This project takes a different angle:

- **Claude writes the fun parts.** Scripts compute the exact numbers. Claude reads a compact list of your chat titles and writes the human parts: topic names, nicknames for your months, your weirdest question, the headline of your year.
- **It gets the data for you.** It looks for your export in Downloads and, with your permission, can request a new one and download it. In plain chat you just attach the zip.
- **Made to be posted.** Story-sized cards, a square summary, and a private mode that hides chat titles and quotes.
- **Runs inside Claude.** It is a skill and a Claude Code plugin, so there is nothing to host and no site to upload your file to.

## Compared with claudewrapped.com

[claudewrapped.com](https://www.claudewrapped.com/) is a website where you drop your export zip and get stats in the browser. It is an independent project and a good option, and this one is a different kind of tool. The table reflects what its public page says (December 2026); check the site for its current features and tell us if anything here is out of date.

| | Claude Wrapped Cards | claudewrapped.com |
|---|---|---|
| Form | Claude skill and Claude Code plugin | Website |
| Output | 18 story cards plus 2 summary cards (PNG, 1080×1920 and 1080×1080), ready to post | Stats page; shareable images aren't mentioned on its page |
| Topics and eras | Claude reads your chat titles and writes topic names, a nickname per month, your weirdest question and a headline | The page mentions conversation stats, writing patterns and "AI collaboration style" |
| Personality | One of 11 types computed from your real habits, shown with the numbers behind it | An "AI Aura" is mentioned; the page doesn't describe it |
| Getting your export | Finds it in Downloads, or (with your permission) requests it and downloads it | You export it yourself and drop the zip on the page |
| Quiz, streak calendar, 24-hour clock chart, habit counts | Yes | Not listed on its page |
| Private mode and demo mode | Yes (hides titles and quotes; fake data to try it) | Not mentioned |
| Privacy | Scripts send nothing anywhere; Claude reads a digest of your chat titles and first lines to write the fun parts | Says processing happens in your browser and your data never leaves your device |
| Setup | Claude with code execution (chat) or Python and Pillow (Claude Code) | None; open the page |
| Years | One year per run | 2023 to 2026 and All Time |
| Source | MIT licensed, with tests | Not stated |

**Where the website is the better choice:** you want zero setup, you need the strictest privacy (nothing read by an AI), or you want an all-time view.
**Where this project is the better choice:** you want cards you can post, themes and nicknames that actually reflect what you talked about, and for Claude to do the fetching.

## What you get

18 story cards (cards with too little data are skipped automatically) and two summary cards:

| | |
|---|---|
| Intro, hours together, word count | The big numbers, with fun comparisons |
| Topic quiz, top topics, your year in eras | What you talked about, month by month |
| Chats on repeat, Claude clock, calendar and streak | When and how you showed up |
| Chat habits, things you made | Your "please"s, "actually…" pivots, code blocks, searches and files |
| Moments, **the moment that mattered** | Your first chat, your latest-night chat, your weirdest question, and one warm moment |
| **Prompting habits** | Your three most common habits, each with a number and a one-line fix |
| Things you learned | What you figured out this year |
| **If your year were a song · a movie** | Claude's playful pick, with its reasoning |
| Your Claude personality | One of 11 types computed from your real habits |

Every metric and how it is computed is in [`references/insights.md`](plugins/year-rewind/skills/year-rewind/references/insights.md).

## How to use it, by how you use Claude

Pick the row that matches you. Every route ends with the same cards.

| You use… | Best route | Effort |
|---|---|---|
| **claude.ai in a browser** | Upload the skill once, attach your export zip, say "make my Claude Wrapped" | Low |
| **Claude Desktop app** | Same as the browser, and with access to your computer it can also find the zip in Downloads and request the export for you | Lowest |
| **Claude mobile app only** | The app can't export. Request the export from claude.ai in any browser, then continue with the browser route | Low |
| **Claude Code (terminal, VS Code, JetBrains)** | Install the plugin, run `/year-rewind:wrapped` | Lowest |
| **Mostly Claude Code, few claude.ai chats** | `/year-rewind:wrapped code` reads your local session logs | Lowest |
| **Both** | `/year-rewind:wrapped all` combines claude.ai and Claude Code | Lowest |

### 1. claude.ai (browser) and Claude Desktop (chat)

1. Download `year-rewind.zip` from the [latest release](../../releases/latest) (or run `bash tools/build-skill-zip.sh`).
2. In Claude, go to **Customize → Skills → + → Upload a skill** and choose the zip. Code execution and file creation must be on (Settings → Capabilities).
3. Get your export: **Settings → Privacy → Export data**. A download link arrives by email and expires after 24 hours.
4. In a new chat, attach the export zip and say **"make my Claude Wrapped"**. To try it without your data: **"make a Claude Wrapped demo"**. To skip every question, say **"make my Claude Wrapped from my own data. Request and download my export yourself."** (this needs a browser or computer access, as in Claude Desktop).

On Claude Desktop with browser and file access, step 3 can be skipped: Claude finds the zip in Downloads, or (when you ask it to) requests the export and downloads it from the email link.

### 2. Claude Code (plugin)

```
/plugin marketplace add aysannazarmohamady/claude-wrapped-cards
/plugin install year-rewind@rewind-plugins
```

Then run `/year-rewind:wrapped`. Add a year (`2026`), `demo`, `code` or `all`:

| Command | Data used |
|---|---|
| `/year-rewind:wrapped` | Your claude.ai export (found in `~/Downloads`; if there isn't one, Claude can request it for you) |
| `/year-rewind:wrapped code` | Your Claude Code sessions in `~/.claude/projects` |
| `/year-rewind:wrapped all` | Both together |
| `/year-rewind:wrapped demo` | Made-up data, no account access |

Requirements: Python 3.9+ and `pip install pillow`. The command itself gives Claude the permission to look in Downloads and request the export, so it won't keep asking.

**About Claude Code logs.** The claude.ai export doesn't include Claude Code. `import_claude_code.py` reads your local logs (prompts, replies, tool names and file extensions only; tool output is never read) and feeds them into the same pipeline. Claude Code deletes sessions after 30 days by default, so the recap may cover less than a year. Add `"cleanupPeriodDays": 365` to `~/.claude/settings.json` to keep more going forward. This path is tested on generated logs, not yet on a wide range of real ones, so please open an issue if something looks off.

### 3. Manual (any Claude Code setup)

Copy `plugins/year-rewind/skills/year-rewind` to `~/.claude/skills/year-rewind`.

## Test it yourself

1. **No Claude needed.** `bash tests/smoke.sh` builds a fake export, runs the whole pipeline and checks the image sizes, in normal and private mode. Open `tests/out/contact_sheet.jpg`.
2. **Claude Code.** From the repo root: `claude --plugin-dir ./plugins/year-rewind`, then `/year-rewind:wrapped demo`. You can also run `claude plugin validate .`.
3. **claude.ai.** Upload `dist/year-rewind.zip`, then say "make a Claude Wrapped demo".
4. **Real data.** Run `/year-rewind:wrapped` (or upload your export) and read the cards before posting them.

## Privacy

- The analysis runs where the skill runs (your machine in Claude Code, Anthropic's sandbox in chat). The scripts send nothing anywhere else.
- Claude reads a compact digest of your chat titles and first lines to write the fun parts, so that text is part of the conversation like anything else you share with Claude.
- Cards never show sensitive topics (health, relationships, money, legal, religion, politics, other people), and the "moment that mattered" card is skipped if the best candidate is a heavy one. Private mode also hides that card. Ask for the **private version** to hide chat titles and quotes before posting publicly.

## How it works

`analyze.py` (export → stats and digest) → Claude defines topics → `classify.py` (assigns every chat to a topic) → Claude writes `insights.json` → `render.py` (Pillow → PNGs). Standard library plus Pillow, Inter fonts bundled, no network access.

## Contributing

Ideas welcome: new cards, new personality types, themes. Please keep every number computed from the export and run `bash tests/smoke.sh` before opening a PR.

## License

MIT. The bundled Inter fonts are under the SIL Open Font License 1.1.

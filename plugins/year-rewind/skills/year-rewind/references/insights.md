# Insight catalog

Every card, what it shows, and where each number comes from.
**S** = computed by `analyze.py` / `classify.py` (exact, from the export).
**C** = written by Claude into `insights.json` (judgment, grounded in the digest).

| # | Card id | Shows | Source and method |
|---|---|---|---|
| 1 | `intro` | Year, total conversations and prompts | S: conversations with ≥1 of your messages dated in the year (in the user's time zone) |
| 2 | `time` | Hours with Claude, movie/workday equivalents, active days ring | S: all message timestamps sorted; gaps ≤30 min are summed, each new session adds 2 min; hours/2 = movies, hours/8 = workdays |
| 3 | `words` | Words you wrote vs. Claude wrote, ratio, novels' worth | S: word tokens; your code blocks are excluded so pasted code doesn't inflate; novel = 90,000 words |
| 4 | `quiz` | "What was your #1 topic?" with 3 options | S: top-3 topics shuffled; the next card reveals the answer. Needs ≥3 topics |
| 5 | `topics` | Top 5 topics with share bars + optional blurb | S: `classify.py`, share = % of your prompts (not chats), so a long deep dive counts more than a one-off question. C: topic names/keywords, `topic_blurb` |
| 6 | `eras` | Main topic of each month, optional era nicknames, "the constant" | S: top topic by prompts per month; constant = topic with ≥15% share in the most months. C: `era_names` |
| 7 | `repeat` | 5 chats with the most of your messages + longest-running chat | S: ranked by your message count; span = days between first and last message. C: `conversation_labels` (clean or anonymize titles) |
| 8 | `clock` | Radial 24-hour chart, clock type, peak hour, favorite weekday | S: hour histogram of your prompts. Night Owl ≥25% at 22–03 h; Early Bird ≥20% at 05–08 h; Nine-to-Fiver ≥60% at 09–17 h; Evening Thinker ≥35% at 18–21 h; else Around-the-Clock |
| 9 | `calendar` | Day-by-day heatmap, longest streak with dates, busiest day/month | S: consecutive dates with ≥1 prompt |
| 10 | `habits` | Up to 6 tiles: please, thank-yous, "actually", questions, sorries, lols, call-outs, "make it shorter", ALL CAPS; favorite one-word reply; signature phrase | S: regexes over your prompts with code stripped (see `PATTERNS` in analyze.py); signature phrase = most frequent 3-word phrase in prompts ≤120 words, de-duplicated |
| 11 | `making` | Code blocks, web searches, artifacts/files, uploads, top languages | S: ``` fences in Claude's replies, fence language tags, `tool_use` names, attachments. Shown only if there's enough activity |
| 12 | `moments` | First chat of the year, latest-night chat, most unexpected question, rabbit hole | S: timestamps + snippets. C: `first_chat`, `latest_night` (paraphrases), `weird_question`, `rabbit_hole` |
| 13 | `learned` | 3–4 "level ups" | C: `learned`, drawn from recurring learning/building topics in the digest |
| 14 | `persona` | Personality name, tagline, 3 evidence chips | S: 11 scored archetypes (below); top one names it, second adds an adjective when strong. C: may rename it, must keep it grounded, adds `evidence` |
| — | summary story (9:16) + summary square (1:1) | Headline, top topics, top chats (or numbers in private mode), hours, chats, streak, peak hour, personality | S + C: `headline` |

## Personality archetypes (score ≥ 1.0 means "clearly true")

| Key | Name | Adjective | Score = |
|---|---|---|---|
| night | The Night Owl | Nocturnal | share of prompts 22–03 h ÷ 0.30 |
| morning | The Early Bird | Sunrise | share 05–08 h ÷ 0.25 |
| marathon | The Marathoner | Relentless | prompts per chat ÷ 12 |
| sniper | The Sniper | Laser-Focused | one-message chats share ÷ 0.6 (×0.6 if median prompt ≥25 words) |
| novelist | The Novelist | Long-Form | median prompt words ÷ 60 |
| builder | The Builder | Hands-On | share of chats with code ÷ 0.4 |
| perfection | The Perfectionist | Detail-Obsessed | (retry + shorter + actually + call-outs) per 100 prompts ÷ 8 |
| diplomat | The Diplomat | Polite | (please + thanks) per 100 prompts ÷ 25 |
| weekend | The Weekend Warrior | Weekend | weekend share ÷ 0.40 |
| streak | The Daily Regular | Unstoppable | longest streak ÷ 30 days |
| curious | The Question Machine | Curious | share of prompts with "?" ÷ 0.65 |

If no score reaches 0.8 the result is **The Explorer**. Example composite: diplomat 2.2 + night 1.3 → "The Nocturnal Diplomat".

## Ideas considered and left out

- Comparisons with other users ("top 1% of …"): there is no population data, so any percentile would be invented.
- A "chat age" score: no honest basis in the data.
- Emoji stats: the bundled font cannot draw emoji.
- Language mix: removed on request; cards are English-only.

## Claude Code logs

`scripts/import_claude_code.py` turns `~/.claude/projects/**/*.jsonl` into the claude.ai export shape. One session = one conversation, titled `<project folder> · <first prompt>`. Skipped: sub-agent lines, tool results, slash-command wrapper lines, system reminders; duplicates (resumed sessions) are removed by line uuid, and assistant messages split over several lines are merged by message id. Tool names map to the analyzer's vocabulary (Bash→bash, Edit/Write→file edits, WebSearch/WebFetch→web). Each edit of a file with a known extension counts as one code block in that language. Coverage is limited by `cleanupPeriodDays` (default 30).

## Emotional moment

`analyze.py` scans your prompts for strong feeling words (proud, relieved, grateful, "I did it", "thank you so much" and similar) and writes the best ten to `emotional_candidates.txt`. This file is deliberately not in `stats.json` or `digest.txt`. Claude picks one warm moment, paraphrases it into `insights.json → emotional_moment` and the `emotional` card shows it between "moments" and "learned". No data means no card; private mode hides it.

## Prompting habits, song, movie

`stats.json → mistakes`: up to three habits, each with a count and a fix, picked by how far above a rough normal level they are. Detectors: chats opened with 5 words or fewer; chats of 40+ messages; prompts with 3+ questions; long pastes with no ask; chats with 3+ "still wrong" corrections. Habits under 0.3x of normal are dropped, so some people see fewer than three. `song` and `movie` come from `insights.json` (Claude's picks, in its own words).

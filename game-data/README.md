# Civ4-GPT match archive

[Dataset specification / 数据集规范](SPEC.md) · [English project guide](../README.md) · [中文项目介绍](../README.zh-CN.md) · [Submit a game / 贡献对局](../CONTRIBUTING.md)

**One folder represents one world.** Repeated loads of that world stay together. The date is the last local day of play. The first three cases were recorded during development on Windows with Beyond the Sword 3.19, Noble difficulty, Quick speed and a 36 × 22 map. Each includes an English and Chinese match report.

| Case | Reports | Seats H / GPT / stock | Official result | Recorded turns | Native saves |
| --- | --- | --- | --- | --- | --- |
| Egypt · 19 Dec | [English](2026-12-19-egypt/) · [中文](2026-12-19-egypt/README.zh-CN.md) | 1 / 4 / 2 | America, Space Race, T119 | 0–235 | 34 across 31 turns |
| Holy Rome · 19–20 Dec | [English](2026-12-20-holy-rome/) · [中文](2026-12-20-holy-rome/README.zh-CN.md) | 1 / 6 / 0 | Holy Rome, Conquest, T379 | 264–379 | 25 across 24 turns |
| China · 25 Dec | [English](2026-12-25-china/) · [中文](2026-12-25-china/README.zh-CN.md) | 1 / 8 / 0 | China, Conquest, T315 | 264–315 | 53 across 52 turns |

All three games were played and contributed by **Yahuis** ([@rucdatascience](https://github.com/rucdatascience)). In Egypt the human controlled seat 1. In Holy Rome and China the human controlled seat 0.

### Player attribution

| Manifest field | Meaning |
| --- | --- |
| `players[].player` | Game seat in this match. Use this key to join events and scores. |
| `players[].name` and `leader` | Historical name and leader as recorded. The first game uses the leader's name where the next two use the player's nickname. |
| `players[].player_handle` | Public game nickname supplied by the human player. |
| `players[].github_login` | Public GitHub handle of that player when explicitly confirmed. |
| `submitted_by_github` | Public GitHub handle of the person who contributed the files. This may be a different person. |

Use public handles without the leading `@` in JSON. During drafting, leave unconfirmed credits absent. For publication, identify the contributor and give the approved nickname or its availability status under the [specification](SPEC.md). Preserve the source names and never infer a player's identity from a computer profile, commit, or uploader alone.

## Inspect a turn

Run from the repository root with Node.js 24+. The browser report is a self-contained local HTML file with no model calls. It contains the conversations, so treat it as a copy of the dataset.

```powershell
node scripts/explore.mjs game-data/2026-12-19-egypt
node scripts/explore.mjs game-data/2026-12-20-holy-rome
node scripts/explore.mjs game-data/2026-12-25-china
node scripts/archive.mjs check game-data/2026-12-20-holy-rome
python scripts/read_replay.py game-data/2026-12-19-egypt
python scripts/read_replay.py game-data/2026-12-25-china
```

**GPT ↔ GPT** shows private exchanges between model-controlled seats. **Send issues** includes failed, deferred and unconfirmed attempts when a controller trace is available. Compare the recipient's recorded copy with the tool receipt. A successful write to the sender's failure log does not establish delivery. An absent receipt alone does not establish failure. Earlier games may have only the surviving inbox copies. These tabs reveal information a human player would not ordinarily have during a match.

The optional Python 3 checker compares each derived replay event and metric to the original replay and a matched late save. It supports the BtS v4 files in these three cases. The official replay alone stops at victory. The Egypt save adds 1,207 more messages, starting **on the victory turn itself**.

**To reopen an exact saved position**, choose a file from `checkpoints.json`, copy it under a new name into the game's single-player save folder, load the matching CIVAI mod and open the copy in Single Player → Load Game. Use a separate local match for experiments. Do not overwrite a campaign or mix another world's controller memory into it. Gameplay after load can diverge. A saved victory may open on the results screen. WorldBuilder exports are scenario snapshots with fewer details.

For your first comparison, inspect the [Holy Rome checkpoints](2026-12-20-holy-rome/checkpoints.json) at turn 378. The automatic save is before the final agreements, the manual save is after them, and the turn 379 save records the result. The names in the archive use the internal game turn. Original filenames sometimes retained a year from a much earlier save.

## Historical format · schema 1

UTF-8 JSON stores metadata. Each `.ndjson` line is one independent JSON object. All data files are local to the match folder. Turn numbers are inclusive and use the game counter. Coordinates start in the southwest, with positive y pointing north.

| File | Unit and interpretation |
| --- | --- |
| `manifest.json`, `settings.json` | Roster, active human, era, game options, victory, recorded span, selected defaults and observed counts. Replay player 7 maps to barbarian slot 18 here. Slot −1 is neutral or unspecified. |
| `official.CivBeyondSwordReplay`, `replay.ndjson` | Ordered engine messages keyed by `seq`, including ownership changes, city foundations and major events. `player` can mean the new owner or an associated seat. `controller` describes that seat. Some messages describe engine outcomes. `source=save_extension` identifies additions after the original message prefix. |
| `scores.ndjson` | One seat per turn, including barbarians. Score, economy, industry and agriculture come from native histories checked against the official replay. Power, culture and espionage come from the save. `defaulted` lists missing values where the engine convention is zero. Treat them separately from measured zeros. |
| `observations.ndjson` | One GPT seat's observation keyed by `(observer, seq)`. `segment` follows the engine-control boundary. `data` preserves game payloads. `participants` maps recognized labels to slots. The legacy `player_turn_begins` marker stored turn + 1. Only its `turn` is normalized, with `raw_turn` and historical year retained. |
| `chat.ndjson` | A copy in an observer's mailbox, keyed by `(observer, seq)` within this file. `player` is the speaker, `recipient` a slot or `all`. Original labels remain in `from` and `to`. The old internal label `claude` refers to the observer's GPT seat. Displays and recipients can duplicate the same message. |
| `usage.ndjson` | Available metering rows with UTC timestamps and token counts. Metering starts on turn 209 in Egypt and 265 in Holy Rome. No missing interval should be counted as zero usage. |
| `last-known.json` | Per-seat snapshots of available offers, proposals, queues, claims, summaries and gates. These can become stale after elimination. They do not form a turn-by-turn history. |
| `harness/` | Versioned project prompts, conditioning rules, session wrappers and structured order and diplomacy schemas. Local segment times and controller backups support the reconstruction. Default models are configuration evidence only. Exact dynamic requests, complete responses and rejected actions were not retained in these two games. |
| `checkpoints/`, `checkpoints.json`, `worldbuilder/` | Original saves, internal turn, game state, native winner IDs, byte counts and SHA-256. The automatic save and a later manual save can differ on the same turn. WorldBuilder snapshots cover selected loads. |
| `SHA256SUMS` | File digests, relative to this directory. Regenerate after approved edits and verify against a clean checkout. |

The two historical games contain **4,973 global event rows, 2,816 seat-turn metrics, 14,124 observer records, 528 message copies and 1,085 metered requests**. No global deduplication is implied. Local clock strings may cross midnight. Preserve original sequence within each stream and use corroborating records to order events across streams.

## New recordings · schema 1

By default, the new recorder writes to the match directory on the player's machine. `CIVAI_RESEARCH=0` in the launch environment disables the extra recorder and checkpoint watcher. Normal game and controller files still exist. The recordings can grow quickly on large maps. Nothing is uploaded automatically.

| Local source → reviewed export | How to use it |
| --- | --- |
| `bridge/research/engine.jsonl` → `engine.ndjson` | Identify branches by `world_revision` and order rows by `seq`. `time_ms` uses Unix milliseconds. Look up seats in each `roster`, columns and enum names in `catalog`. Snapshots include cities, units, teams and deals. `event` rows carry native callback names. |
| `research/gpt.jsonl` → `gpt.ndjson` | Order by `(run_id, seq)`. Join requests and responses within `job_id` using `request_id`. The harness row supplies game policies and schemas. Session inputs can be deltas. Track resets, provider, model, effort, visible results, retries, timeouts and available usage. A returned order, a dispatched request, a confirmed result and an observed game change are different facts. |
| `research/checkpoints.jsonl` and `research/checkpoints/` | New or changed stable CIVAI autosaves are copied during play. The watcher does not change save frequency or capture manual saves. The optional export includes validated files and an index. A save missed between scans cannot be inferred. |
| `bridge/pN/{chat,events}.jsonl` and usage | Optional observer records export to `pN-chat.ndjson`, `pN-events.ndjson` and `usage.ndjson`. Seat N is the observer. |
| `bridge/human-notices-N.jsonl` | Optional `human-notices-N.ndjson` for human seat N. Contains native messages available to the player and explicit notices from the mod, including negotiation terms. An empty timestamp means the original time is unknown. |
| `bridge/failed-say.jsonl` | Optional `failed-say.ndjson` contains unsuccessful GPT sends. A receipt for logging an attempt is not delivery to the recipient. Review private and unsent content before sharing. |

Newer recordings include `turn_budget` (time limits in milliseconds and the current concurrency limit), `turn_outcome` (acknowledged orders, whether the controller ran out of time and whether it retried) and, when a timed-out thread can be checked, `session_recovery` (retained or discarded). These rows are optional in older traces. A controller job can end successfully after a timeout with no new orders. Check tool arguments and results before counting an inspection as an action. A retained thread does not guarantee a cache hit.

Use `mailbox_id` to join a dispatched tool request to synchronous engine activity when present. For each branch, apply `map_chunk` rows by plot index `y × width + x`. Accept a scan after `map_end`. A pass can span several turns. Use the sample times and report incomplete passes. With a reviewed live export, run `node scripts/archive.mjs scene FOLDER TURN [WORLD_REVISION]` to inspect the most recent recorded snapshot, tiles and events. The offline viewer also works with a live recording that includes the replay, scores, observations and chat projections above.

The [China archive](2026-12-25-china/) includes both formats. `victory` retains the engine callback and `native_victory` records the corresponding native replay result. The compact [diplomacy index](2026-12-25-china/diplomacy.ndjson) lists each live job, its input, generated reply, delivery status and original sequence references. Times there are UTC+8. The `key-engine` and `key-gpt` excerpts preserve the original rows and sequence IDs. Do not add these copies to the raw counts. Compare [T314 before and after three surrenders](2026-12-25-china/checkpoints.json) to study how quickly a coalition can unravel.

## What counts as an action?

- `human`, `gpt` and `native_ai` identify control of a civilization. `barbarian`, `engine`, `controller` and `unknown` describe independent game entities, resolved events, orchestration and missing attribution. An automated worker still belongs to its seat. A combat winner may have been defending.
- Cross-check private offers against accepted terms, transfers, wars and subsequent state. The research observer can see the entire map. Keep it separate from each model's information set to avoid leaking future or hidden information into evaluations.
- Plain-language promises, model outputs and save files cannot recover private reasoning. There is no complete record of raw clicks, every internal AI calculation, every intermediate unit position or the random outcomes of a hypothetical replay.
- These three selected matches use changing policies, different eras and different opponents. Results support case analysis. Comparing model quality requires repeated trials with controlled starting states and documented model settings.

## Sharing and citation

The player authorized publication of the game dialogue, in-game names and native saves here. Account credentials, provider account data and machine diagnostics are excluded. Review every new submission separately. See [contribution instructions](../CONTRIBUTING.md) and the [archive skill](../.agents/skills/archive-civ4-match/SKILL.md).

Cite **Civ4-GPT, match ID, repository commit, file and evidence ID**. Include the observer, branch or run when relevant. For example, `2026-12-20-holy-rome / replay.ndjson / seq 2158` identifies the conquest result. Record the commit so later corrections are traceable.

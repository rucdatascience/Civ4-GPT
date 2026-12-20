# Contribute one game

**What would you like other researchers to see?** A leader paying a former enemy for protection, an alliance surviving a costly war, or a campaign lost in the opening turns all make useful case studies. We welcome short games, failures and mixed human, GPT and built-in AI lineups. Explain why you selected this game. Share only games you have permission to publish.

[Dataset specification / 数据集规范](game-data/SPEC.md) · [Dataset and field guide](game-data/) · [Archive skill for Codex](.agents/skills/archive-civ4-match/SKILL.md) · [中文说明](#zh)

## 1. Prepare a private draft

Use Node.js 24+ from a checkout of the project. Finish the session and choose a single match. The Steam game installation is unnecessary for an export. Keep your working copy outside Git.

```powershell
$root = Join-Path $env:LOCALAPPDATA 'Civ4-GPT\matches'
Get-ChildItem $root -Directory
$match = Join-Path $root 'match-REPLACE-WITH-YOUR-MATCH'
$draft = Join-Path $HOME 'Documents\civ4-review\2026-12-20-islands'
node scripts/archive.mjs export "$match" "$draft"
```

Set the date to the last day played and choose a short, unique label. Some earlier installations store matches in `CIVAI\matches` under the same local application data directory. The exporter expects the new engine and controller traces. It refuses to merge into an existing folder. For old games, follow the historical section of the [skill](.agents/skills/archive-civ4-match/SKILL.md) instead.

Native autosaves are optional. To include them in a draft, add `--include-saves` to the export command. Saves and replays may contain names and chat. Keep them private if you cannot inspect them or obtain consent. No command here uploads your files.

## 2. Review the draft

- Inspect every file, including prompts, diplomacy, messages, leader and city names, server or account identifiers and native saves. Search for copied secrets and personal paths. The automated check detects some obvious patterns, and cannot certify privacy or consent.
- Remove account and personal information. Keep edits consistent across repeated observations and copied model context. Document omissions and pseudonyms. Never share login caches, API keys, request headers, screenshots of accounts, private reasoning, crash dumps, installation folders or binaries from the game.
- Credit the player and uploader separately. For a single human submitting their own game, add `--player-handle "IslandFox" --player-github example-player --submitted-by example-player` to the export command, replacing all sample names. A local draft may omit credits. Publication requires the contributor and each approved player nickname or an explicit availability status per the [specification](game-data/SPEC.md). Only include public handles the participant has agreed to share. For a proxy upload, set `--submitted-by` to the actual contributor. Leave unconfirmed identities blank.
- Complete `manifest.json`. Give the game a title, identify actual controller types, describe applicable versions, branch boundaries, gaps, exclusions and sharing permission. Preserve original evidence IDs. Mark mixed or unconfirmed roles explicitly.
- Replace the generated `README.md` with a match report. Explain who played, the official outcome, any extended play and why the diplomatic choices matter. Cite events by turn and stable ID. Include a testable question and limits. A second language is welcome.

## 3. Check integrity and submit

```powershell
node scripts/archive.mjs seal "$draft"
node scripts/archive.mjs check "$draft"
```

Fork the project and create a branch. Copy the reviewed folder under `game-data/` and add a row to the [match index](game-data/README.md). Stage this folder and the index only. Git ignores native saves and replays by default. If explicitly approved, add only the exact reviewed paths with `git add -f -- <path>`. Run `node --test scripts/dataset.test.mjs` from a clean checkout of the contribution. Keep generated HTML reports local. [Open a pull request](https://github.com/rucdatascience/Civ4-GPT/compare) and state the version, source, coverage, rights to share, changes made for privacy and verification results. Never place unreviewed material in a public fork or issue.

<a id="zh"></a>
## 中文投稿说明

欢迎投稿胜局、败局、短局和混合对手局。可以让 Codex 使用项目里的 [archive-civ4-match 技能](.agents/skills/archive-civ4-match/SKILL.md)，先在仓库外整理一局。新版使用上面的 `export` 命令，默认不复制原生存档。要加入存档，在首次导出时增加 `--include-saves`，导出后单独检查。

对照[公开署名规范](game-data/SPEC.md#zh)填写。游戏昵称、真人玩家的公开 GitHub 用户名和上传者的 GitHub 用户名分别用 `--player-handle`、`--player-github`、`--submitted-by` 指定。只写本人同意公开的名称，代传时请区分玩家与投稿者。

按最后游玩日期和简短名称建立目录。逐项检查账号信息、聊天、真实姓名、提示词、路径和原生文件，确认有权公开。补齐清单和 Markdown 战报，写明控制者、关键事件编号、胜负、缺失和脱敏情况。运行 `seal` 和 `check` 后，把审核过的目录加入 `game-data/`，更新索引，通过 Pull Request 投稿。请勿上传原始工作目录。

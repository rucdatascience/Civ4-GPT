# Civ4-GPT dataset specification · v1

[中文规范](#zh) · [Field dictionary and examples](README.md) · [Submission guide](../CONTRIBUTING.md)

A publication is one reviewed folder for one game world. A reload creates a new branch in that folder. The folder ID is `YYYY-MM-DD-short-name` using the last observed local play date. Keep private drafts outside Git.

## Credits

Every public submission identifies the human seat and the GitHub contributor separately. The following excerpt comes from the Egypt game.

```json
{
  "submitted_by_github": "rucdatascience",
  "players": [
    {
      "player": 1,
      "actor": "human",
      "player_handle": "Yahuis",
      "github_login": "rucdatascience",
      "leader": "Hatshepsut",
      "civ": "Egypt"
    }
  ]
}
```

- `submitted_by_github` is required for publication and identifies the GitHub user contributing the match. Write the public login without `@`. Link their public GitHub profile in every language of the match report.
- Give each human's approved in-game name in `player_handle` and repeat it in each report. If unavailable, omit it and record `handle_status` as `withheld` or `unknown`. Check for other copies of names in chats, saves and prompts before withholding a name.
- Include `github_login` only if the player identifies that public profile as their own and agrees to credit. Link it in each report. A proxy submission may have two different profiles. Never infer a match from a login, author email or shared nickname.
- Preserve `player` as the seat key. Keep leader, civilization and recorded names distinct. No personal credits on GPT, native AI or barbarian seats. Keep credentials, private account identifiers and machine paths out of all files.

## Evidence and validation

| File | Publication requirement |
| --- | --- |
| `README.md` | Written match report with credits, setup, participants, decisive choices, evidence IDs, outcome, uncertainty and coverage. Use `README.zh-CN.md` for a Chinese translation. |
| `manifest.json` | `schema_version: 1`, folder `id`, `title`, `source`, credits, `players`, `first_turn`, `last_turn`, `totals`, `victory` or null, `prompt_evidence` and a reviewed `sharing` statement. |
| `checkpoints.json` | Index of approved native saves with turn, relative path, byte count and SHA-256. Use an empty array if none are shared. |
| Historical evidence | Preserve official replay, settings, scores, observer copies, chat, usage and harness templates. Report gaps. Cite `replay.seq` and `(observer, seq)`. |
| Live evidence | `engine.ndjson` orders events by `(world_revision, seq)`. `gpt.ndjson` orders controller records by `(run_id, seq)`. Keep branch boundaries, errors and partial map scans explicit. Do not invent missing actions. |
| Optional game history | `human-notices-N.ndjson` belongs to human seat N. `failed-say.ndjson` contains failed attempts. Preserve repeated entries and `rewind_to` markers. For an active timeline, each marker supersedes earlier entries in its stream at and after that turn. Keep the originals for branch analysis. Review names and message text before sharing. |
| `SHA256SUMS` | Cover all other files in the match after review. Regenerate whenever a report, credit or record changes. |

Export flags map to `player_handle`, `github_login` and `submitted_by_github` respectively. Use actual names with permission. For more than one human, assign player credits to the correct seats in the draft manually.

```powershell
node scripts/archive.mjs export "$match" "$draft" --player-handle IslandFox --player-github island-player --submitted-by island-archivist
# Complete the narrative and privacy review first.
node scripts/archive.mjs seal "$draft"
node scripts/archive.mjs check "$draft"
# After copying the reviewed match to game-data/
node --test scripts/dataset.test.mjs
```

Draft checks cover structure and integrity. The dataset tests also check publication credits, narrative, counts and evidence. Neither step establishes consent or verifies that a third party owns a handle. Review consent and provenance separately before sending a pull request.

<a id="zh"></a>
## 中文规范

每局放在独立的 `game-data/YYYY-MM-DD-short-name/` 目录，日期取最后游玩日。重载同一个世界保留在同一目录，用分支编号区分。草稿放在仓库外。

1. **游戏账号与上传者分别登记。** `players[].player_handle` 写真人同意公开的游戏昵称，`submitted_by_github` 写上传数据的 GitHub 用户名，不带 `@`。每份战报写明游戏昵称，并链接上传者的公开主页。若昵称未获授权或无法核实，省略该值并用 `handle_status` 标记 `withheld` 或 `unknown`，同步检查存档和聊天中的姓名。
2. **代传须区分身份。** 真人另行确认自己的公开 GitHub 账号后，可在相应席位写 `github_login` 并在战报中链接。上传者可以是另一人。上方示例中，玩家 Yahuis 本人通过 @rucdatascience 投稿。原始领袖、文明和席位编号照实保留。GPT、原版 AI 和野蛮人不填写个人署名。
3. **每局必须有 Markdown 战报。** 默认英文 `README.md`，中文版用 `README.zh-CN.md`。交代时间、开局、参与者、关键决策、官方胜负、继续游戏和缺失信息。每个重要结论标注回合和可追溯的事件编号，区分承诺、指令、执行和结果。
4. **保留证据边界。** 历史局说明哪些提示词来自代码模板。新录制对局按分支和控制器运行编号保留顺序、失败及重试。区分真人、GPT、原版 AI 和游戏引擎事件。记录看不到的动作留空。原生存档逐一核对世界、回合与权限。
5. **发布前核验。** 排除登录凭据、非公开账号信息与本机路径。核对私聊和存档的共享许可。按上方命令封存、校验、复制到数据集，再运行全库测试。修改任何署名、战报或数据后都要重新生成校验清单。

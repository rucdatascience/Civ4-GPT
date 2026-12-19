<p align="right"><a href="README.md">简体中文</a> · <strong>English</strong></p>

<p align="center">
  <img src="docs/banner-en.svg" alt="Civ4 × GPT · GPT opponents for Beyond the Sword" width="100%">
</p>

<p align="center">
  <strong>Windows · Beyond the Sword 3.19 · Single player · Mix GPT and stock AI leaders</strong><br>
  <a href="#install">Install with GPT</a> · <a href="#talk">Talk to leaders</a> · <a href="#story">What changes</a> · <a href="#speed">Speed and memory</a> · <a href="#usage">Tokens per hour</a> · <a href="#manual">Manual setup</a>
</p>

# You sold Caesar a technology. Ten turns later, it hit your city walls.

> **You**　“Want to build catapults? That’ll be 250 gold.”<br>
> **Caesar**　“180. Any more and I’ll research it myself.”<br>
> **You**　“Deal. Who are you planning to attack?”<br>
> **Caesar**　“That information costs extra.”

Your border scout delivers the answer for free. Six Roman catapults are heading your way.

**Civ4-GPT lets you talk to rival leaders in natural language, negotiate prices and propose alliances inside Civilization IV: Beyond the Sword.** The same Caesar who just haggled over the price now has to decide which cities will build troops, where to send them and whether to declare war on you.

This fictional opening illustrates the possibilities. Hand Rome to GPT and leave the other rivals on stock AI, or let several GPT leaders pursue their own plans.

<p align="center">
  <strong><a href="#install">Install with GPT</a></strong> · <a href="https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip">Download ZIP</a> · <a href="#usage">How many tokens per hour?</a>
</p>

<a id="talk"></a>
## Talk to a leader in your own words

**Press `Ctrl + Shift + C` to talk to GPT civilizations you’ve met.** Ask why troops are gathering at your border, propose a joint attack or bring up a promise the other leader made. Each leader responds in natural language based on its own view of the map, its interests and your recent conversation. You can ask a follow-up that never appeared on a diplomacy menu.

| What you want to do | How to do it |
| --- | --- |
| Address everyone | Press **Ctrl + Shift + C** and type your message. All GPT leaders you’ve met can receive it. |
| Speak to Caesar alone | Open diplomacy with Rome and select **Chat / negotiate**, or start your chat message with `@Caesar`. If names overlap, use the diplomacy screen. |
| Ask a follow-up or change the price | Click **Negotiate further** after a reply and suggest a different deal. |
| Sign a deal | Review both sides of the offer and click **Confirm deal**. The game rechecks whether the trade is legal. |

**Try sending Caesar this.** Give him a way to get the technology without a fight, then see what he offers.

```text
@Caesar Why are your troops on my border? Pull them back and I'll lower the price of Construction. What would you offer?
```

Messages trigger model requests, so replies can take a moment. A promise to move troops depends on the leader keeping its word. Only terms supported by the game can become binding trades. English input is recommended because some versions of Civ IV have limited font support.

<a id="story"></a>
## Same deal, different opponent

Stock Caesar can trade, build catapults and lay siege to your cities. With GPT in charge, you can ask why he stopped at 180 gold, then change the terms to see what he really wants.

| Your move | Stock Civilization IV | What a GPT-controlled Rome might do |
| --- | --- | --- |
| Put `Construction` on the table | Built-in rules value the technology and determine trade options. | Caesar weighs his treasury against the turns left to research it, names a price and fields your follow-up questions. |
| Point out a bigger threat to the north | The diplomacy menu offers the formal agreements available to you. | Caesar can discuss the threat, then weigh the intelligence he can see before deciding whether to cooperate. A promise may fall through. |
| Pull troops out of a border city while Rome mobilizes | Military AI routines assess the odds and pick targets. | If Roman scouts spot the opening, the leader who negotiated with you can change production and redirect the army. |

**Your call.** Take the gold now, or hold out until reinforcements arrive? Reload a save from before the trade and try a different price. The controller reconstructs each leader’s history at the save point and discards the abandoned timeline.

Formal trades still require validation and confirmation in the game. A leader can misjudge a situation, break a promise or issue an invalid order. The outcome depends on the map and the decisions made in play.

<a id="install"></a>
## Recommended setup | Ask GPT to install it

Start with a **Windows 10 or 11 x64** PC and a legitimate copy of **Civilization IV: Beyond the Sword 3.19**. Paste the following into an assistant with access to your local files and shell, such as the Codex desktop app. A chat with no access to your computer can only guide you through the steps.

```text
Please install https://github.com/rucdatascience/Civ4-GPT on my Windows PC.
Download the repository. Read .agents/skills/install-civ4-gpt/SKILL.md and
docs/SOURCES.md first. The instructions are in Chinese. Follow them and report in English.
Check my Beyond the Sword installation, Node.js and Codex sign-in.
Preserve my base game, existing mods, saved games and match history.
Let me handle sign-in. Install and verify the mod, then show me the Start menu entry.
Do not start a game that uses my model quota.
```

[Installer skill](.agents/skills/install-civ4-gpt/SKILL.md) · [Download ZIP](https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip) · [Pinned build dependencies](scripts/sources.json)

### Where to get the game

| What you own | Recommended download |
| --- | --- |
| New to Civ IV | [Steam Complete Edition](https://store.steampowered.com/sub/4323/) includes the base game and Beyond the Sword. The Windows version was tested on Steam. |
| Base game on Steam | Check the [Beyond the Sword expansion](https://store.steampowered.com/app/8800/). Launch it once after installing. |
| Prefer GOG | [GOG Complete Edition](https://www.gog.com/en/game/sid_meiers_civilization_iv_the_complete_edition) includes the expansion. This Windows installer has yet to be tested on the GOG build. |

You supply the game. This project targets **single-player Beyond the Sword**. Next War, multiplayer and other mods that replace the game core DLL are outside the tested setup.

## Who makes the decisions?

| Area | Stock AI | A GPT-controlled leader |
| --- | --- | --- |
| Setup | The game runs computer opponents. | Pick `GPT` or `Civilization IV AI` for each rival. |
| Economy and war | Built-in AI routines select actions. | The patched engine hands over those decisions. GPT returns structured orders for research, production and units. |
| Diplomacy | Built-in rules evaluate offers. | A leader considers its military position, terms and shared history, and can propose a different deal. |
| Strategy | The game follows its built-in victory objectives. | Official results stand. Leaders keep pursuing dominance in extended play. If your civilization is eliminated, turns and new GPT requests stop. |
| Turn time | Computation runs locally. | Inference uses your internet connection and account quota. Large wars can take longer. |

**What can a leader see?** The bridge prepares a JSON briefing using that civilization's explored map and current visibility. The model receives relevant history, available actions and diplomatic messages. No screenshots are sent. The game handles fog of war, legality checks, pathfinding and combat resolution. A model can still misread the situation or propose an invalid move.

```text
Civilization  →  Visible state  →  Local JSON mailbox  →  Private Codex thread
Game engine   ←  Seat & turn    ←  Structured orders   ←  Research, moves, deals
```

<a id="speed"></a>
## Faster turns and shorter prompts

A leader should remember the terms of a treaty. It rarely needs to reread two hundred turns of scouting reports to do that.

| Mechanism | How it works | What it saves |
| --- | --- | --- |
| Parallel decisions | When several leaders can act at once, their requests run concurrently. Diplomacy and orders for the same leader remain sequential. | Less waiting between leaders. Concurrency alone does not reduce token counts. |
| Private threads | Each civilization reuses its own conversation. Follow-ups within a turn send newly available order results. | Less repeated data and more opportunities for prompt caching. |
| Local history summaries | Keep selected facts by turn for the last **50 turns**. Older events become counts and dated milestones. Refresh at a turn boundary after **10 turns** or when the previous context reaches **40,000 tokens**. | Bounds the size of long campaigns. Summaries run locally without a separate model call. |
| Compact briefings and batch orders | Over 12 units share a single list of field names. One response can cover several cities, units and a research decision. | Fewer repeated labels and fewer round trips. |
| Adaptive reasoning | Use lighter reasoning for quiet turns. Wars, changes of city ownership, critical research and negotiations can warrant more effort, subject to model support. | Reserve more inference for consequential choices. |
| Scout routes | A leader can plan a short route ahead. The controller rechecks positions, visibility and threats before following it locally. | Some uneventful turns can skip inference entirely. |

The controller budgets about **60 seconds per GPT leader per ordinary turn**. It checks the world, turn and leader again after a timeout to prevent late orders from crossing into a reloaded game. Networking, retries and diplomacy can add time. Reloading with the matching campaign directory restores historical summaries. A fresh server session may start with a cold cache.

<a id="usage"></a>
## How many tokens per hour?

**A small trial might use hundreds of thousands of tokens an hour. A war with several GPT leaders could use millions.** The scenarios below are hypothetical. They illustrate how your pace and the amount of information in each decision affect total usage across all GPT opponents.

**Tokens per hour ≈ GPT opponents × turns per hour × requests per opponent per turn × tokens per request**

| Example | GPT rivals | Turns/hour | Requests per rival per turn | Input + output per request | Total/hour |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small-map trial | 1 | 30 | 1 | 6,000 | **180,000** |
| Three expanding empires | 3 | 30 | 2 | 18,000 | **3.24 million** |
| Late-game war on several fronts | 3 | 25 | 2 | 35,000 | **5.25 million** |

Input counts include cached tokens. Output counts include reasoning tokens. A cache hit rate cannot be converted directly into a discount, subscription quota or speedup. **Start with one GPT rival**, then measure your own games using the commands below.

<details>
<summary><b>Measure your own games</b></summary>

Open PowerShell at the project root. When the standard private-session provider reports full counters, these commands summarize the latest match locally.

```powershell
node .\scripts\usage.mjs
node .\scripts\usage.mjs --from 20 --to 40
```

The script reads `token-usage.jsonl` and uses elapsed time between the first and last complete records. Incomplete records are skipped. Breaks, reloads, overnight pauses and very short samples can skew the estimate. Use `--file` to select another local usage log. Keep raw logs private.

</details>

<a id="manual"></a>
## Manual installation and first game

1. **Prepare the game.** Launch Beyond the Sword 3.19 once, then exit. The Steam edition with an English interface is recommended. Close any older CIVAI launchers.
2. **Prepare GPT.** Install [Node.js 24 LTS or newer](https://nodejs.org/en/download) and a current [Codex CLI](https://github.com/openai/codex). In PowerShell, run the following and sign in with your own ChatGPT account. You need available Codex usage. The default launcher needs no API key. If already signed in, check the status.

   ```powershell
   npm.cmd install -g @openai/codex
   codex.cmd login
   codex.cmd login status
   ```

3. **Review and install.** [Download the ZIP](https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip), extract it fully, then double-click `Install.cmd`. If prompted, choose `Civ4BeyondSword.exe`. The installer downloads about 30 MB of [pinned dependencies](scripts/sources.json), checks SHA-256 hashes and runs an older, community-archived Microsoft compiler and linker locally. Review the [build sources](docs/SOURCES.md) and proceed only if you trust them. Wait for `Installed and verified`. The base game's DLL stays in place.
4. **Start a game.** Open **Civ4-GPT** in the Start menu or double-click `Play.cmd`. Pick **1 · New GPT game**, then **Single Player → Custom Game**. Once the map opens, choose **GPT** or **Civilization IV AI** for each opponent. Keep the launcher console open.
5. **Talk to a leader.** Once you’ve made contact, press **Ctrl + Shift + C** or use **Chat / negotiate** in diplomacy. [Try a conversation](#talk).
6. **Continue a game.** Save and exit normally. Next time, choose **2 · Resume latest GPT game → Single Player → Load Game**, then load a save from that world. Use option 1 for a different world. Keep the corresponding match folder alongside your save backups to retain campaign memory.

<details>
<summary><b>Select a model, request Fast mode or resume an older world</b></summary>

The public launcher defaults to the recommended GPT model in your Codex catalog at standard speed. Check `/model` in Codex for available IDs. The settings below apply to the current PowerShell session and the programs it starts. Confirm that your account supports Fast mode and review its usage terms before enabling it.

```powershell
$env:CIVAI_CHATGPT_MODEL = Read-Host 'Available GPT model ID'
$env:CIVAI_FAST = '1'
.\Play.cmd
```

Skip the first line to request Fast with the default model. Open a fresh terminal to restore defaults. If automatic CLI discovery fails, set `CIVAI_CODEX_EXE` to the absolute path to the native `codex.exe`.

To resume an older campaign, find its match directory name and launch it explicitly. Load the corresponding save in the game.

```powershell
Get-ChildItem "$env:LOCALAPPDATA\Civ4-GPT\matches" -Directory
$matchId = Read-Host 'Match directory name'
node "$env:LOCALAPPDATA\Civ4-GPT\app\scripts\play.mjs" resume "$matchId"
```

</details>

<details>
<summary><b>Troubleshooting, upgrading and uninstalling</b></summary>

Run these commands from the extracted project folder. An existing CIVAI directory will stop a fresh installation. Preserve older mods and match folders before migrating. If the installer cannot find your game, add `--game-exe "FULL_PATH_TO_Civ4BeyondSword.exe"` to the install or preflight command.

```powershell
# Preflight for a new installation
node .\scripts\install.mjs --check
# Check an existing installation and sign-in
node .\scripts\install.mjs --verify
# Only when removing or upgrading, after closing the game
node .\scripts\install.mjs --uninstall
```

Uninstalling moves the managed mod and launcher to backup locations. Saves, campaign folders and the download cache are kept. Save both backup paths before installing an update. If a download fails verification, stop and review the pinned source. Do not bypass hash or TLS checks. Compiler diagnostics are in the printed build directory under `out\logs`.

If opponents stop responding, confirm you finished selecting all leaders, the console is open, your account has quota and you are still alive. Try the default model and speed in a fresh terminal. A defeat message ends the game.

</details>

## Local data and source code

| Location | Contents |
| --- | --- |
| `Mods\CIVAI` under Beyond the Sword | Mod-specific engine, Python bridge and UI |
| `%LOCALAPPDATA%\Civ4-GPT\app` | Installed launcher and GPT controller |
| `%LOCALAPPDATA%\Civ4-GPT\matches` | Per-world leader assignments, event history, summaries and usage records |
| [model-runner](model-runner/) · [windows-setup](windows-setup/) | Model sessions, turn scheduling and Windows launcher |
| [game-plugin](game-plugin/) · [changes](changes/) · [scripts](scripts/) | Added game logic, source overlays, builds and verification |

GPT receives relevant game observations and messages for its leader. Private in-game messages can still be included in model requests and local records. Keep personal information and passwords out of game chat. Share only redacted diagnostics when reporting problems.

Thanks to [noreff/civai](https://github.com/noreff/civai) for the original engine integration and bridge, [FinalFrontierPlus](https://github.com/FinalFrontierPlus/CvGameCoreDLL) for the SDK mirror and [f1rpo](https://github.com/f1rpo/BtSGameCoreDLLDepends) for preserving the build dependencies. This is an unofficial fan project. Each third-party component remains subject to its own terms.

---

<p align="center"><strong>Support Civ4-GPT</strong></p>
<p align="center">If this mod kept you up for one more turn, you can buy the author a coffee. Thank you!</p>
<p align="center">
  <a href="docs/alipay.jpg"><img src="docs/sponsor-en.svg" width="274" height="44" alt="Sponsor · Support via Alipay"></a>
</p>
<p align="center"><sub>Click to open the Alipay QR code. Any amount is welcome. The mod is free to use.</sub></p>

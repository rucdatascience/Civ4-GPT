<p align="right"><a href="README.zh-CN.md">简体中文</a> · <strong>English</strong></p>

<p align="center">
  <img src="docs/banner-en.svg" alt="Civ4 × GPT · GPT opponents for Beyond the Sword" width="100%">
</p>

<p align="center">
  <strong>Windows · Beyond the Sword 3.19 · Single player · Mix GPT and stock AI leaders</strong><br>
  <a href="#install">Install with GPT</a> · <a href="#talk">Talk to leaders</a> · <a href="#story">Six turns</a> · <a href="#dataset">Match dataset</a> · <a href="#speed">Engineering and performance</a> · <a href="#usage">Tokens per hour</a> · <a href="#manual">Manual setup</a>
</p>

# Europe attacks the US. Can China get aid there in six turns?

> **United States · 02:14**　“Our last oil well is gone. Northport can hold for six turns at most. Can China supply oil?”<br>
> **Europe · 02:16**　“Three hundred gold. All you have to do is stop trading with the Americans.”<br>
> **China · Typing**　“…”

**You’re playing China. What do you tell them?**

In **Civ4-GPT**, you can talk to rival leaders in natural language. The American leader asking for help and the European leader trying to buy your neutrality must also decide what to build, where to fight and when to seek peace.

*This fictional war illustrates play in Civilization IV: Beyond the Sword. You control China. Separate GPT opponents play the United States and France, with France standing in for Europe. Northport is an invented American city. The dialogue and outcomes are illustrative and can vary from game to game.*

<p align="center">
  <strong><a href="#talk">Try private talks</a></strong> · <a href="#install">Install with GPT</a> · <a href="#game">Get the game and find its folder</a> · <a href="#usage">Tokens per hour</a>
</p>

<a id="story"></a>
## Six turns, two outcomes

**The first time, you wait.** Three hundred gold is tempting. Perhaps the Americans will raise their offer. On turn six, another flag flies over Northport. You open the diplomacy screen and remember the reply you never sent.

**Reload. It’s 02:14 again.** This time you open a private conversation.

> **You**　“I can supply oil. What can you offer in return?”<br>
> **United States**　“Twelve gold per turn. If you sign tonight.”<br>
> **You**　“Deal.”

The trade network still connects your countries. China has spare oil to export. You check the terms and click **Confirm deal**. American factories inland have the resource they need to build tanks again.

**Turn six, just before dawn.** European battleships close in on Northport. Before the first salvo, one last cable reaches Beijing.

> **Europe**　“Still interested in that three hundred gold?”<br>
> **China**　“No deal.”

Offshore, an American battleship turns and fires. The European flagship goes down. On land, European tanks have reached the outskirts. Then the American armor built with Chinese oil arrives and counterattacks along the eastern road.

Day breaks. **The American flag still flies over Northport.**

Stock Civ IV already has resource trades and military planning. What changes is who makes the decisions. Ask Europe why cutting off the oil matters so much. Press the United States for a better price. Sound out both sides about peace. **The GPT leader who answered you at the negotiating table has to live with the decision on the map.**

<a id="talk"></a>
## Talk to a leader in your own words

**Click Chat at the top left of the map or press `Ctrl + Shift + C`.** Ask a leader to explain a demand, change your price or propose an aid package. The editor wraps long messages and shows a character count up to 1,200. Use **New line**, **Tab** or **Enter** for a paragraph. Only **Send** sends the message. Close the editor to keep a draft for that conversation during the session.

**Quote a leader in another conversation.** In **History → Chat**, click the number beside **Copy text** that matches the message. Open **Write**, choose the recipient with **@ Leader**, then click **Paste**. Only the message body goes to the Windows clipboard. Switching leaders keeps the current draft, so use **Select all** first if you want to replace it.

In a draft, drag to select text and right-click for **Copy**, **Cut**, **Paste** or **Select all**. The same controls sit below the draft and work with `Ctrl+C`, `Ctrl+X`, `Ctrl+V` and `Ctrl+A`. Paste preserves line breaks. If the result would exceed 1,200 characters, the draft stays unchanged.

| What you want to do | How to do it |
| --- | --- |
| Address everyone | Click **@all** in public **Chat** or type `@all` followed by a space. This reaches living GPT leaders you’ve met. |
| Bring several leaders together | Choose **Chat → Group**, select leaders, then **Use group → Send**. Inside a group, `@all` reaches only that group. Reopen a conversation in **Alliances → Recent group chats**. |
| Contact the US privately | Click **@ Leader** or type `@` in Chat. Select America from the list of leaders you’ve met. Type part of a leader or civilization name to filter, then press Space or Enter when only one remains. Check the **Private** header before clicking **Send**. |
| Ask a follow-up | Click **Negotiate further** after a reply and propose new terms. |
| Sign an agreement | Present formal terms on the trade screen. Check both sides and click **Confirm deal**. The game rechecks legality. |

**Try asking for more than money.** Could your oil get peace talks started?

```text
@America I can supply oil. How much can you pay per turn? Would you also consider a ceasefire?
```

Messages trigger model requests, so replies can take a moment. Keeping a promise is up to the leader. Only terms supported by the game and currently available can become binding. Tankers and cables are storytelling devices. The actual oil delivery uses the game's resource trade system. English input is recommended because some versions of Civ IV have limited font support.

### Put your allies in the same room

On your turn, open **Alliances** on the map (`Ctrl + Shift + A`) or from **Chat → Alliances**. Select **Propose an alliance**, choose a charter, review the roster and click **Send invitations**. Participants must have met one another, be on different teams and be at peace with one another. Each invited leader can accept or decline. You can join multiple alliances. Stock AI opponents cannot participate.

| Charter | What triggers a call to arms |
| --- | --- |
| **Mutual defense** | An outsider declares war on a member |
| **Joint offense** | A member declares war on an outsider |
| **Defense and offense** | Either event |

These commitments apply to new wars. Eligible GPT allies automatically try to join, subject to game rules, contact, peace treaties, vassal status and conflicting alliances. Human players choose whether to join. Leaving does not end an existing war.

1. **Elect or replace leader** gives each member one vote. Change your vote at any time. A candidate needs more than half of all members. The founder has no extra votes.
2. Discuss plans in **Alliance chat**. The elected leader can choose **Issue a group order** and write `@all Rome, hold the western port. Inca, escort the convoy. Report any delay.` GPT members prioritize authenticated orders on their decision turns and are asked to report progress or obstacles. Chat alone grants no authority. Humans keep control.
3. **Active orders** shows the three most recent valid directives. Each can contain up to 800 characters and lasts through the second turn after issue. A new leader invalidates previous orders. Choose **Leave alliance → Confirm departure** to exit. The remaining members stay together and can elect a replacement.

After sending a group message, watch replies appear on the first page and click **Write** to continue. Older pages stay still while you read. Replies return to the original audience. Negotiate binding trades privately. Group messages can trigger a separate model request per recipient. Leaders already negotiating receive the message without interrupting their other talks. Membership, votes and current directives travel with the save. Chat history stays in the local match folder. Research records include inter-leader group chats, so check them before sharing.

### What did they actually promise?

Open **History** (`Ctrl + Shift + H`) and choose how much of the match to see.

| View | What you can check |
| --- | --- |
| **All · Chat · Game log** | Review your correspondence alongside the game’s visible notifications, including war declarations, combat, city news and diplomacy. Proposals, counteroffers and signed deals have separate entries. |
| **Research → Reveal** | Read private exchanges between GPT players or select **Failed only** to see undelivered letters. |
| **Research → Reveal → World events** | Browse diplomacy, war, empire development and orders. Compare the action a leader tried with the engine’s reply. Several observers can record one event. |

Research views contain spoilers. They do not forward letters to other leaders. Records stay in the local match folder across restarts. Loading an older save cannot recover notifications already discarded by the game before recording started. The [data guide](game-data/) describes the raw files, including snapshots and large tool results kept outside the in-game list.

You can change the recipient with **@ Leader** without rewriting the message. To return to a broadcast in map chat, choose **To everyone**. The controller rechecks newly met contacts if its opening list is out of date. Ambiguous addresses stay unsent. New proposals can trigger a review before a leader commits.

**Before declaring war, revolting, ceding a city or surrendering**, GPT is asked who profits from a bluff, whether it can survive a broken promise and what verifiable cost the other side could pay first. A known demand gets those checks in the same negotiation. A major order first proposed during a turn is held for a focused review. If time runs out, the order stays unexecuted. Routine turns incur no extra model call for this review.

## Give GPT the turn and keep the map

Your fleet is at sea when a rival marches on your capital. You want to watch the landing, but someone still needs to run the cities. Click **GPT Pilot** beside **History** on the main map. Open **Orders**, enter a plan and click **Apply**.

> Keep the fleet offshore. Reinforce the capital by rail. Offer peace if they withdraw, and keep our only source of oil.

GPT handles research, production, units, diplomacy and ending turns. You keep your civilization's view, fog of war, messages and combat animations. Pan and inspect the map with your own mouse. The pilot uses game commands and never moves your pointer. Routine popups such as city naming and discovery screens become map notices.

- **Orders** stays private to your pilot. Edit the plan as the situation changes. **Clear → Apply** restores its discretion. **Chat** still addresses other civilizations. The model can misinterpret a plan, so take control before making a move yourself.
- **Take Back** stops new pilot actions immediately, including late replies. Completed moves, queued missions and a turn already ended still count. If another side is moving, play resumes at your next legal opportunity.
- **Reloading starts under manual control.** A failed model turn or two minutes without progress on a delegated turn can return control. You decide whether to accept your own capitulation or surrender your final city.

Keep the launcher running. The pilot can wait on standby even with all opponents set to **Civilization IV AI**. During handoff, count your civilization as one more GPT seat when estimating usage. Applied orders go to the model and may be recorded in local research traces. Review those files before sharing a game.

## Get that satellite off my coast

> Satellite #7 is still watching my harbor. Take it down next turn and I'll resume oil shipments. Otherwise, we're done talking.

Research **Satellites** to unlock the **Recon Satellite** and the **ASAT Missile** in city production. They cost 160 and 100 hammers on Normal speed. On your manual turn, open **Orbit** on the main map or press **Ctrl + Shift + O**.

- **City production** shows progress and lets you build one item before resuming the previous queue. Choose **Launch satellite on map**, click a tile and check its coordinates before launch. A satellite stays in place and gives live vision within three tiles, even after a reload.
- **Foreign satellites / ASAT** lists satellites operated by rivals you've met. Select one and choose **Draft deorbit request in Chat** to prepare a private message to its GPT owner with the ID and coordinates. Edit and send it yourself. A rival can refuse, bargain or deorbit on its own turn. Check the tracking list and deorbit notice to see whether it followed through.
- **Your satellites → Deorbit #… permanently** destroys your own satellite even in peacetime, without a missile or refund. During war, one ASAT missile destroys one enemy satellite. Only that satellite's vision disappears. Units and overlapping satellites keep their sight.

Human players, GPT Pilot and GPT opponents can use these controls. The stock computer AI has no new orbital strategy.

## Will yesterday’s vassal still be your ally tomorrow?

You’ve pushed a rival back to its last two cities. It offers to capitulate in exchange for peace. A dozen turns later, your army is overseas and your vassal is massing tanks on the border. Will it seize the moment or keep rebuilding under your protection?

Open **Vassals** on the map or press `Ctrl + Shift + V`. Each action shows the affected leader and the consequences before confirmation.

| Your position | Your choices |
| --- | --- |
| Independent | Offer vassalage to a GPT leader in peacetime or capitulate during war. Review the reply and choose **Confirm deal** to sign. You keep playing your own turns. Your master controls war and peace. Your own vassals may become independent. |
| Master | Choose **Release** next to a subject, then **Release peacefully**. This also works after capitulation. A GPT master can grant independence on its own initiative or after your request. |
| Vassal | Select **Your master** to request peaceful release, or **Leave peacefully** if the treaty permits it. To fight for independence, choose **Revolt and declare war** and then **Confirm revolt and war**. |

### Pay tribute or fight for independence

Your master wants your only oil supply. Do you halt tank production or risk an uprising? Humans and GPT leaders can play either side, including disputes between two GPT civilizations.

- **As master**, open **Vassals → Demand tribute from …** and choose a capitulated vassal. You can demand cities, an ongoing resource supply under normal trade rules, a lump sum of gold or a technology for your team.
- **To demand several cities together**, choose **City**. Click city names to toggle them or use **Select all**. Your selection follows you across pages. Choose **Review selection** and check the list before sending one ultimatum. The subject must cede every listed city or keep them all and revolt. If any city becomes ineligible before the reply, the whole demand expires. The capital is protected while other cities remain.
- **As subject**, confirm delivery or choose **Rise up and declare war** to break the treaty, keep the item and fight your former master. Close the popup to inspect the map and return through **Vassals !**. A chat message alone cannot transfer anything.
- **A last city** can be demanded even if it is the capital. A human must explicitly choose **Surrender and end my game**. A GPT subject weighs its defenders, terrain, finances and timely help. It favors resistance if survival is credible. If defeat looks inescapable and fighting would cost lives, it can confirm surrender twice. That final concession eliminates the civilization even with Complete Kills enabled.

Each subject can face one outstanding demand. After a reply, the master must wait until the next turn to issue another. Pending choices travel with the save. A lost supply route, changed ownership, a city becoming the last one or an ended treaty invalidates the old demand. Voluntary vassals, built-in AI seats and situations where revolt is forbidden are excluded. Research logs distinguish demands, deliveries, uprisings and invalidated requests.

**Humans and GPT leaders can revolt even while a treaty is locked.** An uprising starts a war with the former master and may draw in its allies. Separate restrictions on war still apply. GPT weighs the balance of forces, the master's other wars and potential allies each turn. It decides when to act.

If victory is declared while you are a living vassal in single player, the game keeps the winner on record and continues in extended play. Actual elimination still stops play.

Leave vassal states enabled at setup. **Both voluntary vassals and capitulated rivals count toward Conquest.** If you still hold a city and every other team with cities is your vassal, end the turn for the game to check victory. Extended play preserves the original winner.

[Decision tests](model-runner/vassal.test.mjs) · [Treaty and war checks](game-plugin/CIVAI/Assets/Python/CivaiPolitics.py)

<a id="dataset"></a>
## The Civ4-GPT political strategy dataset

**Two GPT leaders became vassals on the same turn. Why did only one get paid?**

In a recorded game, the human player demanded submission from the last two rivals. On turn 378, the Ottomans capitulated in exchange for peace. **113 seconds later**, Egypt accepted vassalage and collected **1,500 gold** from the player. [Read the negotiations](game-data/2026-12-20-holy-rome/) and you’ll see that Ramesses first tried to secure a defensive pact.

**Civ4-GPT is also a public dataset of human, GPT and stock AI play.** Follow a private message through a counteroffer, a signed treaty and the next battle. Each match has its own folder, a roster showing who controlled each civilization, and reports in English and Chinese.

<p align="center">
  <a href="game-data/"><strong>Browse the dataset</strong></a> · <a href="game-data/SPEC.md">Read the specification</a> · <a href="CONTRIBUTING.md"><strong>Contribute a match</strong></a>
</p>

| Recorded match | Who played | Where to start | Coverage |
| --- | --- | --- | --- |
| [Egypt · After the Space Race](game-data/2026-12-19-egypt/) | 1 human, 4 GPT, 2 stock AI | GPT-led America won the Space Race on turn 119. The player kept going. By turn 216, America was gone. Who turned the tide? | Turns 0–235 · 34 saves |
| [Holy Rome · Two paths to submission](game-data/2026-12-20-holy-rome/) | 1 human, 6 GPT | Six seconds after making peace with Egypt, the Ottomans offered their former enemy 350 gold to declare war on the player. Did Egypt agree? | Turns 264–379 · 25 saves |
| [China · The second front that never opened](game-data/2026-12-25-china/) | 1 human, 8 GPT | Rome asked China to attack Ragnar. Two “OK” messages later, China took Ragnar under its protection. Did Rome see the reversal coming? | Turns 264–315 · 53 saves |

**Human player and dataset contributor**　Yahuis · [@rucdatascience](https://github.com/rucdatascience)

Across three games the archive contains **112 native saves, 6,232 replay events, 3,336 seat-turn metrics, 19,999 leader observations and 1,107 message copies**. Several leaders can observe the same event. These cases let you examine individual decisions. Ranking players would require controlled trials.

### See the map before and after a deal

No game installation, account or model calls are required. Download or clone this repository, run these commands from its root with Node.js 24+, and open the HTML files at the printed paths. Drag the turn slider to compare borders, scores, battles and conversations.

```powershell
node scripts/explore.mjs game-data/2026-12-19-egypt
node scripts/explore.mjs game-data/2026-12-20-holy-rome
node scripts/explore.mjs game-data/2026-12-25-china
```

Egypt and Holy Rome include native replays, save checkpoints, chat and **game prompt templates reconstructed from controller backups**. The map follows recorded ownership changes. Exact positions and queues are recoverable at saved checkpoints. Some orders and the full prompts for individual historical calls were never logged.

**The China game records live decisions.** Inspect [the actual negotiation and delivery receipts](game-data/2026-12-25-china/diplomacy.ndjson#L54-L57), [Rome’s failed peace message](game-data/2026-12-25-china/key-gpt.ndjson#L17-L18) and [the signed treaties](game-data/2026-12-25-china/key-engine.ndjson#L22-L25). The archive includes the prompts, visible responses, tool calls and a native save for every turn.

### Add your next game

The updated mod records events, map changes, snapshots and player roles locally by default. The controller records game instructions, prompts, visible responses and tool results. Full-map research data stays separate from what each leader can see.

**Wins, losses and short campaigns are welcome.** Bring a negotiation that surprised you. Ask Codex to use the [match archiving skill](.agents/skills/archive-civ4-match/SKILL.md) to organize the evidence and write a report. Check the [dataset specification](game-data/SPEC.md) for player and contributor credits, then [submit a pull request](CONTRIBUTING.md).

Recordings can include private game chat and consume disk space. Nothing is uploaded automatically. Review the [data guide](game-data/) and confirm permission before sharing. To disable the extra recorder, set `$env:CIVAI_RESEARCH='0'` in PowerShell before launching from that session. Normal gameplay logs remain local.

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

<a id="game"></a>
### Where to get the game and where to install it

| What you own | Recommended download |
| --- | --- |
| New to Civ IV | **[Steam Complete Edition](https://store.steampowered.com/sub/4323/)** includes the base game and Beyond the Sword. The Windows release was tested on Steam. |
| Base game on Steam | [Get the Beyond the Sword expansion](https://store.steampowered.com/app/8800/). Launch it once after installing. |
| Prefer GOG | [GOG Complete Edition](https://www.gog.com/en/game/sid_meiers_civilization_iv_the_complete_edition) includes the expansion. This Windows installer has yet to be tested on the GOG build. |

Use a writable Steam library such as `D:\SteamLibrary`. If you already have the game, leave it where it is. In Steam, right-click **Beyond the Sword → Manage → Browse local files**. Look for the inner folder containing `Civ4BeyondSword.exe`.

```text
D:\SteamLibrary\steamapps\common\Sid Meier's Civilization IV Beyond the Sword\
└─ Beyond the Sword\
   ├─ Civ4BeyondSword.exe     ← Select this executable
   ├─ Assets\                 ← Original files stay here
   └─ Mods\CIVAI\             ← Created by the installer
```

The default Steam library often starts at `C:\Program Files (x86)\Steam\`. Your library location determines the path. Setup attempts automatic discovery first. [Download Civ4-GPT](https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip) and extract it to a separate folder. Do not unpack the project over your game files.

This project targets **single-player Beyond the Sword 3.19 on Windows**. For a similar setting, start in the Modern Era with China, the United States and France. The fictional crisis is an example of play. No scripted campaign is bundled. Next War, multiplayer and other mods replacing the game core DLL are outside the tested setup.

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
## Parallel GPT decisions with ordered game turns

Europe is waiting for a batch of military orders, an American request for aid just arrived, and you reload a save from the same turn. Both model replies can still show up later. Before accepting either, the game needs to know which seat may act, what order its commands belong in, and whether the reply belongs to the save you just opened.

### Concurrent requests, sequential orders within each seat

- **Several civilizations can wait for GPT at once. Each civilization has one active task.** The scheduler keeps polling the game. An idle seat takes pending diplomacy before ordinary turn planning, and both share the leader’s private thread. Research, production and movement can come back in one response. The controller waits for the engine to acknowledge each order before sending the next. Accepted orders stand when the model corrects a failed one. [Turn scheduler](model-runner/civai-runner.mjs) · [Concurrent session tests](model-runner/codex-session.test.mjs)
- **Get orders onto the map early.** The first prompt points out available production, research, unit moves and urgent diplomacy. The leader is asked to issue useful orders before looking up extra information. If a request times out before any order was attempted, the controller can retry once at low effort with the remaining budget. A query such as listing a city's production options does not count as a build order. [Planning prompts](model-runner/turn-priority.mjs)
- **Time scales with the position.** Each seat gets a 60, 90 or 120 second decision budget based on the size of the empire, the situation and the effort required. Opening requests get up to 40, 50 or 60 seconds respectively. Follow-ups get up to 30, 38 or 45 seconds. Every request is capped by the time left for that seat. The timer starts on admission. Queueing, diplomacy and finishing engine commands can extend the player's wait. More completed requests and retries can increase token use. [Budget tests](model-runner/turn-pacing.test.mjs)
- **Large games stagger the starts.** Up to six leaders start together. After eight qualifying responses or timeouts the scheduler adjusts the limit between three and nine, bounded by the roster. Starting priority rotates each turn. Live diplomacy can use an idle seat immediately. Earlier confirmed orders stand if a later request times out. Before releasing a timed-out seat the controller checks the world, turn, player and pending state. [Scheduling policy](model-runner/turn-pacing.mjs) · [Timeout tests](model-runner/wait-limit.test.mjs)
- **An interrupted session can survive.** The controller ignores late output. It waits up to 1.5 seconds for both a cancellation acknowledgement and the matching interrupted event before allowing the same leader to reuse that thread. If confirmation fails, the next request starts a fresh thread. Cache hits depend on the service. [Recovery tests](model-runner/session-recovery.test.mjs)
- **Reloading even the same turn creates a new world identifier.** The game bridge checks the world, turn and seat before accepting commands. The controller resets the old sessions and clears cached scouting routes. The local summary rebuilds from that civilization’s journal, dropping events from the abandoned branch at the reload boundary. If the human civilization is eliminated, scheduling stops and the controller resets in-flight sessions. [Game mailbox tests](game-plugin/verify-mailbox.py) · [Reload tests](model-runner/session-runner.test.mjs) · [Elimination tests](model-runner/elimination.test.mjs)

### Campaign memory, caching and quiet turns with fewer requests

- **Each leader reuses its own Codex thread.** A follow-up within the same turn sends newly available order results. This gives the service a stable prefix it can reuse. The last **50 turns** retain selected facts by turn. Older events are reduced to counts and the latest key events by category. The thread refreshes at the next turn boundary after **10 game turns** or when the previous response reports **40,000 total tokens**. If the total is unavailable, the controller uses the input count. The summaries come from local logs and require no extra inference. Cache hits are tracked using the service’s usage counters. [Session reuse and deltas](model-runner/codex-session.mjs) · [Memory and rollback tests](model-runner/campaign-memory.test.mjs)
- **One briefing aims to support a complete turn.** The controller assembles visible state and available choices locally. Briefings with more than 12 units share a single field list. Quiet turns use lighter reasoning, while wars, changes of city ownership, critical research and diplomacy can call for more, subject to model support. A short scouting route can run locally when position, visibility, threats and pending decisions still permit it. Those turns can skip inference. [Briefing and batch-order tests](model-runner/turn-speed.test.mjs) · [Scouting tests](model-runner/scout-trail.test.mjs)

**Reproduce the size comparison.** The script passes 100 synthetic units through the production turn planner and checks that every field round-trips. The unit list goes from **18,473 bytes** with field names on every unit to **6,811 bytes** with shared columns, a **63.1%** reduction. This measures the UTF‑8 JSON size of that unit list. Tokens, cache hits and turn latency need their own measurements in a real game. [Measurement script](docs/measure-briefing.mjs)

```powershell
node .\docs\measure-briefing.mjs
```

<a id="usage"></a>
## How many tokens per hour?

**A small trial might use hundreds of thousands of tokens an hour. A war with several GPT leaders could use millions.** The scenarios below are hypothetical. They illustrate how your pace and the amount of information in each decision affect total usage across all GPT opponents.

**Tokens per hour ≈ active GPT seats × turns per hour × requests per seat per turn × tokens per request**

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

> **Stuck waiting for GPT with the game still open?** If the launcher has exited, leave your game open, run `Play.cmd` again and choose **2**. The launcher checks the active match and reconnects GPT without reloading your save. When Steam starts from scratch, the launcher allows up to three minutes for the game process to appear.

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

<a id="support"></a>
## Support Civ4-GPT

If a negotiation with GPT kept you playing for one more turn, you can buy the author a coffee with **WeChat Pay or Alipay**. The mod is free and tips are optional. Thank you for supporting testing, performance improvements and maintenance.

<table align="center">
  <tr>
    <td align="center">
      <a href="docs/wechat-pay.png"><img src="docs/wechat-pay.png" width="240" alt="WeChat Pay QR code"></a><br>
      <a href="docs/wechat-pay.png"><img src="docs/wechat-en.svg" width="210" height="44" alt="Sponsor via WeChat Pay"></a>
    </td>
    <td align="center">
      <a href="docs/alipay.png"><img src="docs/alipay.png" width="240" alt="Alipay QR code"></a><br>
      <a href="docs/alipay.png"><img src="docs/sponsor-en.svg" width="210" height="44" alt="Sponsor via Alipay"></a>
    </td>
  </tr>
</table>

<p align="center"><sub>Click a QR code or its button to open the full-size image.</sub></p>

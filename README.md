<p align="center">
  <img src="docs/banner.svg" alt="Civ4 × GPT · 让 GPT 接管《超越刀锋》的文明席位" width="100%">
</p>

<p align="center">
  <strong>Windows · Beyond the Sword 3.19 · 单人游戏 · GPT 与原版 AI 可混搭</strong><br>
  <a href="#install">让 GPT 帮你安装</a>　/　<a href="#story">纽约最后一回合</a>　/　<a href="#speed">如何加速</a>　/　<a href="#usage">每小时用量</a>　/　<a href="#manual">手动安装</a>
</p>

# Civ4-GPT ｜和 GPT 一起玩《文明 IV》

**把秦始皇交给 GPT，你还能用一项科技换来停战吗？**

你照常管理自己的文明。开局时，逐个决定谁由 GPT 接管，谁继续使用原版 AI。交给 GPT 的领袖要自己选科技、排城市生产、调兵、谈交易，还得记住上回合跟谁结了仇。你可以在外交桌上试探它，也可以在地图上检验它的判断。

> 第 119 回合，美国赢得太空竞赛。第 230 回合，秦始皇的部队开进了我最后一座城市。<br>
> 两件事发生在同一局游戏里。

<a id="install"></a>
## 推荐安装方式 ｜把这段话交给 GPT

准备一台 **Windows 10/11 x64** 电脑和已安装的 **《文明 IV：超越刀锋》3.19**。将下面的话复制给能访问本机文件、执行命令的 GPT，例如 Codex 桌面端。只在网页里聊天无法直接修改你的电脑。

```text
请在我的 Windows 电脑上安装 https://github.com/rucdatascience/Civ4-GPT 。
下载仓库，先阅读 .agents/skills/install-civ4-gpt/SKILL.md 和 docs/SOURCES.md。
检查我的超越刀锋、Node.js 和 Codex 登录状态，再按项目流程安装和验证。
保留原版游戏、已有模组、存档和对局记录。需要登录时让我自己操作。
完成后告诉我如何从开始菜单进入。不要替我开始会消耗额度的对局。
```

[查看安装 Skill](.agents/skills/install-civ4-gpt/SKILL.md) · [下载项目 ZIP](https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip) · [检查安装器使用的第三方工具](docs/SOURCES.md)

### 去哪里下载游戏

| 你现在的情况 | 推荐入口 |
| --- | --- |
| 还没有《文明 IV》 | [Steam 完整版](https://store.steampowered.com/sub/4323/) 包含本体和《超越刀锋》。本项目实测使用 Steam 版。 |
| 已在 Steam 拥有本体 | 查看 [Beyond the Sword 资料片](https://store.steampowered.com/app/8800/)，安装后单独启动一次。 |
| 偏好 GOG | [GOG Complete Edition](https://www.gog.com/en/game/sid_meiers_civilization_iv_the_complete_edition) 也包含该资料片。此 Windows 安装器尚未在 GOG 版实测。 |

这个仓库只提供模组改动与工具。游戏需要自行购买。支持范围是 **BtS 单人游戏**，暂未整合 Next War、多人联机或其他会替换游戏核心 DLL 的模组。

<a id="story"></a>
## 一局实战 ｜纽约最后一回合

我扮演哈特谢普苏特，带领埃及。到了游戏后期，我的文明只剩下一座名字很有意思的城市。

| 回合 | 战局 |
| ---: | --- |
| **119** | 华盛顿赢得太空竞赛。游戏照常记录了美国的胜利。我选择继续游戏。 |
| **229** | 1918 年。还有机会在纽约失守前调整部署。 |
| **230** | 1920 年。纽约只剩 1 人口，城外有中国的现代装甲、机动火炮和海军陆战队。纽约陷落，埃及灭亡。 |
| **235** | 旧版出现了一个意外。我已经出局，GPT 却还在继续走回合。 |

这场战役促成了一条新规则。**只要玩家还活着，选择继续游戏后，GPT 仍以征服和霸权为长期目标。玩家一旦出局，这局就结束。** 它不会改写美国的太空胜利，也不会在你出局后继续消耗额度。我们用战前存档副本重演过纽约失守，新版在第 230 回合就显示了战败提示。

<details>
<summary><b>如果提前一回合开价，秦始皇会答应吗？</b>　点击看一段议价示例</summary>

> **埃及**　我愿意付 100 金，换一份和平条约。<br>
> **秦始皇**　你的最后一座城就在我的炮口下。我愿意谈和平，条件是 300 金。<br>
> **埃及**　我还有别的选择吗？

这段对话为演示而创作，金额仅作示例。实局中 GPT 可以接受、拒绝、还价或答复询价。报价要通过游戏当前可用条目的检查，聊天里一句“成交”不会直接转走你的黄金。

</details>

## 和原版有什么不同

| 游戏环节 | 原版 AI | 选为 GPT 的文明 |
| --- | --- | --- |
| 开局 | 游戏引擎控制电脑席位 | 每位对手单独选 `GPT` 或 `Civilization IV AI` |
| 内政与战争 | 内置 AI 例程决定行动 | 引擎让出相应决策，GPT 根据当前可见的局势提交研究、建造和单位命令 |
| 外交 | 预设逻辑判断报价 | 结合战局、条款与历史关系进行议价，有机会主动给出替代方案 |
| 长期策略 | 按游戏内置目标评估 | 保留正式胜负记录，继续游戏时仍争夺霸权 |
| 等待时间 | 主要消耗本地计算资源 | 需要联网推理，会消耗账号额度，复杂大战有时仍需等待 |

**GPT 看到了什么？** 模组读取该文明视野内的游戏数据，整理成 JSON。地图按已探索和当前可见范围提供。控制器发送局势摘要、可用行动、相关历史和收到的外交信息，不发送屏幕截图。游戏继续负责视野、行动合法性、寻路和战斗结算。模型可能误判，也会提出无法执行的命令。

```text
游戏内的文明  →  按席位整理可见状态  →  本地 JSON 信箱  →  该领袖的 Codex 会话
游戏引擎执行  ←  检查所属席位与回合  ←  结构化行动列表  ←  研究、生产、移动或议价
```

<a id="speed"></a>
## 如何减少等待和 Token 消耗

每位领袖都有自己的记忆。让它记得正在谈判的条款很有用，让它从头重读两百回合的侦察记录就太浪费了。

| 机制 | 具体做法 | 主要收益 |
| --- | --- | --- |
| 并行处理 | 多位领袖同时可以行动时，并行发起决策。同一领袖的外交和回合命令依次处理。 | 减少互相等待。并发本身不会降低 Token 总量。 |
| 每位领袖独立会话 | 复用同一文明的上下文。同回合追加反馈时只发送新增的订单结果，尽量复用相同前缀。 | 减少重复传输，给服务端复用缓存的机会。 |
| 本地压缩历史 | 最近 **50 回合**保留筛选后的逐回合要点，更早的内容按类别计数并记录关键事件。跨 **10 回合**或上一次上下文达到 **40,000 Token**，在下一回合边界刷新会话。 | 控制长局上下文长度。摘要由本地代码生成，无需额外的 GPT 总结请求。 |
| 紧凑的局势与批量行动 | 单位超过 12 个时共用一份字段名。一次回复可以安排多座城、多个单位和科技。 | 减少重复字段和往返调用。 |
| 安静回合少推理 | 局势平稳时使用较低推理强度。宣战、城市易手、关键科技或外交选择会提高强度，以账号模型实际支持的档位为准。 | 把较多推理留给重要决定。 |
| 复用侦察路线 | GPT 可为侦察兵预留短路线。位置、视野和局势都满足条件时由本地继续执行，遇敌或出现新决策即重新评估。 | 符合条件的回合可以跳过模型请求。 |

控制器给每个普通 GPT 席位每回合约 **60 秒**的决策预算。超时后会核对世界、回合和席位再处理，避免过期命令影响新存档。网络、重试和外交仍会带来额外等待。读档可从原对局恢复历史摘要，服务端缓存是否仍然命中取决于实际会话。

<a id="usage"></a>
## 玩一小时大概用多少 Token？

**这局后期约 530 万 Token／小时，合计所有 GPT 对手。** 统计区间从第 209 至 230 回合，覆盖 3 个曾经活跃的 GPT 席位。首末请求相隔约 **45 分 39 秒**，共记录 **144 次**请求。已排除玩家出局后继续运行的第 231 至 235 回合。

| 计数 | 样本实测 | 按同样节奏折算一小时 |
| --- | ---: | ---: |
| 缓存命中的输入 | 2,990,463 | 约 393 万 |
| 未命中的输入 | 918,055 | 约 121 万 |
| 输出，含推理 | 123,044 | 约 16 万 |
| **总计** | **4,031,562** | **约 530 万** |

输入总量是 3,908,518，其中 **76.5% 命中缓存**。缓存输入已经计入总量。这个比率描述被复用的输入，不能换算成同等比例的省钱或提速。上表也不能直接推算 ChatGPT 订阅额度或 API 费用。

这是一次多人参战的后期实测外推，未做关闭优化的对照实验。地图大小、可见单位、模型、回合速度和你自己思考的时间都会改变结果。**第一次玩建议小地图、一个 GPT 对手，其余保留原版 AI。**

<details>
<summary><b>计算自己的每小时用量</b></summary>

在项目根目录打开 PowerShell。使用默认的独立会话模式，且服务返回完整计数后，可从最新对局本地统计。

```powershell
node .\scripts\usage.mjs
node .\scripts\usage.mjs --from 20 --to 40
```

工具汇总 `token-usage.jsonl`，用首末两条有效记录的时间差计算。它会跳过计数不完整的记录。长时间暂停、跨天续玩或反复读档会影响平均值，样本很短也会失真。可用 `--file` 指向另一份本地用量日志。不要把私人日志上传到仓库。

</details>

<a id="manual"></a>
## 手动安装与开局

1. **准备游戏。** 安装并运行一次 Beyond the Sword 3.19，然后退出。建议用 Steam 版和英文界面。关闭其他 CIVAI 启动器。
2. **准备 GPT。** 安装 [Node.js 24 LTS 或更新版本](https://nodejs.org/en/download) 和当前的 [Codex CLI](https://github.com/openai/codex)。在 PowerShell 运行以下命令，用自己的 ChatGPT 账号登录。需要有可用的 Codex 额度，默认入口无需 API Key。已安装并登录的用户可直接检查状态。

   ```powershell
   npm.cmd install -g @openai/codex
   codex.cmd login
   codex.cmd login status
   ```

3. **安装模组。** [下载 ZIP](https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip)，完整解压，先看[构建来源](docs/SOURCES.md)，再双击 `Install.cmd`。找不到游戏时，选中 `Civ4BeyondSword.exe`。安装器会从 GitHub 下载约 30 MB 的固定依赖，校验摘要，使用社区存档的旧版编译工具在本机生成 DLL。等到出现 `Installed and verified`。无需替换原版 DLL。
4. **开一局。** 在开始菜单打开 **Civ4-GPT** 或双击 `Play.cmd`。选 **1 · New GPT game**，进入 **Single Player → Custom Game**。进入地图后，依次为对手选择 **GPT** 或 **Civilization IV AI**，保持控制台开启。
5. **聊一聊。** 用 **Ctrl + Shift + C** 给已接触的文明发送消息。输入 `@领袖名 消息` 可以指定接收者。正式交易从游戏外交界面提出。部分版本的游戏字体无法显示中文，建议先用英文聊天。
6. **续玩。** 正常保存并退出，下次启动选 **2 · Resume latest GPT game → Single Player → Load Game**，读取同一局的存档。新世界请用选项 1。要保留记忆，请同时备份存档和对应的 `matches` 目录。

<details>
<summary><b>切换模型、启用 Fast 或选择更早的对局</b></summary>

默认选择当前 Codex 账号目录推荐的 GPT 模型，使用标准速度。若想指定模型，在 Codex 中用 `/model` 查看自己可用的模型 ID。以下设置只作用于当前 PowerShell 及其启动的程序。启用 Fast 前请检查账号支持情况和额度规则。

```powershell
$env:CIVAI_CHATGPT_MODEL = Read-Host '输入可用的 GPT 模型 ID'
$env:CIVAI_FAST = '1'
.\Play.cmd
```

仅需 Fast 时跳过第一行。恢复默认可打开新终端。若安装器无法找到已安装的原生 Codex，可将 `CIVAI_CODEX_EXE` 设为真实 `codex.exe` 的绝对路径。

要续玩更早的世界，找到对应的对局目录名，使用下列命令启动，再在游戏里加载匹配存档。

```powershell
Get-ChildItem "$env:LOCALAPPDATA\Civ4-GPT\matches" -Directory
$matchId = Read-Host '对局目录名'
node "$env:LOCALAPPDATA\Civ4-GPT\app\scripts\play.mjs" resume "$matchId"
```

</details>

<details>
<summary><b>遇到问题、升级或卸载</b></summary>

在解压后的项目目录运行检查。若是手工安装的旧 CIVAI，安装器会停下并保留旧目录。先备份旧模组和原对局，不要用新文件直接覆盖。

```powershell
# 仅检查安装条件，适用于全新安装
node .\scripts\install.mjs --check
# 安装后核验文件和登录
node .\scripts\install.mjs --verify
# 确认要停用或升级时，退出游戏再运行
node .\scripts\install.mjs --uninstall
```

卸载会把本项目管理的模组和控制器移到备份位置，保留对局、存档和缓存。升级时保留这两个备份，再运行新版安装器。若遇构建或登录错误，详见[排查步骤](.agents/skills/install-civ4-gpt/SKILL.md)。

</details>

## 数据和代码

| 位置 | 用途 |
| --- | --- |
| 游戏内层目录的 `Mods\CIVAI` | 模组专用引擎、Python 桥接和界面 |
| `%LOCALAPPDATA%\Civ4-GPT\app` | 已安装的启动器和 GPT 控制器 |
| `%LOCALAPPDATA%\Civ4-GPT\matches` | 每局独立的席位、事件记录、摘要和用量 |
| [model-runner](model-runner/) · [windows-setup](windows-setup/) | 模型会话、回合调度和 Windows 启动流程 |
| [game-plugin](game-plugin/) · [changes](changes/) · [scripts](scripts/) | 新增游戏逻辑、源码差异、构建与验收 |

GPT 决策需要将该席位的可见游戏数据和相关对话发送至模型服务。私聊用于限定游戏内接收者，仍可能进入模型请求和本地记录。请勿在游戏聊天里输入密码或个人敏感信息。排查问题时请只提供脱敏后的错误摘要。

感谢 [noreff/civai](https://github.com/noreff/civai) 提供游戏引擎接管与桥接基础，也感谢维护 BtS SDK 和构建工具的社区。详见[来源、版本与复现说明](docs/SOURCES.md)。本项目是玩家制作的非官方模组。

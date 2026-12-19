<p align="right"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>

<p align="center">
  <img src="docs/banner.svg" alt="Civ4 × GPT · 让 GPT 接管《超越刀锋》的文明席位" width="100%">
</p>

<p align="center">
  <strong>Windows · Beyond the Sword 3.19 · 单人游戏 · GPT 与原版 AI 可混搭</strong><br>
  <a href="#install">让 GPT 帮你安装</a>　/　<a href="#talk">自然语言对话</a>　/　<a href="#story">和原版的区别</a>　/　<a href="#speed">如何加速</a>　/　<a href="#usage">每小时用量</a>　/　<a href="#manual">手动安装</a>
</p>

# 你卖给凯撒的技术，十回合后砸在了自家城墙上。

> **你**　「想学怎么造投石车？250 金。」<br>
> **凯撒**　「180。再贵，我就自己研究。」<br>
> **你**　「成交。你准备打谁？」<br>
> **凯撒**　「这个答案，得另付钱。」

后来，边境的侦察兵替他回答了这个问题。罗马人带来了六台投石车。

**Civ4-GPT 让你在《文明 IV：超越刀锋》里直接用自然语言和 GPT 领袖聊天、谈判、结盟。** 刚跟你砍完价的凯撒，接下来还得决定哪座城造兵、军队往哪里走、要不要向你宣战。

上面是虚构的玩法示例。你可以只把罗马交给 GPT，留下原版 AI 当邻居，也可以让几位 GPT 领袖各自打算盘。

<p align="center">
  <strong><a href="#install">让 GPT 帮我安装</a></strong>　·　<a href="https://github.com/rucdatascience/Civ4-GPT/archive/refs/heads/main.zip">下载 ZIP</a>　·　<a href="#usage">玩一小时用多少 Token？</a>
</p>

<a id="talk"></a>
## 想问什么，就直接打字

**按 `Ctrl + Shift + C`，用自然语言和已经接触的 GPT 文明对话。** 你可以问它为什么在边境集结，提出夹击计划，或者把它上次的承诺拿出来当面质问。领袖根据自己看到的局势、利益和最近的交谈生成回答。你不必从预设台词里挑一句最接近的。

| 想做什么 | 在游戏里怎么操作 |
| --- | --- |
| 公开喊话 | 按 **Ctrl + Shift + C**，直接输入消息。已经接触的 GPT 领袖都能收到。 |
| 只找凯撒 | 打开罗马外交界面，点 **Chat / negotiate**。也可以在聊天框用 `@Caesar` 开头。名字相似时，直接从外交界面选人最稳妥。 |
| 追问或改价 | 收到答复后点 **Negotiate further**，继续聊，或请它换一个条件。 |
| 签署交易 | 核对双方给出的具体条款，点击 **Confirm deal**。游戏会再次检查交易能否执行。 |

**试试把这句话发给凯撒。** 给他一条不用打仗也能得到技术的路，看看他会开出什么条件。

```text
@Caesar Why are your troops on my border? Pull them back and I'll lower the price of Construction. What would you offer?
```

这是一次真实的模型请求，需要等领袖回复。谈判中的口头承诺要靠对方履行，只有游戏支持的交易条款能正式签约。上面的中文对白是演示译文。部分《文明 IV》字体无法显示中文，建议在游戏里先用英文输入。

<a id="story"></a>
## 同一笔交易，换个对手会怎样？

原版凯撒也会交易、造投石车、攻城。换成 GPT 后，你可以直接问他为什么只出 180 金，再拿另一份条件试探他的打算。

| 你做了什么 | 原版《文明 IV》 | 把罗马交给 GPT 后，可能会发生什么 |
| --- | --- | --- |
| 把 `Construction` 摆上谈判桌 | 内置规则评估科技价值，给出相应的交易选项。 | 凯撒考虑还要研究几回合、国库里有多少钱，报出一个还价。你可以继续追问。 |
| 指出北方有个更危险的邻居 | 通过外交菜单提出可用的正式条款。 | 凯撒可以在聊天中讨论共同威胁，随后根据自己看到的军情决定是否合作。口头承诺可能落空。 |
| 趁罗马攒兵，把主力从边城调走 | 内置军事 AI 评估战况、选择目标。 | 如果罗马侦察到了空虚的边防，刚才和你谈判的领袖也能重新决定生产和进军方向。 |

**换你来选。** 现在就收下 180 金，还是等到边城守军到位再卖？你也可以读回交易之前的存档，试试另一种开价。控制器会按读档位置重建各自的记忆，舍弃被回退的行动。

正式交易仍需游戏核验和确认。GPT 只能依据己方已知的情报行动，也可能误判、食言或下达无效命令。每一局的结果由局势和行动决定。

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

## 哪些决策交给了 GPT？

| 游戏环节 | 原版 AI | 选为 GPT 的文明 |
| --- | --- | --- |
| 开局 | 游戏引擎控制电脑席位 | 每位对手单独选 `GPT` 或 `Civilization IV AI` |
| 内政与战争 | 内置 AI 例程决定行动 | 引擎让出相应决策，GPT 根据当前可见的局势提交研究、建造和单位命令 |
| 外交 | 预设逻辑判断报价 | 结合战局、条款与历史关系进行议价，有机会主动给出替代方案 |
| 长期策略 | 按游戏内置目标评估 | 保留正式胜负记录，继续游戏时仍争夺霸权。玩家出局后立即停止推进回合和新的 GPT 调用。 |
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

**先看数量级。** 下面用三组假设估算同一小时里所有 GPT 对手的合计用量。小地图试玩可能只需要几十万 Token，多位领袖同时打仗时可能达到数百万。实际情况要看你的回合速度和每次决策需要的信息量。

**每小时 Token ≈ GPT 对手数 × 每小时回合数 × 每位对手每回合平均请求数 × 每次平均 Token**

| 假设场景 | GPT 对手 | 回合／小时 | 每位每回合请求 | 每次输入＋输出 | 合计／小时 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 小地图试玩 | 1 | 30 | 1 | 6,000 | **18 万** |
| 三方同时扩张 | 3 | 30 | 2 | 18,000 | **324 万** |
| 后期多线作战 | 3 | 25 | 2 | 35,000 | **525 万** |

这些是计算示例。每次的输入已经包含缓存命中的部分，输出已经包含推理 Token。缓存命中率无法直接换算成费用降幅、订阅额度或提速比例。**第一次玩建议只选一个 GPT 对手**，玩一段时间后用下面的命令查看本机实际用量。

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
5. **聊一聊。** 与其他文明接触后，按 **Ctrl + Shift + C** 或在外交界面点 **Chat / negotiate**。[查看对话示例](#talk)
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

---

<p align="center"><strong>支持 Civ4-GPT</strong></p>
<p align="center">如果你又多玩了「最后一回合」，欢迎请作者喝杯咖啡。感谢你的支持！</p>
<p align="center">
  <a href="docs/alipay.jpg"><img src="docs/sponsor-zh.svg" width="222" height="44" alt="Sponsor · 支付宝打赏"></a>
</p>
<p align="center"><sub>点击打开支付宝收款码，金额随意。项目可免费使用。</sub></p>

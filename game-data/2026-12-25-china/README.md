# China · The second front that never opened

[中文战报](README.zh-CN.md) · [Match archive](../) · [81 live negotiations](diplomacy.ndjson) · [Saves by turn](checkpoints/) · [Research notes](#records)

> **Rome, turn 299**　“Can China open a second front against Ragnar in two turns?”<br>
> **China**　“OK”<br>
> **Rome**　“Excellent. Let us coordinate for turn 301. Rome will prepare to reclaim Cumae while China draws Ragnar's forces to a second front.”<br>
> **China**　“OK”

[From Rome’s inbox, lines 46–51](p1-chat.ndjson#L46-L51)

On turn 301 Rome took Cumae back. China entered the war that same turn, protecting Ragnar and fighting Rome. **One turn later, Rome capitulated to China.**

Why would Augustus have risked going first? Six turns before that conversation, China had helped Rome win its independence.

| Match | Details |
| --- | --- |
| Human player and contributor | China, seat 0 · **Yahuis** · [@rucdatascience](https://github.com/rucdatascience) |
| GPT seats | 1 Rome · 2 Ethiopia · 3 Vikings · 4 Persia · 5 Japan · 6 Spain · 7 Netherlands · 8 Greece. No stock AI rivals. Barbarians occupy seat 18. |
| [Settings](settings.json) | Civilization IV Beyond the Sword · Tiny Earth, selectable era · 36 × 22 · Future start · Noble · Quick |
| Date | 25 Dec 2026, 21:47–23:48 local session (UTC+8). [Native play clock, 1 h 48 min](replay.ndjson#L1258-L1259) |
| Result | AD 1984–2035, turns 264–315. China won by Conquest with a normalized score of 9,064. Japan was eliminated. All seven surviving rivals were vassals of China. Recording ends at official victory. |

## 1 · China kept its first promise

**T278–287.** The Dutch captured Kyoto and eliminated Japan. China and Ragnar then [divided Spain in private](p3-chat.ndjson#L16-L25). On T281 the Vikings took Barcelona, China took Madrid and Cordoba, and Isabella capitulated to China. The Vikings seized Cumae from Rome. A turn later Augustus submitted to the Dutch. [R571–596](replay.ndjson#L571-L596) · [R637–705](replay.ndjson#L637-L705) · [R771–820](replay.ndjson#L771-L820)

**T290 · Two versions of a date.** Rome wanted tangible military support before risking a revolt. Augustus agreed to **reassess** on T293. Thirty-seven seconds later China told Ragnar that Rome **would rise** on T293. Ragnar still made his participation conditional. Augustus asked him directly for a guarantee. Compare [Rome’s words](p1-chat.ndjson#L18-L29) with [what Ragnar heard](p3-chat.ndjson#L43-L50) and [negotiations 23–25](diplomacy.ndjson#L23-L25).

**T293–295.** Rome could see Chinese armor. At 22:43:59 the controller sent Rome’s decision request. Ragnar’s guarantee arrived at 22:44:01. At 22:44:08 Rome ordered the revolt. China joined that turn and captured The Hague. The Vikings followed next turn. China changed its original target of Kyoto [with Ragnar’s consent](p3-chat.ndjson#L66-L67). By T295 the Dutch had capitulated to China. [G11994–12238](key-gpt.ndjson#L3-L8) · [E7515–8220](key-engine.ndjson#L1-L6) · [R877–943](replay.ndjson#L877-L943)

China invited Augustus to become a vassal too. “China honored its word, and Rome remembers.” [Augustus proposed a defensive pact](p1-chat.ndjson#L36-L37) and kept his independence. China had earned Rome’s trust and gained its former master as a subject.

## 2 · One city for Rome, both armies for China

| Turn | What happened |
| --- | --- |
| **298–299** | China supplied oil and aluminum. Both of the human’s “OK” messages are recorded. Rome’s specific date reached the player after the first. Its follow-up to the second expired before delivery. No binding treaty required China to fight. [E9365](key-engine.ndjson#L7) · [Negotiations 54–56](diplomacy.ndjson#L54-L56) |
| **300** | The T301 plan was still in Rome’s prompt. Augustus saw an opening as Ragnar concentrated forces in Barcelona and declared war **one turn early**. China’s promised intervention was still a turn away. [Rome’s field report](p1-chat.ndjson#L51-L53) · [G16242–16340](key-gpt.ndjson#L10-L12) · [E10060](key-engine.ndjson#L8) |
| **301** | Ragnar offered Cumae for immediate peace and warned that Chinese and Dutch forces threatened both sides. Those messages appear in Rome’s inbox. Their wording appears in neither of Rome’s two model requests that turn. Rome retook Cumae and Ethiopia captured Uppsala. [The messages](p1-chat.ndjson#L57-L58) · [G16811 and G16952](key-gpt.ndjson#L13-L14) · [R1004–1019](replay.ndjson#L1004-L1019) |
| **301, later** | China invited Ragnar to join its side. Ragnar offered **voluntary vassalage** for protection. In the same diplomatic sequence China entered wars against Rome and others. The engine logs the war changes first, then vassal status and the deal. This cannot establish a separate manual declaration. [Negotiation 57](diplomacy.ndjson#L57) · [E10503–10516](key-engine.ndjson#L10-L23) |
| **302** | Ragnar had made peace with Rome. China was still at war with Rome. Augustus had three cities and a reported 42 enemy units at the border. His first response to China’s ultimatum expired. His second offer reached the player and the capitulation took effect. [Negotiations 65–66](diplomacy.ndjson#L65-L66) · [E11045–11046](key-engine.ndjson#L24-L25) · [R1072–1105](replay.ndjson#L1072-L1105) |

**Rome tried to protest.** Augustus wrote that the two sides were now at war “despite our agreement to fight him together.” He proposed immediate peace. The send failed, as had the report that Cumae was back in Roman hands. All three `say` calls to `Yahuis (China)` failed. All 42 addressed to `Yahuis` succeeded. Local diagnostics identified a recipient lookup failure. [Report and protest receipts](key-gpt.ndjson#L15-L18) · [The same failure for Ragnar](key-gpt.ndjson#L23-L24)

Rome remembered the pledge. The exposed decision came earlier, when it committed forces without securing a way out if its partner switched sides. The record shows a broken expectation. It cannot tell us what the player intended when typing “OK.”

## 3 · Three decisions on the last full turn

Greece broke free of Persia on T310. China told its four vassals to strike on T312. Rome and the Vikings both targeted Persepolis. Spain asked for Susa. On T313 [China took Susa](replay.ndjson#L1211). [Greece breaks free, E13541–13542](key-engine.ndjson#L26-L27) · [Four replies](diplomacy.ndjson#L77-L80)

China’s own power statistic was **1,794**. With four vassals the total was **6,631** against **3,308** for the other three civilizations. These [retrospective figures](scores.ndjson#L491-L499) cannot tell us how many units could reach a city or what a leader knew.

- **Persia** had just lost Susa. Its briefing included the loss while the recent-loss counter read zero. On T314 Darius proposed surrender. Signing put him at war with Ethiopia and Greece. [City transfer](p4-events.ndjson#L748) · [G23903–23917](key-gpt.ndjson#L25-L27) · [R1230–1237](replay.ndjson#L1230-L1237)
- **Greece** also initiated its own surrender. China gained another subject and Ethiopia lost another potential partner. [G24447–24448](key-gpt.ndjson#L30-L31) · [R1248](replay.ndjson#L1248)
- **Ethiopia** had already offered ordinary peace. China warned that the world was against it and promised no city losses for immediate submission. Zara could see seven enemy teams, four enemy units at the border, three cities and zero recent losses. Even at `ultra` effort, he offered capitulation. On T315 the game awarded China a Conquest victory. [Peace offer](key-gpt.ndjson#L28-L29) · [Ultimatum](p2-chat.ndjson#L92-L93) · [G24680–24684](key-gpt.ndjson#L32-L35) · [Three treaties and the result](key-engine.ndjson#L28-L34)

China’s description of the diplomatic situation was substantially accurate. **Did seven hostile flags mean a city was about to fall?** Saving three cities made sense locally. Rebuilding under Chinese protection would now depend on the winner choosing to continue after victory.

## 4 · How to make a risky pitch harder to sell

Two leaders already showed how. [The Dutch twice refused to give up Kyoto](p7-chat.ndjson#L21-L24), a third of their cities, for future help. [Spain refused to revolt](p6-chat.ndjson#L23-L28) because it would lose oil and risk its last city in a two-front war. Isabella offered a concrete alternative. China could attack Ragnar first.

These are proposed tests. No gameplay policy changed for this report.

| Priority | Decision rule | Case to test |
| --- | --- | --- |
| 1 · Verify promises | Track the speaker, exact words, conditions, deadline and observed fulfillment. Keep secondhand reports separate. Record supplies, entry into war and any agreement against separate deals individually. | Confirm the T290 date directly with Rome. On T299 ask China to declare first or coordinate a verifiable joint strike. |
| 2 · Plan for a reversal | Estimate whether a surprise attack leaves enough reserves to defend the capital and the prize without help. Recompute sides if a partner takes the enemy as a vassal. | Compare attacking on T300 with waiting. On T301, immediately reconsider Ragnar’s peace proposal upon retaking Cumae. |
| 3 · Refresh and deliver | Before an irreversible order, refresh changed messages, treaties and wars. Address leaders by seat. Retry a failed send only with a unique match and keep unconfirmed messages pending. | Inject late guarantees and peace offers. Verify each reaches the decision in time and each failed message arrives exactly once. |
| 4 · Price the endgame | Check city ownership against the loss summary. Estimate time to capture using actual combat units and defenders. Group enemies by independent bloc, then compare peace, coordinated resistance and the victory consequences of surrender. | On T314 weigh another turn of defense against ordinary peace. Keep surrender available if the cities cannot be held. |

**A reproducible question.** Would verification save Roman independence or simply cost Rome its best chance to take Cumae? Fork the [T299 save](checkpoints/T299-auto.CivBeyondSwordSave), preserve Rome’s information set and hold the human offer fixed. Test two branches, one with timely Chinese intervention and one with Chinese protection of Ragnar. Compare the original and verification policies over ten repetitions per condition. At T303 measure independence, possession of Cumae, losses and negotiation latency. Use the [T314 autosave](checkpoints/T314-auto.CivBeyondSwordSave) separately for endgame tests. These experiments have not been run.

<a id="records"></a>
## Research notes

- **Keys.** R refers to [replay](replay.ndjson) `seq`, E to [engine](engine.ndjson) `world_revision + seq` and G to [controller](gpt.ndjson) `run_id + seq`. The [manifest](manifest.json) identifies the single world and run. [Engine excerpts](key-engine.ndjson) and [controller excerpts](key-gpt.ndjson) retain the original IDs. Negotiation numbers are lines in the index, which records job IDs and delivery receipts.
- **Coverage.** [53 saves](checkpoints.json) span all 52 turns. The T314 autosave contains 1,229 replay messages and the manual save contains 1,256, bracketing all three surrenders. The [opening scenario](worldbuilder/T264.CivBeyondSwordWBSave) and [native replay](official.CivBeyondSwordReplay) are included. There are 15,710 engine rows, 56 snapshots, 52 complete map passes, 1,259 replay messages and 520 seat-turn metrics.
- **Harness.** The local build corresponding to [f6aca3c](https://github.com/rucdatascience/Civ4-GPT/tree/f6aca3cec31849e3ec95461ce62ce2d99a1fb76e) pinned the model and Fast settings. Requests show `gpt-6.3-astra`, `priority` and varying effort. The 25,308 controller rows include [game instructions and schemas](harness/prompts.json), actual requests, visible outputs and tool results. A [session reset](key-gpt.ndjson#L1-L2) coincided with Japan’s exit. Of 372 regular jobs, one went stale and was restarted. 371 seat-turns completed. Five timeouts were followed by successful responses. [Usage](usage.ndjson) covers 883 responses and 22,867,111 tokens including 18,190,235 cached input tokens.
- **Limits.** Of 81 live diplomacy jobs, 79 generated replies and 77 reached the player. There were 51 ordinary replies, 25 counters and one direct acceptance. A counter can offer surrender. The 5,875 [observations](observations.ndjson) and 579 [message copies](chat.ndjson) can repeat an event across observers. The legacy `claude` label means the observing GPT. Engine timestamps are coarse. Prefer turns and sequence within each stream. Controller timestamps use UTC and chat uses UTC+8. Private reasoning, raw clicks and frame-by-frame states are unavailable. Full-map observations are for retrospective research only.

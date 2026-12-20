[简体中文](README.zh-CN.md) · [Match files](./) · [Project](../../README.md)

# Two vassals in 113 seconds. Only one got paid.

**Human player**　Yahuis · Holy Rome (Charlemagne, seat 0)　·　**Player and contributor on GitHub**　[@rucdatascience](https://github.com/rucdatascience)

On turn 378, the human ruler of Holy Rome demanded submission from the last two rivals. Mehmed II surrendered. Ramesses II sent back a price.

**Tiny Earth · 36 × 22 · Future Era · Quick · Turns 264–379.** [The roster](manifest.json) has one human (seat 0), six GPT rivals and barbarians. No standard AI controlled a rival civilization in this match. In chat and observation links, `5/90` means observer 5, local sequence 90. The official replay uses one sequence across the game.

## Two private conversations

On turn 372, Holy Rome urged the Ottoman leader to take Thebes. He agreed, asking for a quiet frontier. **Thirty-seven seconds after that request to take Thebes**, the human urged Egypt to attack Ottoman-held Akkad. Ramesses wanted Holy Rome to strike first from Babylon. [Ottoman chat 5/90–91](chat.ndjson#L196-L197) · [Egyptian chat 3/45–48](chat.ndjson#L80-L83)

The human took Akkad on turn 376. Philadelphia, Edirne and Barcelona fell on 377. Mehmed tried to buy peace, raising his offer from **300 to 500 to 570 gold**. He argued that an independent Ottoman army could still fight Egypt. None of those sums appears in a settled deal with Holy Rome. [Replay 2042–2098](replay.ndjson#L2042-L2098) · [Chat 5/92–105](chat.ndjson#L198-L211)

## Six seconds from peace to an offer of war

On turn 378, Egypt accepted **180 gold** from Mehmed for peace. Six seconds later, he offered **350 more** if Egypt attacked Holy Rome. Both sides logged proposal 25. Egypt’s refusal appears on turn 379, after both submissions. Counting that offer as a payment or a military alliance would change the story. [Ottoman observations 5/2697–2698](observations.ndjson#L5738-L5739) · [Egypt 3/1621–1623](observations.ndjson#L2626-L2628) · [Egypt 3/1652](observations.ndjson#L2657)

After Istanbul fell, Holy Rome pressed both leaders to submit. The [official replay](replay.ndjson#L2117-L2158) distinguishes the outcomes.

| Local time · turn 378 | Response | Confirmed terms |
| --- | --- | --- |
| 11:05:35 · Ottomans | “I offer Ottoman capitulation.” [Chat 5/106–107](chat.ndjson#L212-L213) | War ended. Holy Rome paid no gold. [Observations 5/2712–2714](observations.ndjson#L5753-L5755) |
| 11:07:28 · Egypt | Ramesses proposed a defensive pact. Faced with a threat to destroy his cities, he named a price for rebuilding. [Chat 3/55–58](chat.ndjson#L90-L93) | Holy Rome paid Egypt **1,500 gold** for voluntary vassalage. [Observations 3/1642–1645](observations.ndjson#L2647-L2650) |

“Voluntary” describes the treaty type. The human’s threat is in the transcript.

## What changed Mehmed’s mind?

His [power score](scores.ndjson#L902-L918) fell from 3,679 to 2,311 between turns 376 and 378. His diplomatic instructions also changed. [Reconstructed prompts](harness/prompts.json) place the switch from an independence objective to explicit consideration of submission at segment 5, during turn 378. The archive cannot isolate either effect or recover every model input. A useful test would replay the same pre-negotiation position under both policies and compare counteroffers across repeated runs.

[Compare the native saves](checkpoints.json) in order. Turn 378’s automatic save precedes the treaties. Its manual save follows both, with victory still pending. Turn 379 records **Conquest for Holy Rome** ([replay 2158](replay.ndjson#L2158)). The archive preserves 25 saves across 24 turns, with gaps between them.

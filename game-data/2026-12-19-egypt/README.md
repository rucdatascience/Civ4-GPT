# What could 500 gold buy from Asoka?

[中文战报](README.zh-CN.md) · [Match record](manifest.json) · [Save points](checkpoints.json)

**Human player**　Yahuis · Egypt (Hatshepsut, seat 1)　·　**Player and contributor on GitHub**　[@rucdatascience](https://github.com/rucdatascience)

On turn 225, the human playing Egypt sent India a warning.

> **Egypt** — “after we, he will rule you, stop him”
>
> **Asoka** — “I share your concern about China's growing power, but India cannot risk its independence in a premature war. What concrete protection can Egypt offer?”

China already had an offer on Asoka’s desk. **500 gold to declare war on Egypt.** Five turns later, China offered the same sum for something else entirely.

*Private chat `C2#105–106` and proposal `O2#1655`.*

### Seven civilizations on a 36 × 22 Earth

Hatshepsut’s Egypt was the human seat (1). GPT played Rome (0), India (2), China (3) and America (5). The built-in AI played Mongolia (4) and the Inca (6). The game ran at Quick speed on Noble difficulty. [Full settings](settings.json)

**Reading the evidence.** `R1606` means `seq=1606` in the [replay](replay.ndjson). `C2#105` and `O2#1655` identify a row by `observer=2` and its own `seq` in the [chat](chat.ndjson) and [observations](observations.ndjson) respectively. The observer is the seat that recorded a copy. Check the sender before attributing a line.

## Two requests for help

**Turns 26–30.** Genghis Khan sought peace from Qin, who refused. Mongolia then asked Asoka to enter the war. India declined. On that same turn China took Karakorum and Mongolia disappeared from the map. The Inca secured open borders with Washington on turn 19. He declared war on turn 53 and captured Cuzco on turn 58. Both built-in rivals were gone.

*China `O3#233,240` · India `O2#251,253` · America `O5#186–188` · `R334,387,744,778,848`*

**Turns 40–49.** When China took Delhi, India called Rome. Caesar asked Asoka to keep the southern front busy. India recovered Delhi. Rome took Karakorum and lost it one turn later. Caesar reported that he was withdrawing from Beijing. Both governments made peace with Qin on turn 49.

*India `C2#2,6` · Rome `C0#9,18` · `R492,573,628,671,712–713`*

## Ten turns to stop a spaceship

Washington launched on turn 109. Qin and Washington had discussed nonaggression through at least turn 120. By turn 111, Qin was privately coordinating a strike with Asoka for turn 116. India would bombard first, China would send aircraft, then India would fire its missiles.

> **Qin to Asoka, turn 116** — “Air strikes ordered. Fire your missiles now!”

The replay records both declarations of war. On turn 118, China’s combat log shows nine losses on the hill at (8,16) and two wins at Washington (8,15). **The capital held. America won the Space Race on turn 119, AD 1180.** China led the [score table](scores.ndjson) by 5,352 to America’s 3,934.

*America `O5#935,937` · China `C3#22–28,33,35,43`, `O3#1123–1133` · `R1596–1598,1606`*

## The winner asks for a city

Egypt and America signed a defensive pact on turn 122. On turn 205 Washington asked whether the Egyptian fleet off Chicago was just passing through. The same turn, Egypt declared war and seized Washington.

| Turn | What the parties put on the table | What the record confirms |
| --- | --- | --- |
| 207 | America wanted its capital back before a ceasefire. | Washington voted against the UN ceasefire. India voted for it. `C5#45` · `O5#1862` · `O2#1490` |
| 210–213 | Egypt demanded three cities. Washington countered with 500 gold. Later he raised a separate offer from 290 plus 50 per turn to 290 plus 65. | The log records counteroffers. Fighting continued. `C5#49–50,56–57` · `O5#1925,1977–1978` |
| 215 | China entered the war. Egypt asked “how to make peace” and Qin named 4,500 gold and a world map. | China recorded receipt of both. Peace came that turn. `C3#75–76` · `O3#2250` · `R1944–1945` |
| 216 | With New York under threat, Washington asked both China and India for a city of refuge. | Egypt captured New York. America was eliminated. `C5#60–61` · `R1998,2065` |

*Pact, fleet and invasion · `R1622,1771–1772` · `C5#40`*

## The price of independence

India had already refused Chinese vassalage and secured a defensive pact instead. It had also offered Washington 900 gold for Boston. Washington refused. On turn 224, Qin told Asoka, “Boston is yours to pursue.”

On turn 225, Egypt sent its warning. **On turn 226, India accepted China’s 500 gold and declared war.** Both sides recorded the exchange. India took Boston on turn 228. Egypt fell on turn 230.

*India `C2#87–90,100–106`, `O2#1520–1521,1534,1670–1672` · China `O3#2535` · `R2193,2340,2560`*

Qin offered 400 gold for Indian submission, then **500 gold for the same concession**. Asoka declined both, proposed nonaggression through turn 245 and offered 250 gold for another defensive pact. Qin cancelled open borders and attacked on turn 231. Boston fell again. By turn 232 India was gone.

*India `C2#107`, `O2#1730,1742,1744` · China `O3#2648,2688,2715,2717–2718` · `R2576–2577,2672,2725`*

China stood alone among the seven civilizations with 9,046 points on turn 235. The [last manual save](checkpoints/T235-manual.CivBeyondSwordSave) still names America as the official winner.

## What can this game tell us?

- **How current was the diplomacy?** India cited its pact with China in declining Egypt’s overture (`C2#104`). Its own log had already recorded the pact ending (`O2#1660,1662`). Stale information and diplomatic rhetoric are both plausible. The records cannot establish motive.
- **What might have saved India?** Compare the two 500-gold decisions. A possible experiment is to branch from the [turn 226 checkpoint](checkpoints/T226-auto.CivBeyondSwordSave) and vary the response to the later vassal offers. Any continuation would be a new run.

The [official replay](official.CivBeyondSwordReplay) ends at `R1607`. Later entries through turn 235 come from the save. The 34 checkpoints cover 31 turns. Observer logs can duplicate events, and the archive contains neither a complete order history nor private model reasoning. This historical match continued after the human was eliminated. It does not demonstrate the behavior of every later mod version.

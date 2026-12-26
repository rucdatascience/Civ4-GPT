"""Validate human/GPT offers against the currently loaded Beyond the Sword game."""

import re


MAX_INT = 2147483647
MONEY = ("gold", "gold_per_turn")
COMMON_TREATIES = ("peace", "open_borders", "defensive_pact")
MUTUAL = COMMON_TREATIES + ("permanent_alliance",)
SUBMISSION = ("vassal", "surrender")
SIMPLE = MUTUAL + SUBMISSION + ("map",)
TEAM = ("war", "peace_with", "embargo")
INDEXED = {
	"tech": "getNumTechInfos", "resource": "getNumBonusInfos",
	"civic": "getNumCivicInfos", "religion": "getNumReligionInfos",
}
ITEM_ID = re.compile(r"\A([a-z_]+)(?::(0|[1-9][0-9]{0,9}))?\Z")


def parties(B, seat, human):
	limit = B.gc.getMAX_CIV_PLAYERS()
	for number in (seat, human):
		if type(number) not in (int, long) or not 0 <= number < limit:
			raise ValueError("Invalid trade participant.")
	if seat == human:
		raise ValueError("A trade needs two different civilizations.")
	gpt, person = B.gc.getPlayer(seat), B.gc.getPlayer(human)
	if not (gpt.isAlive() and person.isAlive() and person.isHuman()) or gpt.isHuman():
		raise ValueError("The trade participants are no longer available.")
	gptTeam, humanTeam = gpt.getTeam(), person.getTeam()
	team = B.gc.getTeam(gptTeam)
	if gptTeam == humanTeam or not team.isHasMet(humanTeam):
		raise ValueError("These civilizations cannot negotiate with one another.")
	return team.isAtWar(humanTeam)


def itemPair(kind, data):
	if not isinstance(kind, basestring) or type(data) not in (int, long):
		raise ValueError("Invalid trade item.")
	if kind in SIMPLE and data == -1:
		return kind, data
	if kind in MONEY and 0 < data <= MAX_INT:
		return kind, data
	if (kind in INDEXED or kind in TEAM or kind == "city") and 0 <= data <= MAX_INT:
		return kind, data
	raise ValueError("Invalid or unsupported trade item.")


def originalPairs(items):
	if not isinstance(items, (list, tuple)):
		raise ValueError("Invalid original trade terms.")
	result = []
	for item in items:
		if not isinstance(item, (list, tuple)) or len(item) != 2:
			raise ValueError("Invalid original trade item.")
		result.append(itemPair(item[0], item[1]))
	return result


def itemId(item):
	kind, data = item
	if kind in SIMPLE:
		return kind
	return "%s:%d" % item


def parseIds(ids):
	if not isinstance(ids, (list, tuple)):
		raise ValueError("Trade terms must be a list of item IDs.")
	result = []
	for identifier in ids:
		if not isinstance(identifier, basestring) or len(identifier) > 32:
			raise ValueError("Invalid trade item ID.")
		match = ITEM_ID.match(identifier)
		if not match:
			raise ValueError("Invalid trade item ID.")
		kind, value = match.groups()
		if value is None:
			data = -1
		else:
			data = int(value)
		result.append(itemPair(kind, data))
	return result


def moneyLimit(B, giver, taker, kind):
	player = B.gc.getPlayer(giver)
	if kind == "gold":
		return min(player.getGold(), MAX_INT - B.gc.getPlayer(taker).getGold())
	# canTradeItem checks the trading unlock, not what the diplomacy screen allows per turn.
	return min(player.AI_maxGoldPerTurnTrade(taker), MAX_INT)


def checkItem(B, giver, taker, item):
	kind, data = item
	if kind in SUBMISSION:
		# The giver becomes the subject. B.checkItem checks the current seats,
		# rules and native denial for either direction.
		player = B.gc.getPlayer(giver)
		atWar = B.gc.getTeam(player.getTeam()).isAtWar(B.gc.getPlayer(taker).getTeam())
		if bool(atWar) != (kind == "surrender"):
			raise ValueError("Use surrender during war or vassal during peace.")
	if kind in INDEXED and data >= getattr(B.gc, INDEXED[kind])():
		raise ValueError("Unknown trade item.")
	if kind in MONEY and data > moneyLimit(B, giver, taker, kind):
		raise ValueError("The amount exceeds the current trade limit.")
	if kind == "city":
		city = B.gc.getPlayer(giver).getCity(data)
		if not city or city.isNone() or city.getOwner() != giver:
			raise ValueError("The offering civilization no longer owns that city.")
	if kind in TEAM:
		if data >= B.gc.getMAX_CIV_PLAYERS():
			raise ValueError("Unknown trade target.")
		target = B.gc.getPlayer(data)
		team = target.getTeam()
		giverTeam = B.gc.getPlayer(giver).getTeam()
		takerTeam = B.gc.getPlayer(taker).getTeam()
		if not target.isAlive() or team in (giverTeam, takerTeam) or not (
				B.gc.getTeam(giverTeam).isHasMet(team) and B.gc.getTeam(takerTeam).isHasMet(team)):
			raise ValueError("The proposed third party is unavailable.")
	try:
		B.checkItem(giver, taker, item)
	except Exception:
		raise ValueError("The game no longer allows one of these trade items.")


def canTrade(B, giver, taker, item):
	try:
		checkItem(B, giver, taker, item)
	except ValueError:
		return False
	return True


def counterItem(item, original):
	return item in original or item[0] in ("tech", "resource", "map") + MONEY + COMMON_TREATIES + SUBMISSION


def catalogSide(B, giver, taker, original, otherOriginal):
	items = [("tech", i) for i in range(B.gc.getNumTechInfos())]
	items.extend([("resource", i) for i in range(B.gc.getNumBonusInfos())])
	items.extend([(kind, -1) for kind in ("map",) + COMMON_TREATIES])
	items.extend([(kind, -1) for kind in SUBMISSION])
	items.extend([item for item in original if item[0] not in MONEY])
	items.extend([item for item in otherOriginal if item[0] in MUTUAL])
	result = []
	for kind in MONEY:
		maximum = moneyLimit(B, giver, taker, kind)
		if maximum >= 1 and canTrade(B, giver, taker, (kind, 1)):
			label = "Gold"
			if kind == "gold_per_turn":
				label = "Gold per turn"
			result.append({"id": kind + ":amount", "label": label, "min": 1, "max": maximum})
	for item in sorted(set(items)):
		if not canTrade(B, giver, taker, item):
			continue
		if item[0] in MUTUAL and not canTrade(B, taker, giver, item):
			continue
		label = B.itemText(item, giver)
		if item[0] in SUBMISSION:
			target = "the human player"
			if B.gc.getPlayer(giver).isHuman():
				target = "the GPT leader"
			if item[0] == "vassal":
				label = "Become a voluntary vassal of " + target
			else:
				label = "Capitulate to %s and end this war" % target
		result.append({"id": itemId(item), "label": label})
	return result


def validateSide(B, giver, taker, items):
	seen = set()
	for kind, data in items:
		checkItem(B, giver, taker, (kind, data))
		key = (kind, data)
		if kind in MONEY or kind == "religion":
			key = (kind, None)
		elif kind in TEAM:
			key = (kind, B.gc.getPlayer(data).getTeam())
		elif kind == "civic":
			key = (kind, B.gc.getCivicInfo(data).getCivicOptionType())
		if key in seen:
			raise ValueError("A trade side contains duplicate or conflicting items.")
		seen.add(key)


def validateDeal(B, seat, human, atWar, humanGives, gptGives):
	if not (humanGives or gptGives):
		raise ValueError("A deal needs at least one item.")
	humanKinds = set([item[0] for item in humanGives])
	gptKinds = set([item[0] for item in gptGives])
	mutual = set(MUTUAL)
	if humanKinds.intersection(mutual) != gptKinds.intersection(mutual):
		raise ValueError("A mutual treaty must appear on both sides.")
	submissions = [item for item in humanGives + gptGives if item[0] in SUBMISSION]
	if len(submissions) > 1 or (submissions and gptKinds.intersection(mutual)):
		raise ValueError("The deal contains conflicting agreements.")
	if atWar and not ("peace" in gptKinds or "surrender" in humanKinds or "surrender" in gptKinds):
		raise ValueError("A wartime deal needs a peace treaty or a capitulation.")
	validateSide(B, human, seat, humanGives)
	validateSide(B, seat, human, gptGives)


def catalog(B, seat, human, gives, wants):
	"""Show currently tradable terms and the IDs from the human's original offer."""
	atWar = parties(B, seat, human)
	humanGives, gptGives = originalPairs(gives), originalPairs(wants)
	try:
		validateDeal(B, seat, human, atWar, humanGives, gptGives)
		available = True
	except ValueError:
		available = False
	return {
		"gpt_gives": catalogSide(B, seat, human, gptGives, humanGives),
		"human_gives": catalogSide(B, human, seat, humanGives, gptGives),
		"requested_gpt_gives": [itemId(item) for item in gptGives],
		"offered_human_gives": [itemId(item) for item in humanGives],
		"original_available": available, "at_war": atWar,
	}


def resolve(B, seat, human, gives, wants, decision, gpt_gives, human_gives):
	"""Return the exact terms to confirm, in executeDeal(human, seat, ...) order."""
	atWar = parties(B, seat, human)
	oldHuman, oldGpt = originalPairs(gives), originalPairs(wants)
	if decision == "accept":
		humanGives, gptGives = oldHuman, oldGpt
	elif decision == "counter":
		humanGives, gptGives = parseIds(human_gives), parseIds(gpt_gives)
		for items, original in ((humanGives, oldHuman), (gptGives, oldGpt)):
			for item in items:
				# A specialised agreement can only carry over from the original offer.
				if not counterItem(item, original) and not (
						item[0] in MUTUAL and item in oldHuman + oldGpt):
					raise ValueError("A specialised item is outside the original offer.")
	else:
		raise ValueError("The trade decision must be accept or counter.")
	validateDeal(B, seat, human, atWar, humanGives, gptGives)
	return humanGives, gptGives

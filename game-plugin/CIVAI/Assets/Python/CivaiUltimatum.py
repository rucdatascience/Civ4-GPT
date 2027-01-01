"""Coercive tribute after capitulation. BtS Python 2.4, single player only.

One outstanding choice per subject. The native save carries the request, never
a permission to transfer anything. All irreversible operations run on the
game thread in response to an explicit, validated subject action.
"""
import os
from binascii import hexlify
import CivaiSovereignty as Rules

KINDS = ("city", "resource", "gold", "tech")
MARK = "\nCIVAI_TRIBUTE_V1="
MAX_INT = 2147483647


def number(v):
	return type(v) in (int, long) and 0 <= v <= MAX_INT


def _load(B):
	# Preserve existing scenario data byte-for-byte. Never run or unpickle
	# anything from a save. Branching and quickloads restore the exact choice.
	game = B.gc.getGame()
	if not hasattr(game, "getScriptData"):
		return "", {}
	raw = game.getScriptData() or ""
	pos = raw.rfind(MARK)
	if pos < 0:
		return raw, {}
	try:
		data = raw[pos+len(MARK):]
		if len(data) <= 65536:
			rows = B.fromJson(data)
			if isinstance(rows, dict):
				return raw[:pos], rows
	except Exception:
		pass
	raise ValueError("Cannot read saved tribute requests.")


def _store(B, subject, row):
	game = B.gc.getGame()
	prefix, rows = _load(B)
	rows[str(subject)] = row
	data = B.toJson(rows)
	if len(data) > 65536:
		raise ValueError("Cannot save this tribute request.")
	value = prefix + MARK + data
	game.setScriptData(value)
	if game.getScriptData() != value:
		raise ValueError("Could not save this choice.")


def _participant(B, seat):
	gc = B.gc
	if not number(seat) or seat >= gc.getMAX_CIV_PLAYERS():
		return False
	p = gc.getPlayer(seat)
	if not p.isAlive() or p.isMinorCiv() or p.isHuman() != gc.getTeam(p.getTeam()).isHuman():
		return False
	if p.isHuman():
		return gc.getGame().getActivePlayer() == seat
	return B.isAgent(seat) and p.isClaude()


def _actor(B, seat, agent=False):
	if (not B.gameReady() or not B.engineReady() or B.gc.getGame().isGameMultiPlayer()
			or not _participant(B, seat) or not B.gc.getPlayer(seat).isTurnActive()):
		raise ValueError("Only the active participant may decide.")
	if B.gc.getPlayer(seat).isHuman():
		if agent and not (hasattr(B, "Pilot") and B.Pilot.acting(B, seat)):
			raise ValueError("A GPT order cannot answer for a human.")
	elif seat != B.getClaudePlayer() or not B.engineControl():
		raise ValueError("Wrong acting GPT seat.")


def _treaty(B, master, subject, key):
	import CivaiPolitics as Politics
	if not number(key) or not _participant(B, master) or not _participant(B, subject):
		raise ValueError("Both parties must be living human or GPT players.")
	d, info = Rules.findDeal(B, subject, key)
	if info["other"] != master or info["role"] != "subject" or info["kind"] != "surrender":
		raise ValueError("Only a master may demand tribute from a capitulated vassal.")
	reason = Politics.revoltBlock(B, subject, info)
	if reason:
		raise ValueError(reason)
	return d, info


def _identity(item):
	return tuple([item.get(k) for k in ("kind", "id", "x", "y", "acquired", "last_city")])


def cityBundle(items):
	"""One ultimatum, one decision. Preserve the single-city save format."""
	if not items:
		raise ValueError("Select at least one city.")
	cities, seen = [], set()
	for city in items:
		if (not isinstance(city, dict) or city.get("kind") != "city" or "cities" in city
				or not number(city.get("id")) or city["id"] in seen):
			raise ValueError("Choose distinct cities from the same vassal.")
		if len(items) > 1 and city.get("last_city") is not False:
			raise ValueError("The last city requires a separate decision.")
		seen.add(city["id"])
		cities.append(dict(city))
	if len(cities) == 1:
		return cities[0]
	return {"kind":"city", "last_city":False, "cities":cities,
		"name":u", ".join([c["name"] for c in cities])}


def _city(B, master, subject, c):
	gc, game = B.gc, B.gc.getGame()
	m, p = gc.getPlayer(master), gc.getPlayer(subject)
	last = p.getNumCities() == 1
	if (not c or c.isNone() or c.getOwner() != subject or (c.isCapital() and not last)
			or (last and not hasattr(game, "civaiCedeLastCity"))
			or game.getMaxCityElimination() or not c.isRevealed(m.getTeam(), False)
			or (m.isHuman() and game.isOption(B.GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE))):
		return None
	return {"kind":"city", "last_city":last, "id":c.getID(), "name":c.getName(), "pop":c.getPopulation(),
		"x":c.getX(), "y":c.getY(), "acquired":c.getGameTurnAcquired()}


def _item(B, master, subject, kind, i):
	gc = B.gc
	src, dst = gc.getPlayer(subject), gc.getPlayer(master)
	if not number(i) or kind not in KINDS:
		return None
	if kind == "city":
		c = src.getCity(i)
		if c and not c.isNone() and c.getID() == i:
			return _city(B, master, subject, c)
		return None
	if kind == "resource":
		if i >= gc.getNumBonusInfos() or src.getNumTradeableBonuses(i) < 1:
			return None
	elif kind == "tech":
		if (i >= gc.getNumTechInfos() or not gc.getTeam(src.getTeam()).isHasTech(i)
				or gc.getTeam(dst.getTeam()).isHasTech(i)):
			return None
	elif not 0 < i <= min(src.getGold(), MAX_INT-dst.getGold()):
		return None
	# False checks the game's rules (including network and obsolescence),
	# leaving the decision to the actual subject instead of the default AI.
	if not src.canTradeItem(master, B.tradeData((kind,i)), False):
		return None
	if kind == "resource":
		return {"kind":kind, "id":i, "name":gc.getBonusInfo(i).getDescription(),
			"copies":src.getNumTradeableBonuses(i)}
	if kind == "tech":
		return {"kind":kind, "id":i, "name":gc.getTechInfo(i).getDescription()}
	return {"kind":kind, "id":i, "amount":i, "name":u"%d gold" % i}


def _validate(B, master, subject, item):
	# Resolve every stored identity before transferring even the first city.
	# Never silently drop a stale entry or use names to identify cities.
	if "cities" not in item:
		live = _item(B, master, subject, item.get("kind"), item.get("id"))
		if not live or _identity(item) != _identity(live):
			raise ValueError("The requested tribute is no longer available.")
		return live
	selected = item["cities"]
	if (item.get("kind") != "city" or "id" in item or item.get("last_city") is not False
			or not isinstance(selected, list) or len(selected) < 2
			or len(selected) >= B.gc.getPlayer(subject).getNumCities()):
		raise ValueError("The city list is no longer valid. Reopen Vassals.")
	live = []
	for saved in selected:
		if (not isinstance(saved, dict) or saved.get("kind") != "city" or "cities" in saved
				or saved.get("last_city") is not False):
			raise ValueError("Only ordinary cities may be requested together.")
		current = _item(B, master, subject, "city", saved.get("id"))
		if not current or _identity(saved) != _identity(current):
			raise ValueError("A selected city changed. The entire demand has expired.")
		live.append(current)
	return cityBundle(live)


def _list(B, master, subject, kind):
	gc = B.gc
	p = gc.getPlayer(subject)
	if kind == "city":
		result = []
		c, it = p.firstCity(False)
		while c and not c.isNone():
			row = _city(B, master, subject, c)
			if row:
				result.append(row)
			c, it = p.nextCity(it, False)
		result.sort(key=lambda row:(-row["pop"], row["id"]))
		return result
	if kind == "resource":
		ids = range(gc.getNumBonusInfos())
	elif kind == "tech":
		ids = range(gc.getNumTechInfos())
	elif kind == "gold":
		total = min(p.getGold(), MAX_INT-gc.getPlayer(master).getGold(), MAX_INT)
		ids = sorted(set([max(1,total//4), max(1,total//2), total]))
	else:
		raise ValueError("Unknown tribute type.")
	return [r for r in [_item(B, master, subject, kind, i) for i in ids] if r]


def _record(B, kind, demand, actor, detail=u""):
	master, subject = demand["master"], demand["subject"]
	item = demand["item"]
	data = {"master":master, "subject":subject, "deal":demand["deal"], "token":demand["token"],
		"issued":demand["turn"], "item":item, "detail":detail}
	B.research("tribute", kind, data, actor)
	for seat in (master, subject):
		try:
			if B.isAgent(seat):
				if kind == "tribute_complied":
					B.asSeatOf(seat, B.refreshSnapshot)
				B.asSeatOf(seat, B.writeEvent, kind, dict(data))
			if B.gc.getPlayer(seat).isHuman() and B.gc.getGame().getActivePlayer() == seat:
				text = {"tribute_demand":u"%s demands %s from %s. Awaiting a decision.",
					"tribute_complied":u"%s received %s from %s. The vassal treaty continues.",
					"tribute_revolt":u"%s demanded %s. %s refused and rose in revolt.",
					"tribute_void":u"%s demanded %s from %s. The demand is no longer active."}[kind]
				if item.get("last_city"):
					if kind == "tribute_complied":
						text = u"%s received the last city, %s. %s surrendered and left the game."
					elif kind == "tribute_demand":
						text = u"%s demands the last city, %s. Surrender would eliminate %s."
				text = (text % (B.realName(master), item["name"], B.realName(subject))) + u" " + detail
				text = text.replace(u"<",u"(").replace(u">",u")")
				B.CyInterface().addImmediateMessage(text, "")
				B.Notices.note(B, seat, text, u"Tribute")
		except Exception, err:
			B.log("Tribute notification failed: %s" % err)


def _resolve(B, subject, demand, kind, actor, detail=u""):
	_store(B, subject, {"turn":B.gc.getGame().getGameTurn()})
	_record(B, kind, demand, actor, detail)


def pending(B, subject):
	"""No global queue. Discard a stale request, never charge a substitute."""
	row = _load(B)[1].get(str(subject))
	if not isinstance(row, dict) or not row.get("token"):
		return None
	m = row.get("master")
	item = row.get("item")
	if (row.get("subject") != subject or not number(m) or m >= B.gc.getMAX_CIV_PLAYERS()
			or not isinstance(item, dict) or not number(row.get("turn"))
			or not isinstance(row.get("token"), basestring) or not row["token"].isalnum()):
		return None
	# Control flags are restored seat by seat on load. A brief delay
	# between two registrations must not cancel the saved ultimatum.
	if hasattr(B, "selectionReady") and not B.selectionReady():
		return None
	for seat in (m, subject):
		p = B.gc.getPlayer(seat)
		if p.isAlive() and not p.isHuman() and B.isAgent(seat) and not p.isClaude():
			return None
	try:
		d, info = _treaty(B, m, subject, row.get("deal"))
		if row.get("since") != d.getInitialGameTurn() or row["turn"] > B.gc.getGame().getGameTurn():
			raise ValueError("The treaty has changed.")
		live = _validate(B, m, subject, item)
	except ValueError, err:
		_resolve(B, subject, row, "tribute_void", None, u"%s" % err)
		return None
	row["item"] = live
	return row


def block(B, master, info):
	try:
		_actor(B, master)
		if (info.get("role") != "master" or info.get("kind") != "surrender"
				or info.get("revision") != B.g_worldRevision or info.get("turn") != B.gc.getGame().getGameTurn()):
			raise ValueError("This demand window has expired. Reopen Vassals.")
		subject = info["other"]
		_treaty(B, master, subject, info["deal"])
		if pending(B, subject):
			return u"Your vassal has yet to answer the last ultimatum."
		if _load(B)[1].get(str(subject), {}).get("turn") == info["turn"]:
			return u"Wait until next turn to demand more from this vassal."
	except ValueError, err:
		return u"%s" % err
	return None


def items(B, master, info, kind):
	if block(B, master, info):
		return []
	return _list(B, master, info["other"], kind)


def demand(B, master, info, item):
	reason = block(B, master, info)
	if reason:
		raise ValueError(reason)
	subject = info["other"]
	d, terms = _treaty(B, master, subject, info["deal"])
	live = _validate(B, master, subject, item)
	row = {"token":hexlify(os.urandom(6)), "turn":info["turn"], "master":master, "subject":subject,
		"deal":info["deal"], "since":d.getInitialGameTurn(), "item":live}
	_store(B, subject, row)
	_record(B, "tribute_demand", row, master)
	return row


def _received(B, master, city):
	current = B.CyMap().plot(city["x"], city["y"]).getPlotCity()
	return current and not current.isNone() and current.getOwner() == master


def _transfer(B, row):
	gc, master, subject = B.gc, row["master"], row["subject"]
	dst, src = gc.getPlayer(master), gc.getPlayer(subject)
	item = row["item"]
	kind = item["kind"]
	if kind == "city":
		if item.get("last_city"):
			return (gc.getGame().civaiCedeLastCity(subject, master, item["id"], item["x"], item["y"], item["acquired"])
				and not src.isAlive())
		# acquireCity destroys the old object. Never cache native pointers
		# across another city's synchronous transfer callbacks.
		verified = _validate(B, master, subject, item)
		cities = verified.get("cities", [verified])
		before, after = src.getNumCities(), dst.getNumCities()
		for city in cities:
			_validate(B, master, subject, city)
			dst.acquireCity(src.getCity(city["id"]), False, True)
			if not _received(B, master, city):
				return False
		return (src.getNumCities() == before - len(cities) and dst.getNumCities() == after + len(cities)
			and not [c for c in cities if not _received(B, master, c)])
	i = item["id"]
	if kind == "resource":
		exported, imported = src.getBonusExport(i), dst.getBonusImport(i)
	elif kind == "gold":
		before, after = src.getGold(), dst.getGold()
	pair = (kind, i)
	if not src.implementDealText(master, B.engineText([pair]), ""):
		return False
	if kind == "resource":
		ok = src.getBonusExport(i) > exported and dst.getBonusImport(i) > imported
	elif kind == "tech":
		ok = gc.getTeam(dst.getTeam()).isHasTech(i)
	else:
		ok = src.getGold() == before-i and dst.getGold() == after+i
	if ok:
		B.research("deal", subject, master, [pair], [])
	return ok


def answer(B, subject, demand, choice, confirm=False):
	import CivaiPolitics as Politics
	_actor(B, subject)
	row = pending(B, subject)
	if not row or demand.get("token") != row["token"] or choice not in ("comply","revolt"):
		raise ValueError("No such active choice for this subject.")
	last = choice == "comply" and bool(row["item"].get("last_city"))
	if last is not confirm:
		raise ValueError("Surrendering the last city requires separate, explicit confirmation of elimination.")
	master = row["master"]
	d, info = _treaty(B, master, subject, row["deal"])
	# Consume before entering native code. Synchronous callbacks, including
	# autosaves and repeat clicks, cannot cause a second execution.
	_store(B, subject, {"turn":B.gc.getGame().getGameTurn()})
	try:
		if choice == "revolt":
			result = Politics._revolt(B, d, info, subject, master)
		else:
			if not _transfer(B, row):
				raise ValueError("The engine did not confirm the requested tribute.")
			result = {"war":False, "subject":subject, "master":master, "item":row["item"]}
	except Exception:
		detail = u"Action could not be confirmed. Check the current game state."
		# A native callback may fail after ownership changed. Never replay
		# an order or pretend that a reverse trade can undo these effects.
		if choice == "comply" and "cities" in row["item"]:
			try:
				moved = [c for c in row["item"]["cities"] if _received(B, master, c)]
				if moved:
					detail += u" Now held by the master: " + u", ".join([c["name"] for c in moved])
			except Exception:
				pass
		_record(B, "tribute_void", row, subject, detail)
		raise
	if last:
		result["eliminated"] = True
	result["choice"] = choice
	kind = choice == "revolt" and "tribute_revolt" or "tribute_complied"
	_record(B, kind, row, subject, result.get("warning", u""))
	return result


def _menu(B, master, subject, turn):
	# Human menus show every item. Bound the model context to two options
	# per kind, rotating a second choice as the campaign advances.
	result = []
	for kind in KINDS:
		rows = _list(B, master, subject, kind)
		if rows:
			result.append(rows[0])
		if len(rows) > 1:
			result.append(rows[1+turn%(len(rows)-1)])
	return result


def brief(B, me, result):
	game = B.gc.getGame()
	if not hasattr(game, "getScriptData"):
		return
	if result.get("subject"):
		request = pending(B, me)
		if request:
			result["tribute_ultimatum"] = request
			result["review"] = "Answer the ultimatum first. Comply and remain a vassal, or refuse and revolt at war."
			if request["item"].get("last_city"):
				result["review"] = "Final city. Compliance eliminates us. Assess real chances to survive by revolt versus the cost in lives."
			elif "cities" in request["item"]:
				result["review"] = "One ultimatum. Assess the combined loss of all listed cities. Comply with all or keep them and revolt at war."
	for entry in result.get("releases", []):
		if entry["kind"] != "surrender":
			continue
		other = entry["subject"]
		request = pending(B, other)
		if request and request["master"] == me:
			entry["demand_pending"] = {"token":request["token"], "item":request["item"]}
			continue
		info = dict(entry, other=other, role="master", revision=B.g_worldRevision, turn=game.getGameTurn())
		if not block(B, me, info):
			rows = _menu(B, me, other, info["turn"])
			if rows:
				entry["demand_items"] = rows


def issueOrder(B, args):
	master = B.getClaudePlayer()
	_actor(B, master, True)
	multiple = sorted(args.keys()) == ["deal", "ids", "kind", "subject"]
	if multiple:
		ids = args["ids"]
		if (args["kind"] != "city" or not isinstance(ids, list) or len(ids) < 2
				or [i for i in ids if not number(i)] or len(set(ids)) != len(ids)):
			raise ValueError("Select distinct listed city IDs.")
	elif sorted(args.keys()) != ["deal", "id", "kind", "subject"] or not number(args["id"]):
		raise ValueError("Specify a listed tribute item, subject and treaty.")
	if args["kind"] not in KINDS or not number(args["subject"]) or not number(args["deal"]):
		raise ValueError("Specify a listed tribute item, subject and treaty.")
	turn, subject = B.gc.getGame().getGameTurn(), args["subject"]
	info = {"kind":"surrender", "role":"master", "other":subject, "revision":B.g_worldRevision,
		"turn":turn, "deal":args["deal"]}
	reason = block(B, master, info)
	if reason:
		raise ValueError(reason)
	menu = _menu(B, master, subject, turn)
	if multiple:
		available = dict([(c["id"], c) for c in menu if c["kind"] == "city"])
		if [i for i in ids if i not in available]:
			raise ValueError("Choose only cities in the current tribute menu.")
		return demand(B, master, info, cityBundle([available[i] for i in ids]))
	for item in menu:
		if args["kind"] == item["kind"] and args["id"] == item["id"]:
			return demand(B, master, info, item)
	raise ValueError("Choose an item in the current tribute menu.")


def answerOrder(B, args):
	me = B.getClaudePlayer()
	_actor(B, me, True)
	if B.gc.getPlayer(me).isHuman():
		row = pending(B, me)
		if row and row["item"].get("last_city"):
			raise ValueError("Only the human can answer a final-city demand.")
	if sorted(args.keys()) not in (["choice","token"], ["choice","confirm_elimination","token"]):
		raise ValueError("Specify the exact ultimatum token and your decision.")
	return answer(B, me, args, args["choice"], args.get("confirm_elimination",False))


def cancel(B, subject):
	# A release chosen by the master, a separate revolt or treaty expiry
	# cannot leave a collectible debt behind on a replacement treaty.
	try:
		row = _load(B)[1].get(str(subject))
		if isinstance(row, dict) and row.get("token"):
			_resolve(B, subject, row, "tribute_void", None, u"The treaty ended.")
	except Exception, err:
		B.log("Tribute cancellation failed: %s" % err)


def awaitingHuman(B):
	# Dismissing the popup allows map inspection, never an implicit answer.
	# Only gate manual end-turn controls. A model timeout cannot stall play.
	try:
		game = B.gc.getGame()
		h = game.getActivePlayer()
		if (not B.gameReady() or game.isGameMultiPlayer() or not number(h) or h >= B.gc.getMAX_CIV_PLAYERS()
				or not hasattr(game,"getScriptData") or MARK not in (game.getScriptData() or "")):
			return False
		player = B.gc.getPlayer(h)
		return bool(player.isHuman() and player.isAlive() and player.isTurnActive() and pending(B,h))
	except Exception:
		return False

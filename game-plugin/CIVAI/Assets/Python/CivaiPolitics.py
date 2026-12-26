"""Human and GPT treaties, peaceful releases, threat summaries and revolts."""
import CivaiSovereignty as Rules
import CivaiUltimatum as Tribute

SUBMISSION = ("vassal", "surrender")
# A live UI request is advice for the master's next decision, never consent.
# Match both seats, a full native treaty ID, the current world and turn.
_releaseRequests = {}


def hasSubmission(items):
	for item in items:
		if item and item[0] in SUBMISSION:
			return True
	return False


def canSubmit(B, giver, taker, kind):
	if kind not in SUBMISSION or not B.engineReady():
		return False
	gc = B.gc
	if gc.getGame().isOption(B.GameOptionTypes.GAMEOPTION_NO_VASSAL_STATES):
		return False
	if min(giver, taker) < 0 or max(giver, taker) >= gc.getMAX_CIV_PLAYERS():
		return False
	p, q = gc.getPlayer(giver), gc.getPlayer(taker)
	if not p.isAlive() or not q.isAlive() or p.isMinorCiv() or q.isMinorCiv():
		return False
	a, b = p.getTeam(), q.getTeam()
	t, master = gc.getTeam(a), gc.getTeam(b)
	if a == b or t.isAVassal() or master.isAVassal():
		return False
	if t.isHuman():
		# Only the local human can offer their own team to an active GPT.
		game = gc.getGame()
		if (not p.isHuman() or game.isGameMultiPlayer() or game.getActivePlayer() != giver
				or master.isHuman() or not B.isAgent(taker) or not q.isClaude()):
			return False
	if not t.isHasMet(b) or not p.canContact(taker) or not master.isVassalStateTrading():
		return False
	if bool(t.isAtWar(b)) != (kind == "surrender"):
		return False
	# False checks the trade itself. True also checks third-party war
	# obligations. The CIVAI SDK lets GPT decide its own willingness.
	td = B.tradeData((kind, -1))
	return p.canTradeItem(taker, td, False) and p.canTradeItem(taker, td, True)


def validateSubmission(B, a, b, give, get):
	terms = [(a, b, x[0]) for x in give if x[0] in SUBMISSION]
	terms.extend([(b, a, x[0]) for x in get if x[0] in SUBMISSION])
	if not terms:
		return None
	if len(terms) != 1 or [x for x in give + get if x[0] in ("permanent_alliance", "peace", "defensive_pact", "open_borders")]:
		raise ValueError("Only one side can submit. Omit other treaties, including peace.")
	giver, taker, kind = terms[0]
	if not canSubmit(B, giver, taker, kind):
		raise ValueError("The proposed vassal relationship is no longer legal.")
	return terms[0]


def revoltBlock(B, me, info):
	"""Predict the engine's war checks after the subject deal is gone."""
	gc = B.gc
	if info.get("role") != "subject" or not info.get("active"):
		return "Only a current subject can rebel."
	p, m = gc.getPlayer(me), gc.getPlayer(info["other"])
	vt, mt = p.getTeam(), m.getTeam()
	v, master = gc.getTeam(vt), gc.getTeam(mt)
	if p.isHuman() != v.isHuman() or not p.isAlive() or not m.isAlive() or not v.isVassal(mt) or master.isAVassal():
		return "The subject or master changed."
	if not v.isHasMet(mt) or v.isAtWar(mt) or v.isForcePeace(mt) or master.isForcePeace(vt):
		return "A separate peace restriction or war prevents this uprising."
	if v.isPermanentWarPeace(mt) or master.isPermanentWarPeace(vt):
		return "Permanent relations prevent war."
	game, options = gc.getGame(), B.GameOptionTypes
	if game.isOption(options.GAMEOPTION_ALWAYS_PEACE) or game.isOption(options.GAMEOPTION_NO_CHANGING_WAR_PEACE):
		return "The game settings prohibit war."
	if gc.getDefineINT("USE_CAN_DECLARE_WAR_CALLBACK"):
		return "A scenario-specific war rule cannot be checked in advance."
	for i in range(gc.getMAX_CIV_TEAMS()):
		if i in (vt, mt):
			continue
		ally = gc.getTeam(i)
		if ally.isAlive() and ((ally.isVassal(mt) and ally.isPermanentWarPeace(vt)) or
				(ally.isVassal(vt) and ally.isPermanentWarPeace(mt))):
			return "Another binding team agreement prevents war."
	return None


def record(B, kind, subject, master, treaty, granted=False):
	if kind in ("independence", "revolt"):
		actor = subject
		if granted:
			actor = master
		B.research("secession", kind, subject, master, treaty, actor)
		Tribute.cancel(B, subject)
	# Only the participants receive private campaign history.
	for seat in (subject, master):
		if B.isAgent(seat):
			try:
				B.asSeatOf(seat, B.refreshSnapshot)
				d = {"subject": subject, "master": master, "treaty": treaty}
				if granted:
					d["released_by"] = master
				B.asSeatOf(seat, B.writeEvent, kind, d)
			except Exception, err:
				B.log("sovereignty history failed: %s" % err)


def _delegated(B, seat):
	return hasattr(B, "Pilot") and B.Pilot.acting(B, seat)


def leave(B, deal, master=None):
	"""Only an explicit revolt order waives the peaceful release tests."""
	me = B.getClaudePlayer()
	gc = B.gc
	if not B.engineControl() or me < 0 or not gc.getPlayer(me).isTurnActive() or (gc.getPlayer(me).isHuman() and not _delegated(B, me)):
		raise ValueError("Only the active GPT subject may secede.")
	d, info = Rules.findDeal(B, me, deal)
	other = info["other"]
	if info["role"] != "subject" or (gc.getTeam(gc.getPlayer(me).getTeam()).isHuman() and not _delegated(B, me)):
		raise ValueError("Only a GPT subject team may end this agreement.")
	if master is None:
		Rules.leave(B, me, deal)
		record(B, "independence", me, other, info["kind"])
		return {"independent": True, "former_master": other, "war": False}
	if type(master) not in (int, long) or master != other:
		raise ValueError("Wrong master for this deal. Read the current treaty.")
	return _revolt(B, d, info, me, master)


def _revolt(B, d, info, me, master):
	gc = B.gc
	block = revoltBlock(B, me, info)
	if block:
		raise ValueError(block)
	vt, mt = gc.getPlayer(me).getTeam(), gc.getPlayer(master).getTeam()
	# BtS prohibits war while the teams are still linked.
	Rules.endTreaty(gc, d, me, master)
	v = gc.getTeam(vt)
	if not v.isAtWar(mt) and v.canDeclareWar(mt):
		v.declareWar(mt, True, B.WarPlanTypes.WARPLAN_TOTAL)
	if not v.isAtWar(mt):
		B.log("revolt: unexpected native veto after release, no war started")
		record(B, "independence", me, master, info["kind"])
		return {"independent": True, "former_master": master, "war": False, "warning": "War vetoed after separation."}
	record(B, "revolt", me, master, info["kind"])
	return {"independent": True, "former_master": master, "war": True}


def _release(B, master, subject, d, info):
	if info["role"] != "master" or not info.get("can_release") or info["other"] != subject:
		raise ValueError("Only the master can grant freedom to this subject.")
	Rules.endTreaty(B.gc, d, subject, master)
	_releaseRequests.pop((master, subject), None)
	record(B, "independence", subject, master, info["kind"], True)
	return {"independent": True, "former_master": master, "subject": subject, "war": False}


def release(B, deal, subject):
	"""GPT master order. Unlike cancel, never interpret a stale ID as a player."""
	master = B.getClaudePlayer()
	gc = B.gc
	if not 0 <= master < gc.getMAX_CIV_PLAYERS() or not B.engineControl():
		raise ValueError("Only the acting GPT master may grant independence.")
	p = gc.getPlayer(master)
	if not p.isTurnActive() or ((p.isHuman() or gc.getTeam(p.getTeam()).isHuman()) and not _delegated(B, master)):
		raise ValueError("Only the active GPT master team may grant independence.")
	if type(subject) not in (int, long) or type(deal) not in (int, long):
		raise ValueError("Release requires an exact treaty number and subject slot.")
	d, info = Rules.findDeal(B, master, deal)
	return _release(B, master, subject, d, info)


def _humanTurn(B, human):
	gc, game = B.gc, B.gc.getGame()
	if (not B.gameReady() or not B.engineReady() or game.isGameMultiPlayer()
			or human != game.getActivePlayer() or not 0 <= human < gc.getMAX_CIV_PLAYERS()):
		return False
	p = gc.getPlayer(human)
	return p.isAlive() and p.isHuman() and p.isTurnActive()


def humanSubmission(B, human, seat):
	"""Return the legal offer for this UI. A second confirmation signs it."""
	if not _humanTurn(B, human) or not 0 <= seat < B.gc.getMAX_CIV_PLAYERS():
		return None
	for kind in SUBMISSION:
		if canSubmit(B, human, seat, kind):
			return kind
	return None


def humanOptions(B, human):
	if not _humanTurn(B, human):
		return []
	game = B.gc.getGame()
	options = []
	for i in range(game.getIndexAfterLastDeal()):
		info = Rules.inspectDeal(B, game.getDeal(i), human)
		if not info or not info["active"]:
			continue
		block = None
		if info["role"] == "subject":
			block = revoltBlock(B, human, info)
		info.update({"revision": B.g_worldRevision, "turn": game.getGameTurn(),
			"armed_revolt": info["role"] == "subject" and not block, "revolt_block": block,
			"can_release": info.get("can_release", False)})
		options.append(info)
	return options


def _humanDeal(B, human, revision, turn, deal, other):
	if (not _humanTurn(B, human) or revision != B.g_worldRevision
			or turn != B.gc.getGame().getGameTurn()):
		raise ValueError("This treaty window has expired. Reopen it on your turn.")
	d, info = Rules.findDeal(B, human, deal)
	if type(other) not in (int, long) or info["other"] != other:
		raise ValueError("The other party changed. Reopen the treaty window.")
	return d, info


def humanAction(B, human, revision, turn, deal, other, action):
	"""Recheck a confirmed UI action against the live deal, not the menu state."""
	d, info = _humanDeal(B, human, revision, turn, deal, other)
	if action == "release":
		return _release(B, human, other, d, info)
	if info["role"] != "subject" or action not in ("leave", "revolt"):
		raise ValueError("Only the subject may leave or revolt.")
	if action == "revolt":
		result = _revolt(B, d, info, human, other)
		result["subject"] = human
		return result
	if not info["can_leave"]:
		raise ValueError(info["reason"])
	Rules.endTreaty(B.gc, d, human, other)
	record(B, "independence", human, other, info["kind"])
	return {"independent": True, "former_master": other, "subject": human, "war": False}


def requestRelease(B, human, revision, turn, deal, other):
	d, info = _humanDeal(B, human, revision, turn, deal, other)
	if info["role"] != "subject" or not B.isAgent(other):
		raise ValueError("Only a subject can ask its GPT master for release.")
	key = (other, human)
	marker = (revision, turn, info["deal"])
	if _releaseRequests.get(key) != marker:
		text = u"Please grant us peaceful independence from your rule."
		B.asSeatOf(other, B.writeChat, "player", text, "you")
		B.asSeatOf(other, B.writeEvent, "release_request", {"subject": human, "master": other,
			"deal": info["deal"], "treaty": info["kind"]})
		_releaseRequests[key] = marker
	return {"requested": True, "deal": info["deal"], "master": other}


def _losses(B, me, turn):
	owner = B.pname(me)
	count = 0
	for e in B.readSeatTail(B.EVENTS_FILE, 100):
		if e.get("turn", -1) > turn or e.get("kind") in ("rewind", "engine_control"):
			count = 0
			continue
		if e.get("turn", -1) >= turn - 3 and e.get("kind") == "city_changed_hands" and e.get("from") == owner:
			count += 1
	return count


def brief(B, state):
	gc = B.gc
	if gc.getGame().isOption(B.GameOptionTypes.GAMEOPTION_NO_VASSAL_STATES):
		return {"disabled": True}
	me = state["me"]
	p = gc.getPlayer(me)
	team = gc.getTeam(p.getTeam())
	known = [r for r in state["players"] if r.get("met") and not r.get("barbarian") and
		"team" in r and r["team"] != p.getTeam() and team.isHasMet(r["team"])]
	if not known:
		return {}
	result, allies, options, releases = {}, [], [], []
	turn = state["turn"]
	for d, other, give, get in B.ourDeals():
		info = Rules.inspectDeal(B, d, me)
		if not info or not info["active"]:
			continue
		if info["role"] == "master":
			allies.append(other)
			entry = {"deal": info["deal"], "subject": other, "kind": info["kind"]}
			request = _releaseRequests.get((me, other))
			if (request and request[0] == B.g_worldRevision and request[2] == info["deal"]
					and 0 <= turn - request[1] <= 1):
				entry["requested"] = True
			releases.append(entry)
		elif not result.has_key("subject"):
			info["armed_revolt"] = not revoltBlock(B, me, info)
			info["since"] = d.getInitialGameTurn()
			result["subject"] = info
	if allies:
		result["our_vassals"] = sorted(set(allies))
		result["releases"] = releases
	subject = result.get("subject")
	own = gc.getGame().getPlayerScore(me)
	invaders, enemies = 0, []
	outmatched = False
	warTeams = set()
	for row in known:
		other, tid = row["id"], row["team"]
		war = team.isAtWar(tid)
		local = [g for g in state.get("foreign_seen", []) if g["owner"] == other]
		near = sum([len(g["units"]) for g in local if g.get("where") == "near"])
		inside = sum([len(g["units"]) for g in local if g.get("where") == "inside"])
		score = row.get("score", 0)
		if war:
			warTeams.add(tid)
			invaders += near + inside
			enemies.append(other)
			if score * 3 > own * 4:
				outmatched = True
		if subject:
			if other == subject["other"]:
				master = gc.getTeam(tid)
				subject["master_score"] = score
				subject["their_units_inside"] = inside
				subject["their_units_near"] = near
				subject["master_known_enemies"] = [r["id"] for r in known if r["team"] != tid and master.isAtWar(r["team"])]
			continue
		kind = "vassal"
		if war:
			kind = "surrender"
		canGive = not p.isHuman() and canSubmit(B, me, other, kind)
		canAsk = canSubmit(B, other, me, kind)
		if canGive or canAsk:
			entry = {"player": str(other)}
			if canGive:
				entry["give"] = kind
			if canAsk:
				entry["get"] = kind
			options.append((not war, -score, other, entry))
	if not (subject or options or allies):
		return {}
	if options:
		options.sort()
		result["options"] = [r[-1] for r in options]
	if enemies or subject:
		cities = state.get("my_empire", {}).get("cities", [])
		lost = _losses(B, me, turn)
		result.update({"own_score": own, "cities": len(cities), "recent_city_losses": lost,
			"enemy_units_at_border": invaders, "enemies": enemies})
		# Signals prioritize model time. They never sign treaties or start wars.
		result["crisis"] = bool(lost or (enemies and (len(cities) <= 2 or outmatched or
			len(warTeams) >= 2 or invaders >= max(2, len(cities)))))
	if subject:
		result["review"] = "Compare protection, peaceful release and armed revolt. Choose your own timing."
	elif result.get("crisis"):
		result["review"] = "Consider resistance, peace, protection or capitulation before losing your last cities."
	if options:
		pending = []
		for item in B.loadOffers()["open"].values():
			if (item.get("revision") == B.g_worldRevision and item.get("turn", -9) >= turn - 1
					and hasSubmission(item.get("give", []) + item.get("get", []))):
				pending.append(item["to"])
		if pending:
			result["awaiting_human"] = pending
	if subject or releases:
		Tribute.brief(B, me, result)
	return result

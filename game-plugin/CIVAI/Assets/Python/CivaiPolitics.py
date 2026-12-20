"""Treaties, threat summaries and an explicit GPT-only armed secession order."""
import CivaiSovereignty as Rules

SUBMISSION = ("vassal", "surrender")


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
	if a == b or t.isHuman() or t.isAVassal() or master.isAVassal():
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
	if p.isHuman() or v.isHuman() or not p.isAlive() or not m.isAlive() or not v.isVassal(mt) or master.isAVassal():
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


def record(B, kind, subject, master, treaty):
	# Only the participants receive private campaign history.
	for seat in (subject, master):
		if B.isAgent(seat):
			try:
				B.asSeatOf(seat, B.refreshSnapshot)
				B.asSeatOf(seat, B.writeEvent, kind, {"subject": subject, "master": master, "treaty": treaty})
			except Exception, err:
				B.log("sovereignty history failed: %s" % err)


def leave(B, deal, master=None):
	"""Only an explicit revolt order waives the peaceful release tests."""
	me = B.getClaudePlayer()
	gc = B.gc
	if not B.engineControl() or me < 0 or not gc.getPlayer(me).isTurnActive() or gc.getPlayer(me).isHuman():
		raise ValueError("Only the active GPT subject may secede.")
	d, info = Rules.findDeal(B, me, deal)
	other = info["other"]
	if info["role"] != "subject" or gc.getTeam(gc.getPlayer(me).getTeam()).isHuman():
		raise ValueError("Only a GPT subject team may end this agreement.")
	if master is None:
		Rules.leave(B, me, deal)
		record(B, "independence", me, other, info["kind"])
		return {"independent": True, "former_master": other, "war": False}
	if type(master) not in (int, long) or master != other:
		raise ValueError("Wrong master for this deal. Read the current treaty.")
	block = revoltBlock(B, me, info)
	if block:
		raise ValueError(block)
	vt, mt = gc.getPlayer(me).getTeam(), gc.getPlayer(master).getTeam()
	# BtS prohibits war while the teams are still linked. Team-deal
	# cancellation invalidates the CyDeal and triggers team cleanup.
	d.kill()
	v = gc.getTeam(vt)
	if v.isVassal(mt):
		raise ValueError("The engine did not release the subject.")
	if not v.isAtWar(mt) and v.canDeclareWar(mt):
		v.declareWar(mt, True, B.WarPlanTypes.WARPLAN_TOTAL)
	if not v.isAtWar(mt):
		B.log("revolt: unexpected native veto after release, no war started")
		record(B, "independence", me, master, info["kind"])
		return {"independent": True, "former_master": master, "war": False, "warning": "War vetoed after separation."}
	record(B, "revolt", me, master, info["kind"])
	return {"independent": True, "former_master": master, "war": True}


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
	result, allies, options = {}, [], []
	for d, other, give, get in B.ourDeals():
		info = Rules.inspectDeal(B, d, me)
		if not info or not info["active"]:
			continue
		if info["role"] == "master":
			allies.append(other)
		elif not result.has_key("subject"):
			info["armed_revolt"] = not revoltBlock(B, me, info)
			info["since"] = d.getInitialGameTurn()
			result["subject"] = info
	if allies:
		result["our_vassals"] = sorted(set(allies))
	turn = state["turn"]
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
		canGive = canSubmit(B, me, other, kind)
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
					and hasSubmission(item.get("give", []))):
				pending.append(item["to"])
		if pending:
			result["awaiting_human"] = pending
	return result

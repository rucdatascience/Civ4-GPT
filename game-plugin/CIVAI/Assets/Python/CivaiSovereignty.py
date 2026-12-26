"""BtS vassal deal inspection and peaceful independence for CIVAI (Python 2.4)."""


def _territory(gc, team):
	# CyTeam totals include the vassal scoring adjustment. Summing player
	# totals reproduces CvTeam::getTotalLand/Population(false).
	land, population = 0, 0
	for i in range(gc.getMAX_CIV_PLAYERS()):
		p = gc.getPlayer(i)
		if p.isAlive() and p.getTeam() == team:
			land += p.getTotalLand()
			population += p.getTotalPopulation()
	return land, population


def _canRevolt(gc, subject, master):
	# CvTeam::canVassalRevolt. Only the master's loss test includes
	# dependent territory. Both historical baselines belong to the subject.
	v = gc.getTeam(subject)
	land, population = _territory(gc, subject)
	if 100 * land < gc.getDefineINT("VASSAL_REVOLT_OWN_LOSSES_FACTOR") * v.getVassalPower():
		return True
	if 100 * gc.getTeam(master).getTotalLand() < gc.getDefineINT("VASSAL_REVOLT_MASTER_LOSSES_FACTOR") * v.getMasterPower():
		return True
	landPct = gc.getDefineINT("FREE_VASSAL_LAND_PERCENT")
	popPct = gc.getDefineINT("FREE_VASSAL_POPULATION_PERCENT")
	if landPct < 0 or popPct < 0:
		return False
	otherLand, otherPop = _territory(gc, master)
	return 100 * land >= otherLand * landPct and 100 * population >= otherPop * popPct


def inspectDeal(B, d, me):
	"""Read a participant's vassal treaty without returning the rival's totals."""
	if d is None or d.isNone():
		return None
	first, second = d.getFirstPlayer(), d.getSecondPlayer()
	if me not in (first, second):
		return None
	kinds = {int(B.TradeableItems.TRADE_VASSAL): "vassal",
		int(B.TradeableItems.TRADE_SURRENDER): "surrender"}
	terms = []
	for giver, taker, count, getItem in (
		(first, second, d.getLengthFirstTrades(), d.getFirstTrade),
		(second, first, d.getLengthSecondTrades(), d.getSecondTrade)):
		for index in range(count):
			kind = kinds.get(int(getItem(index).ItemType))
			if kind:
				terms.append((giver, taker, kind))
	if not terms:
		return None
	subject, master, kind = terms[0]
	role, other = "subject", master
	if me == master:
		role, other = "master", subject
	gc = B.gc
	left = d.getInitialGameTurn() + gc.getDefineINT("PEACE_TREATY_LENGTH") - gc.getGame().getGameTurn()
	info = {"deal": int(d.getID()), "kind": kind, "role": role, "other": int(other),
		"turns_left": max(0, left), "can_leave": False, "active": False,
		"meets_revolt_rule": False, "reason": "No matching active vassal treaty."}
	# Reject conflicting or stale terms before dereferencing native IDs.
	if len(terms) != 1 or min(first, second) < 0 or max(first, second) >= gc.getMAX_CIV_PLAYERS():
		return info
	v, m = gc.getPlayer(subject), gc.getPlayer(master)
	if not v.isAlive() or not m.isAlive():
		return info
	vt, mt = v.getTeam(), m.getTeam()
	if vt == mt or min(vt, mt) < 0 or max(vt, mt) >= gc.getMAX_CIV_TEAMS():
		return info
	if not gc.getTeam(vt).isVassal(mt):
		return info
	info["active"] = True
	# The native cancel lock governs subject-side peaceful exits. The
	# separate CIVAI master action can grant freedom at any time.
	if role == "master":
		info["can_release"] = True
		info["reason"] = "You may release this subject peacefully."
		return info
	info["meets_revolt_rule"] = kind == "vassal" or _canRevolt(gc, vt, mt)
	if left > 0:
		info["reason"] = "Treaty locked for %d more turns." % left
	elif not info["meets_revolt_rule"]:
		info["reason"] = "Capitulation still binds us under the game's revolt rules."
	else:
		info["can_leave"] = True
		info["reason"] = "Peaceful independence is available."
	return info


def findDeal(B, me, deal_id):
	"""Resolve a full deal ID, rejecting recycled slots and unrelated deals."""
	raw = str(deal_id).strip()
	if not raw.isdigit() or len(raw) > 10 or int(raw) > 2147483647:
		raise ValueError("Invalid vassal deal ID.")
	key = int(raw)
	d = B.gc.getGame().getDeal(key)
	# FFreeListTrashArray accepts bare slot indexes as well as full IDs.
	if d is None or d.isNone() or d.getID() != key:
		raise ValueError("Vassal deal no longer exists.")
	info = inspectDeal(B, d, me)
	if not info or not info["active"]:
		raise ValueError("No matching vassal treaty for this player.")
	return d, info


def leave(B, me, deal_id):
	"""End one eligible subject-side deal using BtS team-trade cleanup."""
	gc = B.gc
	if not 0 <= me < gc.getMAX_CIV_PLAYERS() or me != B.getClaudePlayer() or not B.engineControl() or (
			gc.getPlayer(me).isHuman() and not (hasattr(B,"Pilot") and B.Pilot.acting(B,me))):
		raise ValueError("Only the acting GPT player can request independence.")
	d, info = findDeal(B, me, deal_id)
	if not info["can_leave"]:
		raise ValueError(info["reason"])
	endTreaty(gc, d, me, info["other"])
	return info


def endTreaty(gc, d, subject, master):
	"""Shared native cleanup only after caller checks role, deal and intent."""
	vt = gc.getPlayer(subject).getTeam()
	mt = gc.getPlayer(master).getTeam()
	# CvDeal::endTeamTrade removes the matching teammates' deals. The native
	# pointer held by d is invalid as soon as kill returns.
	d.kill()
	if gc.getTeam(vt).isVassal(mt):
		raise ValueError("The game did not end the vassal relationship.")

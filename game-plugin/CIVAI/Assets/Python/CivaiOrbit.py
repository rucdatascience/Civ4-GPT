"""BtS Python 2.4. Native process queues and visibility counts survive a save.
Satellite locations and stock are in the same save, never in a bridge cache.
"""
import sys

MARK = "\nCIVAI_ORBIT_V1="
KINDS = ("satellite", "asat")
TYPES = {"satellite":"PROCESS_CIVAI_SATELLITE", "asat":"PROCESS_CIVAI_ASAT"}
LABEL = {"satellite":u"Recon Satellite", "asat":u"ASAT Missile"}
RADIUS = 3


def number(n):
	return type(n) in (int, long) and 0 <= n <= 2147483647


def _read(B):
	# Keep the existing scenario bytes and the separate tribute JSON trailer.
	raw = B.gc.getGame().getScriptData() or ""
	pos = raw.rfind(B.Tribute.MARK)
	if pos == -1:
		pos = len(raw)
	at = raw.rfind(MARK, 0, pos)
	if at == -1:
		return raw[:pos], {"next":1, "stock":{}, "birds":{}, "yards":{}}, raw[pos:]
	try:
		value = raw[at + len(MARK):pos]
		if len(value) < 524288:
			data = B.fromJson(value)
			if (isinstance(data,dict) and number(data["next"]) and data["next"] > 0
				and isinstance(data["stock"],dict) and isinstance(data["birds"],dict)
				and isinstance(data["yards"],dict)):
				return raw[:at], data, raw[pos:]
	except Exception:
		pass
	raise ValueError("Cannot read saved orbital data. The save has not been changed.")


def _write(B, saved):
	before, data, after = saved
	value = B.toJson(data)
	if len(value) >= 524288:
		raise ValueError("Orbital records are full.")
	game = B.gc.getGame()
	value = before + MARK + value + after
	game.setScriptData(value)
	if game.getScriptData() != value:
		raise ValueError("Could not save orbital data.")


def _stock(data, seat):
	return data["stock"].setdefault(str(seat), {"satellite":0, "asat":0})


def _yard(city):
	return "%d:%d:%d:%d" % (city.getOwner(), city.getID(), city.getX(), city.getY())


def _tech(B, team):
	tech = B.gc.getInfoTypeForString("TECH_SATELLITES")
	return tech >= 0 and B.gc.getTeam(team).isHasTech(tech)


def _costs(B):
	pct = B.gc.getGameSpeedInfo(B.gc.getGame().getGameSpeedType()).getTrainPercent()
	return {"satellite":max(1,160*pct//100), "asat":max(1,100*pct//100)}


def processKind(B, process):
	if process >= 0:
		for key in KINDS:
			if B.gc.getInfoTypeForString(TYPES[key]) == process:
				return key
	return None


def active(B, city):
	if hasattr(city, "getProductionProcess"):
		return processKind(B, city.getProductionProcess())
	return None


def _owner(B, seat):
	if not number(seat) or seat >= B.gc.getMAX_CIV_PLAYERS():
		raise ValueError("Invalid civilization.")
	return B.gc.getPlayer(seat)


def _contact(B, seat, other):
	p = _owner(B, other)
	a = _owner(B, seat).getTeam()
	b = p.getTeam()
	return p.isAlive() and (a == b or B.gc.getTeam(a).isHasMet(b))


def _rate(B, city):
	if city.isDisorder():
		return 0
	return max(0,city.getYieldRate(B.YieldTypes.YIELD_PRODUCTION))


def view(B, seat):
	p = _owner(B, seat)
	team = B.gc.getTeam(p.getTeam())
	data = _read(B)[1]
	stock = _stock(data, seat)
	result = {"tech":_tech(B, p.getTeam()), "satellites":stock["satellite"], "asat":stock["asat"],
		"costs":_costs(B), "radius":RADIUS, "cities":[], "own":[], "targets":[]}
	for key in sorted(data["birds"], key=int):
		row = dict(data["birds"][key])
		if row["owner"] == seat:
			result["own"].append(row)
		elif _contact(B, seat, row["owner"]):
			rival = B.gc.getPlayer(row["owner"]).getTeam()
			if rival != p.getTeam():
				row["war"] = team.isAtWar(rival)
				result["targets"].append(row)
	if result["tech"]:
		c, it = p.firstCity(False)
		while c and not c.isNone():
			y = data["yards"].get(_yard(c), {})
			result["cities"].append({"id":c.getID(), "name":c.getName(), "active":active(B,c),
				"rate":_rate(B,c), "satellite":y.get("satellite",0), "asat":y.get("asat",0)})
			c, it = p.nextCity(it,False)
	return result


def brief(B, state):
	if not hasattr(B.gc, "getInfoTypeForString") or not hasattr(B.gc.getGame(),"getScriptData"):
		return
	seat = state["me"]
	if MARK not in (B.gc.getGame().getScriptData() or "") and not _tech(B,_owner(B,seat).getTeam()):
		return
	v = view(B,seat)
	if v["tech"] or v["own"] or v["targets"]:
		state["orbit"] = v


def negotiation(B, d):
	# Only public orbital positions of the parties to this conversation.
	if MARK not in (B.gc.getGame().getScriptData() or ""):
		return
	seat, human = d["me"], d["human"]
	own, other = [], []
	birds = _read(B)[1]["birds"]
	for key in sorted(birds,key=int):
		row = birds[key]
		if row["owner"] == seat:
			own.append(dict(row))
		elif row["owner"] == human and _contact(B,seat,human):
			other.append(dict(row))
	if own or other:
		d["orbit"] = {"radius":RADIUS,"own":own,"counterparty":other}


def currentBranch(rows, turn):
	# A previous timeline may have assigned the same satellite number to a
	# different location. History stays intact on disk, including rewinds.
	kept = []
	ceiling = turn
	for row in reversed(rows):
		if row.get("from") == "system" and number(row.get("rewind_to")):
			ceiling = min(ceiling,row["rewind_to"]-1)
		elif row.get("kind") == "rewind" and number(row.get("to_turn")):
			ceiling = min(ceiling,row["to_turn"]-1)
		elif row.get("turn",turn) <= ceiling:
			kept.append(row)
	kept.reverse()
	return kept


def chatWindow(rows, turn):
	rows = currentBranch(rows,turn)
	# Keep up to two displaced satellite messages even in a busy inbox.
	extra = []
	for row in rows[:-16]:
		if row.get("turn",turn) < turn-1 or row.get("from") == "claude":
			continue
		text = row.get("text",u"").lower()
		if "satellite" in text or "deorbit" in text or u"\u536b\u661f" in text or u"\u64a4\u661f" in text:
			extra.append(row)
	return extra[-2:] + rows[-16:]


def footprint(m, x, y):
	# BtS plotDistance, with one contribution per plot even on tiny maps.
	w,h = m.getGridWidth(),m.getGridHeight()
	if not number(x) or not number(y) or x >= w or y >= h:
		raise ValueError("Select a tile inside this map.")
	points = set()
	for i in range(-RADIUS,RADIUS+1):
		for j in range(-RADIUS,RADIUS+1):
			if max(abs(i),abs(j)) + min(abs(i),abs(j))//2 > RADIUS:
				continue
			xx,yy = x+i,y+j
			if m.isWrapX():
				xx %= w
			if m.isWrapY():
				yy %= h
			if 0 <= xx < w and 0 <= yy < h:
				points.add((xx,yy))
	return sorted(points)


def _commit(B, saved, rows, delta):
	# Use the current team: permanent alliances transfer native sight.
	m = B.CyMap()
	changes = {}
	for row in rows:
		team = _owner(B,row["owner"]).getTeam()
		for x,y in footprint(m,row["x"],row["y"]):
			key = (team,x,y)
			changes[key] = changes.get(key,0) + delta
	ops = []
	for (team,x,y),d in changes.items():
		pl = m.plot(x,y)
		if not pl or pl.isNone() or not 0 <= pl.getVisibilityCount(team)+d < 32767:
			raise ValueError("Orbital visibility out of sync. No changes made.")
		ops.append((pl,team,d))
	applied = []
	try:
		for pl,team,d in ops:
			pl.changeVisibilityCount(team,d,-1)
			applied.append((pl,team,d))
		_write(B,saved)
	except Exception:
		for pl,team,d in applied:
			pl.changeVisibilityCount(team,-d,-1)
		raise


def _event(B, actor, kind, data, text, public=False):
	# Observers never learn anyone else's queues or stock.
	try:
		B.research("orbit",kind,data,actor)
		for i in range(B.gc.getMAX_CIV_PLAYERS()):
			if i != actor and i != data.get("owner"):
				if not public or not B.gc.getPlayer(i).isAlive() or not _contact(B,i,actor):
					continue
				if not _contact(B,i,data["owner"]):
					continue
			try:
				if B.isAgent(i):
					B.asSeatOf(i, B.writeEvent, kind, dict(data))
				if i == B.gc.getGame().getActivePlayer() and B.gc.getPlayer(i).isHuman():
					B.Notices.note(B,i,text,u"Orbit")
					if kind != "orbit_started":
						B.CyInterface().addImmediateMessage(text,"")
			except Exception, err:
				B.log("orbit notice: %s" % err)
	except Exception, err:
		B.log("orbit record: %s" % err)


def _city(B, seat, id):
	if not number(id):
		raise ValueError("Choose a city.")
	# Do not pass unchecked external IDs to the native object pool.
	p = B.gc.getPlayer(seat)
	c,it = p.firstCity(False)
	while c and not c.isNone():
		if c.getID() == id and c.getOwner() == seat:
			return c
		c,it = p.nextCity(it,False)
	raise ValueError("You no longer control that city.")


def _claim(B,c,done=None):
	try:
		seat = c.getOwner()
		if B.isAgent(seat):
			if done is None:
				B.asSeatOf(seat,B.claimCity,c)
				B.g_queueWaiting.pop(B.cityKey(c),None)
			else:
				B.asSeatOf(seat,B.cityItemDone,c,B.OrderTypes.ORDER_MAINTAIN,done)
	except Exception, err:
		B.log("orbit city queue: %s" % err)


def _start(B,seat,args):
	key = args.get("kind")
	if key not in KINDS:
		raise ValueError("Choose satellite or asat.")
	c = _city(B,seat,args.get("city"))
	i = B.gc.getInfoTypeForString(TYPES[key])
	if i < 0 or not _tech(B,c.getTeam()) or not c.canMaintain(i,False):
		raise ValueError("Satellites technology is required.")
	if active(B,c):
		raise ValueError("This city is already building orbital equipment.")
	c.pushOrder(B.OrderTypes.ORDER_MAINTAIN,i,-1,False,False,False,False)
	if c.getProductionProcess() != i:
		raise ValueError("The city could not start this project.")
	_claim(B,c)
	text = u"%s started %s." % (c.getName(),LABEL[key])
	_event(B,seat,"orbit_started",{"owner":seat,"city":c.getID(),"item":key,"detail":text},text)
	return text


def produce(B,c):
	key = active(B,c)
	if not key:
		return False
	seat = c.getOwner()
	if not number(seat) or seat >= B.gc.getMAX_CIV_PLAYERS() or not _tech(B,c.getTeam()):
		return False
	rate = _rate(B,c)
	if rate <= 0:
		return True
	saved = _read(B)
	data = saved[1]
	yard = data["yards"].setdefault(_yard(c),{})
	# Do not spend overflow, forest chops or food twice. Store surplus
	# hammers locally toward the next item of this type.
	cost = _costs(B)[key]
	total = yard.get(key,0) + rate
	if total < cost:
		yard[key] = total
		_write(B,saved)
		return True
	yard[key] = total - cost
	stock = _stock(data,seat)
	stock[key] += 1
	_write(B,saved)
	_claim(B,c,c.getProductionProcess())
	# No native bFinish message exists for ORDER_MAINTAIN.
	c.popOrder(0,False,True)
	text = u"%s completed %s. Open Orbit to use it." % (c.getName(),LABEL[key])
	_event(B,seat,"orbit_ready",{"owner":seat,"city":c.getID(),"item":key,"detail":text},text)
	return True


def productionHook(args):
	import CvGameInterfaceFile
	B = sys.modules["ClaudeBridge"]
	try:
		if produce(B,args[0]):
			return True
	except Exception, err:
		B.log("orbit production: %s" % err)
	return CvGameInterfaceFile.GameUtils._civaiOriginalProduction(args)


def _name(p):
	return unicode(p.getCivilizationShortDescription(0)).replace(u"<",u"(").replace(u">",u")")


def act(B, seat, args):
	g = B.gc.getGame()
	p = _owner(B,seat)
	if g.isGameMultiPlayer() or not g.isFinalInitialized() or not p.isAlive():
		raise ValueError("Only living civilizations in single player can use Orbit.")
	op = args.get("op")
	if op == "status":
		return view(B,seat)
	if not p.isTurnActive():
		raise ValueError("It is not your turn.")
	if p.isHuman():
		if not B.Pilot.acting(B,seat) and (seat != g.getActivePlayer() or B.Pilot.enabled(B)):
			raise ValueError("Take back your turn before giving orders.")
	elif not B.engineControl() or B.g_dispatchSeat[0] != seat or B.getClaudePlayer() != seat:
		raise ValueError("Invalid orbital command seat.")
	if op == "build":
		return _start(B,seat,args)
	saved = _read(B)
	data = saved[1]
	birds = data["birds"]
	stock = _stock(data,seat)
	if op == "launch":
		x,y = args.get("x"),args.get("y")
		if stock["satellite"] <= 0:
			raise ValueError("Build a Recon Satellite first.")
		footprint(B.CyMap(),x,y)
		for old in birds.values():
			if old["owner"] == seat and old["x"] == x and old["y"] == y:
				raise ValueError("You already have a satellite over that tile.")
		i = data["next"]
		if str(i) in birds or i == 2147483647:
			raise ValueError("Satellite number unavailable.")
		row = {"id":i,"owner":seat,"x":x,"y":y}
		birds[str(i)] = row
		data["next"] += 1
		stock["satellite"] -= 1
		_commit(B,saved,[row],1)
		text = u"%s deployed satellite #%d over (%d, %d)." % (_name(p),i,x,y)
		kind = "orbit_launch"
	elif op in ("deorbit","strike"):
		i = args.get("id")
		if not number(i) or str(i) not in birds:
			raise ValueError("Satellite not available.")
		row = birds[str(i)]
		owner = row["owner"]
		if not _contact(B,seat,owner):
			raise ValueError("Satellite not available.")
		if op == "deorbit":
			if owner != seat:
				raise ValueError("Only the owner may deorbit a satellite.")
			text = u"%s voluntarily deorbited satellite #%d at (%d, %d)." % (_name(p),i,row["x"],row["y"])
			kind = "orbit_deorbit"
		else:
			other = B.gc.getPlayer(owner)
			if p.getTeam() == other.getTeam() or not B.gc.getTeam(p.getTeam()).isAtWar(other.getTeam()):
				raise ValueError("ASAT strikes require an existing war.")
			if stock["asat"] <= 0:
				raise ValueError("Build an ASAT Missile first.")
			stock["asat"] -= 1
			text = u"%s destroyed %s satellite #%d at (%d, %d)." % (_name(p),_name(other),i,row["x"],row["y"])
			kind = "orbit_strike"
		del birds[str(i)]
		_commit(B,saved,[row],-1)
	else:
		raise ValueError("Unknown orbital operation.")
	entry = dict(row)
	entry.update({"by":seat,"detail":text})
	_event(B,seat,kind,entry,text,True)
	return text


def command(B, args):
	seat = B.getClaudePlayer()
	if not B.engineControl() or B.g_dispatchSeat[0] != seat or (B.gc.getPlayer(seat).isHuman() and not B.Pilot.acting(B,seat)):
		raise ValueError("Only the assigned GPT seat can send this order.")
	result = act(B,seat,args)
	if isinstance(result,dict):
		return result
	return {"detail":result}


def eliminated(B, seat):
	if not number(seat) or seat >= B.gc.getMAX_CIV_PLAYERS() or not B.gameReady():
		return
	if MARK not in (B.gc.getGame().getScriptData() or ""):
		return
	saved = _read(B)
	data = saved[1]
	removed = []
	for key,row in data["birds"].items():
		if row["owner"] == seat:
			removed.append(row)
			del data["birds"][key]
	for key in data["yards"].keys():
		if key.startswith("%d:" % seat):
			del data["yards"][key]
	data["stock"].pop(str(seat),None)
	_commit(B,saved,removed,-1)
	if removed:
		B.research("orbit","orbit_eliminated",{"owner":seat,"satellites":removed},seat)

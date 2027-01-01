"""Voluntary, overlapping single-player coalitions. BtS Python 2.4.

Membership, ballots and active directives travel with the save. Only a real
changeWar event can call the allies to arms. Text never executes as code.
"""
MARK = "\nCIVAI_ALLIANCE_V1="
KINDS = ("defense", "offense", "both")
MAX_TEXT = 800
_wars = []
_busy = False
_stamp = None


def dirty():
	global _stamp
	_stamp = None


def reset():
	global _busy
	del _wars[:]
	_busy = False
	dirty()


def _number(x):
	return type(x) in (int, long) and 0 <= x < 2147483647


def _seat(B, x):
	return _number(x) and x < B.gc.getMAX_CIV_PLAYERS()


def _valid(B, data):
	# Never pass an unchecked player index from scriptData to a Cy* method.
	if not _number(data["next"]) or not data["next"] or not isinstance(data["rows"], list):
		return False
	ids = set()
	for row in data["rows"]:
		m, inv, leader = row["members"], row["invited"], row["leader"]
		if (not isinstance(m, list) or not m or not isinstance(inv, list)
			or row["kind"] not in KINDS or not _number(row["id"]) or not 0 < row["id"] < data["next"]
			or row["id"] in ids or len(m+inv) != len(set(m+inv)) or [i for i in m+inv if not _seat(B,i)]
			or type(leader) not in (int,long) or (leader != -1 and leader not in m)):
			return False
		ids.add(row["id"])
		for voter, choice in row["votes"].items():
			if voter not in map(str,m) or not _seat(B,choice) or choice not in m:
				return False
		if not isinstance(row["orders"],list) or len(row["orders"]) > 3:
			return False
		for order in row["orders"]:
			if (not _seat(B,order["issuer"]) or order["issuer"] != leader
				or not _number(order["id"]) or not 0 < order["id"] < data["next"] or order["id"] in ids
				or not _number(order["turn"]) or order["expires"] != order["turn"]+2
				or not isinstance(order["text"],basestring) or not 0 < len(order["text"]) <= MAX_TEXT
				or not isinstance(order["audience"],list) or [i for i in order["audience"] if not _seat(B,i) or i not in m]):
				return False
			ids.add(order["id"])
	return True


def _read(B):
	game = B.gc.getGame()
	raw = game.getScriptData() or ""
	end = len(raw)
	for trailer in (B.Orbit.MARK, B.Tribute.MARK):
		at = raw.rfind(trailer)
		if at >= 0:
			end = min(at,end)
	at = raw.rfind(MARK)
	if at == -1:
		return raw[:end], {"next":1,"rows":[]}, raw[end:]
	try:
		if at < end and end-at < 524288 and raw.find(MARK) == at:
			data = B.fromJson(raw[at+len(MARK):end])
			if _valid(B,data):
				return raw[:at],data,raw[end:]
	except Exception:
		pass
	raise ValueError("Cannot read saved alliances. The save has not been changed.")


def _store(B, saved):
	before, data, after = saved
	value = MARK+B.toJson(data)
	if len(value) >= 524288 or not _valid(B,data):
		raise ValueError("Cannot save this alliance update.")
	game = B.gc.getGame()
	game.setScriptData(before+value+after)
	if game.getScriptData() != before+value+after:
		raise ValueError("Could not save alliances.")


def _send(B, audience, text, ident):
	if not audience:
		return
	try:
		B.Group.notify(B,list(audience),text,ident)
	except Exception, err:
		# Never turn an already committed vote into an invitation to retry.
		B.log("alliance #%d notice failed: %s" % (ident,err))


def _new(data):
	ident = data["next"]
	data["next"] += 1
	return ident


def _participant(B, seat):
	if not _seat(B,seat):
		return False
	p = B.gc.getPlayer(seat)
	if not p.isAlive() or p.isMinorCiv():
		return False
	if p.isHuman():
		return seat == B.gc.getGame().getActivePlayer()
	return B.isAgent(seat) and p.isClaude() and not B.gc.getTeam(p.getTeam()).isHuman()


def _team(B, seat):
	return B.gc.getPlayer(seat).getTeam()


def _compatible(B, roster, seat):
	if not _participant(B,seat):
		return False
	t = _team(B,seat)
	team = B.gc.getTeam(t)
	for other in roster:
		rival = _team(B,other)
		if t == rival or not team.isHasMet(rival) or team.isAtWar(rival):
			return False
	return True


def _elect(row):
	# A successful vote closes this ballot. No incumbent votes carry over.
	votes = row["votes"].values()
	for i in row["members"]:
		if votes.count(i)*2 > len(row["members"]):
			if row["leader"] != i:
				row["orders"] = []
			row["leader"] = i
			row["votes"] = {}
			return i
	return -1


def _leave(row, seat):
	row["members"].remove(seat)
	for voter, choice in row["votes"].items():
		if voter == str(seat) or choice == seat:
			del row["votes"][voter]
	if row["leader"] == seat or len(row["members"]) < 2:
		row["leader"],row["orders"] = -1,[]
	for order in row["orders"]:
		if seat in order["audience"]:
			order["audience"].remove(seat)
	if len(row["members"]) < 2:
		row["votes"] = {}
	else:
		_elect(row)


def _roster(B, row, turn):
	# Reading before tick must not resurrect the old leader or stale orders.
	row["orders"] = [o for o in row["orders"] if o["turn"] <= turn <= o["expires"]]
	# Models are selected separately after a load. Wait for the confirmed
	# selection, not isClaude(), which may still be initializing this frame.
	ready = hasattr(B,"selectionReady") and B.selectionReady()
	def available(i):
		p = B.gc.getPlayer(i)
		return p.isAlive() and (not ready or p.isHuman() or B.isAgent(i))
	for i in list(row["members"]):
		if not available(i):
			_leave(row,i)
	row["invited"] = [i for i in row["invited"] if available(i)]


def view(B, seat):
	game = B.gc.getGame()
	if not _seat(B,seat) or game.isGameMultiPlayer() or not hasattr(game,"getScriptData"):
		return []
	results = []
	for row in _read(B)[1]["rows"]:
		if seat not in row["members"]+row["invited"]:
			continue
		_roster(B,row,game.getGameTurn())
		if not row["members"]:
			continue
		if seat in row["members"]:
			orders = []
			for order in row["orders"]:
				if seat in order["audience"]:
					del order["audience"]
					orders.append(order)
			row["orders"] = orders
		elif seat in row["invited"]:
			row["invited"],row["votes"],row["orders"] = [seat],{},[]
		else:
			continue
		results.append(row)
	return results


def _find(data, ident):
	if _number(ident):
		for row in data["rows"]:
			if row["id"] == ident:
				return row
	raise ValueError("Choose an available alliance ID.")


def _actor(B, seat):
	game = B.gc.getGame()
	if (not B.gameReady() or game.isGameMultiPlayer() or not _participant(B,seat)
		or not B.gc.getPlayer(seat).isTurnActive()):
		raise ValueError("An active human or GPT leader is required.")
	if B.gc.getPlayer(seat).isHuman():
		if not B.Pilot.acting(B,seat) and (B.Pilot.enabled(B) or B.g_dispatchSeat[0] is not None):
			raise ValueError("Take back your turn before changing an alliance.")
	elif B.g_dispatchSeat[0] != seat or B.getClaudePlayer() != seat or not B.engineControl():
		raise ValueError("Invalid GPT alliance seat.")


_FIELDS = {"status":[], "propose":["kind","targets"], "invite":["id","targets"], "accept":["id"],
	"decline":["id"], "leave":["id"], "vote":["id","candidate"], "order":["id","text"]}


def act(B, seat, args):
	op = args.get("op")
	if not isinstance(op,basestring) or op not in _FIELDS or set(args) != set(["op"]+_FIELDS[op]):
		raise ValueError("Invalid alliance arguments.")
	if op == "status":
		return view(B,seat)
	_actor(B,seat)
	turn = B.gc.getGame().getGameTurn()
	saved = _read(B)
	data = saved[1]
	name = B.realName(seat)
	if op == "propose":
		if args["kind"] not in KINDS:
			raise ValueError("Select defense, offense or both.")
		row = {"id":_new(data),"kind":args["kind"],"members":[seat],"invited":[],"leader":-1,"votes":{},"orders":[]}
		data["rows"].append(row)
	else:
		row = _find(data,args["id"])
		_roster(B,row,turn)
	m, pending = row["members"],row["invited"]
	if not m or (op in ("accept","decline") and seat not in pending) or (op not in ("accept","decline") and seat not in m):
		raise ValueError("No such membership or invitation.")
	ident = row["id"]
	audience = list(m)
	if op in ("propose","invite"):
		targets = args["targets"]
		if not isinstance(targets,list) or not targets or len(targets) > B.gc.getMAX_CIV_PLAYERS():
			raise ValueError("Choose at least one other eligible leader.")
		for target in targets:
			if target in pending or not _compatible(B,m+pending,target):
				raise ValueError("Choose distinct, mutually met human/GPT leaders at peace on different teams.")
			pending.append(target)
		for other in data["rows"]:
			if (other != row and other["kind"] == row["kind"]
				and set(other["members"]+other["invited"]) == set(m+pending)):
				raise ValueError("This alliance already exists or is awaiting replies.")
		notice = u"%s invited %s to a %s alliance." % (name,u", ".join([B.realName(i) for i in targets]),row["kind"])
	elif op in ("accept","decline"):
		pending.remove(seat)
		if op == "accept":
			if not _compatible(B,m,seat):
				raise ValueError("You must know every member and be at peace with them.")
			m.append(seat)
			notice = u"%s joined the %s alliance." % (name,row["kind"])
		else:
			notice = u"%s declined the invitation." % name
		audience.append(seat)
	elif op == "leave":
		_leave(row,seat)
		notice = u"%s left the alliance." % name
		if not m:
			data["rows"].remove(row)
			audience.extend(pending)
			notice += u" No members remain. Invitations closed."
		elif row["leader"] == -1:
			notice += u" No leader. Members may vote."
		else:
			notice += u" Leader: %s." % B.realName(row["leader"])
	elif op == "vote":
		c = args["candidate"]
		if len(m) < 2 or not _seat(B,c) or c not in m:
			raise ValueError("Vote for a current member once the alliance has two members.")
		row["votes"][str(seat)] = c
		notice = u"%s voted for %s." % (name,B.realName(c))
		if _elect(row) != -1:
			notice += u" %s was elected leader." % B.realName(row["leader"])
	else:
		text = args["text"]
		if seat != row["leader"] or len(m) < 2:
			raise ValueError("Only the elected leader may issue an order.")
		if not isinstance(text,basestring) or not 1 <= len(text) <= MAX_TEXT:
			raise ValueError("An alliance order must contain 1 to 800 characters.")
		text = text.replace(u"<",u"(").replace(u">",u")").replace(u"\x00",u"").strip()
		if text.lower().split(None,1)[:1] == [u"@all"]:
			text = text[4:].strip()
		if not text:
			raise ValueError("Write an order for the members.")
		order = {"id":_new(data),"issuer":seat,"text":text,"audience":list(m),"turn":turn,"expires":turn+2}
		row["orders"] = (row["orders"]+[order])[-3:]
		notice = u"Order #%d from %s through turn %d: %s" % (order["id"],name,turn+2,text)
	_store(B,saved)
	_send(B,audience,notice,ident)
	if op in ("propose","invite"):
		for i in targets:
			_send(B,[i],u"%s invites you to a %s alliance. Accept or decline in Alliances." % (name,row["kind"]),ident)
	return {"op":op,"id":ident}


def war(B, isWar, teamA, teamB):
	"""The engine reports declarer first, before applying its own treaties.
	Snapshot signatories now, but never re-enter declareWar from a callback.
	"""
	if B.gc.getGame().isGameMultiPlayer():
		return
	a,b = int(teamA),int(teamB)
	if a == b or min(a,b) < 0 or max(a,b) >= B.gc.getMAX_CIV_TEAMS():
		return
	if not isWar:
		# Peace followed immediately by the reverse declaration is a *new*
		# war. Do not execute a lapsed commitment from the first declaration.
		_wars[:] = [e for e in _wars if set([_team(B,e[1]),e[2]]) != set([a,b])]
		return
	for row in _read(B)[1]["rows"]:
		teams = dict([(_team(B,i),i) for i in row["members"]])
		breach = a in teams and b in teams
		if not breach and (_busy or (a not in teams and b not in teams)):
			continue
		if b in teams and (breach or row["kind"] != "offense"):
			source,enemy = teams[b],a
		elif a in teams and row["kind"] != "defense":
			source,enemy = teams[a],b
		else:
			continue
		respond = not _busy and (not breach or row["kind"] != "offense")
		event = (row["id"],source,enemy,list(row["members"]),breach,respond)
		if event not in _wars:
			_wars.append(event)
	dirty()


def _response(B, data, seat, enemy, reveal):
	p = B.gc.getPlayer(seat)
	t = B.gc.getTeam(p.getTeam())
	if not t.isHasMet(enemy):
		return u"cannot join against an unmet opponent"
	rival = B.gc.getTeam(enemy)
	target = rival.getLeaderID()
	if not _seat(B,target) or _team(B,target) != enemy:
		return u"has no valid target"
	name = reveal and B.realName(target) or u"the opposing team"
	if t.isAtWar(enemy):
		return u"is already at war with %s" % name
	# BtS also brings in the opponent's master, vassals and defensive pact
	# partners. Do not knowingly attack another ally by that route.
	if t.isDefensivePact(enemy):
		return u"has a conflicting defensive pact with %s" % name
	for row in data["rows"]:
		if seat not in row["members"]:
			continue
		for other in row["members"]:
			if other != seat:
				ally = _team(B,other)
				if (ally == enemy or rival.isVassal(ally) or B.gc.getTeam(ally).isVassal(enemy)
					or rival.isDefensivePact(ally)):
					return u"has conflicting alliance obligations and must resolve them first"
	if not t.canDeclareWar(enemy):
		return u"cannot join against %s under current game rules" % name
	if p.isHuman() or t.isHuman():
		return u"must decide personally whether to join against %s" % name
	if not _participant(B,seat):
		return u"is not GPT-controlled"
	try:
		B.asSeatOf(seat,B.cmdWar,{"player":target})
	except Exception, err:
		B.log("alliance call to arms for seat %d failed: %s" % (seat,err))
	if t.isAtWar(enemy):
		return u"joined the war against %s" % name
	return u"could not join the war against %s" % name


def tick(B):
	global _stamp, _busy
	game = B.gc.getGame()
	if _busy or not B.gameReady() or game.isGameMultiPlayer() or not hasattr(game,"getScriptData"):
		return
	turn = game.getGameTurn()
	stamp = (B.g_worldRevision,turn)
	if _stamp == stamp and not _wars:
		return
	_stamp = stamp
	events = list(_wars)
	del _wars[:]
	saved = _read(B)
	data = saved[1]
	if not data["rows"]:
		return
	before = B.toJson(data)
	notices, calls = [],[]
	for row in list(data["rows"]):
		m, ident = row["members"],row["id"]
		old = list(m)
		_roster(B,row,turn)
		for key,source,enemy,signatories,breach,respond in events:
			if key != ident or source not in m or not B.gc.getTeam(_team(B,source)).isAtWar(enemy):
				continue
			if breach:
				for i in list(m):
					if i in signatories and _team(B,i) == enemy:
						_leave(row,i)
			if respond:
				calls.append((row,source,enemy,signatories))
		if not m:
			data["rows"].remove(row)
		for i in old:
			if i not in m:
				audience = list(m)
				if _participant(B,i):
					audience.append(i)
				notices.append((audience,u"%s is no longer a member." % B.realName(i),ident))
	if before != B.toJson(data):
		_store(B,saved)
	for m,text,ident in notices:
		_send(B,m,text,ident)
	_busy = True
	try:
		for row,source,enemy,signatories in calls:
			m = row["members"]
			if source not in m:
				continue
			reveal = not [i for i in m if not B.gc.getTeam(_team(B,i)).isHasMet(enemy)]
			for seat in m:
				if seat != source and seat in signatories:
					status = _response(B,data,seat,enemy,reveal)
					_send(B,m,u"Call to arms for %s: %s %s." % (B.realName(source),B.realName(seat),status),row["id"])
	finally:
		_busy = False

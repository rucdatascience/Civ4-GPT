"""Post-game research trace. Never used as a source for a seat briefing.

Civ4 passes borrowed native objects to events. Read their scalar fields during
the callback only. Only JSON strings and plain Python data survive a callback.
"""
import os
import time

ENABLED = os.environ.get("CIVAI_RESEARCH", "1") != "0"
S = {}
WARNED = set()
PLOTS_PER_POLL = 128


def _warn(B, stage):
	if stage not in WARNED:
		WARNED.add(stage)
		try:
			B.log("Research capture incomplete at " + stage + ". Gameplay continues.")
		except Exception:
			pass


def _flush(B):
	if not S.get("lines"):
		return
	lines = S["lines"]
	S["lines"] = []
	try:
		directory = os.path.join(B.OUT_DIR, "research")
		if not os.path.isdir(directory):
			os.makedirs(directory)
		f = open(os.path.join(directory, "engine.jsonl"), "ab")
		try:
			f.write("".join(lines))
		finally:
			f.close()
	except Exception:
		# Avoid repeated disk access or unbounded queues on a full drive.
		S["blocked"] = True
		_warn(B, "disk write")


def _actor(B, i):
	if i is None:
		return "engine"
	if not 0 <= i < B.gc.getMAX_PLAYERS():
		return "unknown"
	p = B.gc.getPlayer(i)
	if p.isHuman():
		return "human"
	if p.isBarbarian():
		return "barbarian"
	if not p.isAlive():
		return S["actors"].get(i, "unknown")
	if p.isClaude():
		return "gpt"
	if not S["chosen"] or i in S["pending"]:
		return "unknown"
	return "native_ai"


def _emit(B, kind, data, player=None, urgent=False):
	if S.get("blocked"):
		return
	if player is not None and player < 0:
		player = None
	g = B.gc.getGame()
	S["seq"] += 1
	row = {"schema_version": 1, "world_revision": S["revision"], "seq": S["seq"],
		"time_ms": long(time.time() * 1000), "turn": int(g.getGameTurn()),
		"year": int(g.getGameTurnYear()), "kind": kind, "player": player,
		"actor": _actor(B, player), "data": data}
	if S.get("order"):
		row["mailbox_id"] = S["order"]
	# Keep the roster anchored to the owner. Attribute an order only when
	# the human seat itself was the delegated mailbox caller.
	if player is not None and hasattr(B, "Pilot") and B.Pilot.owns(B, player):
		row["delegated"] = True
		row["control_revision"] = B.Pilot.revision(B)
		if S.get("order") and B.g_dispatchSeat[0] == player and kind != "pilot":
			row["actor"] = "gpt"
	S["lines"].append(B.toJson(row) + "\n")
	if urgent or len(S["lines"]) >= 16:
		_flush(B)


def _roster(B):
	# Human names and free-form labels are deliberately absent.
	gc = B.gc
	S["chosen"] = B.selectionReady()
	S["pending"] = set(B.agentPlayers())
	rows = []
	for i in range(gc.getMAX_PLAYERS()):
		p = gc.getPlayer(i)
		if not p.isEverAlive() and not p.isAlive():
			continue
		role = _actor(B, i)
		S["actors"][i] = role
		rows.append({"player": i, "actor": role, "team": p.getTeam(), "alive": p.isAlive(),
			"civilization": B.infoType(gc.getCivilizationInfo, p.getCivilizationType()),
			"leader": B.infoType(gc.getLeaderHeadInfo, p.getLeaderType())})
	if rows != S.get("roster") or S["chosen"] != S.get("last_chosen"):
		S["roster"], S["last_chosen"] = rows, S["chosen"]
		_emit(B, "roster", {"selection_complete": S["chosen"], "seats": rows})
		S["capture"] = True


def _catalog(B):
	gc, g = B.gc, B.gc.getGame()
	m = gc.getMap()
	data = {"width": m.getGridWidth(), "height": m.getGridHeight(),
		"wrap_x": m.isWrapX(), "wrap_y": m.isWrapY(), "start_turn": g.getStartTurn(),
		"speed": g.getGameSpeedType(), "victories": [v for v in range(gc.getNumVictoryInfos()) if g.isVictoryValid(v)],
		"options": [i for i in range(gc.getNumGameOptionInfos()) if g.isOption(i)]}
	# Lookup tables use enum IDs as list indices, never translated labels.
	tables = {}
	for name in ("Unit", "Building", "Project", "Process", "Mission", "Tech", "Civic", "Religion",
		"Corporation", "Era", "Promotion", "Build", "Hurry", "Terrain", "Feature", "Route", "Bonus",
		"Improvement", "Victory", "GameOption", "GameSpeed"):
		try:
			count = getattr(gc, "getNum" + name + "Infos")()
			get = getattr(gc, "get" + name + "Info")
			tables[name] = [get(i).getType() for i in range(count)]
		except Exception:
			continue
	tables["trade_items"] = dict((str(int(getattr(B.TradeableItems, key))), key)
		for key in dir(B.TradeableItems) if key.startswith("TRADE_"))
	data["ids"] = tables
	data["plot_columns"] = ["index", "plot_type", "terrain", "feature", "bonus", "owner",
		"improvement", "route", "river_north", "river_west"]
	data["unit_columns"] = ["owner", "id", "type", "x", "y", "damage", "level", "experience",
		"moves_spent", "group", "unit_ai"]
	data["city_columns"] = ["owner", "id", "x", "y", "population", "food", "culture", "occupation",
		"defense", "production", "unit", "building", "project", "process"]
	_emit(B, "catalog", data)


def _map(B, turn):
	# Limit native work per poll. Rows carry the turn actually sampled.
	# A pass can span turns. Missing map_end means it was interrupted.
	if S.get("last_scan") == turn:
		return
	m = B.gc.getMap()
	size = m.numPlots()
	offset = S["offset"]
	if offset == 0:
		S["scan"] += 1
		S["start_turn"] = turn
	stop = min(size, offset + PLOTS_PER_POLL)
	changes = []
	for i in xrange(offset, stop):
		p = m.plotByIndex(i)
		row = (int(p.getPlotType()), int(p.getTerrainType()), int(p.getFeatureType()),
			int(p.getBonusType(-1)), int(p.getOwner()), int(p.getImprovementType()),
			int(p.getRouteType()), int(p.isNOfRiver()), int(p.isWOfRiver()))
		if S["tiles"].get(i) != row:
			changes.append((i,) + row)
			S["tiles"][i] = row
	if changes:
		_emit(B, "map_chunk", {"scan": S["scan"], "rows": changes})
	if stop == size:
		_emit(B, "map_end", {"scan": S["scan"], "start_turn": S["start_turn"], "plots": size})
		S["last_scan"] = S["start_turn"]
		S["offset"] = 0
	else:
		S["offset"] = stop


def _deals(g):
	out = []
	for i in range(g.getIndexAfterLastDeal()):
		d = g.getDeal(i)
		if d is None or d.isNone():
			continue
		def side(n, getter):
			items = []
			for k in range(n):
				item = getter(k)
				items.append([int(item.ItemType), item.iData])
			return items
		out.append({"id": d.getID(), "since": d.getInitialGameTurn(), "first": d.getFirstPlayer(),
			"second": d.getSecondPlayer(), "first_gives": side(d.getLengthFirstTrades(), d.getFirstTrade),
			"second_gives": side(d.getLengthSecondTrades(), d.getSecondTrade)})
	return out


def _snapshot(B):
	gc, game = B.gc, B.gc.getGame()
	data = {"game_state": int(game.getGameState()), "winner": game.getWinner(), "victory": game.getVictory(),
		"cities": [], "units": [], "players": [], "teams": []}
	teams = set()
	failures = []
	for i in xrange(gc.getMAX_PLAYERS()):
		p = gc.getPlayer(i)
		if not p.isAlive():
			continue
		teams.add(p.getTeam())
		try:
			data["players"].append({"player": i, "team": p.getTeam(), "actor": _actor(B, i),
				"score": game.getPlayerScore(i), "gold": p.getGold(), "era": p.getCurrentEra(),
				"research": p.getCurrentResearch(), "religion": p.getStateReligion(),
				"civics": [p.getCivics(c) for c in xrange(gc.getNumCivicOptionInfos())]})
		except Exception:
			failures.append(["player", i])
		try:
			c, it = p.firstCity(False)
			while c and not c.isNone():
				data["cities"].append([i, c.getID(), c.getX(), c.getY(), c.getPopulation(),
					c.getFood(), c.getCulture(i), c.getOccupationTimer(), c.getDefenseModifier(False),
					c.getProduction(), c.getProductionUnit(), c.getProductionBuilding(),
					c.getProductionProject(), c.getProductionProcess()])
				c, it = p.nextCity(it, False)
		except Exception:
			failures.append(["cities", i])
		try:
			u, it = p.firstUnit(False)
			while u and not u.isNone():
				data["units"].append([i, u.getID(), u.getUnitType(), u.getX(), u.getY(),
					u.getDamage(), u.getLevel(), u.getExperience(), u.getMoves(), u.getGroupID(), u.getUnitAIType()])
				u, it = p.nextUnit(it, False)
		except Exception:
			failures.append(["units", i])
	for i in sorted(teams):
		try:
			t = gc.getTeam(i)
			row = {"team": i, "techs": [k for k in xrange(gc.getNumTechInfos()) if t.isHasTech(k)]}
			for key, test in (("wars", t.isAtWar), ("contacts", t.isHasMet), ("masters", t.isVassal),
				("open_borders", t.isOpenBorders), ("defensive_pacts", t.isDefensivePact)):
				row[key] = [j for j in sorted(teams) if i != j and test(j)]
			data["teams"].append(row)
		except Exception:
			failures.append(["team", i])
	try:
		data["deals"] = _deals(game)
	except Exception:
		failures.append(["deals"])
	if failures:
		data["missing"] = failures
		_warn(B, "snapshot fields")
	_emit(B, "snapshot", data)


def _xy(p):
	if p is None or p.isNone():
		return None
	return [p.getX(), p.getY()]


def _unit(u):
	if u is None or u.isNone():
		return None
	return {"owner": u.getOwner(), "id": u.getID(), "type": u.getUnitType(),
		"at": _xy(u), "damage": u.getDamage()}


def _city(c):
	return {"owner": c.getOwner(), "id": c.getID(), "at": _xy(c), "population": c.getPopulation()}


# Numeric-only callbacks. Fields identify involved seats and teams. A game
# effect without a known issuing seat belongs to the engine.
SCALARS = {
	"BeginPlayerTurn": ("turn_arg", "player"), "EndPlayerTurn": ("turn_arg", "player"),
	"BeginGameTurn": ("turn_arg",), "EndGameTurn": ("turn_arg",),
	"firstContact": ("team", "other_team"), "changeWar": ("war", "team", "other_team"),
	"vassalState": ("master_team", "subject_team", "active"), "victory": ("team", "victory"),
	"setPlayerAlive": ("player", "alive"), "goldenAge": ("player",), "endGoldenAge": ("player",),
	"playerChangeStateReligion": ("player", "new", "old"), "playerGoldTrade": ("from", "to", "gold"),
	"religionFounded": ("religion", "player"), "corporationFounded": ("corporation", "player"),
	"techAcquired": ("tech", "team", "player", "announced"), "techSelected": ("tech", "player"),
	"improvementBuilt": ("improvement", "x", "y"), "routeBuilt": ("route", "x", "y"),
	"improvementDestroyed": ("improvement", "owner", "x", "y"),
	"GameStart": (), "GameEnd": (), "OnLoad": (), "OnPreSave": ()
}
CITY = {"cityBuilt": None, "cityGrowth": None, "cultureExpansion": None, "cityRazed": "razed_by",
	"cityBuildingUnit": "unit_type", "cityBuildingBuilding": "building",
	"buildingBuilt": "building", "projectBuilt": "project", "cityHurry": "hurry"}
UNIT = {"unitPromoted": ("promotion",), "unitPillage": ("improvement", "route", "owner"),
	"unitSpreadReligionAttempt": ("religion", "success"), "unitBuildImprovement": ("build", "finished"),
	"unitGifted": ("given_by",), "unitKilled": ("killer",)}
URGENT = ("victory", "GameEnd", "EndGameTurn", "OnPreSave", "vassalState", "changeWar", "setPlayerAlive")


def _event(B, tag, a):
	d = {"event": tag}
	owner = None
	if tag in SCALARS:
		d.update(dict(zip(SCALARS[tag], a)))
		if tag in ("techSelected", "playerChangeStateReligion"):
			owner = d["player"]
		elif tag == "playerGoldTrade":
			owner = d["from"]
		elif tag == "setPlayerAlive":
			S["refresh"] = True
	elif tag == "selectionGroupPushMission":
		owner = a[0]
		d.update({"mission": int(a[1]), "count": a[2], "units": list(a[3])})
	elif tag == "unitMove":
		d.update({"unit": _unit(a[1]), "from": _xy(a[2]), "to": _xy(a[0])})
		owner = d["unit"]["owner"]
	elif tag == "combatResult":
		# A winner may have been defending. Do not invent an attacker.
		d.update({"winner": _unit(a[0]), "loser": _unit(a[1])})
	elif tag == "unitBuilt":
		d.update({"city": _city(a[0]), "unit": _unit(a[1])})
	elif tag == "nukeExplosion":
		d.update({"at": _xy(a[0]), "unit": _unit(a[1])})
		if d["unit"]:
			owner = d["unit"]["owner"]
	elif tag == "greatPersonBorn":
		d.update({"unit": _unit(a[0]), "player": a[1]})
	elif tag in UNIT:
		d["unit"] = _unit(a[0])
		d.update(dict(zip(UNIT[tag], a[1:])))
		if tag == "unitGifted":
			owner = d["given_by"]
		elif tag != "unitKilled":
			owner = d["unit"]["owner"]
	elif tag == "cityAcquired":
		d.update({"from": a[0], "to": a[1], "city": _city(a[2]), "conquest": a[3], "trade": a[4]})
	elif tag == "cityAcquiredAndKept":
		d["city"] = _city(a[1])
		owner = a[0]
	elif tag in CITY:
		d["city"] = _city(a[0])
		if CITY[tag]:
			d[CITY[tag]] = a[1]
		if tag in ("cityBuildingUnit", "cityBuildingBuilding", "cityHurry", "cityBuilt"):
			owner = d["city"]["owner"]
		elif tag == "cityRazed":
			owner = a[1]
	elif tag == "goodyReceived":
		d.update({"player": a[0], "at": _xy(a[1]), "goody": a[3]})
	elif tag == "plotFeatureRemoved":
		d.update({"at": _xy(a[0]), "feature": a[1]})
	elif tag in ("corporationSpread", "corporationRemove", "religionSpread", "religionRemove"):
		d.update({"type": a[0], "player": a[1], "city": _city(a[2])})
	else:
		return
	if tag in ("OnPreSave", "victory", "GameEnd"):
		S["capture"] = True
	_emit(B, "event", d, owner, tag in URGENT)


def _poll(B):
	turn = B.gc.getGame().getGameTurn()
	changed = turn != S.get("turn")
	S["turn"] = turn
	if changed or S.get("refresh") or not S["chosen"]:
		S["refresh"] = False
		try:
			_roster(B)
		except Exception:
			_warn(B, "roster")
	if not S.get("catalog"):
		S["catalog"] = True
		try:
			_catalog(B)
		except Exception:
			_warn(B, "catalog")
	if changed or S.get("capture"):
		S["capture"] = False
		try:
			_snapshot(B)
		except Exception:
			_warn(B, "snapshot")
	if not S.get("map_error"):
		try:
			_map(B, turn)
		except Exception:
			S["map_error"] = True
			_warn(B, "map")
	_flush(B)


def record(B, mode, *args):
	"""Never let an unavailable callback, bad record or disk error affect play."""
	if not ENABLED:
		return
	try:
		if mode == "reset":
			_flush(B)
			S.clear()
			WARNED.clear()
			S.update({"revision": B.g_worldRevision, "seq": 0, "reason": args[0],
				"actors": {}, "chosen": False, "pending": set(), "lines": [],
				"tiles": {}, "offset": 0, "scan": 0})
			return
		if S.get("revision") != B.g_worldRevision or S.get("blocked"):
			return
		if mode == "order":
			S["order"] = args[0]
			return
		if not B.gameReady():
			return
		if not S.get("started"):
			if not B.engineReady() or B.gc.getGame().isGameMultiPlayer() or not B.seatsConfigured():
				return
			S["started"] = True
			_emit(B, "branch", {"reason": S["reason"], "bridge_version": B.BRIDGE_VERSION}, None, True)
		if mode == "event":
			_event(B, args[0], args[1])
		elif mode == "poll":
			_poll(B)
		elif mode == "deal":
			a, b, first, second = args
			_emit(B, "deal", {"first": a, "second": b, "first_gives": first,
				"second_gives": second}, None, True)
		elif mode == "pilot":
			human, action, revision, reason = args
			_emit(B, "pilot", {"action":action, "control_revision":revision, "reason":reason}, human, True)
		elif mode in ("tribute","orbit","alliance","group"):
			kind, data, actor = args
			_emit(B, kind, data, actor, True)
		elif mode == "secession":
			action, subject, master, treaty = args[:4]
			actor = subject
			if len(args) > 4:
				actor = args[4]
			_emit(B, action, {"subject": subject, "master": master, "treaty": treaty}, actor, True)
	except Exception:
		_warn(B, mode)

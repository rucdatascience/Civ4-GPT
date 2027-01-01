# Runs under the game's Python 2.4 DLL with a minimal stand-in for Civ's API.
import os
import re
import shutil
import sys
import tempfile
import types


class Player:
	def __init__(self, number):
		self.number = number
		self.controlled = False
		self.ready = False
		self.units = []
		self.cities = []

	def isAlive(self):
		return self.number != 4

	def isEverAlive(self):
		return True

	def isBarbarian(self):
		return False

	def isMinorCiv(self):
		return False

	def isHuman(self):
		return self.number == 0

	def isTurnActive(self):
		return self.number != 3

	def isClaude(self):
		return self.controlled

	def setClaude(self, value):
		self.controlled = bool(value)

	def isClaudeReady(self):
		return self.ready

	def setClaudeReady(self, value):
		self.ready = bool(value)

	def getCivilizationDescription(self, unused):
		return u"Civilization %d" % self.number

	def getCivilizationType(self):
		return self.number

	def getLeaderType(self):
		return self.number

	def getTeam(self):
		return self.number

	def firstUnit(self, unused):
		return self.nextUnit(0, unused)

	def nextUnit(self, index, unused):
		if index >= len(self.units):
			return None, index
		return self.units[index], index + 1

	def getUnit(self, number):
		for unit in self.units:
			if unit.getID() == number:
				return unit
		return None

	def getSelectionGroup(self, gid):
		for unit in self.units:
			if unit.getGroupID() == gid:
				return unit.getGroup()
		return None

	def firstCity(self, unused):
		return self.nextCity(0, unused)

	def nextCity(self, index, unused):
		if index >= len(self.cities):
			return None, index
		return self.cities[index], index + 1


class Unit:
	def __init__(self, owner, number, group):
		self.owner = owner
		self.number = number
		self.group = group

	def getID(self):
		return self.number

	def getOwner(self):
		return self.owner

	def isNone(self):
		return False

	def isDead(self):
		return False

	def getGroupID(self):
		return self.group.getID()

	def getX(self):
		return 0

	def getY(self):
		return 0

	def getMoves(self):
		return 0

	def movesLeft(self):
		return 1

	def getGroup(self):
		return self.group

	def plot(self):
		return None


class Group:
	def __init__(self, owner, number, automatic=-1, queued=0):
		self.automatic = automatic
		self.queued = queued
		self.unit = Unit(owner, number, self)
		self.skips = 0

	def getHeadUnit(self):
		return self.unit

	def getUnitAt(self, index):
		assert index == 0
		return self.unit

	def getNumUnits(self):
		return 1

	def isAutomated(self):
		return self.automatic >= 0

	def getAutomateType(self):
		return self.automatic

	def setAutomateType(self, value):
		if value != self.automatic:
			self.automatic = value
			self.clearMissionQueue()

	def getLengthMissionQueue(self):
		return self.queued

	def clearMissionQueue(self):
		self.queued = 0

	def getID(self):
		return self.unit.getID() + 1000

	def getOwner(self):
		return self.unit.getOwner()

	def isNone(self):
		return False

	def readyToMove(self, any):
		return self.queued == 0

	def setActivityType(self, activity):
		assert activity == ActivityTypes.ACTIVITY_HOLD
		assert self.queued == 0
		self.skips += 1

	def pushMission(self, mission, *unused):
		raise AssertionError("must not queue a synthetic skip")


class City:
	def __init__(self, owner, number, queued=None):
		self.owner = owner
		self.number = number
		self.queued = queued or []

	def getID(self):
		return self.number

	def getOwner(self):
		return self.owner

	def getName(self):
		return "Town %d" % self.number

	def isNone(self):
		return False

	def getOrderQueueLength(self):
		return len(self.queued)

	def clearOrderQueue(self):
		self.queued = []

	def pushOrder(self, kind, item, *unused):
		self.queued.append((kind, item))


class BaseGameUtils:
	def _claudeOrigUnitUpdate(self, unused):
		return "stock unit"

	def _claudeOrigChooseProduction(self, unused):
		return "stock production"


class AutomateTypes(object):
	NO_AUTOMATE = -1

	def __new__(cls, value):
		return value


class ActivityTypes:
	ACTIVITY_HOLD = 7

class MissionTypes(int):
	MISSION_MOVE_TO = 0
	MISSION_SKIP = 3


class MissionAITypes:
	NO_MISSIONAI = -1


class Game:
	def isFinalInitialized(self):
		return True

	def isNetworkMultiPlayer(self):
		return False

	isGameMultiPlayer = isNetworkMultiPlayer
	def getAIAutoPlay(self):
		return 0

	def getActivePlayer(self):
		return 0

	def countHumanPlayersAlive(self):
		return int(B.gc.getPlayer(0).isAlive())

	def getGameState(self):
		return 2

	def getGameTurn(self):
		return 7

	def getGameTurnYear(self, turn=None):
		return -3400

	getTurnYear = getGameTurnYear

	def claudeSetSimultaneousTurns(self, value):
		pass


class Context:
	def __init__(self):
		self.players = [Player(i) for i in range(5)]
		self.game = Game()

	def getGame(self):
		return self.game

	def getMAX_PLAYERS(self):
		return len(self.players)

	getMAX_CIV_PLAYERS = getMAX_PLAYERS

	def getPlayer(self, number):
		return self.players[number]

	def getCivilizationInfo(self, number):
		return BriefTech("CIVILIZATION_%d" % number)

	def getLeaderHeadInfo(self, number):
		return BriefTech("LEADER_%d" % number)


def transact(name, values):
	request = {"id": name, "cmd": "ping", "args": {}}
	request.update(values)
	fileName = "%s.json" % name
	B.writeAtomic(os.path.join(B.IN_DIR, fileName), B.toJson(request))
	B.handleRequest(fileName)
	f = open(os.path.join(B.REPLY_DIR, fileName), "rb")
	try:
		return B.fromJson(f.read())
	finally:
		f.close()


def verify():
	assert B.OUT_DIR == home
	assert B.getClaudePlayer() == -1
	assert B.agentPlayers() == []
	B.writeAtomic(B.CONFIG_FILE, "players = auto\nmulti = yes\nexec = on\n")
	B.saveModels({"1": "gpt", "2": "builtin", "3": "gpt", "4": "gpt"})
	assert B.agentPlayers() == []  # picker has not finished
	B.saveModels({"1": "gpt", "2": "builtin", "3": "gpt", "4": "gpt", "done": True})
	assert B.agentPlayers() == [1, 3]
	assert transact("readonly_before_control", {"cmd": "chat", "player": 1})["ok"] is False
	B.forEachSeat(B.startSeatWhenAvailable)
	B.forEachSeat(B.startSeatWhenAvailable)
	state = transact("test_ping", {})["result"]
	assert state["selection_ready"] and state["engine_ready"]
	assert state["pending_players"] == [1]
	assert [seat["player"] for seat in state["seats"]] == [1, 3]
	assert [seat["controlled"] for seat in state["seats"]] == [True, True]
	assert [(seat["civ_id"], seat["leader_id"]) for seat in state["seats"]] == [
		("CIVILIZATION_1", "LEADER_1"), ("CIVILIZATION_3", "LEADER_3")]
	assert not B.gc.getPlayer(2).isClaude()
	previous = B.actAs(1)
	try:
		B.writeChat("player", u"\u4f60\u597d, first seat", "you")
	finally:
		B.actAs(previous)
	assert transact("first_chat", {"cmd": "chat", "player": 1, "turn": 7})["result"][0]["text"] == u"\u4f60\u597d, first seat"
	assert transact("second_chat", {"cmd": "chat", "player": 3})["result"] == []
	assert transact("wrong_player", {"cmd": "chat", "player": 2})["ok"] is False
	assert transact("human_player", {"cmd": "chat", "player": 0})["ok"] is False
	assert transact("wrong_turn", {"cmd": "chat", "player": 1, "turn": 6})["ok"] is False
	assert transact("director_exec", {"cmd": "exec", "player": 1, "dev": True})["ok"] is False
	assert transact("unrecognized_field", {"dev": True})["ok"] is False
	assert transact("wrong_id", {"id": "../wrong_id"})["ok"] is False
	assert transact("bad_gate", {"cmd": "gate", "player": 1, "args": {"on": False}})["ok"] is False
	assert transact("gate_inspect", {"cmd": "gate", "player": 1})["ok"] is True
	assert transact("bad_area_size", {"cmd": "area", "player": 1, "args": {"r": 5000}})["ok"] is False
	for number in (1, 3):
		f = open(os.path.join(B.seatDir(number), "events.jsonl"), "rb")
		try:
			wakes = [row for row in f if B.fromJson(row)["kind"] == "claude_wake"]
		finally:
			f.close()
		assert len(wakes) == 1


def verifyPilot():
	# Exercise the real mailbox, including role switches while a decision
	# is in flight. The DLL is represented by a human with a busy animation.
	P = B.Pilot
	game, human = B.gc.getGame(), B.gc.getPlayer(0)
	world = B.g_worldRevision
	times, turns, blocked, ends, popups, lines = [15.0], [7], [True], [], [], []
	def handoff(on):
		human.setClaude(on)
		human.setClaudeReady(not on)
		return True
	def finish():
		assert human.isHuman() and human.isClaude() and human.isClaudeReady()
		if blocked[0]:
			return False
		ends.append(turns[0])
		return True
	def send(label, revision, cmd="brief", args=None):
		return transact("pilot_" + label, {"player":0, "turn":turns[0], "cmd":cmd,
			"world_revision":revision, "args":args or {}})
	def choices():
		B.saveProposals({"next":2,"open":{"1":{"comment":"free_tech","data":0}}})
	def reject(fn, *args):
		try:
			fn(*args)
		except ValueError:
			return
		raise AssertionError("should have rejected command")
	names = ("collectPlayers","collectMyEmpire","collectMyUnits","collectForeignSeen","camClock","CyInterface")
	old = [(name,getattr(B,name,None)) for name in names]
	ui = types.ModuleType("interface")
	ui.addImmediateMessage = lambda line, sound: lines.append(line)
	B.CyInterface = lambda: ui
	for key in names[:4]:
		setattr(B,key,lambda i: [])
	B.camClock = lambda: times[0]
	game.civaiSetDelegated = handoff
	game.civaiIsDelegated = human.isClaude
	game.civaiFinishDelegatedTurn = finish
	game.getGameTurn = lambda: turns[0]
	human.getCurrentEra = lambda: 2
	human.chooseTech = lambda count,text,front: popups.append(count)
	group, city = Group(0, 140, -1, 1), City(0, 150, [[0,1]])
	human.units, human.cities = [group.unit], [city]
	human.getCurrentResearch = lambda: 1
	city.isDisorder = lambda: False
	try:
		reject(P.toggle, B, 1)
		game.isGameMultiPlayer = lambda: True
		reject(P.toggle, B, 0)
		del game.isGameMultiPlayer
		assert not P.enabled(B)
		P.toggle(B,0)
		a = P.revision(B)
		assert a and a != world and human.isHuman() and P.owns(B,0)
		assert B.agentPlayers() == [1,3] and B.controlledPlayers() == [1,3,0]
		B.forEachSeat(B.startSeatWhenAvailable)
		assert city.getOrderQueueLength() == 1 and group.queued == 1
		first = transact("pilot_ping",{})["result"]
		assert first["world_revision"] == world and 0 in first["pending_players"]
		assert first["seats"][-1]["control_revision"] == a and first["seats"][-1]["delegated"]
		assert not send("wrong_world",world,"ready")["ok"]
		assert not transact("pilot_unscoped", {"cmd":"ready","player":0})["ok"]
		assert not transact("pilot_noturn", {"cmd":"ready","player":0,"world_revision":a})["ok"]
		assert not transact("pilot_peer", {"cmd":"pilot_return","player":1,"world_revision":world,"turn":7})["ok"]
		assert not send("gate",a,"hold")["ok"] and not send("live",a,"live_read")["ok"]
		assert send("initial",a)["result"]["campaign"]["commander"]["orders"] == u""
		assert not B.asSeatOf(0,P.acting,B,0)
		reject(P.direct,B,1,u"wrong seat")
		reject(P.direct,B,0,u"A" * 1501)
		text = u"@Rome \u5b88\u4f4f\u897f\u7ebf\nNo new wars."
		P.direct(B,0,text)
		b = P.revision(B)
		assert b != a and B.g_worldRevision == world and not send("late",a,"ready")["ok"]
		state = send("new",b)["result"]
		assert state["world_revision"] == b and state["campaign"]["commander"]["orders"] == text
		assert send("status",b,"status")["result"]["campaign"]["commander"]["orders"] == text
		assert not send("chat",b,"chat")["result"]
		other = transact("pilot_private",{"cmd":"brief","player":1,"world_revision":world})["result"]
		assert "commander" not in other.get("campaign",{}) and text not in repr(first)
		assert not [s for s in lines if text in s]
		B.asSeatOf(0,B.saveClaims,{140:{"target":[5,6]}})
		assert B.asSeatOf(0,B.loadClaims)[140]["target"] == [5,6]
		assert send("ready",b,"ready")["ok"] and human.isClaudeReady()
		P.tick(B)
		assert not ends
		assert not send("after_ready",b,"ready")["ok"]
		blocked[0] = False
		P.tick(B)
		P.tick(B)
		assert ends == [7]
		turns[0] = 8
		B.asSeatOf(0,B.seatTurnStart,8)
		assert not human.isClaudeReady() and P.orders(B) == text
		assert send("ready_again",b,"ready")["ok"]
		P.tick(B)
		assert ends == [7,8]
		B.asSeatOf(0,choices)
		P.toggle(B,0)
		assert not P.enabled(B) and popups == [1] and not human.isClaude() and human.isHuman()
		assert not send("late_after_reclaim",b,"ready")["ok"]
		assert B.controlledPlayers() == [1,3] and P.orders(B) == u""
		P.toggle(B,0)
		c = P.revision(B)
		assert c != b and not send("past_session",b,"ready")["ok"]
		assert not B.asSeatOf(0,B.loadClaims) and not B.asSeatOf(0,B.loadProposals)["open"]
		assert send("failed",c,"pilot_return")["ok"] and not P.enabled(B)
		P.toggle(B,0)
		times[0] += P.STALL_SECONDS + 1
		P.tick(B)
		assert not P.enabled(B) and not human.isClaude() and ends == [7,8]
		P.toggle(B,0)
		P.direct(B,0,text)
		P.direct(B,0,u"")
		assert P.orders(B) == u""
		last = P.revision(B)
		B.resetSeatLifecycle("load")
		assert not P.enabled(B) and world != B.g_worldRevision and not send("reload",last,"ready")["ok"]
		P.toggle(B,0)
		human.isAlive = lambda: False
		P.tick(B)
		assert not P.enabled(B)
		del human.isAlive
		print "Python 2.4 verified private orders, two pilot turns, reclaim, watchdog, last replies and reload."
	finally:
		P.reset(B)
		human.units, human.cities = [], []
		del game.getGameTurn
		for name,func in old:
			if func is not None:
				setattr(B,name,func)
			elif hasattr(B,name):
				delattr(B,name)


def verifyElimination():
	human = B.gc.getPlayer(0)
	normal = transact("extended_alive", {})["result"]
	assert not normal["human_eliminated"] and normal["seats"]
	human.isAlive = lambda: False
	try:
		terminal = transact("eliminated", {})["result"]
		assert terminal["human_eliminated"] and not terminal["pending_players"]
		assert terminal["seats"] == terminal["diplomacy"] == []
		for cmd in ("brief","ready","build","live_reply","say"):
			reply = transact("eliminated_" + cmd, {"cmd":cmd,"turn":7,"world_revision":B.g_worldRevision,"player":1})
			assert not reply["ok"] and "human eliminated" in reply["error"]
	finally:
		del human.isAlive
	assert not transact("playing_again", {})["result"]["human_eliminated"]
	print "Elimination cancels all seats and rejects late orders. A live extended game can resume."

class StockEventManager:
	def onGameStart(self, args):
		pass

	def onLoadGame(self, args):
		return 0


def verifyWorldRevision():
	pattern = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z"
	initial = transact("revision_initial", {})["result"]
	assert re.match(pattern, initial["world_revision"])
	managerModule = types.ModuleType("CvEventManager")
	managerModule.CvEventManager = StockEventManager
	sys.modules["CvEventManager"] = managerModule
	try:
		eventFile = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "ClaudeEventManager.py")
		manager = types.ModuleType("ClaudeEventManager")
		execfile(eventFile, manager.__dict__)
		events = manager.ClaudeEventManager()
		events.onGameStart([])
		started = transact("revision_started", {})["result"]
		assert re.match(pattern, started["world_revision"])
		assert started["world_revision"] != initial["world_revision"]
		assert events.onLoadGame([]) == 0
		loaded = transact("revision_loaded", {})["result"]
	finally:
		del sys.modules["CvEventManager"]
	current = loaded["world_revision"]
	assert re.match(pattern, current)
	assert current != started["world_revision"] and loaded["turn"] == started["turn"]
	player = B.gc.getPlayer(1)
	assert not player.isClaudeReady()
	stale = transact("revision_stale_ready", {"cmd": "ready", "turn": loaded["turn"], "player": 1,
		"world_revision": started["world_revision"]})
	assert not stale["ok"] and stale["error"] == "stale world revision"
	assert not player.isClaudeReady()
	assert transact("revision_current_chat", {"cmd": "chat", "player": 1, "world_revision": current})["ok"]
	assert transact("revision_legacy_chat", {"cmd": "chat", "player": 1})["ok"]
	names = ("collectPlayers", "collectMyEmpire", "collectMyUnits", "collectForeignSeen")
	saved = [(name, getattr(B, name)) for name in names]
	try:
		for name in names:
			setattr(B, name, lambda unused: [])
		snapshot = transact("revision_status", {"cmd": "status", "player": 1, "world_revision": current})["result"]
		assert snapshot["world_revision"] == current
	finally:
		for name, func in saved:
			setattr(B, name, func)


def verifyReplays():
	p = B.gc.getPlayer(1)
	previous = B.actAs(1)
	saved = p.units, B.waypoints, getattr(B, "CyMap", None), B.loadClaims()
	try:
		mp = types.ModuleType("dummyMap")
		mp.plot = lambda x, y: None
		B.CyMap = lambda: mp
		B.waypoints = lambda u, x, y: [(x, y)]
		for case in ("lost", "switched", "queued", "idle", "dead", "special"):
			group = Group(1, 77)
			p.units = [group.unit]
			other = Group(1, 77)
			other.getID = lambda: 1234
			calls = []
			def stale(*args):
				raise AssertionError("read through a retired group or unit")
			def issue(m, x, y, flags, append, manual, ai, plot, u):
				assert not manual and not append
				calls.append(m)
				if case in ("lost", "switched", "special"):
					p.units = []
					if case == "switched":
						p.units = [other.unit]
					group.getLengthMissionQueue = group.readyToMove = group.getID = stale
					u.isDead = u.movesLeft = u.getID = stale
				if case == "queued":
					group.queued = 1
				if case == "dead":
					u.isDead = lambda: True
			group.pushMission = issue
			claim = {"target": [5, 6]}
			if case == "special":
				claim = {"mission": [4, -1, -1], "started": False}
			B.saveClaims({77: claim})
			assert B.aiUnitUpdate(BaseGameUtils(), [group.unit]) == 1
			assert len(calls) == 1 and group.skips == int(case == "idle") and other.skips == 0
		print "Verified mission lifetime: lost unit, changed group, pending order, idle, dead and consumed unit."
	finally:
		p.units, B.waypoints, B.CyMap, claims = saved
		B.saveClaims(claims)
		B.actAs(previous)


def verifyOwnership():
	player = B.gc.getPlayer(1)
	inherited = Group(1, 10, automatic=2, queued=1)
	ordered = Group(1, 11, queued=1)
	empty = City(1, 20, [(1, 5)])
	manual = City(1, 21)
	automatic = City(1, 22, [(1, 7)])
	player.units = [inherited.unit, ordered.unit]
	player.cities = [empty, manual, automatic]
	utils = BaseGameUtils()
	previous = B.actAs(1)
	try:
		B.saveClaims({11: {"target": [2, 3]}})
		B.saveCityClaims({"1:21": [[1, 6]], "1:22": None})
		B.clearInheritedOrders(player)
		assert inherited.queued == 0 and not inherited.isAutomated()
		assert ordered.queued == 1
		assert not empty.queued and automatic.queued == [(1, 7)]
		assert B.aiUnitUpdate(utils, [inherited.unit]) == 1 and inherited.skips == 1
		assert B.aiUnitUpdate(utils, [ordered.unit]) == 1 and ordered.skips == 0
		assert B.aiUnitUpdate(utils, [Group(2, 10).unit]) == "stock unit"
		B.setUnitAutomation(inherited, 2)
		assert inherited.isAutomated()
		assert B.aiUnitUpdate(utils, [inherited.unit]) == "stock unit"
		assert B.cmdClaim({"id": 10})["claimed"] and not inherited.isAutomated()
		assert B.aiUnitUpdate(utils, [inherited.unit]) == 1 and inherited.skips == 2
		assert not B.cmdRelease({"id": 10})["claimed"]
		assert B.aiUnitUpdate(utils, [inherited.unit]) == "stock unit"
		assert B.aiChooseProduction(utils, [empty]) is True and not empty.queued
		assert B.aiChooseProduction(utils, [manual]) is True and manual.queued == [(1, 6)]
		B.cityItemDone(manual, 1, 6)
		manual.clearOrderQueue()
		assert B.aiChooseProduction(utils, [manual]) is True and not manual.queued
		assert B.aiChooseProduction(utils, [automatic]) == "stock production"
		assert B.aiChooseProduction(utils, [City(2, 20)]) == "stock production"
	finally:
		B.actAs(previous)


class BriefPlot:
	def __init__(self, x, y):
		self.x, self.y = x, y

	def getX(self):
		return self.x

	def getY(self):
		return self.y

	def isNone(self):
		return False

	def isRevealed(self, team, debug):
		assert team == 1 and not debug
		return (self.x, self.y) != (2, 3)

	def isVisible(self, team, debug):
		return self.isRevealed(team, debug) and (self.x, self.y) != (1, 2)

	def getTerrainType(self):
		return 0

	def getFeatureType(self):
		assert self.isVisible(1, False)
		return -1

	def getBonusType(self, team):
		assert self.isVisible(team, False)
		return -1

	def getRevealedOwner(self, team, debug):
		assert team == 1 and not debug
		return -1

	def calculateYield(self, kind, display):
		assert self.isVisible(1, False)
		return (2, 1, 0)[kind]

	def isVisibleEnemyUnit(self, owner):
		assert owner == 1 and self.isVisible(1, False)
		return (self.x, self.y) == (3, 2)

	def isHills(self):
		return False

	isPeak = isHills
	isCoastalLand = isHills
	isRiverSide = isHills
	isFreshWater = isHills
	isCity = isHills


class BriefTech:
	def __init__(self, name, required=-1, alternative=-1):
		self.name, self.required, self.alternative = name, required, alternative

	def getType(self):
		return self.name

	def getPrereqAndTechs(self, index):
		return self.required

	def getPrereqOrTechs(self, index):
		return self.alternative


def verifyBrief():
	player = B.gc.getPlayer(1)
	other = B.gc.getPlayer(3)
	group = Group(1, 250)
	unit = group.unit
	unit.canMove = lambda: True
	unit.isCargo = lambda: False
	unit.getUnitType = lambda: 0
	unit.getX = lambda: 2
	unit.getY = lambda: 2
	unit.plot = lambda: BriefPlot(2, 2)
	unit.canMoveInto = lambda plot, attack, declare, ignoreLoad: (plot.x, plot.y) in ((1, 1), (3, 1))
	unit.canFound = lambda plot, visible: (plot.x, plot.y) == (1, 1)
	group.canStartMission = lambda mission, data1, data2, plot, visible: mission == 1
	player.cities = []
	player.units = [unit]
	other.cities = []
	other.units = []
	for p in (player, other):
		p.getCurrentResearch = lambda: -1
		p.isFoundedFirstCity = lambda: False
		p.getAdvancedStartPoints = lambda: -1
		p.canEverResearch = lambda i: i != 4
		p.canTrain = lambda i, continuing, visible: True
		p.getCivilizationType = lambda: 0
	player.getNumCities = lambda: len(player.cities)
	other.getNumCities = lambda: len(other.cities)
	techs = [BriefTech("TECH_FISHING"), BriefTech("TECH_AGRICULTURE"),
		BriefTech("TECH_SAILING", 0), BriefTech("TECH_POTTERY", -1, 1), BriefTech("TECH_DISABLED")]
	team = types.ModuleType("team")
	team.isHasTech = lambda i: i == 0
	B.gc.getTeam = lambda i: team
	B.gc.getNumTechInfos = lambda: len(techs)
	B.gc.getTechInfo = lambda i: techs[i]
	B.gc.getNUM_AND_TECH_PREREQS = lambda: 1
	B.gc.getNUM_OR_TECH_PREREQS = lambda: 1
	B.gc.getTerrainInfo = lambda i: BriefTech("TERRAIN_GRASS")
	B.gc.getFeatureInfo = lambda i: BriefTech("FEATURE_FOREST")
	B.gc.getBonusInfo = lambda i: BriefTech("BONUS_HORSE")
	B.gc.getNumUnitClassInfos = lambda: 1
	civ = types.ModuleType("civ")
	civ.getCivilizationUnits = lambda i: i
	B.gc.getCivilizationInfo = lambda i: civ
	settler = BriefTech("UNIT_SETTLER")
	settler.isFound = lambda: True
	settler.getWorkRate = lambda: 0
	settler.getDomainType = lambda: 0
	B.gc.getUnitInfo = lambda i: settler
	B.gc.getNumBuildingClassInfos = lambda: 0
	B.gc.getNumProjectInfos = lambda: 0
	B.gc.getNumProcessInfos = lambda: 0
	B.MissionTypes.MISSION_FOUND = 1
	B.YieldTypes = int
	B.DomainTypes = types.ModuleType("domains")
	B.DomainTypes.DOMAIN_LAND = 0
	gameMap = types.ModuleType("CyMap")
	gameMap.plot = BriefPlot
	B.CyMap = lambda: gameMap
	def fakeStatus(args):
		i = B.getClaudePlayer()
		rows = []
		if i == 1:
			rows.append({"id": 250, "moves": 60, "automated": False, "missions_queued": 0})
		return {"me": i, "turn": 7, "year": -3400, "world_revision": B.g_worldRevision,
			"my_empire": {}, "players": [], "foreign_seen": [], "my_units": rows}
	B.cmdStatus = fakeStatus
	B.proposalText = lambda data: data["text"]
	previous = B.actAs(1)
	try:
		B.saveProposals({"open": {"4": {"turn": 7, "text": "private first-seat offer"}}})
		B.writeEvent("war_declared", {"team": "one", "against": "two"})
	finally:
		B.actAs(previous)
	reply = transact("brief_opening", {"cmd": "brief", "player": 1, "turn": 7})
	assert reply["ok"]
	state = reply["result"]
	assert state["me"] == 1 and state["my_units"][0]["id"] == 250
	assert state["world_revision"] == B.g_worldRevision
	brief = state["briefing"]
	assert not brief["unavailable"], repr(brief["unavailable"]) + "\n" + open(os.path.join(home, "bridge.log")).read()
	assert brief["research"]["after_founding"]
	assert brief["research"]["known_techs"] == ["TECH_FISHING"]
	assert brief["research"]["can_research"] == [{"tech": "TECH_AGRICULTURE", "turns": None},
		{"tech": "TECH_SAILING", "turns": None}]
	assert brief["first_city_units"] == ["UNIT_SETTLER"]
	assert brief["units"] == [{"id": 250, "at": [2, 2], "moves": [[1, 1], [3, 1]],
		"settle": [[1, 1], [2, 2]], "actions": ["FOUND"]}]
	tiles = dict((tuple(row[:2]), row) for row in brief["tiles"])
	assert (2, 3) not in tiles
	assert "fog" in tiles[(1, 2)][-2] and tiles[(1, 2)][-1] is None
	assert "enemy" in tiles[(3, 2)][-2]
	assert brief["proposals"]["open"] == ["#4 (turn 7): private first-seat offer"]
	assert brief["events"] == [{"kind": "war_declared", "turn": 7, "team": "one", "against": "two"}]
	assert brief["chat"][0]["text"].endswith("first seat")
	second = transact("brief_other", {"cmd": "brief", "player": 3, "turn": 7})["result"]["briefing"]
	assert second["events"] == [] and second["chat"] == [] and second["proposals"]["open"] == []
	assert not transact("brief_bad_args", {"cmd": "brief", "player": 1, "args": {"all_seats": True}})["ok"]
	assert not transact("brief_builtin", {"cmd": "brief", "player": 2})["ok"]
	city = City(1, 201)
	city.getX = lambda: 2
	city.getY = lambda: 2
	city.isDisorder = lambda: False
	city.isCapital = lambda: True
	city.canTrain = lambda i, continuing, visible: True
	player.cities = [city]
	player.isFoundedFirstCity = lambda: True
	player.canResearch = lambda tech, trade: tech == 1
	player.getResearchTurnsLeft = lambda tech, overflow: 4
	brief = transact("brief_after_found", {"cmd": "brief", "player": 1})["result"]["briefing"]
	assert brief["research"]["can_research"] == [{"tech": "TECH_AGRICULTURE", "turns": 4}]
	assert brief["cities"][0]["units"] == ["UNIT_SETTLER"] and brief["first_city_units"] == []
	city.canTrain = None
	brief = transact("brief_degraded", {"cmd": "brief", "player": 1})["result"]["briefing"]
	assert brief["unavailable"] == ["cities"] and brief["cities"] == []
	assert brief["units"][0]["actions"] == ["FOUND"]
	assert group.skips == 0 and city.getOrderQueueLength() == 0


def verifyInbox():
	names = [u"Yahuis", u"Augustus Caesar", u"Ragnar", u"Ragnar", u"Tokugawa"]
	civs = [u"China", u"Rome", u"Greece", u"Vikings", u"Japan"]
	B.realName = lambda i: names[i]
	for i in range(len(civs)):
		B.gc.getPlayer(i).getCivilizationShortDescription = lambda unused, i=i: civs[i]
		B.gc.getPlayer(i).getName = lambda i=i: names[i]
	B.gc.getTeam(0).isHasMet = lambda team: True
	B.gc.getEVENT_MESSAGE_TIME = lambda: 2
	sent = []
	ui = types.ModuleType("chat")
	ui.addMessage = lambda to, *args: sent.append(to)
	B.CyInterface = lambda: ui
	B.InterfaceMessageTypes = types.ModuleType("messages")
	B.InterfaceMessageTypes.MESSAGE_TYPE_MAJOR_EVENT = 1
	def call(label, cmd, args, player=1):
		return transact("inbox_" + label, {"cmd":cmd, "player":player, "turn":7,
			"world_revision":B.g_worldRevision, "args":args})
	team = B.gc.getTeam(B.gc.getPlayer(1).getTeam())
	oldMet = team.isHasMet
	team.isHasMet = lambda other: other == B.gc.getPlayer(0).getTeam()
	try:
		contacts = call("latest", "chat_contacts", {})["result"]["contacts"]
		assert [p["id"] for p in contacts] == [0] and contacts[0]["human"]
		assert not call("not_met", "say", {"to":"3","text":"Private."})["ok"]
	finally:
		team.isHasMet = oldMet
	for n, target in enumerate([u"Yahuis (China)", u"Human player (China)", u"0", 0, u"Ragnar (Vikings)"]):
		reply = call("private_%d" % n, "say", {"to":target, "text":u"Propose peace."})
		assert reply["ok"] and reply["result"]["shown"], repr(reply)
		assert reply["result"]["recipient"] == [0,0,0,0,3][n]
	for n, target in enumerate([u"Ragnar", u"", u"Yah", u"Yahuis (Rome)", u"Tokugawa", u"Greece"]):
		assert not call("denied_%d" % n, "say", {"to":target, "text":u"A private offer."})["ok"]
	assert sent == [0,0,0,0]
	assert call("received", "chat", {}, 3)["result"][-1]["text"] == u"Propose peace."
	cursor = call("start", "brief", {})["result"]["inbox_revision"]
	other = call("other", "brief", {}, 3)["result"]["inbox_revision"]
	prev = B.actAs(1)
	try:
		for text in (u"Take Cumae.", u"Sign peace immediately."):
			B.writeEvent("message_from_leader", {"text":text,"from":u"Ragnar (Vikings)","private":True})
	finally:
		B.actAs(prev)
	assert not call("isolated", "inbox", {"since":other}, 3)["result"]["events"]
	delta = call("delta", "inbox", {"since":cursor})["result"]
	assert [e["text"] for e in delta["events"]] == [u"Take Cumae.", u"Sign peace immediately."]
	performed = []
	B.COMMANDS["war"] = lambda args: performed.append(args)
	held = call("hold", "war", {"player":"3","_inbox_revision":cursor})
	assert held["result"]["inbox"] == delta and held["result"]["deferred"] and not performed
	assert not call("invalid", "war", {"player":"3","_inbox_revision":-1})["ok"]
	assert call("approved", "war", {"player":"3","_inbox_revision":delta["revision"]})["ok"]
	assert performed == [{"player":"3"}]
	prev = B.actAs(1)
	try:
		B.writeEvent("message_from_player", {"text":u"Any terms?", "private":True})
		for i in range(7):
			B.writeChat("claude", u"Outgoing report.", "all")
	finally:
		B.actAs(prev)
	nativeRead = B.Live.read
	try:
		B.Live.read = lambda args: {"turn":7,"message":u"Any terms?"}
		live = call("ticket", "live_read", {"id":18})["result"]
	finally:
		B.Live.read = nativeRead
	assert live["inbox_revision"] == delta["revision"] + 1
	for cmd in ("demand_tribute", "answer_tribute", "group_say", "alliance"):
		assert cmd in B.COMMANDS
		missing = transact("stale_" + cmd, {"cmd":cmd, "player":1, "turn":7, "args":{}})
		assert not missing["ok"] and "world revision" in missing["error"]
	B.asSeatOf(1, B.writeEvent, "tribute_demand", {"subject":1,"master":3,"item":{"kind":"city","id":10}})
	updates = call("tribute", "inbox", {"since":live["inbox_revision"]})["result"]["events"]
	assert len(updates) == 1 and updates[0]["kind"] == "tribute_demand"
	assert not [e for e in call("private_tribute", "inbox", {"since":0}, 3)["result"]["events"] if e["kind"] == "tribute_demand"]
	assert not [r for r in live["recent_diplomacy"] if r["kind"] == "message_from_player"]
	assert live["recent_diplomacy"][-1]["text"] == u"Sign peace immediately."
	assert [r for r in call("next_brief", "brief", {})["result"]["briefing"]["chat"] if r["from"] == "player"]
	B.resetSeatLifecycle()
	assert not call("reloaded", "inbox", {"since":0})["result"]["events"]


parent = os.path.realpath(tempfile.gettempdir())
home = os.path.realpath(tempfile.mkdtemp(prefix="civai-test-", dir=parent))
try:
	os.environ["CIVAI_BRIDGE_DIR"] = home
	extensions = types.ModuleType("CvPythonExtensions")
	extensions.CyGlobalContext = Context
	extensions.AutomateTypes = AutomateTypes
	extensions.MissionTypes = MissionTypes
	extensions.ActivityTypes = ActivityTypes
	extensions.MissionAITypes = MissionAITypes
	extensions.OrderTypes = int
	sys.modules["CvPythonExtensions"] = extensions
	sys.path.insert(0,os.environ["CIVAI_VERIFY_PLUGIN"])
	B = types.ModuleType("ClaudeBridge")
	B.__file__ = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "ClaudeBridge.py")
	sys.modules["ClaudeBridge"] = B
	source = open(B.__file__, "r")
	try:
		code = compile(source.read(), B.__file__, "exec")
	finally:
		source.close()
	exec code in B.__dict__
	B.realName = lambda i: u"Leader %d" % i
	B.announceShips = lambda: None
	os.makedirs(B.IN_DIR)
	os.makedirs(B.REPLY_DIR)
	verify()
	verifyPilot()
	verifyElimination()
	verifyWorldRevision()
	verifyOwnership()
	verifyReplays()
	verifyBrief()
	verifyInbox()
	print "Python 2.4 verified world revisions, seat ownership, automation, scoped briefings, and the mailbox."
finally:
	if os.path.dirname(home) == parent and os.path.basename(home).startswith("civai-test-"):
		shutil.rmtree(home)

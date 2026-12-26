"""Offline checks of the real Python 2.4 observer and its bridge hooks."""
import os
import sys
import types
import tempfile
import shutil


class Stub:
	def __init__(self, **kw):
		self.__dict__.update(kw)


def yes(*a):
	return True


def no(*a):
	return False


def item(n):
	return Stub(getType=lambda: "TEST_%d" % n)


def plot(index):
	return Stub(isNone=no, getX=lambda: index, getY=lambda: 0, getPlotType=lambda: 2,
		getTerrainType=lambda: 5, getFeatureType=lambda: -1, getBonusType=lambda team: -1,
		getOwner=lambda: owners[index], getImprovementType=lambda: 3, getRouteType=lambda: 1,
		isNOfRiver=no, isWOfRiver=yes)


def unit(owner):
	return Stub(isNone=no, getOwner=lambda: owner, getID=lambda: 11, getX=lambda: owner,
		getY=lambda: 0, getUnitType=lambda: 1, getDamage=lambda: 13, getLevel=lambda: 3,
		getExperience=lambda: 5, getMoves=lambda: 60, getGroupID=lambda: 9, getUnitAIType=lambda: 2)


def city(owner):
	return Stub(isNone=no, getOwner=lambda: owner, getID=lambda: 17, getX=lambda: owner,
		getY=lambda: 0, getPopulation=lambda: 10, getCulture=lambda i: 15, getFood=lambda: 7,
		getProduction=lambda: 22, getProductionBuilding=lambda: 3, getProductionUnit=lambda: -1,
		getProductionProcess=lambda: -1, getProductionProject=lambda: -1, getOccupationTimer=lambda: 0,
		getDefenseModifier=lambda ignore: 45, getName=lambda: "PRIVATE LABEL")


def player(i):
	return Stub(isEverAlive=yes, isAlive=yes, isHuman=lambda: i == 0,
		isBarbarian=lambda: i == 3, isClaude=lambda: chosen[0] and i == 1,
		getTeam=lambda: i, getCivilizationType=lambda: i, getLeaderType=lambda: i + 1,
		getCivics=lambda c: 2, getGold=lambda: 75, getCurrentEra=lambda: 0, getStateReligion=lambda: 2,
		getCurrentResearch=lambda: 1, firstUnit=lambda rev: (unit(i), 1), nextUnit=lambda it, rev: (None, 0),
		firstCity=lambda rev: (city(i), 1), nextCity=lambda it, rev: (None, 0),
		getName=lambda: "PRIVATE LABEL")


def team(i):
	return Stub(isHasMet=yes, isAtWar=no, isVassal=lambda j: i == 1 and j == 0,
		isOpenBorders=no, isDefensivePact=no, isHasTech=lambda tech: tech == 0)


chosen, turn, owners = [False], [104], [0, 1, 2, 3]
world = Stub(getGridWidth=lambda: 4, getGridHeight=lambda: 1, isWrapX=yes, isWrapY=no,
	numPlots=lambda: 4, plotByIndex=plot)
deal = Stub(isNone=no, getID=lambda: 88, getInitialGameTurn=lambda: 100,
	getFirstPlayer=lambda: 1, getSecondPlayer=lambda: 0,
	getLengthFirstTrades=lambda: 1, getFirstTrade=lambda i: Stub(ItemType=3, iData=1),
	getLengthSecondTrades=lambda: 0, getSecondTrade=lambda i: None)
game = Stub(getActivePlayer=lambda: 0, civaiTurnLog=lambda: [(104, 2, u"Visible to human only")], isGameMultiPlayer=no, isFinalInitialized=yes, getGameTurn=lambda: turn[0],
	getGameTurnYear=lambda: 1500 + turn[0], getTurnYear=lambda i: i + 1500, getStartTurn=lambda: 99,
	getGameSpeedType=lambda: 1, isVictoryValid=yes, isOption=no, getGameState=lambda: 0,
	getWinner=lambda: -1, getVictory=lambda: -1, getPlayerScore=lambda i: 100 - i,
	getIndexAfterLastDeal=lambda: 1, getDeal=lambda i: deal)
gc = Stub(getMAX_CIV_PLAYERS=lambda: 4, getGame=lambda: game, getMap=lambda: world, getMAX_PLAYERS=lambda: 4, getPlayer=player,
	getTeam=team, getLeaderHeadInfo=item, getCivilizationInfo=item, getNumCivicOptionInfos=lambda: 1,
	getNumVictoryInfos=lambda: 1, getVictoryInfo=item, getNumGameOptionInfos=lambda: 2,
	getNumUnitInfos=lambda: 2, getUnitInfo=item, getNumTechInfos=lambda: 2, getTechInfo=item)


def rows(kind=None):
	f = open(trace, "rb")
	try:
		raw = f.read()
	finally:
		f.close()
	assert "PRIVATE LABEL" not in raw and "private chat" not in raw and home not in raw
	out = [B.fromJson(line) for line in raw.splitlines()]
	if kind:
		return [r for r in out if r["kind"] == kind]
	return out


def verify():
	B.engineReady = B.seatsConfigured = yes
	B.humanEliminated = no
	B.selectionReady = lambda: chosen[0]
	B.agentPlayers = lambda: [1]
	B.TradeableItems = Stub(TRADE_VASSAL=3)
	B.forEachSeat = lambda *args: None
	errors = []
	B.log = errors.append
	research = B.Research
	research.ENABLED = True
	research.PLOTS_PER_POLL = 2
	research.S.clear()
	B.resetSeatLifecycle("new")
	B.safeRecordEvent("GameStart", [])
	B.research("poll")
	assert rows("branch")[0]["data"]["reason"] == "new"
	assert rows("roster")[0]["data"]["seats"][1]["actor"] == "unknown"
	assert not rows("map_end") and len(rows("map_chunk")[0]["data"]["rows"]) == 2
	chosen[0] = True
	B.research("poll")
	assert [p["actor"] for p in rows("roster")[-1]["data"]["seats"]] == [
		"human", "gpt", "native_ai", "barbarian"]
	assert rows("map_end")[0]["data"]["plots"] == 4
	meta = rows("catalog")[0]["data"]
	assert meta["ids"]["Unit"][1] == "TEST_1"
	snap = rows("snapshot")[-1]["data"]
	assert "missing" not in snap
	assert snap["players"][2]["actor"] == "native_ai" and snap["teams"][1]["masters"] == [0]
	assert snap["deals"][0]["first_gives"] == [[3, 1]]
	assert len(snap["units"]) == 4 and len(snap["cities"]) == 4
	assert dict(zip(meta["unit_columns"], snap["units"][2]))["x"] == 2
	assert dict(zip(meta["city_columns"], snap["cities"][3]))["building"] == 3
	assert not errors, errors
	n = len(rows())
	B.research("poll")
	assert len(rows()) == n

	# One real mailbox dispatch. Capture IDs only for callbacks inside it.
	def move(args):
		B.safeRecordEvent("unitMove", [plot(2), unit(1), plot(1)])
		return {"done": True}
	os.makedirs(B.IN_DIR)
	os.makedirs(B.REPLY_DIR)
	B.COMMANDS["move"] = move
	B.writeAtomic(os.path.join(B.IN_DIR, "runner-22.json"), B.toJson({"id": "runner-22", "player": 1,
		"cmd": "move", "turn": turn[0], "world_revision": B.g_worldRevision, "args": {}}))
	B.handleRequest("runner-22.json")
	B.safeRecordEvent("selectionGroupPushMission", [2, 5, 2, [11, 14]])
	B.safeRecordEvent("techSelected", [0, 0])
	B.safeRecordEvent("chat", ["private chat"])
	B.safeRecordEvent("cityBuilt", [city(2)])
	B.safeRecordEvent("combatResult", [unit(0), unit(3)])
	B.safeRecordEvent("vassalState", [0, 1, True])
	B.research("deal", 1, 0, [("vassal", -1)], [])
	B.research("secession", "revolt", 1, 0, "vassal")
	B.safeRecordEvent("victory", [0, 1])
	assert B.Notices.messages(B, 0)[0][5] == u"Visible to human only"
	assert "Visible to human only" not in open(trace, "rb").read()
	events = dict((r["data"]["event"], r) for r in rows("event"))
	assert events["unitMove"]["mailbox_id"] == "runner-22"
	assert events["unitMove"]["actor"] == "gpt"
	assert events["unitMove"]["data"]["from"] == [1, 0]
	assert events["selectionGroupPushMission"]["actor"] == "native_ai"
	assert events["techSelected"]["actor"] == "human"
	assert "mailbox_id" not in events["techSelected"]
	assert events["combatResult"]["actor"] == "engine"
	assert events["vassalState"]["data"]["master_team"] == 0
	assert events["victory"]["data"]["victory"] == 1
	assert rows("deal")[0]["data"]["first_gives"] == [["vassal", -1]]
	assert rows("revolt")[0]["player"] == 1
	traceItem = {"master":0,"subject":1,"deal":8192,"item":{"kind":"city","id":123,"last_city":True}}
	B.research("tribute", "tribute_demand", traceItem, 0)
	B.research("tribute", "tribute_revolt", traceItem, 1)
	assert rows("tribute_demand")[0]["actor"] == "human"
	assert rows("tribute_revolt")[0]["player"] == 1
	assert rows("tribute_revolt")[0]["data"]["item"]["last_city"]

	turn[0] += 1
	owners[2] = 0
	B.research("poll")
	B.research("poll")
	delta = rows("map_chunk")[-1]["data"]
	assert delta["scan"] == 2 and len(delta["rows"]) == 1
	assert delta["rows"][0][0] == 2 and delta["rows"][0][5] == 0
	records = rows()
	assert [r["seq"] for r in records] == range(1, 1 + len(records))
	assert records[-1]["turn"] == 105 and records[-1]["year"] == 1605 and records[-1]["time_ms"] > 0
	assert not errors, errors
	prev = B.g_worldRevision
	B.resetSeatLifecycle()
	B.research("poll")
	assert B.g_worldRevision != prev
	assert rows("branch")[-1]["seq"] == 1 and rows("branch")[-1]["data"]["reason"] == "load"
	assert rows("map_chunk")[-1]["data"]["scan"] == 1
	assert rows("map_chunk")[-1]["world_revision"] == B.g_worldRevision

	# Opt-out, unavailable callbacks, network games and write errors.
	research.ENABLED = False
	count = len(rows())
	B.safeRecordEvent("victory", [1, 2])
	B.research("poll")
	assert len(rows()) == count
	research.ENABLED = True
	game.isGameMultiPlayer = yes
	B.resetSeatLifecycle()
	B.research("poll")
	assert len(rows()) == count
	game.isGameMultiPlayer = no
	B.safeRecordEvent("unitMove", [])
	B.safeRecordEvent("victory", [0, 2])
	assert len(errors) == 1 and rows("event")[-1]["data"]["victory"] == 2
	B.OUT_DIR = trace
	B.resetSeatLifecycle()
	B.research("poll")
	assert research.S["blocked"] and not research.S["lines"]
	B.safeRecordEvent("victory", [1, 2])
	assert not research.S["lines"]


plugin = os.environ["CIVAI_VERIFY_PLUGIN"]
parent = os.path.realpath(tempfile.gettempdir())
home = os.path.realpath(tempfile.mkdtemp(prefix="civai-research-", dir=parent))
trace = os.path.join(home, "research", "engine.jsonl")
old = sys.modules.get("ClaudeBridge")
oldext = sys.modules.get("CvPythonExtensions")
oldroot = os.environ.get("CIVAI_BRIDGE_DIR")
try:
	os.environ["CIVAI_BRIDGE_DIR"] = home
	ext = types.ModuleType("CvPythonExtensions")
	ext.CyGlobalContext = lambda: gc
	sys.modules["CvPythonExtensions"] = ext
	sys.path.insert(0, plugin)
	B = types.ModuleType("ClaudeBridge")
	B.__file__ = os.path.join(plugin, "ClaudeBridge.py")
	sys.modules["ClaudeBridge"] = B
	execfile(B.__file__, B.__dict__)
	verify()
	print "Research trace verified: controllers, mailbox, map deltas, events, branch reset and isolation."
finally:
	sys.path.remove(plugin)
	for name, previous in (("ClaudeBridge", old), ("CvPythonExtensions", oldext)):
		if previous is None:
			del sys.modules[name]
		else:
			sys.modules[name] = previous
	if oldroot is None:
		del os.environ["CIVAI_BRIDGE_DIR"]
	else:
		os.environ["CIVAI_BRIDGE_DIR"] = oldroot
	if os.path.dirname(home) == parent and os.path.basename(home).startswith("civai-research-"):
		shutil.rmtree(home)

"""Self-contained BtS diplomacy checks for Python 2.4 and newer."""

import os
import sys


class Stub:
	def __init__(self, **values):
		self.__dict__.update(values)


class Deal:
	def __init__(self, key, subjectFirst, kind):
		self.key = key
		self.calls = 0
		self.endsTreaty = True
		self.first, self.second = 1, 0
		self.give, self.get = [Stub(ItemType=kind, iData=1)], []
		if not subjectFirst:
			self.first, self.second = 0, 1
			self.give, self.get = self.get, self.give

	def isNone(self):
		assert not self.calls, "used a deleted native deal"
		return False

	def getID(self):
		assert not self.calls
		return self.key

	def getFirstPlayer(self):
		return self.first

	def getSecondPlayer(self):
		return self.second

	def getInitialGameTurn(self):
		return 300

	def getLengthFirstTrades(self):
		return len(self.give)

	def getLengthSecondTrades(self):
		return len(self.get)

	def getFirstTrade(self, i):
		return self.give[i]

	def getSecondTrade(self, i):
		return self.get[i]

	def kill(self):
		assert not self.calls
		self.calls += 1
		if self.endsTreaty:
			state.subject = False


class Player:
	def __init__(self, team, land, pop):
		self.team, self.land, self.pop = team, land, pop
		self.human = False
		self.alive = True

	def getTeam(self):
		return self.team

	def getTotalLand(self):
		return self.land

	def getTotalPopulation(self):
		return self.pop

	def isHuman(self):
		return self.human

	def isAlive(self):
		return self.alive


def rejected(fn, *args):
	try:
		fn(*args)
	except ValueError:
		return
	raise AssertionError("invalid treaty operation succeeded")


plugin = os.environ.get("CIVAI_VERIFY_PLUGIN")
if not plugin:
	plugin = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "CIVAI", "Assets", "Python")
path = os.path.join(plugin, "CivaiSovereignty.py")
source = open(path, "r")
try:
	code = compile(source.read(), path, "exec")
finally:
	source.close()
module = {}
eval(code, module)
inspectDeal, findDeal, leave = module["inspectDeal"], module["findDeal"], module["leave"]

VASSAL, SURRENDER = 40, 41
state = Stub(turn=309, acting=1, controlled=True, subject=True, weighted=125)
rules = {"PEACE_TREATY_LENGTH": 10, "VASSAL_REVOLT_OWN_LOSSES_FACTOR": 50,
	"VASSAL_REVOLT_MASTER_LOSSES_FACTOR": 0,
	"FREE_VASSAL_LAND_PERCENT": 50, "FREE_VASSAL_POPULATION_PERCENT": 50}
players = [Player(5, 90, 70), Player(6, 25, 39), Player(5, 10, 30), Player(6, 25, 11)]
teams = {5: Stub(isVassal=lambda i: False, getTotalLand=lambda: state.weighted),
	6: Stub(isVassal=lambda i: i == 5 and state.subject, getMasterPower=lambda: 250,
		getVassalPower=lambda: 100)}
missing = Stub(isNone=lambda: True)
game = Stub(getGameTurn=lambda: state.turn, getDeal=lambda i: deals.get(i, missing))
gc = Stub(getGame=lambda: game, getPlayer=lambda i: players[i], getTeam=lambda i: teams[i],
	getMAX_CIV_PLAYERS=lambda: len(players), getMAX_CIV_TEAMS=lambda: 7, getDefineINT=lambda name: rules[name])
B = Stub(gc=gc, TradeableItems=Stub(TRADE_VASSAL=VASSAL, TRADE_SURRENDER=SURRENDER),
	getClaudePlayer=lambda: state.acting, engineControl=lambda: state.controlled)

voluntary, surrender = Deal(8192, False, VASSAL), Deal(16385, True, SURRENDER)
ordinary, conflict = Deal(24578, True, 7), Deal(32771, False, SURRENDER)
conflict.give.append(Stub(ItemType=VASSAL))
deals = {0: voluntary, 8192: voluntary, 16385: surrender, 24578: ordinary, 32771: conflict}
assert inspectDeal(B, ordinary, 1) is None
assert inspectDeal(B, missing, 1) is None
assert inspectDeal(B, voluntary, 2) is None
for bad in (0, -1, True, 8192.0, "8192x", 2147483648, 12, 24578, 32771):
	rejected(findDeal, B, 1, bad)
rejected(findDeal, B, 3, 8192)
for d in (voluntary, surrender):
	info = inspectDeal(B, d, 1)
	assert info["role"] == "subject" and info["other"] == 0
	assert info["turns_left"] == 1 and not info["can_leave"]
	rejected(leave, B, 1, d.key)
state.turn = 310
for d in (voluntary, surrender):
	info = inspectDeal(B, d, 0)
	assert info["role"] == "master" and not info["can_leave"] and info["can_release"]
	state.acting = 0
	rejected(leave, B, 0, d.key)
	rejected(leave, B, 1, d.key)
state.acting = 1
state.controlled = False
rejected(leave, B, 1, 8192)
state.controlled = True
players[1].human = True
rejected(leave, B, 1, 8192)
players[1].human = False
players[0].alive = False
rejected(leave, B, 1, 8192)
players[0].alive = True
state.subject = False
rejected(findDeal, B, 1, 8192)
state.subject = True
assert findDeal(B, 1, "8192")[0] is voluntary
assert inspectDeal(B, voluntary, 1)["kind"] == "vassal"

# Exactly 50% of both unadjusted team totals meets the power test.
status = inspectDeal(B, surrender, 1)
assert status["kind"] == "surrender" and status["can_leave"]
assert sorted(status.keys()) == sorted(["deal", "kind", "role", "other", "turns_left",
	"can_leave", "reason", "active", "meets_revolt_rule"])
players[1].pop -= 1
assert not inspectDeal(B, surrender, 1)["can_leave"]
rejected(leave, B, 1, 16385)
assert not surrender.calls and not voluntary.calls
assert leave(B, 1, 8192)["kind"] == "vassal"
assert not state.subject and voluntary.calls == 1
del deals[8192]
rejected(leave, B, 1, 8192)
state.subject = True

# The own-loss branch is strict. The master-loss branch uses weighted land.
players[1].land -= 1
assert inspectDeal(B, surrender, 1)["can_leave"]
players[1].land += 1
rules["VASSAL_REVOLT_MASTER_LOSSES_FACTOR"] = 50
assert not inspectDeal(B, surrender, 1)["can_leave"]
state.weighted = 124
assert inspectDeal(B, surrender, 1)["can_leave"]
state.weighted = 125
players[1].pop += 1
rules["FREE_VASSAL_LAND_PERCENT"] = -1
assert not inspectDeal(B, surrender, 1)["can_leave"]
rules["FREE_VASSAL_LAND_PERCENT"] = 50
rules["FREE_VASSAL_POPULATION_PERCENT"] = -1
assert not inspectDeal(B, surrender, 1)["can_leave"]
rules["FREE_VASSAL_POPULATION_PERCENT"] = 50
rules["PEACE_TREATY_LENGTH"] = 12
rejected(leave, B, 1, 16385)
state.turn = 312
assert leave(B, 1, 16385)["can_leave"]
assert not state.subject and surrender.calls == 1

# A native operation that fails to dissolve the relationship is an error.
state.subject = True
broken = Deal(40965, False, SURRENDER)
broken.endsTreaty = False
deals[40965] = broken
rejected(leave, B, 1, 40965)
assert broken.calls == 1
print("Vassal treaty verification passed.")

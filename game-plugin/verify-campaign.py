"""Synthetic Python 2.4 check for the conquest briefing."""

import os
import sys


class Stub:
	def __init__(self, **methods):
		self.__dict__.update(methods)


def fixed(value):
	return lambda *args: value


def hidden(*args):
	raise AssertionError("read details of a city in fog")


def city(visible, name, x, y, capital=False):
	return Stub(isNone=fixed(False), isVisible=fixed(visible),
		getName=visible and fixed(name) or hidden, isCapital=visible and fixed(capital) or hidden,
		getX=visible and fixed(x) or hidden, getY=visible and fixed(y) or hidden)


def rival_player(*cities):
	def next_city(cursor, *args):
		if cursor < len(cities):
			return cities[cursor], cursor + 1
		return None, cursor
	return Stub(firstCity=lambda backwards: next_city(0), nextCity=next_city)


def unit(domain, siege=0, berths=0):
	return Stub(isNone=fixed(False), getDomainType=fixed(domain), canFight=fixed(True),
		canAttack=fixed(True), canAirAttack=fixed(True), isCargo=fixed(False),
		bombardRate=fixed(siege), collateralDamage=fixed(0), cargoSpaceAvailable=fixed(berths))


plugin = os.environ.get("CIVAI_VERIFY_PLUGIN")
if not plugin:
	plugin = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "CIVAI", "Assets", "Python")
module = {}
execfile(os.path.join(plugin, "CivaiCampaign.py"), module)

units = {1: unit(2, 10), 2: unit(2), 3: unit(0, berths=2), 4: unit(1)}
players = {
	0: Stub(getTeam=fixed(0), getUnit=lambda i: units[i]),
	1: rival_player(city(False, u"Hidden", 78, 79, True), city(True, u"Visible capital", 20, 14, True)),
	2: rival_player(city(True, u"Visible port", 18, 10)),
	3: rival_player(),
}
teams = {
	0: Stub(isHasMet=lambda i: i in (1, 2, 3), isAtWar=lambda i: i == 1,
		isForcePeace=lambda i: i == 2, canDeclareWar=lambda i: i == 3, isVassal=fixed(False)),
	1: Stub(isVassal=fixed(False)),
	2: Stub(isVassal=lambda i: i == 3),
	3: Stub(isVassal=fixed(False)),
}
game = Stub(getWinner=fixed(1), getVictory=fixed(2))
gc = Stub(getPlayer=lambda i: players[i], getTeam=lambda i: teams[i], getGame=fixed(game),
	getVictoryInfo=lambda i: Stub(getDescription=fixed(u"Culture")))
B = Stub(gc=gc, DomainTypes=Stub(DOMAIN_LAND=2, DOMAIN_SEA=0, DOMAIN_AIR=1))
state = {
	"me": 0,
	"players": [
		{"id": 1, "team": 1, "met": True, "name": u"Known enemy", "their_attitude_to_me": "ATTITUDE_FURIOUS"},
		{"id": 2, "team": 2, "met": True, "name": u"Private human name", "civ": u"Egypt", "human": True},
		{"id": 3, "team": 3, "met": True, "name": u"Known master"},
		{"id": 99, "team": 99, "met": False, "name": u"Uncontacted name"},
	],
	"my_empire": {"gold": 30, "gold_per_turn": -2, "finances": {"unit_supply": 3},
		"cities": [{"name": u"Rally city", "x": 10, "y": 11, "capital": True}]},
	"my_units": [
		{"id": 1, "damage": 0, "moves": 1, "x": 10, "y": 11},
		{"id": 2, "damage": 40, "moves": 1, "x": 10, "y": 11},
		{"id": 3, "damage": 0, "moves": 1, "x": 9, "y": 10},
		{"id": 4, "damage": 0, "moves": 1, "x": 10, "y": 11},
	],
	"foreign_seen": [
		{"owner": 1, "x": 11, "y": 12, "where": "inside", "units": ["Spearman", "Catapult"], "war": True},
		{"owner": 2, "x": 8, "y": 10, "where": "near", "units": ["Warrior"], "war": False},
	],
}
before = repr(state)
result = module["brief"](B, state)
assert repr(state) == before
assert u"Known enemy won by Culture" in result["official_result"]
assert u"Visible capital capital (20,14)" in result["rivals"][0]
assert u"furious" in result["rivals"][0]
assert u"forced peace active" in result["rivals"][1]
assert u"vassal of Known master" in result["rivals"][1]
assert u"can declare" in result["rivals"][2]
assert u"1 attack-ready, 1 wounded, 1 siege" in result["readiness"]
assert u"free troop berths 2" in result["readiness"]
assert u"unit supply 3" in result["readiness"]
assert result["rally"] == [u"Rally city (10,11) 2 land units"]
assert len(result["visible_threats"]) == 1 and u"inside borders" in result["visible_threats"][0]
assert "Private human name" not in repr(result) and "Uncontacted name" not in repr(result)
assert len(repr(result)) < 2000

game.getWinner = fixed(99)
assert u"unmet team" in module["brief"](B, state)["official_result"]
game.getWinner = fixed(-1)
assert "official_result" not in module["brief"](B, state)
print "Python 2.4 campaign visibility and strategy checks passed"

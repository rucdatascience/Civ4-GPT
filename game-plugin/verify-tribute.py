"""Offline tribute choices. Run under BtS Python 2.4 after verify-mailbox."""
import CivaiPolitics as Politics
import CivaiUltimatum as Ult
from ClaudeBridge import toJson, fromJson


class Stub:
	def __init__(self, **kw):
		self.__dict__.update(kw)


def reject(fn, *args):
	try:
		fn(*args)
	except ValueError:
		return
	raise AssertionError("Accepted invalid %s: %r" % (fn.__name__, args[1:]))


# Distinguish team IDs from seat IDs. The capitulation is still locked.
MASTER, SUBJECT, BYSTANDER = 0, 1, 2
TEAM = [2, 0, 1]
DEAL = 8192
CAPITAL, PORT = 8192, 8193
LEGACY = "map-specific data\nv1"
RULES = {"PEACE_TREATY_LENGTH":10, "USE_CAN_DECLARE_WAR_CALLBACK":0,
	"VASSAL_REVOLT_OWN_LOSSES_FACTOR":50, "VASSAL_REVOLT_MASTER_LOSSES_FACTOR":0,
	"FREE_VASSAL_LAND_PERCENT":50, "FREE_VASSAL_POPULATION_PERCENT":50}


class City:
	def __init__(self, owner, key, title, x):
		self.owner, self.key, self.title, self.x = owner, key, title, x
		self.acquired, self.capital, self.revealed = 28, key == CAPITAL, True
	def isNone(self):
		return False
	def getOwner(self):
		return self.owner
	def getID(self):
		return self.key
	def getName(self):
		return self.title
	def getGameTurnAcquired(self):
		return self.acquired
	def getGameTurnFounded(self):
		return 20
	def getPopulation(self):
		return 5
	def getX(self):
		return self.x
	def getY(self):
		return 6
	def isCapital(self):
		return self.capital
	def isRevealed(self, team, debug):
		assert team == TEAM[MASTER] and not debug
		return self.revealed


class Player:
	def __init__(self, seat):
		self.seat, self.gold, self.exports, self.imports = seat, 0, 0, 0
		self.cities = [City(seat, CAPITAL, u"Capital", seat)]
	def getTeam(self):
		return TEAM[self.seat]
	def isAlive(self):
		return self.seat != SUBJECT or not state.extinct
	def isHuman(self):
		return self.seat == state.human
	def isClaude(self):
		return self.seat in state.agents and self.seat not in state.loading
	def isTurnActive(self):
		return self.seat == state.active
	def isMinorCiv(self):
		return False
	def getTotalLand(self):
		return 20
	def getTotalPopulation(self):
		return 10
	def getGold(self):
		return self.gold
	def getNumCities(self):
		return len(self.cities)
	def getCity(self, key):
		for c in self.cities:
			if c.key == key:
				return c
		return Stub(isNone=lambda: True)
	def getCapitalCity(self):
		return self.cities[0]
	def firstCity(self, rev):
		return self.nextCity(0, rev)
	def nextCity(self, i, rev):
		if i >= len(self.cities):
			return None, i
		return self.cities[i], i+1
	def acquireCity(self, c, conquest, trade):
		assert self.seat == MASTER and c.getOwner() == SUBJECT and not conquest and trade
		assert not c.isCapital() and state.bound and state.actions == ["city"] * len(state.actions)
		assert Ult.pending(B, SUBJECT) is None
		players[SUBJECT].cities.remove(c)
		new = City(MASTER, 16385 + len(state.actions), c.title, c.x)
		if c is state.port:
			state.port = new
		self.cities.append(new)
		state.actions.append("city")
	def getBonusExport(self, i):
		return self.exports
	def getBonusImport(self, i):
		return self.imports
	def getNumTradeableBonuses(self, i):
		return int(self.seat == SUBJECT and i == 1) - self.exports
	def getNumAvailableBonuses(self, i):
		return self.getNumTradeableBonuses(i) + self.imports
	def canTradeItem(self, other, pair, denial):
		assert self.seat == SUBJECT and other == MASTER
		kind, i = pair
		# Willingness must be decided by the subject. Vassals cannot use a
		# normal city trade, and only the last domestic iron is available.
		if denial or kind == "city":
			return False
		if kind == "resource":
			return state.route and self.getNumTradeableBonuses(i) > 0
		if kind == "gold":
			return 0 < i <= self.gold
		return kind == "tech" and i == 1 and not state.learned
	def implementDealText(self, other, ours, theirs):
		assert len(ours) == 1 and not theirs and not state.actions and state.bound
		assert self.canTradeItem(other, ours[0], False)
		# Native event callbacks may inspect diplomacy during the transfer.
		assert Ult.pending(B, SUBJECT) is None
		kind, i = ours[0]
		if kind == "resource":
			self.exports += 1
			players[other].imports += 1
		elif kind == "gold":
			self.gold -= i
			players[other].gold += i
		else:
			state.learned = True
		state.actions.append(kind)
		return True


def declare(target, notify, plan):
	assert (target, notify, plan) == (TEAM[MASTER], True, 7)
	assert not state.bound and state.actions == ["release"]
	state.actions.append("war")


def release():
	assert state.bound and not state.actions
	state.bound = False
	state.actions.append("release")


def cedeLast(subject, master, key, x, y, acquired):
	assert (subject, master) == (SUBJECT, MASTER)
	assert state.bound and not state.actions and not state.extinct
	assert Ult.pending(B, SUBJECT) is None
	assert players[MASTER].cities and len(players[SUBJECT].cities) == 1
	c = players[SUBJECT].cities[0]
	assert (key, x, y, acquired) == (c.key, c.x, c.getY(), c.acquired)
	players[SUBJECT].cities.remove(c)
	state.port = City(MASTER, 16385, c.title, c.x)
	players[MASTER].cities.append(state.port)
	state.extinct, state.bound = True, False
	state.actions.append("extinction")
	return True


def team(seat):
	return Stub(isAlive=lambda:True, isHuman=lambda:seat == state.human,
		isAVassal=lambda:state.bound and seat == SUBJECT,
		isVassal=lambda t:state.bound and seat == SUBJECT and t == TEAM[MASTER],
		getTotalLand=lambda:20, getMasterPower=lambda:20, getVassalPower=lambda:20,
		isHasMet=lambda t:True, isAtWar=lambda t:"war" in state.actions,
		isForcePeace=lambda t:False, isPermanentWarPeace=lambda t:False,
		isHasTech=lambda i:i == 1 and (seat == SUBJECT or state.learned),
		canDeclareWar=lambda t:not state.bound and seat == SUBJECT and t == TEAM[MASTER],
		declareWar=declare)


def dispatch(seat, fn, *args):
	assert seat in state.agents and seat in (MASTER, SUBJECT)
	state.receipts.append(seat)


def start(human=MASTER):
	global state, players, B
	state = Stub(human=human, agents=[i for i in range(3) if i != human], loading=[], extinct=False,
		active=MASTER, bound=True, kind=41, turn=31, deal=DEAL, script=LEGACY,
		actions=[], receipts=[], research=[], options=[], route=True, learned=False)
	players = [Player(i) for i in range(3)]
	state.port = City(SUBJECT, PORT, u"Port \u6e2f", 7)
	players[SUBJECT].cities.append(state.port)
	players[SUBJECT].gold = 500
	deal = Stub(isNone=lambda:not state.bound, getID=lambda:state.deal,
		getFirstPlayer=lambda:MASTER, getSecondPlayer=lambda:SUBJECT,
		getInitialGameTurn=lambda:30, getLengthFirstTrades=lambda:0,
		getFirstTrade=lambda i:None, getLengthSecondTrades=lambda:1,
		getSecondTrade=lambda i:Stub(ItemType=state.kind, iData=1), kill=release)
	game = Stub(getGameTurn=lambda:state.turn, getActivePlayer=lambda:state.human,
		isGameMultiPlayer=lambda:False, getMaxCityElimination=lambda:0,
		isOption=lambda k:k in state.options, getIndexAfterLastDeal=lambda:1,
		getDeal=lambda i:deal, getScriptData=lambda:state.script, civaiCedeLastCity=cedeLast,
		setScriptData=lambda data:setattr(state, "script", data))
	gc = Stub(getGame=lambda:game, getPlayer=lambda i:players[i],
		getTeam=lambda t:team(TEAM.index(t)), getMAX_CIV_PLAYERS=lambda:3,
		getMAX_CIV_TEAMS=lambda:3, getDefineINT=lambda key:RULES[key],
		getNumBonusInfos=lambda:2, getNumTechInfos=lambda:2,
		getBonusInfo=lambda i:Stub(getDescription=lambda:u"Iron"),
		getTechInfo=lambda i:Stub(getDescription=lambda:u"Navigation"))
	def plot(x, y):
		for p in players:
			for c in p.cities:
				if (x,y) == (c.x,c.getY()):
					return Stub(isCity=lambda:True, getPlotCity=lambda:c)
		raise AssertionError("Missing city on map")
	def acting():
		if state.active in state.agents:
			return state.active
		return -1
	noop = lambda *args:None
	B = Stub(gc=gc, Politics=Politics, CyMap=lambda:Stub(plot=plot),
		g_worldRevision="world", getClaudePlayer=acting, gameReady=lambda:True,
		engineReady=lambda:True, engineControl=lambda:acting() >= 0,
		isAgent=lambda i:i in state.agents and players[i].isAlive(), toJson=toJson, fromJson=fromJson,
		TradeableItems=Stub(TRADE_VASSAL=40, TRADE_SURRENDER=41),
		GameOptionTypes=Stub(GAMEOPTION_ALWAYS_PEACE=1, GAMEOPTION_NO_CHANGING_WAR_PEACE=2,
			GAMEOPTION_NO_VASSAL_STATES=3, GAMEOPTION_ONE_CITY_CHALLENGE=4),
		WarPlanTypes=Stub(WARPLAN_TOTAL=7), tradeData=lambda it:it, engineText=lambda pairs:pairs,
		asSeatOf=dispatch, realName=lambda i:u"Leader %d" % i, pname=lambda i:"P%d" % i,
		CyInterface=lambda:Stub(addImmediateMessage=noop, addMessage=noop),
		Notices=Stub(note=noop), log=noop, writeEvent=noop, refreshSnapshot=noop,
		research=lambda *args:state.research.append(args))


def order(kind, key):
	return {"deal":DEAL, "subject":SUBJECT, "kind":kind, "id":key}


def response(d, choice):
	return {"token":d["token"], "choice":choice}


def take(kind):
	info = Politics.humanOptions(B, MASTER)[0]
	items = Ult.items(B, MASTER, info, kind)
	assert items and items[0]["kind"] == kind
	return info, items[0]


# Human master, GPT subject. A demand is a pending decision, never a transfer.
start()
info, city = take("city")
assert city["id"] == PORT and len(Ult.items(B, MASTER, info, "city")) == 1
assert city["name"] == state.port.title and city["pop"] == 5
state.options.append(4)
assert not Ult.items(B, MASTER, info, "city")
state.options.pop()
state.port.revealed = False
assert not Ult.items(B, MASTER, info, "city")
state.port.revealed = True
for bad in (dict(info, turn=30), dict(info, revision="old"), dict(info, deal=0)):
	reject(Ult.demand, B, MASTER, bad, city)
reject(Ult.demand, B, MASTER, info, dict(city, id=CAPITAL))
state.kind = 40
reject(Ult.demand, B, MASTER, info, city)
state.kind = 41
state.agents.remove(SUBJECT)
reject(Ult.demand, B, MASTER, info, city)
state.agents.append(SUBJECT)
state.options.append(1)
reject(Ult.demand, B, MASTER, info, city)
state.options.pop()
assert not state.actions and not Ult.pending(B, SUBJECT)

d = Ult.demand(B, MASTER, info, city)
assert (d["master"], d["subject"], d["deal"], d["turn"]) == (MASTER, SUBJECT, DEAL, 31)
assert d["item"]["id"] == PORT and state.script.startswith(LEGACY)
assert not state.actions and not Ult.pending(B, BYSTANDER)
reject(Ult.demand, B, MASTER, info, city)
saved = state.script
# A different game must not inherit this pending demand. Reload the first one.
state.script = LEGACY
B.g_worldRevision = "other"
assert not Ult.pending(B, SUBJECT)
state.script = saved
B.g_worldRevision = "reload"
state.turn += 1
# The DLL resets GPT control on load and reattaches each seat shortly after.
B.selectionReady = lambda:False
assert not Ult.pending(B, SUBJECT) and state.script == saved
B.selectionReady = lambda:True
state.loading.append(SUBJECT)
Ult.pending(B, SUBJECT)
assert state.script == saved
state.loading.pop()
state.active = BYSTANDER
reject(Ult.answerOrder, B, response(d, "comply"))
state.active = SUBJECT
pending = Ult.pending(B, SUBJECT)
assert pending and pending["item"]["name"] == state.port.title
reject(Ult.answerOrder, B, {"token":"bogus", "choice":"comply"})
reject(Ult.answerOrder, B, response(pending, "ignore"))
reject(Ult.answerOrder, B, dict(response(pending, "comply"), confirm_elimination=True))
assert not state.actions
result = Ult.answerOrder(B, response(pending, "comply"))
assert result["choice"] == "comply" and not result["war"]
assert state.actions == ["city"] and state.port.owner == MASTER and state.bound
assert not Ult.pending(B, SUBJECT) and state.script.startswith(LEGACY)
assert [row[1] for row in state.research if row[0] == "tribute"] == ["tribute_demand", "tribute_complied"]
reject(Ult.answerOrder, B, response(pending, "comply"))

# Re-check the actual city and capitulation at decision time.
for change in ("capital", "acquired", "deal", "becameLast"):
	start()
	info, city = take("city")
	d = Ult.demand(B, MASTER, info, city)
	state.active = SUBJECT
	if change == "capital":
		state.port.capital = True
	elif change == "acquired":
		state.port.acquired += 1
	elif change == "becameLast":
		players[SUBJECT].cities.pop(0)
	else:
		state.deal += 8192
	reject(Ult.answerOrder, B, response(d, "comply"))
	assert not state.actions

# GPT master, human subject. Only the subject can choose to fight.
start(SUBJECT)
for bad in (order("city", CAPITAL), order("city", 1), order("resource", -1),
		dict(order("city", PORT), subject=BYSTANDER), dict(order("city", PORT), deal=0)):
	reject(Ult.issueOrder, B, bad)
Ult.issueOrder(B, order("resource", 1))
d = Ult.pending(B, SUBJECT)
assert d and d["item"]["copies"] == 1
reject(Ult.answer, B, SUBJECT, d, "comply")
state.active = SUBJECT
assert not Politics.humanOptions(B, SUBJECT)[0]["can_leave"]
assert Ult.awaitingHuman(B)
reject(Ult.answerOrder, B, response(d, "comply"))
reject(Ult.answer, B, SUBJECT, dict(d, token="stale"), "comply")
assert state.bound and not state.actions and not players[MASTER].imports
result = Ult.answer(B, SUBJECT, d, "revolt")
assert result["choice"] == "revolt" and result["war"] and not state.bound
assert state.actions == ["release", "war"] and not players[MASTER].imports
assert not Ult.awaitingHuman(B)
assert not Ult.pending(B, SUBJECT)
reject(Ult.answer, B, SUBJECT, d, "comply")

# GPT to GPT, supply the last domestic copy through a normal ongoing deal.
start(BYSTANDER)
def masterBrief():
	row = {"subject":SUBJECT, "deal":DEAL, "kind":"surrender"}
	Ult.brief(B, MASTER, {"releases":[row]})
	return row
items = masterBrief()["demand_items"]
assert set([it["kind"] for it in items]) == set(["city","resource","gold","tech"])
Ult.issueOrder(B, order("resource", 1))
issued = masterBrief()
assert "demand_pending" in issued and "demand_items" not in issued
state.active = SUBJECT
d = Ult.pending(B, SUBJECT)
subjectBrief = {"subject":{"other":MASTER}}
Ult.brief(B, SUBJECT, subjectBrief)
assert subjectBrief["tribute_ultimatum"]["token"] == d["token"] == issued["demand_pending"]["token"]
assert not state.actions
Ult.answerOrder(B, response(d, "comply"))
assert players[SUBJECT].exports == players[MASTER].imports == 1
assert state.bound and state.actions == ["resource"]
state.active = MASTER
reject(Ult.issueOrder, B, order("city", PORT))
assert not Ult.pending(B, SUBJECT)
assert set(state.receipts) == set([MASTER,SUBJECT])
state.turn += 1
assert "demand_items" in masterBrief()

# The trade route can disappear while a decision is pending.
start()
info, iron = take("resource")
d = Ult.demand(B, MASTER, info, iron)
state.active, state.route = SUBJECT, False
reject(Ult.answerOrder, B, response(d, "comply"))
assert not state.actions and not players[MASTER].imports
assert state.research[-1][1] == "tribute_void"

# An unconfirmed native transaction cannot count as a payment or be replayed.
start()
info, gold = take("gold")
d = Ult.demand(B, MASTER, info, gold)
state.active = SUBJECT
players[SUBJECT].implementDealText = lambda *args:True
reject(Ult.answerOrder, B, response(d, "comply"))
assert not state.actions and not players[MASTER].gold and not Ult.pending(B, SUBJECT)
assert state.research[-1][1] == "tribute_void"

# Monetary and technology transfers use the original trade engine too.
for kind in ("gold", "tech"):
	start()
	info, item = take(kind)
	d = Ult.demand(B, MASTER, info, item)
	assert not state.learned and not players[MASTER].gold
	state.active = SUBJECT
	Ult.answerOrder(B, response(d, "comply"))
	assert state.actions == [kind] and state.bound
	if kind == "gold":
		assert players[MASTER].gold == item["amount"] > 0
		assert players[SUBJECT].gold == 500 - item["amount"]
	else:
		assert state.learned

# Last city consent is separate from ordinary cession, even for a capital.
def onlyCapital(human):
	start(human)
	players[SUBJECT].cities.pop()
	state.port = players[SUBJECT].cities[0]


onlyCapital(MASTER)
info, last = take("city")
assert last["last_city"] is True and last["id"] == CAPITAL
d = Ult.demand(B, MASTER, info, last)
state.active = SUBJECT
args = response(d, "comply")
reject(Ult.answerOrder, B, args)
for invalid in (False, 1, "true"):
	reject(Ult.answerOrder, B, dict(args, confirm_elimination=invalid))
assert not state.actions and players[SUBJECT].isAlive()
assert Ult.answerOrder(B, dict(args, confirm_elimination=True))["eliminated"]
assert state.actions == ["extinction"] and not players[SUBJECT].isAlive()
assert players[MASTER].getNumCities() == 2 and not players[SUBJECT].getNumCities()
assert not Ult.pending(B, SUBJECT)

onlyCapital(SUBJECT)
Ult.issueOrder(B, order("city", CAPITAL))
state.active = SUBJECT
d = Ult.pending(B, SUBJECT)
assert d["item"]["last_city"] is True
reject(Ult.answer, B, SUBJECT, d, "comply")
assert not state.actions and players[SUBJECT].isAlive()
assert Ult.answer(B, SUBJECT, d, "comply", True)["eliminated"]
assert state.actions == ["extinction"] and not players[SUBJECT].isAlive()

# A last-city demand cannot be downgraded into a different decision.
onlyCapital(MASTER)
info, last = take("city")
d = Ult.demand(B, MASTER, info, last)
state.active = SUBJECT
state.port.capital = False
newCapital = City(SUBJECT, PORT, u"New capital", 9)
newCapital.capital = True
players[SUBJECT].cities.append(newCapital)
reject(Ult.answerOrder, B, dict(response(d, "comply"), confirm_elimination=True))
assert not state.actions and players[SUBJECT].isAlive()

# Taking up arms instead must preserve the city and the vassal's civilization.
onlyCapital(BYSTANDER)
Ult.issueOrder(B, order("city", CAPITAL))
state.active = SUBJECT
d = Ult.pending(B, SUBJECT)
reject(Ult.answerOrder, B, dict(response(d, "revolt"), confirm_elimination=True))
assert Ult.answerOrder(B, response(d, "revolt"))["war"]
assert state.actions == ["release","war"] and players[SUBJECT].isAlive()
assert state.port.getOwner() == SUBJECT

def provinceSet(human=MASTER, count=3):
	start(human)
	for j in range(1,count):
		players[SUBJECT].cities.append(City(SUBJECT, PORT+j, u"Town %d" % j, 7+j))


# A multi-city demand persists as one pending choice, including across a reload.
provinceSet(count=8)
info, first = take("city")
options = Ult.items(B, MASTER, info, "city")
batch = Ult.cityBundle(options)
assert Ult.cityBundle([first]) == first and len(batch["cities"]) == 8
reject(Ult.cityBundle, [])
reject(Ult.cityBundle, [first,first])
reject(Ult.cityBundle, [first,dict(options[1],last_city=True)])
reject(Ult.cityBundle, [first,dict(options[1],kind="resource")])
reject(Ult.demand, B, MASTER, info, dict(batch, cities=[first, first]))
reject(Ult.demand, B, MASTER, info, dict(batch, cities=[first, dict(options[1],id=CAPITAL)]))
assert not state.actions and state.script == LEGACY
request = Ult.demand(B, MASTER, info, batch)
assert not state.actions and len(state.research) == 1
reject(Ult.demand, B, MASTER, info, first)
saved = state.script
state.script = LEGACY
assert not Ult.pending(B, SUBJECT)
state.script = saved
state.turn += 1
B.g_worldRevision = "after-load"
state.active = SUBJECT
restored = Ult.pending(B, SUBJECT)
assert restored["item"] == batch and restored["token"] == request["token"]
brief = {"subject":{"other":MASTER}}
Ult.brief(B, SUBJECT, brief)
assert brief["tribute_ultimatum"] == restored and "all listed cities" in brief["review"]
reply = response(request, "comply")
reject(Ult.answerOrder, B, dict(reply, confirm_elimination=True))
assert Ult.answerOrder(B, reply)["item"] == batch
assert state.actions == ["city"]*8 and state.bound and not state.extinct
assert players[SUBJECT].getNumCities() == 1 and players[MASTER].getNumCities() == 9
assert state.research[-1][1] == "tribute_complied" and state.research[-1][2]["item"] == batch
reject(Ult.answerOrder, B, reply)

# One stale entry invalidates the whole list, even if it was the final entry.
for change in ("capital", "lost", "acquired", "hidden", "coordinate", "deal"):
	provinceSet()
	info, first = take("city")
	row = Ult.demand(B, MASTER, info, Ult.cityBundle(Ult.items(B, MASTER, info, "city")))
	state.active = SUBJECT
	last = players[SUBJECT].cities[-1]
	if change == "capital": last.capital = True
	if change == "lost": players[SUBJECT].cities.pop()
	if change == "acquired": last.acquired += 1
	if change == "hidden": last.revealed = False
	if change == "coordinate": last.x += 1
	if change == "deal": state.deal += 1
	reject(Ult.answerOrder, B, response(row, "comply"))
	assert not state.actions and state.research[-1][1] == "tribute_void" and not Ult.pending(B, SUBJECT)

# GPT may only combine offered cities. The human can reject the complete list.
provinceSet(SUBJECT, 2)
args = {"deal":DEAL, "subject":SUBJECT, "kind":"city", "ids":[PORT, PORT+1]}
for invalid in ([], [PORT], [PORT, PORT], [PORT, CAPITAL], [PORT, 9999], [PORT, True], [PORT, []], None):
	reject(Ult.issueOrder, B, dict(args,ids=invalid))
reject(Ult.issueOrder, B, dict(args,id=PORT))
reject(Ult.issueOrder, B, dict(args,kind="gold"))
row = Ult.issueOrder(B, args)
assert [c["id"] for c in row["item"]["cities"]] == args["ids"]
state.active = SUBJECT
assert Ult.awaitingHuman(B) and Ult.answer(B, SUBJECT, row, "revolt")["war"]
assert state.actions == ["release","war"] and players[SUBJECT].getNumCities() == 3

# An exception in a native callback cannot authorize another handover.
provinceSet(BYSTANDER, 2)
row = Ult.issueOrder(B, args)
state.active = SUBJECT
native = players[MASTER].acquireCity
def interrupt(c, conquest, trade):
	if state.actions:
		raise ValueError("test interrupt")
	native(c, conquest, trade)
players[MASTER].acquireCity = interrupt
reject(Ult.answerOrder, B, response(row, "comply"))
assert state.actions == ["city"] and not Ult.pending(B, SUBJECT)
assert state.research[-1][1] == "tribute_void" and state.port.title in state.research[-1][2]["detail"]
reject(Ult.answerOrder, B, response(row, "comply"))

print "Tribute verified: multi-city consent, stale lists, reload, roles, extinction, resources, gold, tech and revolt."

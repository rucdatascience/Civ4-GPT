"""Offline turn and treaty checks against the BtS Python 2.4 bridge."""

import os
import sys
import types


class Stub:
	def __init__(self, **values):
		self.__dict__.update(values)


def rejected(fn, *args):
	try:
		fn(*args)
	except ValueError:
		return
	raise AssertionError("Invalid action accepted: %r" % (args,))


plugin = os.environ.get("CIVAI_VERIFY_PLUGIN")
if not plugin:
	plugin = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "CIVAI", "Assets", "Python")
for name in ("CivaiSovereignty", "CivaiPolitics"):
	if name not in sys.modules:
		mod = types.ModuleType(name)
		execfile(os.path.join(plugin, name + ".py"), mod.__dict__)
		sys.modules[name] = mod
import CivaiPolitics as Politics


def player(team):
	return Stub(getTeam=lambda: team, isAlive=lambda: True,
		isHuman=lambda: team in state.human, isMinorCiv=lambda: False,
		isClaude=lambda: team not in state.human,
		isTurnActive=lambda: state.active, canContact=lambda i: state.contact,
		canTradeItem=lambda i, trade, check: not (check and state.veto),
		getTotalPopulation=lambda: size[team], getTotalLand=lambda: size[team])


def atWar(a, b):
	return (a, b) in wars or (b, a) in wars


def declareWar(target, diplo, plan):
	assert not state.subject and actionLog == ["release"]
	assert (target, diplo, plan) == (3, True, 7)
	wars.append((1, target))
	actionLog.append("war")


def team(t):
	return Stub(isAlive=lambda: True, isHuman=lambda: t in state.human,
		isAVassal=lambda: state.subject and t == 1,
		isVassal=lambda i: state.subject and (t, i) == (1, 3),
		isHasMet=lambda i: i != 2, isVassalStateTrading=lambda: state.trading,
		isAtWar=lambda i: atWar(t, i), isForcePeace=lambda i: state.peace,
		isPermanentWarPeace=lambda i: state.permanent,
		getTotalLand=lambda: size[t], getVassalPower=lambda: 20, getMasterPower=lambda: 100,
		canDeclareWar=lambda i: not state.subject and (t, i) == (1, 3), declareWar=declareWar)


def release():
	assert state.subject and not actionLog
	state.subject = False
	actionLog.append("release")


def dispatch(seat, fn, *args):
	assert seat in agents
	if fn == B.writeEvent:
		history.append((seat, args[0], args[1]))
	elif fn == B.writeChat:
		chats.append((seat, args))
	else:
		assert fn == B.refreshSnapshot


def fail(message):
	raise AssertionError(message)


# The master is player 0, team 3. The unseen player 3 is team 2.
state = Stub(subject=False, active=True, acting=1, human=[3], contact=True, trading=True,
	veto=False, peace=False, permanent=False, turn=302, kind=41)
size = [80, 20, 30, 100]
players = [player(t) for t in (3, 1, 0, 2)]
teams = [team(t) for t in range(4)]
wars, options, history, agents, actionLog = [(1, 3)], [], [], [1, 2], []
chats, research = [], []
rules = {"PEACE_TREATY_LENGTH": 10, "USE_CAN_DECLARE_WAR_CALLBACK": 0,
	"VASSAL_REVOLT_OWN_LOSSES_FACTOR": 50, "VASSAL_REVOLT_MASTER_LOSSES_FACTOR": 0,
	"FREE_VASSAL_LAND_PERCENT": 50, "FREE_VASSAL_POPULATION_PERCENT": 50}
deal = Stub(isNone=lambda: False, getID=lambda: 8192, getInitialGameTurn=lambda: 300,
	getFirstPlayer=lambda: 0, getSecondPlayer=lambda: 1, getLengthFirstTrades=lambda: 0,
	getFirstTrade=lambda i: None, getLengthSecondTrades=lambda: 1,
	getSecondTrade=lambda i: Stub(ItemType=state.kind, iData=1), kill=release)
game = Stub(getGameTurn=lambda: state.turn, getPlayerScore=lambda i: 25,
	isGameMultiPlayer=lambda: False, getActivePlayer=lambda: state.local, getIndexAfterLastDeal=lambda: 1,
	isOption=lambda key: key in options, getDeal=lambda key: deal)
state.local = 0
gc = Stub(getGame=lambda: game, getPlayer=lambda i: players[i], getTeam=lambda i: teams[i],
	getMAX_CIV_PLAYERS=lambda: len(players), getMAX_CIV_TEAMS=lambda: len(teams),
	getDefineINT=lambda key: rules[key])
terms, surrender = [("vassal", -1)], [("surrender", -1)]
events = [{"turn": 300, "kind": "city_changed_hands", "from": "us"},
	{"turn": 301, "kind": "rewind"}, {"turn": 301, "kind": "city_changed_hands", "from": "us"},
	{"turn": 302, "kind": "city_changed_hands", "from": "other"}]
offers = {"open": {"1": {"turn": 301, "revision": "r2", "give": surrender, "to": 0},
	"2": {"turn": 301, "revision": "r1", "give": terms, "to": 2},
	"3": {"turn": 299, "revision": "r2", "give": terms, "to": 2}}}
B = Stub(gc=gc, engineReady=lambda: True, engineControl=lambda: state.acting in agents,
	gameReady=lambda: True, writeChat=object(), research=lambda *args: research.append(args),
	getClaudePlayer=lambda: state.acting, isAgent=lambda i: i in agents,
	TradeableItems=Stub(TRADE_VASSAL=40, TRADE_SURRENDER=41), tradeData=lambda item: item,
	WarPlanTypes=Stub(WARPLAN_TOTAL=7), GameOptionTypes=Stub(GAMEOPTION_ALWAYS_PEACE=1,
		GAMEOPTION_NO_CHANGING_WAR_PEACE=2, GAMEOPTION_NO_VASSAL_STATES=3),
	g_worldRevision="r2", loadOffers=lambda: offers, EVENTS_FILE="unused",
	readSeatTail=lambda path, count: events, pname=lambda i: "us",
	ourDeals=lambda: [], asSeatOf=dispatch, refreshSnapshot=object(), writeEvent=object(), log=fail)
snapshot = {"me": 1, "turn": 302, "my_empire": {"cities": [{"name": "Capital"}]},
	"players": [{"id": 0, "met": True, "team": 3, "score": 110},
		{"id": 1, "met": True, "team": 1, "score": 25},
		{"id": 2, "met": True, "team": 0, "score": 80}, {"id": 3, "met": False}],
	"foreign_seen": [{"owner": 0, "where": "near", "units": ["tank", "tank"]},
		{"owner": 0, "where": "inside", "units": ["tank"]},
		{"owner": 0, "where": "elsewhere", "units": ["destroyer"]}]}

# Both directions are legal, with human confirmation required at execution.
validate = Politics.validateSubmission
assert validate(B, 1, 2, [], []) is None
assert validate(B, 1, 2, terms, []) == (1, 2, "vassal")
assert validate(B, 2, 1, [], terms) == (1, 2, "vassal")
assert validate(B, 1, 0, surrender, []) == (1, 0, "surrender")
assert validate(B, 0, 1, [], surrender) == (1, 0, "surrender")
assert validate(B, 0, 1, surrender, []) == (0, 1, "surrender")
assert validate(B, 1, 0, [], surrender) == (0, 1, "surrender")
assert Politics.humanSubmission(B, 0, 1) == "surrender"
assert Politics.humanSubmission(B, 0, 2) == "vassal"
agents.remove(1)
rejected(validate, B, 0, 1, surrender, [])
agents.append(1)
for a, b, give, get in (
		(1, 0, terms, []), (1, 2, surrender, []), (1, 2, terms, terms),
		(1, 2, terms * 2, []), (1, 0, surrender, [("peace", -1)]),
		(1, 2, terms + [("permanent_alliance", -1)], []), (1, 3, terms, [])):
	rejected(validate, B, a, b, give, get)
for key in ("trading", "contact", "veto"):
	setattr(state, key, not getattr(state, key))
	rejected(validate, B, 1, 0, surrender, [])
	setattr(state, key, not getattr(state, key))

# A briefing can prioritize a crisis, never sign an offer or launch a war.
options.append(3)
assert Politics.brief(B, snapshot) == {"disabled": True}
options.pop()
brief = Politics.brief(B, snapshot)
assert brief["crisis"] and brief["recent_city_losses"] == 1
assert brief["enemy_units_at_border"] == 3 and brief["enemies"] == [0]
assert brief["options"] == [{"player": "0", "give": "surrender", "get": "surrender"},
	{"player": "2", "give": "vassal", "get": "vassal"}]
assert brief["awaiting_human"] == [0]
assert not actionLog and not history and not state.subject

# Same early capitulation throughout. Neither a lost capital nor a weak
# master makes the bridge independently choose rebellion.
state.subject = True
wars[:] = [(3, 0), (1, 0), (3, 2)]
B.ourDeals = lambda: [(deal, 0, ["surrender"], [])]
brief = Politics.brief(B, snapshot)
subject = brief["subject"]
assert not subject["can_leave"] and not subject["meets_revolt_rule"]
assert subject["armed_revolt"] and subject["turns_left"] == 8
assert subject["deal"] == 8192 and subject["other"] == 0 and subject["since"] == 300
assert subject["master_known_enemies"] == [2] and subject["master_score"] == 110
assert subject["their_units_inside"] == 1 and subject["their_units_near"] == 2
assert "options" not in brief
rejected(Politics.leave, B, 8192)
for key, master in ((0, 0), (8192, 2), (8192, False), (8192, "0")):
	rejected(Politics.leave, B, key, master)
for key in ("active", "peace", "permanent"):
	setattr(state, key, not getattr(state, key))
	rejected(Politics.leave, B, 8192, 0)
	setattr(state, key, not getattr(state, key))
for option in (1, 2):
	options.append(option)
	assert not Politics.brief(B, snapshot)["subject"]["armed_revolt"]
	rejected(Politics.leave, B, 8192, 0)
	options.pop()
rules["USE_CAN_DECLARE_WAR_CALLBACK"] = 1
rejected(Politics.leave, B, 8192, 0)
rules["USE_CAN_DECLARE_WAR_CALLBACK"] = 0
state.human.append(1)
rejected(Politics.leave, B, 8192, 0)
state.human[:] = []
agents.append(0)
state.acting = 0
rejected(Politics.leave, B, 8192, 1)
state.acting = 1
assert not actionLog and not history and state.subject and not atWar(1, 3)

# An explicit subject order alone dissolves the deal and starts war.
assert Politics.leave(B, 8192, 0) == {"independent": True, "former_master": 0, "war": True}
assert actionLog == ["release", "war"] and not state.subject and atWar(1, 3)
assert history == [(i, "revolt", {"subject": 1, "master": 0, "treaty": "surrender"}) for i in (1, 0)]
rejected(Politics.leave, B, 8192, 0)

# Voluntary peaceful release is possible after the lock, never automatic.
actionLog[:], history[:], wars[:] = [], [], []
state.subject, state.kind, state.turn = True, 40, 310
snapshot["turn"] = 310
state.human.append(3)
agents.remove(0)
assert Politics.brief(B, snapshot)["subject"]["can_leave"]
assert not actionLog and not history and state.subject
assert Politics.leave(B, 8192) == {"independent": True, "former_master": 0, "war": False}
assert actionLog == ["release"] and not state.subject and not wars
assert history == [(1, "independence", {"subject": 1, "master": 0, "treaty": "vassal"})]
print("GPT surrender, protection, threat and uprising checks passed.")

# The master may end a locked capitulation during the human turn. A stale
# menu, recycled ID, wrong seat or inappropriate action must change nothing.
actionLog[:], history[:], wars[:] = [], [], []
state.turn, state.kind, state.subject = 302, 41, True
snapshot["turn"] = 302
entry = Politics.humanOptions(B, 0)[0]
assert entry["role"] == "master" and entry["can_release"] and not entry["armed_revolt"]
assert entry["deal"] == 8192 and entry["other"] == 1 and entry["turns_left"] == 8
for rev, t, key, other, cmd in (("stale",302,8192,1,"release"), ("r2",301,8192,1,"release"),
		("r2",302,0,1,"release"), ("r2",302,8192,2,"release"), ("r2",302,8192,1,"leave"),
		("r2",302,8192,1,"revolt")):
	rejected(Politics.humanAction,B,0,rev,t,key,other,cmd)
state.active = False
rejected(Politics.humanAction,B,0,"r2",302,8192,1,"release")
state.active = True
assert not actionLog
assert Politics.humanAction(B,0,"r2",302,8192,1,"release") == {
	"independent":True,"subject":1,"former_master":0,"war":False}
assert actionLog == ["release"] and not wars
assert history[0][2]["released_by"] == 0 and research[-1] == ("secession","independence",1,0,"surrender",0)
rejected(Politics.humanAction,B,0,"r2",302,8192,1,"release")

# Reverse the roles. The human can ask the GPT master privately, leave
# under the normal rules, or start a war while peaceful withdrawal is locked.
state.human[:], agents[:], state.local, state.acting = [1], [0,2], 1, 0
state.subject = True
actionLog[:], history[:] = [], []
opts = Politics.humanOptions(B, 1)[0]
assert opts["armed_revolt"] and not opts["can_leave"] and not opts["can_release"]
for cmd in ("release", "leave"):
	rejected(Politics.humanAction,B,1,"r2",302,8192,0,cmd)
for i in (1,2):
	assert Politics.requestRelease(B,1,"r2",302,8192,0)["requested"]
assert len(chats) == 1 and chats[0][0] == 0 and chats[0][1][2] == "you"
assert len(history) == 1 and history[0][1] == "release_request"
masterState = dict(snapshot)
masterState["me"] = 0
B.ourDeals = lambda: [(deal, 1, [], ["surrender"])]
masterState["turn"] = 303
assert Politics.brief(B,masterState)["releases"][0]["requested"]
masterState["turn"] = 304
assert "requested" not in Politics.brief(B,masterState)["releases"][0]
for key, sub in ((0,1),(8192,2),(8192,True)):
	rejected(Politics.release,B,key,sub)
assert state.subject and not actionLog
assert Politics.release(B,8192,1)["independent"] and actionLog == ["release"] and not wars
actionLog[:], state.subject = [], True
state.peace = True
rejected(Politics.humanAction,B,1,"r2",302,8192,0,"revolt")
assert state.subject and not actionLog
state.peace = False
assert Politics.humanAction(B,1,"r2",302,8192,0,"revolt")["war"]
assert actionLog == ["release","war"] and research[-1] == ("secession","revolt",1,0,"surrender",1)
state.kind, state.turn, state.subject = 40, 310, True
actionLog[:], wars[:] = [], []
assert not Politics.humanAction(B,1,"r2",310,8192,0,"leave")["war"]
assert actionLog == ["release"] and not wars
state.human[:], agents[:], state.local, state.acting = [3], [1,2], 0, 1
B.ourDeals = lambda: [(deal, 0, ["surrender"], [])]
print("Human and GPT masters, private request, human independence and armed revolt checks passed.")

# Run the actual offer, acceptance, briefing and command handlers in memory.
# No requests are sent to a running game or a model.
def flow():
	old = sys.modules.get("ClaudeBridge")
	oldExt = sys.modules.get("CvPythonExtensions")
	bridge = types.ModuleType("ClaudeBridge")
	ext = types.ModuleType("CvPythonExtensions")
	ext.CyGlobalContext = lambda: gc
	bridge.__file__ = os.path.join(plugin, "ClaudeBridge.py")
	sys.modules["CvPythonExtensions"] = ext
	sys.modules["ClaudeBridge"] = bridge
	try:
		execfile(bridge.__file__, bridge.__dict__)
		def act(seat):
			prev = state.acting
			state.acting = seat
			return prev
		def sign(other, ours, theirs):
			assert (other, ours, theirs) == (0, "41:0", "")
			assert not state.subject
			state.subject = True
			wars[:] = []
			return True
		def switch(i, fn, *args):
			prev = act(i)
			try:
				return fn(*args)
			finally:
				act(prev)
		state.turn = 302
		snapshot["turn"] = state.turn
		state.subject, state.kind = False, 41
		wars[:] = [(1, 3)]
		actionLog[:] = []
		box = {"open": {}, "next": 1}
		proposals = {"open": {}, "next": 1}
		popups, notes, rows = [], [], []
		noop = lambda *a: None
		bridge.gc = gc
		bridge.GameOptionTypes, bridge.TradeableItems = B.GameOptionTypes, B.TradeableItems
		bridge.WarPlanTypes = B.WarPlanTypes
		bridge.TradeData = Stub
		bridge.actAs = act
		bridge.asSeatOf = switch
		bridge.engineReady = bridge.seatsConfigured = B.engineReady
		bridge.getClaudePlayer = B.getClaudePlayer
		bridge.isAgent, bridge.engineControl = B.isAgent, B.engineControl
		bridge.readSeatTail, bridge.pname = B.readSeatTail, B.pname
		bridge.ourDeals = lambda: []
		bridge.refreshSnapshot = bridge.noteAct = noop
		bridge.writeEvent = lambda kind, row: rows.append((state.acting, kind))
		bridge.CyInterface = lambda: Stub(addMessage=noop, addImmediateMessage=lambda s,f: notes.append(s))
		bridge.InterfaceMessageTypes = Stub(MESSAGE_TYPE_MAJOR_EVENT=0)
		bridge.loadOffers = lambda: box
		bridge.loadProposals = lambda: proposals
		bridge.saveOffers = bridge.saveProposals = noop
		bridge.dealPopup = lambda *a: popups.append(a)
		bridge.findPlayer = int
		players[1].getName = lambda: "Player 1"
		players[1].implementDealText = sign
		gc.getEVENT_MESSAGE_TIME = lambda: 10
		rejected(bridge.executeDeal,0,1,surrender,[])
		rejected(bridge.executeDeal,0,1,surrender,[],1)
		get = bridge.sovereigntyBrief(snapshot)
		assert get["options"][0]["give"] == "surrender" and get["crisis"]
		request = {"player":"0", "give":["surrender"], "get":[]}
		options.append(3)
		rejected(bridge.cmdOffer,request)
		options.pop()
		bridge.cmdOffer(request)
		bridge.cmdOffer(request)
		assert len(popups) == 1 and not state.subject
		assert bridge.sovereigntyBrief(snapshot)["awaiting_human"] == [0]
		click = Stub(getButtonClicked=lambda: 0)
		bridge.answerOffer(u"!accept 1",0)
		bridge.dealApply(0, (1, 2), click)
		assert not state.subject and "1" in box["open"]
		bridge.g_worldRevision = "reload"
		bridge.dealApply(0, (1, 1), click)
		assert not state.subject and not box["open"]
		bridge.cmdOffer(request)
		bridge.dealApply(0, (2, 1), click)
		assert state.subject and not wars and (1,"submission") in rows, repr(notes)
		bridge.ourDeals = B.ourDeals
		report = bridge.sovereigntyBrief(snapshot)["subject"]
		assert report["armed_revolt"] and not report["can_leave"]
		rejected(bridge.cmdCancel, {"what":"8192"})
		for args in ({"deal":8192}, {"deal":8192,"master":False}, {"deal":8192,"master":1}):
			rejected(bridge.COMMANDS["revolt"], args)
		assert not actionLog
		assert bridge.COMMANDS["revolt"]({"deal":8192,"master":0})["war"]
		assert actionLog == ["release", "war"] and (1,"revolt") in rows
		# A GPT master decides independently. Do not accept expired submissions.
		state.human[:] = []
		agents.append(0)
		state.acting = 0
		bridge.newProposal(1,"agent_offer",0,surrender,[])
		assert "YOUR vassal" in bridge.briefProposals()["open"][0]
		bridge.g_worldRevision = "reload-2"
		assert not bridge.briefProposals()["open"]
		rejected(bridge.answerProposal, "1", True)
		bridge.newProposal(1,"agent_offer",0,surrender,[])
		assert not state.subject
		assert bridge.answerProposal("2",True)["answer"] == "yes"
		assert state.subject and (0,"submission") in rows
		actionLog[:] = []
		rejected(bridge.COMMANDS["release_vassal"], {"deal":8192,"subject":2})
		assert bridge.COMMANDS["release_vassal"]({"deal":8192,"subject":1})["war"] == False
		assert actionLog == ["release"] and not state.subject and not wars
		# Human seat 1 is now the subject. A GPT demand or a typed acceptance
		# cannot submit the human. Only a matching in-game confirmation may.
		state.human[:], agents[:], state.local = [1], [0,2], 1
		wars[:], actionLog[:] = [(1,3)], []
		players[0].getName = lambda: "Master"
		def signDemand(other, ours, theirs):
			assert (other, ours, theirs) == (1, "", "41:0")
			return sign(0, theirs, ours)
		players[0].implementDealText = signDemand
		demand = {"player":"1", "give":[], "get":["surrender"]}
		n = bridge.cmdOffer(demand)["offer"]
		assert n == bridge.cmdOffer(demand)["offer"]
		bridge.answerOffer(u"!accept %d" % n, 1)
		assert not state.subject
		bridge.dealApply(1, (n, 0), click)
		assert state.subject and not wars and not actionLog
		bridge.COMMANDS["release_vassal"]({"deal":8192,"subject":1})
		assert not state.subject and actionLog == ["release"] and not wars
		wars[:], actionLog[:] = [(1,3)], []
		bridge.executeDeal(1,0,surrender,[],1)
		assert state.subject and not wars
		print "Verified real bridge: mutual consent, human submission, reload, peaceful release and armed revolt."
	finally:
		for key, module in (("ClaudeBridge",old), ("CvPythonExtensions",oldExt)):
			if module is not None:
				sys.modules[key] = module
			else:
				del sys.modules[key]
flow()

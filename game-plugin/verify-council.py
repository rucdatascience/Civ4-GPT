# Real HUD module under the same Python runtime as the game.
import os
import sys
import types
from CivaiUltimatum import cityBundle

class Stub:
	def __init__(self, **kwargs):
		self.__dict__.update(kwargs)

class Menu:
	def __init__(self, event, context):
		assert event == 5925
		self.labels = []
		dialogs.append(self)
	def setHeaderString(self, text):
		self.header = text
	def setBodyString(self, text):
		self.body = text
	def addButton(self, label):
		self.labels.append(label)
	def setUserData(self, data):
		self.data = data
	def launch(self, ok):
		assert not ok
	def click(self, label, sender=0):
		idx = self.labels.index(label)
		return em.Events[5925][1](sender, self.data, Stub(getButtonClicked=lambda:idx))

class Map:
	def updateScreen(self):
		return 54
	def interfaceScreen(self):
		return 12
	def handleInput(self, e):
		return 7
	def setButtonGFC(self, name, label, art, x, y, width, height, *args):
		assert 55 <= x and x + width < self.getXResolution()//2 - 225
		assert (25 <= y and y + height < 50) or (x >= 176 and 50 <= y and y + height < 100)
		layout[name] = (x, y, x+width, y+height)
		labels[name] = label
		if name=="CivaiTreaties":
			self.treatyLabel = label
	def show(self, key):
		shown.add(key)
	def hide(self, key):
		shown.discard(key)
	def getXResolution(self):
		return scene.width
	def getYResolution(self):
		return 800
	def click(self, key):
		return self.handleInput(Stub(getNotifyCode=lambda:1, getFunctionName=lambda:key))

dialogs, actions, logs, shown = [], [], [], set()
layout, labels = {}, {}
scene = Stub(city=False, alive=True, active=True, chat=False, focused=False, demand=None, blocked=None, width=1280, pilot=False)
hud = Map()
game = Stub(getActivePlayer=lambda:0, getGameTurn=lambda:40, isGameMultiPlayer=lambda:False)
player = Stub(isHuman=lambda:True,isAlive=lambda:scene.alive,isTurnActive=lambda:scene.active,
	getCivilizationShortDescription=lambda n:u"Rome")
ui = Stub(isCityScreenUp=lambda:scene.city, getShowInterface=lambda:1, isFocused=lambda:scene.focused,
	addImmediateMessage=lambda s,art:logs.append(s))
info = dict(role="master", other=1, revision="test", turn=40, deal=61443, reason=u"Locked",
	can_leave=False, can_release=True, armed_revolt=True)
pol = Stub(humanOptions=lambda b,h:[info],humanSubmission=lambda b,h,s:"surrender",
	humanAction=lambda *a:actions.append(a[2:]) or {"war":a[-1]=="revolt"},
	requestRelease=lambda *a:actions.append("request"))
live = Stub(active={},pending={},current=lambda b,r:r,
	contactSerial=lambda h,s:len(live.pending),add=lambda h,s,m,g,w:live.pending.update({s:g}))
def toggle(b,h):
	assert b is B and h == 0
	scene.pilot = not scene.pilot
pilot = Stub(enabled=lambda b:scene.pilot, toggle=toggle)
typesStub = Stub(EVENTCONTEXT_ALL=0, NOTIFY_CLICKED=1, INTERFACE_SHOW=1, WIDGET_GENERAL=0,
	BUTTON_STYLE_STANDARD=1, KB_H=8, KB_V=9)
B = Stub(gc=Stub(getGame=lambda:game,getPlayer=lambda i:player,getMAX_CIV_PLAYERS=lambda:8),
	agentPlayers=lambda:[1], isAgent=lambda i:True,realName=lambda i:u"Augustus",Live=live,Politics=pol,Pilot=pilot,
	gameReady=lambda:True,engineReady=lambda:True, CyGInterfaceScreen=lambda a,b:hud, CyInterface=lambda:ui,
	CyEngine=lambda:Stub(isGlobeviewUp=lambda:False), log=logs.append,g_worldRevision="test",
	chatBegin=lambda:actions.append("chat"), EventContextTypes=typesStub, NotifyCode=typesStub,
	InputTypes=typesStub, InterfaceVisibility=typesStub, WidgetTypes=typesStub, ButtonStyles=typesStub)
em = Stub(Events={},EventKeyDown=6,bShift=True,bCtrl=True,bAlt=False)
util = Stub(SilentEvents=[])
items = {"city":[dict(kind="city", id=i, name=u"Port %d" % i, pop=5, x=9, y=i, last_city=False) for i in range(7)],
	"resource":[dict(kind="resource", id=11, name=u"Iron", copies=2)],
	"tech":[dict(kind="tech", id=12, name=u"Railroad")],
	"gold":[dict(kind="gold", id=100, name=u"Gold", amount=100)]}
def demand(b,h,t,item):
	assert h==0 and t is info
	for part in item.get("cities", [item]):
		assert part in items[item["kind"]]
	actions.append(("demand",item))
def answer(b,h,d,choice,*extra):
	assert h==0 and d is scene.demand
	if choice=="comply" and d["item"].get("last_city"):
		assert extra==(True,)
	else:
		assert not extra
	actions.append((choice,d["item"]))
	scene.demand=None
	return {"war":choice=="revolt"}
ult = Stub(items=lambda b,h,t,k:items[k], pending=lambda b,h:scene.demand, block=lambda b,h,t:scene.blocked,
	demand=demand, answer=answer, cityBundle=cityBundle)


def pilotTests():
	def check():
		hud.updateScreen()
		for first in shown:
			a,b,c,d = layout[first]
			for other in shown:
				if first != other:
					e,f,g,h = layout[other]
					assert c <= e or a >= g or d <= f or b >= h
	for scene.width in (1024, 1280, 1366, 1920, 2880, 3840):
		check()
		assert len(shown) == 4 and "CivaiPilot" in shown and "GPT Pilot" in labels["CivaiPilot"]
		before = layout["CivaiPilot"]
		hud.click("CivaiPilotOrders")
		assert not actions
		hud.click("CivaiPilot")
		hud.click("CivaiPilot")
		check()
		assert scene.pilot and len(shown) == 5 and "CivaiPilot" not in shown
		assert "Take Back" in labels["CivaiTakeBack"] and layout["CivaiTakeBack"] == before
		assert "CivaiPilotOrders" in shown
		hud.click("CivaiPilotOrders")
		assert actions == [("orders",0)]
		actions[:] = []
		scene.active = False
		hud.click("CivaiTakeBack")
		hud.click("CivaiTakeBack")
		check()
		assert not scene.pilot and "CivaiPilotOrders" not in shown and "CivaiTakeBack" not in shown
		scene.active = True
	# A pending demand stays non-modal until the human has control again.
	scene.pilot = True
	scene.demand = dict(token="auto",turn=39,subject=0,master=1,deal=info["deal"],item=items["city"][0])
	check()
	assert not dialogs
	scene.pilot = False
	check()
	assert len(dialogs) == 1 and "Vassals !" in hud.treatyLabel
	dialogs[-1].click("Close")
	scene.demand = None
	check()


def tributeTests():
	actions[:]=[]
	info.update(role="master", kind="vassal")
	hud.click("CivaiTreaties")
	button = u"Demand tribute from Augustus (Rome)"
	assert button not in dialogs[-1].labels and u"Release Augustus (Rome)" in dialogs[-1].labels
	info["kind"]="surrender"
	scene.blocked=u"Peace prevents war."
	hud.click("CivaiTreaties")
	dialogs[-1].click(button)
	assert scene.blocked in dialogs[-1].body and dialogs[-1].labels==[u"Back",u"Close"]
	scene.blocked=None
	dialogs[-1].click("Back")
	dialogs[-1].click(button)
	techs=items["tech"]
	items["tech"]=[]
	dialogs[-1].click("Technology")
	assert "Nothing eligible" in dialogs[-1].body and dialogs[-1].labels==[u"Back",u"Close"]
	items["tech"]=techs
	dialogs[-1].click("Back")
	dialogs[-1].click("City")
	assert u"[ ] Port 0  (pop. 5, 9,0)" in dialogs[-1].labels
	dialogs[-1].click("More...")
	city=u"Port 6  (pop. 5, 9,6)"
	dialogs[-1].click("[ ] "+city)
	dialogs[-1].click("Review selection (1)")
	assert city in dialogs[-1].body and u"WAR" in dialogs[-1].body
	dialogs[-1].click("Back")
	assert "[x] "+city in dialogs[-1].labels
	dialogs[-1].click("Review selection (1)")
	dialogs[-1].click("Close")
	assert not actions
	cases = (("city","City",city,"Cede city","city changes hands"),
		("resource","Resource","Iron  (2 available)","Supply resource","duration"),
		("gold","Gold","100 gold","Pay gold","single payment"),
		("tech","Technology","Railroad","Share technology","permanently"))
	for kind, title, item, buttonLabel, effect in cases:
		hud.click("CivaiTreaties")
		dialogs[-1].click(button)
		dialogs[-1].click(title)
		if kind=="city":
			dialogs[-1].click("More...")
			dialogs[-1].click("[ ] "+item)
			dialogs[-1].click("Review selection (1)")
		else:
			dialogs[-1].click(item)
		assert not actions and effect in dialogs[-1].body
		confirm=dialogs[-1]
		if kind=="city":
			confirm.click("Send ultimatum", sender=1)
			assert not actions and "expired" in logs[-1]
			hud.click("CivaiTreaties")
			dialogs[-1].click(button)
			dialogs[-1].click(title)
			dialogs[-1].click("More...")
			dialogs[-1].click("[ ] "+item)
			dialogs[-1].click("Review selection (1)")
			confirm=dialogs[-1]
		confirm.click("Send ultimatum")
		confirm.click("Send ultimatum")
		assert actions==[("demand",items[kind][-1])]
		actions[:]=[]
	# Dismissing a popup or leaving a draft open is not an answer.
	info["role"]="subject"
	for kind, title, item, buttonLabel, effect in cases:
		part=items[kind][-1]
		scene.demand=dict(token=kind,turn=39,subject=0,master=1,deal=info["deal"],item=part)
		before=len(dialogs)
		scene.active=False
		hud.updateScreen()
		scene.active=True
		scene.chat=True
		hud.updateScreen()
		scene.chat=False
		scene.focused=True
		hud.updateScreen()
		scene.focused=False
		assert len(dialogs)==before
		hud.updateScreen()
		assert len(dialogs)==before+1 and "Vassals !" in hud.treatyLabel
		assert effect in dialogs[-1].body and item in dialogs[-1].body
		dialogs[-1].click("Close")
		hud.updateScreen()
		assert len(dialogs)==before+1 and scene.demand and not actions
		hud.click("CivaiTreaties")
		dialogs[-1].click("Rise up and declare war")
		assert "WAR" in dialogs[-1].body and not actions
		dialogs[-1].click("Back")
		dialogs[-1].click(buttonLabel)
		assert not actions
		confirm=dialogs[-1]
		confirm.click("Confirm tribute")
		confirm.click("Confirm tribute")
		assert actions==[("comply",part)]
		actions[:]=[]
		hud.updateScreen()
		assert "!" not in hud.treatyLabel
	# Reject an old confirmation even if the master and treaty match.
	scene.demand=dict(token="old",turn=40,subject=0,master=1,deal=info["deal"],item=items["city"][0])
	hud.updateScreen()
	dialogs[-1].click("Rise up and declare war")
	scene.demand=dict(scene.demand, token="new")
	dialogs[-1].click("Confirm revolt and war")
	assert not actions and "expired" in logs[-1]
	hud.updateScreen()
	dialogs[-1].click("Rise up and declare war")
	dialogs[-1].click("Confirm revolt and war")
	assert actions==[("revolt",items["city"][0])]


def multiCityTests():
	actions[:]=[]
	info["role"]="master"
	def click(label):
		dialogs[-1].click(label)
	def openCities():
		hud.click("CivaiTreaties")
		click("Demand tribute from Augustus (Rome)")
		click("City")
	cities=items["city"]
	first=u"Port 0  (pop. 5, 9,0)"
	seventh=u"Port 6  (pop. 5, 9,6)"
	openCities()
	assert "0 of 7 selected" in dialogs[-1].body
	click("[ ] "+first)
	click("More...")
	click("[ ] "+seventh)
	click("Previous")
	assert "[x] "+first in dialogs[-1].labels
	click("[x] "+first)
	assert "1 of 7 selected" in dialogs[-1].body
	click("[ ] "+first)
	click("Review selection (2)")
	assert first in dialogs[-1].body and seventh in dialogs[-1].body and "WAR" in dialogs[-1].body
	click("Back")
	assert "[x] "+first in dialogs[-1].labels
	click("More...")
	assert "[x] "+seventh in dialogs[-1].labels
	click("Clear selection")
	assert "[ ] "+seventh in dialogs[-1].labels and "0 of 7 selected" in dialogs[-1].body
	click("Select all (7)")
	click("Review selection (7)")
	assert first in dialogs[-1].body and seventh not in dialogs[-1].body
	click("More cities...")
	assert seventh in dialogs[-1].body and "ALL 7" in dialogs[-1].body
	stale=dialogs[-1]
	click("Close")
	stale.click("Send ultimatum for 7 cities")
	assert not actions
	openCities()
	assert "0 of 7 selected" in dialogs[-1].body
	click("[ ] "+first)
	cities[0]["acquired"]=30
	click("More...")
	assert "changed" in logs[-1] and not actions
	del cities[0]["acquired"]
	openCities()
	click("[ ] "+first)
	click("More...")
	click("[ ] "+seventh)
	click("Review selection (2)")
	confirm=dialogs[-1]
	confirm.click("Send ultimatum for 2 cities")
	confirm.click("Send ultimatum for 2 cities")
	assert actions==[("demand",cityBundle([cities[0],cities[6]]))]
	actions[:]=[]
	info["role"]="subject"
	group=cityBundle([dict(city) for city in cities])
	scene.demand=dict(token="batch",turn=39,subject=0,master=1,deal=info["deal"],item=group)
	hud.updateScreen()
	assert "ALL 7" in dialogs[-1].body and first in dialogs[-1].body
	click("More cities...")
	assert seventh in dialogs[-1].body
	click("Cede all 7 cities")
	click("More cities...")
	group["cities"][6]["acquired"]=31
	click("Confirm transfer of 7 cities")
	assert not actions and "expired" in logs[-1]
	hud.updateScreen()
	click("Cede all 7 cities")
	click("Back")
	click("Rise up and declare war")
	click("More cities...")
	assert seventh in dialogs[-1].body and "WAR" in dialogs[-1].body
	click("Confirm revolt and war")
	assert actions==[("revolt",group)]
	actions[:]=[]
	scene.demand=dict(token="batch2",turn=39,subject=0,master=1,deal=info["deal"],item=group)
	hud.updateScreen()
	click("Cede all 7 cities")
	click("More cities...")
	click("Previous cities")
	assert first in dialogs[-1].body and not actions
	confirm=dialogs[-1]
	confirm.click("Confirm transfer of 7 cities")
	confirm.click("Confirm transfer of 7 cities")
	assert actions==[("comply",group)]


def lastCityTests():
	actions[:]=[]
	info["role"]="master"
	last=dict(items["city"][0], last_city=True)
	items["city"]=[last]
	hud.click("CivaiTreaties")
	dialogs[-1].click("Demand tribute from Augustus (Rome)")
	dialogs[-1].click("City")
	assert "permanently eliminates" in dialogs[-1].body
	assert "LAST CITY" in dialogs[-1].labels[0]
	dialogs[-1].click(dialogs[-1].labels[0])
	assert "LAST CITY" in dialogs[-1].body and "permanently eliminates" in dialogs[-1].body
	assert not actions and "Send ultimatum" not in dialogs[-1].labels
	dialogs[-1].click("Send LAST CITY ultimatum")
	assert actions==[("demand",last)]
	actions[:]=[]
	info["role"]="subject"
	# A stale ordinary city confirmation may not transfer the last city,
	# even when the token is unchanged and the item was mutated in place.
	scene.demand=dict(token="last",turn=40,subject=0,master=1,deal=info["deal"],item=dict(last,last_city=False))
	hud.updateScreen()
	dialogs[-1].click("Cede city")
	scene.demand["item"]["last_city"]=True
	dialogs[-1].click("Confirm tribute")
	assert not actions and "expired" in logs[-1]
	hud.updateScreen()
	assert "LAST CITY" in dialogs[-1].body and "ends your game" in dialogs[-1].body
	assert "remain a vassal" not in dialogs[-1].body
	dialogs[-1].click("Give up my LAST CITY")
	assert "permanently eliminates" in dialogs[-1].body and "Confirm tribute" not in dialogs[-1].labels
	confirm=dialogs[-1]
	confirm.click("Close")
	confirm.click("Surrender and end my game")
	assert scene.demand and not actions
	hud.click("CivaiTreaties")
	dialogs[-1].click("Give up my LAST CITY")
	dialogs[-1].click("Back")
	dialogs[-1].click("Rise up and declare war")
	dialogs[-1].click("Confirm revolt and war")
	assert actions==[("revolt",last)]
	actions[:]=[]
	scene.demand=dict(token="final",turn=40,subject=0,master=1,deal=info["deal"],item=last)
	hud.updateScreen()
	dialogs[-1].click("Give up my LAST CITY")
	assert not actions
	confirm=dialogs[-1]
	confirm.click("Surrender and end my game")
	confirm.click("Surrender and end my game")
	assert actions==[("comply",last)]


C = types.ModuleType("TestCouncil")
replace = {"Popup":Stub(PyPopup=Menu), "ClaudeBridge":B,"CvScreenEnums":Stub(MAIN_INTERFACE=1),
	"CivaiUltimatum":ult, "CvScreensInterface":Stub(mainInterface=hud),
	"CivaiChat":Stub(active=lambda:scene.chat,showHistory=lambda:actions.append("history"),
		showOrders=lambda h:actions.append(("orders",h)))}
originals = dict([(k,sys.modules.get(k)) for k in replace])
try:
	sys.modules.update(replace)
	execfile(os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "CivaiCouncil.py"), C.__dict__)
	C.install(em,util)
	C.install(em,util)
	assert util.SilentEvents == [5925]
	assert hud.interfaceScreen()==12 and hud.updateScreen()==54 and len(shown)==4
	pilotTests()
	scene.city=True
	hud.updateScreen()
	assert not shown
	scene.city=False
	hud.updateScreen()
	assert hud.click("StockButton")==7 and hud.click("CivaiTalk")==1
	assert hud.click("CivaiHistoryMap")==1 and C.shortcut(B,em,(6,8))
	assert actions==["chat","history","history"]
	actions[:]=[]
	assert C.shortcut(B,em,(6,9))
	dialogs[-1].click(u"Release Augustus (Rome)")
	assert not actions
	stale = dialogs[-1]
	B.g_worldRevision = "reload"
	stale.click(u"Release peacefully")
	assert not actions and "expired" in logs[-1]
	B.g_worldRevision = "test"
	hud.click("CivaiTreaties")
	dialogs[-1].click(u"Release Augustus (Rome)")
	confirm=dialogs[-1]
	confirm.click(u"Release peacefully")
	confirm.click(u"Release peacefully")
	assert actions==[("test",40,61443,1,"release")]
	hud.click("CivaiTreaties")
	dialogs[-1].click(u"Capitulate to Augustus (Rome)")
	assert not live.pending
	dialogs[-1].click(u"Send offer")
	assert live.pending[1]==[("surrender",-1)]
	info["role"]="subject"
	hud.click("CivaiTreaties")
	dialogs[-1].click("Your master: Augustus (Rome)")
	assert u"Leave peacefully" not in dialogs[-1].labels
	dialogs[-1].click("Request peaceful release")
	assert actions[-1]=="request"
	hud.click("CivaiTreaties")
	dialogs[-1].click("Your master: Augustus (Rome)")
	dialogs[-1].click("Revolt and declare war")
	assert "WAR" in dialogs[-1].body and actions[-1]=="request"
	dialogs[-1].click("Confirm revolt and war")
	assert actions[-1]==("test",40,61443,1,"revolt")
	tributeTests()
	multiCityTests()
	lastCityTests()
	scene.alive=False
	hud.updateScreen()
	assert not shown
	print "Verified map controls, GPT Pilot handoff, HUD layout, treaties, stale menus, multi-city demands, final-city consent and revolt."
finally:
	for k,v in originals.items():
		if v is None:
			del sys.modules[k]
		else:
			sys.modules[k]=v

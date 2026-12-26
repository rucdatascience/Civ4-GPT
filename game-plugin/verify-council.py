# Real HUD module under the same Python runtime as the game.
import os
import sys
import types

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
		assert 55 <= x and x + width < 279 and y + height < 50
	def show(self, key):
		shown.add(key)
	def hide(self, key):
		shown.discard(key)
	def getXResolution(self):
		return 1280
	def getYResolution(self):
		return 800
	def click(self, key):
		return self.handleInput(Stub(getNotifyCode=lambda:1, getFunctionName=lambda:key))

dialogs, actions, logs, shown = [], [], [], set()
scene = Stub(city=False, alive=True, active=True)
hud = Map()
game = Stub(getActivePlayer=lambda:0, getGameTurn=lambda:40, isGameMultiPlayer=lambda:False)
player = Stub(isHuman=lambda:True,isAlive=lambda:scene.alive,isTurnActive=lambda:scene.active,
	getCivilizationShortDescription=lambda n:u"Rome")
ui = Stub(isCityScreenUp=lambda:scene.city, getShowInterface=lambda:1, isFocused=lambda:False,
	addImmediateMessage=lambda s,art:logs.append(s))
info = dict(role="master", other=1, revision="test", turn=40, deal=61443, reason=u"Locked",
	can_leave=False, can_release=True, armed_revolt=True)
pol = Stub(humanOptions=lambda b,h:[info],humanSubmission=lambda b,h,s:"surrender",
	humanAction=lambda *a:actions.append(a[2:]) or {"war":a[-1]=="revolt"},
	requestRelease=lambda *a:actions.append("request"))
live = Stub(active={},pending={},current=lambda b,r:r,
	contactSerial=lambda h,s:len(live.pending),add=lambda h,s,m,g,w:live.pending.update({s:g}))
typesStub = Stub(EVENTCONTEXT_ALL=0, NOTIFY_CLICKED=1, INTERFACE_SHOW=1, WIDGET_GENERAL=0,
	BUTTON_STYLE_STANDARD=1, KB_H=8, KB_V=9)
B = Stub(gc=Stub(getGame=lambda:game,getPlayer=lambda i:player,getMAX_CIV_PLAYERS=lambda:8),
	agentPlayers=lambda:[1], isAgent=lambda i:True,realName=lambda i:u"Augustus",Live=live,Politics=pol,
	gameReady=lambda:True,engineReady=lambda:True, CyGInterfaceScreen=lambda a,b:hud, CyInterface=lambda:ui,
	CyEngine=lambda:Stub(isGlobeviewUp=lambda:False), log=logs.append,g_worldRevision="test",
	chatBegin=lambda:actions.append("chat"), EventContextTypes=typesStub, NotifyCode=typesStub,
	InputTypes=typesStub, InterfaceVisibility=typesStub, WidgetTypes=typesStub, ButtonStyles=typesStub)
em = Stub(Events={},EventKeyDown=6,bShift=True,bCtrl=True,bAlt=False)
util = Stub(SilentEvents=[])
C = types.ModuleType("TestCouncil")
execfile(os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "CivaiCouncil.py"), C.__dict__)
replace = {"Popup":Stub(PyPopup=Menu), "ClaudeBridge":B,"CvScreenEnums":Stub(MAIN_INTERFACE=1),
	"CvScreensInterface":Stub(mainInterface=hud), "CivaiChat":Stub(active=lambda:False,showHistory=lambda:actions.append("history"))}
originals = dict([(k,sys.modules.get(k)) for k in replace])
try:
	sys.modules.update(replace)
	C.install(em,util)
	C.install(em,util)
	assert util.SilentEvents == [5925]
	assert hud.interfaceScreen()==12 and hud.updateScreen()==54 and len(shown)==3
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
	scene.alive=False
	hud.updateScreen()
	assert not shown
	print "Verified map controls, treaty confirmation, stale menus, request, offer and revolt."
finally:
	for k,v in originals.items():
		if v is None:
			del sys.modules[k]
		else:
			sys.modules[k]=v

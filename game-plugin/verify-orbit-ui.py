"""Exercise the actual Council/Orbit routing in the game's Python 2.4 runtime."""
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
	def setHeaderString(self, value):
		self.title = value
	def setBodyString(self, value):
		self.text = value
	def addButton(self, value):
		self.labels.append(value)
	def setUserData(self, data):
		self.data = data
	def launch(self, ok):
		assert not ok
	def click(self, prefix, who=0):
		ids = [i for i,label in enumerate(self.labels) if label.startswith(prefix)]
		assert len(ids) == 1, (prefix, self.labels)
		em.Events[5925][1](who, self.data, Stub(getButtonClicked=lambda:ids[0]))
		return dialogs[-1]


def paint(name, label, art, x, y, width, height, *args):
	assert 55 <= x and x + width < scene.width//2 - 225
	assert y == 25 or (y in (50,75) and x >= 176)
	labels[name] = label
	boxes[name] = (x,y,x+width,y+height)


def toggle(B, h):
	scene.pilot = not scene.pilot


def mouse(button=1, x=3, y=8, consumed=False):
	return U.mouse(B, em, (button, 50, 70, x, y, consumed, []))


def home():
	C.openButton(B, "CivaiOrbit")
	return dialogs[-1]


def pick():
	home().click("Launch satellite")
	assert U.selecting(B)


def test():
	C.install(em, Stub(SilentEvents=[]))
	for scene.width in (1024, 1280, 1366, 1920, 3840):
		for scene.pilot in (False, True, False):
			hud.updateScreen()
			assert len(boxes) == 5 and ("CivaiOrbit" in boxes) != scene.pilot
			for k,(x,y,u,v) in boxes.items():
				for j,(a,b,c,d) in boxes.items():
					assert k == j or x>=c or y>=d or u<=a or v<=b
	assert C.shortcut(B, em, (6, 15))
	assert "Research Satellites" in dialogs[-1].text and "City production" not in dialogs[-1].labels
	view["tech"] = True
	prod = home().click("City production")
	assert "(Port)   SAT 25/200" in prod.labels
	active = prod.click("(Port)")
	assert active.labels == ["Back", "Close"] and "(building)" in active.text
	active.click("Back").click("More...").click("City5").click("Build ASAT Missile")
	assert actions == [{"op":"build","city":5,"kind":"asat"}]
	actions[:] = []
	pick()
	hud.updateScreen()
	assert "Cancel" in labels["CivaiOrbit"]
	assert not mouse(consumed=True) and not mouse(x=-1) and not mouse(x=36) and not mouse(y=22)
	assert mouse(3) and not U.selecting(B)
	pick()
	assert C.shortcut(B, em, (6, 1)) and not U.selecting(B)
	pick()
	C.openButton(B,"CivaiOrbit")
	assert not U.selecting(B)
	pick()
	scene.turn += 1
	assert not mouse() and not U.selecting(B)
	pick()
	assert mouse()
	dialogs[-1].click("Pick another")
	assert mouse(x=0, y=0) and "(0, 0)" in dialogs[-1].text
	dialogs[-1].click("Close")
	assert not actions and not U.selecting(B)
	pick()
	assert mouse()
	B.g_worldRevision = "new"
	dialogs[-1].click("Launch at")
	assert not actions and "expired" in notices[-1]
	pick()
	assert mouse()
	confirm = dialogs[-1]
	C.openButton(B, "CivaiPilot")
	C.openButton(B, "CivaiTakeBack")
	confirm.click("Launch at")
	assert not actions
	pick()
	assert mouse()
	confirm = dialogs[-1]
	confirm.click("Launch at (3, 8)")
	confirm.click("Launch at")
	assert actions == [{"op":"launch","x":3,"y":8}]
	actions[:] = []
	home().click("Your satellites").click("#7").click("Locate")
	assert hops == [(0, 0)]
	home().click("Your satellites").click("#7").click("Deorbit #7")
	assert actions == [{"op":"deorbit","id":7}]
	actions[:] = []
	sat = home().click("Foreign satellites").click("#8")
	assert not [s for s in sat.labels if "Fire" in s]
	sat.click("Draft deorbit")
	key = (B.g_worldRevision, 0, 1)
	assert "#8" in chat.drafts[key][0] and chat.targets[key] == 1 and calls == [(0, 1)]
	chat.drafts[key] = (u"Do not overwrite", 3)
	home().click("Foreign satellites").click("#8").click("Draft deorbit")
	assert chat.drafts[key] == (u"Do not overwrite", 3)
	target["war"] = True
	for prop, invalid in [("war",False), ("x",5), ("owner",2)]:
		confirm = home().click("Foreign satellites").click("#8")
		old = target[prop]
		target[prop] = invalid
		confirm.click("Fire ASAT")
		assert not actions
		target[prop] = old
	for prop in ("pilot", "inactive", "busy"):
		confirm = home().click("Foreign satellites").click("#8")
		setattr(scene,prop,True)
		confirm.click("Fire ASAT")
		setattr(scene,prop,False)
		assert not actions
	confirm = home().click("Foreign satellites").click("#8")
	confirm.click("Fire ASAT")
	confirm.click("Fire ASAT")
	assert actions == [{"op":"strike","id":8}]
	view["asat"] = 0
	assert not [s for s in home().click("Foreign satellites").click("#8").labels if "Fire" in s]
	assert not errors, errors


scene = Stub(width=1024,turn=12,pilot=False,inactive=False,busy=False)
boxes, labels = {}, {}
dialogs, notices, actions, calls, hops, errors = [], [], [], [], [], []
target = dict(id=8, owner=1, x=12, y=5, war=False)
cities = [dict(id=i, name=u"City%d"%i, active=None, satellite=0, asat=0, rate=30) for i in range(6)]
cities[0].update(name=u"<Port>", active="satellite", satellite=25)
view = dict(satellites=2, asat=1, tech=False, radius=3, costs={"satellite":200, "asat":120}, cities=cities,
	own=[dict(id=7, owner=0, x=0, y=0)], targets=[target])
chat = Stub(drafts={},targets={},active=lambda:scene.busy,compose=lambda h,s:calls.append((h,s)))
hud = Stub(getXResolution=lambda:scene.width, getYResolution=lambda:768,
	setButtonGFC=paint, hide=lambda k:boxes.pop(k,None), show=lambda k:None,
	updateScreen=lambda:None, handleInput=lambda e:0, interfaceScreen=lambda:None)
ui = Stub(getShowInterface=lambda:1,isCityScreenUp=lambda:False,isFocused=lambda:False,
	addImmediateMessage=lambda text,art:notices.append(text))
enums = Stub(EVENTCONTEXT_ALL=0, INTERFACE_SHOW=1, WIDGET_GENERAL=0, BUTTON_STYLE_STANDARD=0,
	KB_ESCAPE=1,KB_O=15,KB_H=8,KB_V=22)
em = Stub(Events={},EventKeyDown=6,EventLButtonDown=1,EventRButtonDown=3,bCtrl=True,bShift=True,bAlt=False)
game = Stub(getGameTurn=lambda:scene.turn,getActivePlayer=lambda:0,isGameMultiPlayer=lambda:False)
human = Stub(isHuman=lambda:True,isAlive=lambda:True,isTurnActive=lambda:not scene.inactive,
	getCivilizationShortDescription=lambda i:u"Rome")
world = Stub(getGridWidth=lambda:36,getGridHeight=lambda:22,plot=lambda x,y:(x,y))
C,U = types.ModuleType("OrbitCouncil"), types.ModuleType("OrbitUI")
B = Stub(gc=Stub(getGame=lambda:game,getPlayer=lambda i:human,getMAX_CIV_PLAYERS=lambda:8), Chat=chat,
	Council=C, OrbitUI=U, Pilot=Stub(enabled=lambda b:scene.pilot, toggle=toggle),
	Orbit=Stub(view=lambda b,h:view, act=lambda b,h,args:actions.append(args)), Live=Stub(valid=lambda b,h,s:True),
	CyInterface=lambda:ui,CyMap=lambda:world,CyCamera=lambda:Stub(JustLookAtPlot=hops.append),
	CyGInterfaceScreen=lambda a,b:hud, CyEngine=lambda:Stub(isGlobeviewUp=lambda:False),
	InterfaceVisibility=enums, WidgetTypes=enums, ButtonStyles=enums, InputTypes=enums,
	EventContextTypes=enums, engineReady=lambda:True,gameReady=lambda:True,g_worldRevision="test",log=errors.append)
replace = {"ClaudeBridge":B,"CivaiChat":chat,"Popup":Stub(PyPopup=Menu),"CvScreenEnums":Stub(MAIN_INTERFACE=1),
	"CivaiUltimatum":Stub(pending=lambda b,h:None),"CvScreensInterface":Stub(mainInterface=hud)}
previous = dict([(key,sys.modules.get(key)) for key in replace])
try:
	sys.modules.update(replace)
	for module, name in [(C,"CivaiCouncil"), (U,"CivaiOrbitUI")]:
		execfile(os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"],name+".py"), module.__dict__)
	test()
	print "Verified Orbit HUD, production, map selection, cancels, stale actions, ASAT, deorbit and draft-only requests."
finally:
	for key,value in previous.items():
		if value is None:
			del sys.modules[key]
		else:
			sys.modules[key] = value

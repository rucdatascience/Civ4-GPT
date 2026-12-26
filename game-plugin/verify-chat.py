"""Exercise the actual correspondence screen and the bridge in the game's Python 2.4."""
import os
import sys
import shutil
import tempfile
import types


class Player:
	def __init__(self, i):
		self.i = i
	def getName(self):
		return (u"Human", u"Augustus", u"Ragnar", u"Alexander")[self.i]
	def getCivilizationShortDescription(self, dummy):
		return (u"China", u"Rome", u"Russia", u"Greece")[self.i]
	getCivilizationAdjective = getCivilizationShortDescription
	def getTeam(self):
		return self.i
	def isHasMet(self, team):
		return self.i != 3 and team != 3
	def isAlive(self):
		return True
	isEverAlive = isAlive
	def isHuman(self):
		return self.i == 0
	def isClaude(self):
		return self.i != 0


class Context:
	def getGame(self):
		return self
	def getActivePlayer(self):
		return 0
	def getGameTurn(self):
		return 301
	def getTurnYear(self, turn):
		return turn+1720
	def isGameMultiPlayer(self):
		return False
	def getMAX_CIV_PLAYERS(self):
		return 4
	def getPlayer(self, i):
		return Player(i)
	getTeam = getPlayer


class Flags:
	KB_A, KB_RETURN, KB_BACKSPACE, KB_DOWN, KB_UP, KB_TAB, KB_NUMPADENTER = range(7)
	KB_LSHIFT, KB_RSHIFT, KB_2, KB_SPACE, KB_R, KB_O, KB_U, KB_ESCAPE = range(10, 18)
	NOTIFY_CHARACTER, NOTIFY_CLICKED = 8, 9
	BUTTON_STYLE_STANDARD = WIDGET_GENERAL = POPUPSTATE_IMMEDIATE = 1
	PANEL_STYLE_MAIN = PANEL_STYLE_IN = GAME_FONT = 2


class Screen:
	def __init__(self, *args):
		self.active = False
		self.labels = {}
		self.destroyed = False
	def showScreen(self, *args):
		assert not self.destroyed
		self.active = True
	def hideScreen(self):
		assert not self.destroyed
		self.active = False
		self.destroyed = True
	def isActive(self):
		if self.destroyed:
			raise RuntimeError("native screen destroyed")
		return self.active
	def getXResolution(self):
		return 1024
	def getYResolution(self):
		return 768
	def setLabel(self, name, group, text, *args):
		self.labels[name] = text
	def setButtonGFC(self, name, text, *args):
		self.labels[name] = text
	def addMultilineText(self, name, text, *args):
		self.labels[name] = text
	def deleteWidget(self, name):
		self.labels.pop(name, None)
	def unused(self, *args):
		pass
	addPanel = setDimensions = showWindowBackground = unused
	addImmediateMessage = unused
	def determineWidth(self, text):
		return 12


class Input:
	def __init__(self, key, ctrl=False, down=True, shift=False):
		self.key, self.ctrl, self.down = key, ctrl, down
		self.shift = shift
	def getNotifyCode(self):
		if isinstance(self.key, str):
			return Flags.NOTIFY_CLICKED
		return Flags.NOTIFY_CHARACTER
	def getID(self):
		return int(self.down)
	def isCtrlKeyDown(self):
		return self.ctrl
	def isShiftKeyDown(self):
		return self.shift
	def isAltKeyDown(self):
		return False
	def getData(self):
		return self.key
	getFunctionName = getData


def verify(B):
	chat = B.Chat
	B.chatBegin()
	ui = chat._window
	assert chat.active() and not ui.history
	ui.handleInput(Input(Flags.KB_A))
	ui.handleInput(Input(Flags.KB_A, False, False))
	ui.handleInput(Input(Flags.KB_RETURN))
	ui.handleInput(Input(Flags.KB_A))
	assert ui.text == u"a\na"
	ui.handleInput(Input("CivaiNewLine"))
	ui.handleInput(Input(Flags.KB_TAB))
	ui.handleInput(Input(Flags.KB_NUMPADENTER))
	assert ui.text == u"a\na\n\n\n"
	ui.handleInput(Input(Flags.KB_RETURN, True))
	assert chat.active() and not B.Live.pending and ui.text == u"a\na\n\n\n"
	ui.handleInput(Input("CivaiClose"))
	B.chatBegin()
	ui = chat._window
	assert ui.text == u"a\na\n\n\n"
	for n in range(3):
		ui.handleInput(Input(Flags.KB_BACKSPACE))
	ui.handleInput(Input(Flags.KB_UP))
	ui.handleInput(Input(Flags.KB_BACKSPACE))
	assert ui.text == u"\na"
	ui.handleInput(Input("CivaiClose"))
	B.Live.compose(0, 1)
	ui = chat._window
	assert ui.text == u"" and ui.seat == 1
	longMessage = u"Offer peace.\n" + u"army " * 200 + u"End."
	ui.edit(longMessage)
	assert ui.offset > 0 and ui.text == longMessage
	assert "End." in ui.screen.labels["CivaiLine12"]
	ui.handleInput(Input("CivaiClose"))
	B.Live.compose(0, 1)
	ui = chat._window
	assert ui.text == longMessage
	ui.handleInput(Input("CivaiSend"))
	assert not chat.active()
	assert B.Live.pending[1]["message"] == longMessage
	assert B.Live.pending[1]["mode"] == "chat"
	assert chat.send(B, 0, 1, u"Do not replace", B.g_worldRevision, 301)
	assert B.Live.pending[1]["message"] == longMessage
	assert chat.send(B, 0, 2, u"z"*1201, B.g_worldRevision, 301)
	assert chat.send(B, 0, 2, u"stale", "old", 301)
	assert chat.send(B, 0, 2, u"stale", B.g_worldRevision, 300)
	assert chat.send(B, 0, None, u"@r ambiguous", B.g_worldRevision, 301)
	assert chat.send(B, 0, None, u"@alex unknown", B.g_worldRevision, 301)
	assert not chat.send(B, 0, None, u"@Ragnar Hello\nthere", B.g_worldRevision, 301)
	assert B.Live.pending[2]["message"] == u"Hello\nthere"
	assert len(B.Live.pending) == 2
	assert len(B.events) == 2 and B.events[0][0] == "message_from_player"
	B.Live.reset()
	for i in [1,2]:
		B.asSeatOf(i, B.writeChat, "player", "one broadcast", "all")
	B.asSeatOf(1, B.writeChat, "claude", "private <tag>", "private human reply")
	B.asSeatOf(1, B.writeChat, "claude", "old direct", "Human (China)")
	B.asSeatOf(1, B.writeChat, "claude", "other leader", "Ragnar (Russia)")
	B.asSeatOf(1, B.writeChat, "Ragnar (Russia)", "to another GPT", "you")
	B.asSeatOf(1, B.writeChat, "claude", "old public", "all")
	B.asSeatOf(1, B.writeChat, "claude", "not seen", "all", [])
	B.asSeatOf(1, B.writeChat, "claude", "visible", "all", [0])
	B.asSeatOf(3, B.writeChat, "claude", "unmet", "all", [0])
	path = os.path.join(B.seatDir(2), "chat.jsonl")
	f = open(path, "ab")
	try:
		for row in [{"turn":302,"from":"player","to":"you","text":"future"},
			{"turn":301,"from":"player","to":"you","text":"discarded"},
			{"from":"system", "rewind_to":301, "turn":301}]:
			f.write(B.toJson(row)+"\n")
	finally:
		f.close()
	rows = chat.messages(B, 0)
	assert sorted([row[5] for row in rows]) == sorted([longMessage, u"one broadcast", u"private (tag)", u"old direct", u"visible"])
	assert chat.messages(B, 1) == []
	assert chat.messages(B, 0, 2) == []
	for n in range(7):
		B.asSeatOf(2, B.writeChat, "claude", u"private %d" % n, "private human reply")
	chat.showHistory()
	ui = chat._window
	assert ui.history and chat.active()
	ui.handleInput(Input("CivaiOlder"))
	assert ui.offset == chat.PAGE
	ui.handleInput(Input("CivaiNewer"))
	assert ui.offset == 0
	# Research requires a separate warning and explicit confirmation.
	B.asSeatOf(2, B.writeChat, "Augustus (Rome)", "other leader", "you")
	B.asSeatOf(2, B.writeChat, "Augustus (Rome)", "old public", "all")
	B.asSeatOf(3, B.writeChat, "Augustus (Rome)", "old public", "all")
	B.asSeatOf(3, B.writeChat, "claude", "without receipt", "Ragnar (Russia)")
	chat.failed(B, 1, {"to":"Human (China)", "text":u"discarded failure"})
	chat.rewind(B, 301)
	chat.failed(B, 2, {"to":"Augustus (Rome)", "text":u"lost proposal", "extra":"private diagnostic"})
	assert "private diagnostic" not in open(os.path.join(B.OUT_DIR,"failed-say.jsonl"),"rb").read()
	paths = [os.path.join(B.seatDir(i), "chat.jsonl") for i in (1,2,3)]
	before = [open(path, "rb").read() for path in paths]
	assert chat.researchMessages(B, 1) == []
	ui.handleInput(Input("CivaiReveal"))
	assert ui.scope == "mail"
	ui.handleInput(Input("CivaiResearch"))
	assert ui.scope == "warning" and not ui.letters and "CivaiLetters" not in ui.screen.labels
	ui.handleInput(Input("CivaiReveal"))
	assert ui.scope == "research"
	titles = dict([(r[5], r[4]) for r in ui.letters])
	assert len(titles) == len(ui.letters)
	assert u"Private / delivered" in titles[u"other leader"]
	assert u"Broadcast / 2 GPT inboxes" in titles[u"old public"]
	assert u"Unconfirmed" in titles[u"without receipt"]
	assert u"Failed" in titles[u"lost proposal"]
	assert u"discarded failure" not in titles and u"old direct" not in titles
	assert u"private (tag)" not in titles and longMessage not in titles
	ui.handleInput(Input("CivaiFailures"))
	assert len(ui.letters) == 1 and ui.letters[0][5] == u"lost proposal"
	ui.handleInput(Input("CivaiHistory"))
	assert ui.scope == "mail"
	assert not [r for r in ui.letters if r[5] in (u"lost proposal",u"other leader",u"old public",u"without receipt")]
	assert before == [open(path, "rb").read() for path in paths] and not B.Live.pending
	ui.handleInput(Input("CivaiResearch"))
	ui.handleInput(Input("CivaiReveal"))
	ui.handleInput(Input("CivaiFailures"))
	stale = ui
	wrapper = ui.screen
	ui.handleInput(Input("CivaiClose"))
	assert wrapper.destroyed and ui.screen is None and not chat.active()
	screens = sys.modules["CvScreensInterface"]
	assert chat.SCREEN not in screens.HandleInputMap and chat.SCREEN not in screens.HandleCloseMap
	B.chatBegin()
	assert chat.active() and chat._window.screen is not wrapper
	stale.onClose()
	assert chat.active() and screens.HandleInputMap[chat.SCREEN] is chat._window
	# BtS may also close a window itself, without the Close button.
	ui = chat._window
	ui.screen.hideScreen()
	screens.HandleCloseMap[chat.SCREEN].onClose()
	assert not chat.active() and ui.screen is None
	chat.showHistory()
	ui = chat._window
	assert ui.scope == "mail" and not [r for r in ui.letters if r[5] == u"lost proposal"]
	ui.handleInput(Input("CivaiType"))
	assert ui.text == u"\na"
	# Native insertion uses independent edit groups. It must not implicitly
	# post a message, flatten empty lines, or retarget a private draft.
	class Insert:
		def getButtonClicked(self):
			return 0
		def getEditBoxString(self, index):
			return (u"First", u"", u"Third", u"", u"", u"")[index]
	ui.handleInput(Input("CivaiClose"))
	stamp = (0, 1, B.g_worldRevision, 301, True)
	B.chatApply(0, stamp, Insert())
	assert chat._window.text == u"First\n\nThird"
	assert chat._window.seat == 1 and not B.Live.pending
	chat._window.handleInput(Input("CivaiClose"))
	B.chatApply(0, (0, 1, B.g_worldRevision, 300, True), Insert())
	assert not chat.active()
	chat.reset()
	assert not chat.active() and not chat.drafts
	assert chat.wrap(u"abcdef\n\nab", 3, lambda c: 1) == [(0,3),(3,6),(7,7),(8,10)]


def verifyPicker(B):
	chat = B.Chat
	B.Live.reset()
	B.chatBegin()
	ui = chat._window
	body = u"Protect the port.\nWe can send oil."
	ui.edit(body)
	assert "CivaiPick" in ui.screen.labels
	ui.handleInput(Input("CivaiPick"))
	assert ui.scope == "pick" and sorted(ui.choices.values()) == [1, 2]
	# Alexander is alive but unmet. Do not expose him in the picker.
	assert u"Alexander" not in u" ".join(ui.screen.labels.values())
	name = [k for k, seat in ui.choices.items() if seat == 2][0]
	assert name in ui.screen.labels
	ui.handleInput(Input(name))
	assert ui.target == 2 and ui.text == body and not B.Live.pending
	ui.handleInput(Input("CivaiClose"))
	B.chatBegin()
	ui = chat._window
	assert ui.target == 2 and ui.text == body
	ui.handleInput(Input("CivaiPick"))
	ui.handleInput(Input("CivaiBack"))
	assert ui.target == 2 and ui.text == body
	ui.handleInput(Input("CivaiPick"))
	ui.handleInput(Input("CivaiAll"))
	assert ui.target is None and ui.text == body and not B.Live.pending
	ui.handleInput(Input("CivaiPick"))
	ui.handleInput(Input([k for k, seat in ui.choices.items() if seat == 2][0]))
	# Losing a selected seat while composing must never fall back to broadcast.
	agents = B.agentPlayers
	try:
		B.agentPlayers = lambda: [1, 3]
		ui.handleInput(Input("CivaiSend"))
		assert ui.text == body and chat.active() and not B.Live.pending
	finally:
		B.agentPlayers = agents
	ui.handleInput(Input("CivaiSend"))
	assert not chat.active() and B.Live.pending.keys() == [2]
	assert B.Live.pending[2]["message"] == body
	assert body in [r[5] for r in chat.messages(B, 0, 2)]
	assert body not in [r[5] for r in chat.messages(B, 0, 1)]
	B.Live.reset()
	assert chat.send(B, 0, None, u"\uff20unknown private", B.g_worldRevision, 301)
	assert not B.Live.pending
	# Some BtS builds send Shift as its own key. Others include a modifier flag.
	for held, letter, accept, seat in [(True, Flags.KB_O, Flags.KB_SPACE, 1),
			(False, Flags.KB_U, Flags.KB_RETURN, 2)]:
		B.chatBegin()
		ui = chat._window
		if held:
			ui.handleInput(Input(Flags.KB_LSHIFT))
		ui.handleInput(Input(Flags.KB_2, shift=not held))
		ui.handleInput(Input(Flags.KB_2, down=False))
		if held:
			ui.handleInput(Input(Flags.KB_LSHIFT, down=False))
		assert ui.scope == "pick" and not ui.text
		ui.handleInput(Input(Flags.KB_R))
		assert sorted(ui.choices.values()) == [1, 2]
		ui.handleInput(Input(letter))
		assert ui.choices.values() == [seat]
		ui.handleInput(Input(accept))
		assert ui.target == seat and not ui.text and not B.Live.pending
		ui.handleInput(Input(Flags.KB_A))
		assert ui.text == u"a"
		ui.handleInput(Input("CivaiSend"))
		assert B.Live.pending.keys() == [seat] and B.Live.pending[seat]["message"] == u"a"
		B.Live.reset()
	chat.reset()


def verifyHistory(B):
	import CivaiJournal
	import CivaiNotices
	chat = B.Chat
	stream, notices = CivaiJournal.stream, CivaiNotices.messages
	seen = []
	def events(bridge, human, category):
		assert bridge is B and human == 0
		seen.append(category)
		for n in range(chat.PAGE * 2):
			yield (301-n, u"09:30", 2, n, u"Orders", u"Hidden %s %d" % (category, n))
	try:
		CivaiJournal.stream = events
		CivaiNotices.messages = lambda b,h: [(301, u"09:29", 0, 1, u"Game", u"Granary built")]
		chat.showHistory()
		ui = chat._window
		assert ui.scope == "mail" and u"Granary built" in [r[5] for r in ui.letters]
		ui.handleInput(Input("CivaiNotices"))
		assert ui.scope == "notices" and u"Granary built" in ui.screen.labels["CivaiLetters"]
		ui.handleInput(Input("CivaiMail"))
		assert ui.scope == "chat" and u"Granary built" not in [r[5] for r in ui.letters]
		ui.handleInput(Input("CivaiCombined"))
		assert ui.scope == "mail" and u"Granary built" in [r[5] for r in ui.letters]
		ui.handleInput(Input("CivaiEvents"))
		ui.handleInput(Input("CivaiWar"))
		assert not seen
		ui.handleInput(Input("CivaiResearch"))
		assert ui.scope == "warning" and not seen
		ui.handleInput(Input("CivaiReveal"))
		ui.handleInput(Input("CivaiEvents"))
		assert ui.scope == "events" and seen[-1] == "all"
		assert u"Hidden all 0" in ui.screen.labels["CivaiLetters"]
		ui.handleInput(Input("CivaiOlder"))
		assert u"Hidden all %d" % chat.PAGE in ui.screen.labels["CivaiLetters"]
		ui.handleInput(Input("CivaiNewer"))
		assert u"Hidden all 0" in ui.screen.labels["CivaiLetters"]
		ui.handleInput(Input("CivaiWar"))
		assert ui.category == "war" and seen[-1] == "war"
		assert u"Hidden war 0" in ui.screen.labels["CivaiLetters"]
		ui.handleInput(Input("CivaiClose"))
		chat.showHistory()
		assert u"Hidden " not in chat._window.screen.labels["CivaiLetters"]
		assert not B.Live.pending
	finally:
		CivaiJournal.stream, CivaiNotices.messages = stream, notices
		chat.reset()


parent = os.path.realpath(tempfile.gettempdir())
home = os.path.realpath(tempfile.mkdtemp(prefix="civai-chat-", dir=parent))
saved = dict([(key, sys.modules.get(key)) for key in ("ClaudeBridge", "CvPythonExtensions", "CvScreensInterface")])
oldRoot = os.environ.get("CIVAI_BRIDGE_DIR")
sys.path.insert(0, os.environ["CIVAI_VERIFY_PLUGIN"])
try:
	os.environ["CIVAI_BRIDGE_DIR"] = home
	ext = types.ModuleType("CvPythonExtensions")
	ext.CyGlobalContext = Context
	ext.CyGInterfaceScreen = ext.CyInterface = Screen
	ext.ButtonStyles = ext.PanelStyles = ext.WidgetTypes = ext.FontTypes = Flags
	ext.InputTypes = ext.NotifyCode = ext.PopupStates = Flags
	sys.modules["CvPythonExtensions"] = ext
	ui = types.ModuleType("CvScreensInterface")
	ui.HandleInputMap, ui.HandleCloseMap = {}, {}
	sys.modules["CvScreensInterface"] = ui
	B = types.ModuleType("ClaudeBridge")
	sys.modules["ClaudeBridge"] = B
	B.__file__ = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "ClaudeBridge.py")
	execfile(B.__file__, B.__dict__)
	B.realName = lambda i: Player(i).getName()
	B.gameReady = B.seatsConfigured = lambda: True
	B.agentPlayers = lambda: [1,2,3]
	B.isAgent = lambda i: i in B.agentPlayers()
	B.events = []
	B.writeEvent = lambda k,d: B.events.append((k,d))
	B.Live.reset()
	verify(B)
	verifyPicker(B)
	verifyHistory(B)
	print "Python 2.4 verified editor, private recipients, drafts, notices, event pages, history privacy and delivery receipts."
finally:
	for key, value in saved.items():
		if value is None:
			sys.modules.pop(key, None)
		else:
			sys.modules[key] = value
	sys.path.pop(0)
	if oldRoot is None:
		del os.environ["CIVAI_BRIDGE_DIR"]
	else:
		os.environ["CIVAI_BRIDGE_DIR"] = oldRoot
	if os.path.dirname(home) == parent and os.path.basename(home).startswith("civai-chat-"):
		shutil.rmtree(home)

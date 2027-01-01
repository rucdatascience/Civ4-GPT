"""Exercise the actual correspondence screen and the bridge in the game's Python 2.4."""
import os
import re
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
	def __init__(self):
		self.clipboard = u""
		self.copyOK = True
		self.pasteStatus = u"ok"
		self.reads = self.writes = 0
		self.pointer = ()
	def civaiCopyText(self, text):
		self.writes += 1
		if self.copyOK:
			self.clipboard = text
		return self.copyOK
	def civaiPasteText(self):
		self.reads += 1
		return (self.pasteStatus, self.clipboard)
	def civaiChatPointer(self):
		return self.pointer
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
	KB_C, KB_V, KB_X, KB_LEFT, KB_RIGHT, KB_DELETE, KB_L = range(18, 25)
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
		return 10 * len(re.sub(ur"<[^>]*>", u"", text))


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


def verifyGroups(B):
	chat = B.Chat
	chat.reset()
	B.Live.reset()
	saved, agents = getattr(B,"Group",None), B.agentPlayers
	sent, calls = [], []
	class Group:
		participants = [2,1]
		leader = True
		LOG = "group-fixture.jsonl"
		def recipients(self, b, h, alliance):
			assert b is B and h == 0 and alliance == 4
			return self.participants
		def send(self, b, h, to, text, rev, turn, alliance, order):
			assert b is B and h == 0 and rev == B.g_worldRevision and turn == 301
			if order and not self.leader:
				raise ValueError("Leadership changed.")
			sent.append((to,text,alliance,order))
			return u""
		def openCouncil(self, b, h):
			assert b is B and h == 0 and not chat.active()
			calls.append("council")
		def history(self, b, h, seat, research=False, alliance=None, readers=None):
			calls.append((seat,research,alliance,readers))
			return [(301,u"12:00",1,1,u"Group",research and u"Other room" or u"My room")]
	def click(button):
		chat._window.handleInput(Input("Civai" + button))
	def choose(seat):
		win = chat._window
		win.handleInput(Input([k for k, i in win.choices.items() if seat == i][0]))
	try:
		B.Group = Group()
		begin = len(B.events)
		chat.composeGroup(0,None)
		assert chat._window.multi and chat._window.scope == "pick"
		click("Back")
		ui = chat._window
		assert "CivaiGroup" in ui.screen.labels and "CivaiAtAll" in ui.screen.labels
		ui.edit(u"@all Keep our peace.")
		click("Group")
		click("UseGroup")
		assert ui.scope == "pick" and not ui.chosen and sorted(ui.results) == [1,2]
		choose(1)
		assert ui.chosen == set([1])
		choose(1)
		assert not ui.chosen
		click("Known")
		assert ui.chosen == set([1,2])
		click("ClearGroup")
		choose(2)
		choose(1)
		click("UseGroup")
		assert ui.target == (1,2) and "Rome" in ui.screen.labels["CivaiHint"] and not sent
		click("Group")
		choose(1)
		click("Back")
		click("AtAll")
		assert ui.target == (1,2)
		click("Close")
		B.chatBegin()
		ui = chat._window
		assert ui.target == (1,2) and ui.text == u"@all Keep our peace."
		click("History")
		assert ui.scope == "thread" and calls[-1] == (None,False,None,[1,2])
		assert len(ui.letters) == 1 and ui.letters[0][5] == u"My room"
		click("Inbox")
		assert ui.scope == "mail"
		click("Thread")
		assert ui.scope == "thread"
		click("Type")
		B.agentPlayers = lambda:[2]
		click("Send")
		assert chat.active() and not sent
		B.agentPlayers = agents
		click("Send")
		assert ui.scope == "thread" and sent.pop() == ([1,2], u"Keep our peace.", None, False)
		n = len(calls)
		B.Group.serial = 1
		ui.update(0.2)
		ui.update(0.2)
		assert len(calls) == n + 1
		click("Type")
		assert not ui.text and ui.target == (1,2)
		click("Close")
		chat.reset()
		assert not chat.send(B,0,None,u"\uff20ALL hello",B.g_worldRevision,301)
		assert sent.pop() == (None,u"hello",None,False)
		assert not chat.send(B,0,None,u"\uff20\uff21\uff2c\uff2c hello",B.g_worldRevision,301)
		assert sent.pop() == (None,u"hello",None,False)
		for text in [u"@all", u"@allied hello", u"@all @Rome secret"]:
			assert chat.send(B,0,None,text,B.g_worldRevision,301)
		assert chat.send(B,0,1,u"@all private",B.g_worldRevision,301)
		assert not sent and not B.Live.pending
		B.chatBegin()
		ui = chat._window
		ui.handleInput(Input(Flags.KB_2,shift=True))
		for key in [Flags.KB_A,Flags.KB_L,Flags.KB_L,Flags.KB_SPACE]:
			ui.handleInput(Input(key))
		assert ui.target == "all" and ui.scope != "pick" and not sent
		ui.edit(u"World message")
		click("Send")
		assert sent.pop() == (None,u"World message",None,False)
		chat.composeGroup(0,None,False,[2,1])
		ui = chat._window
		assert ui.target == (1,2)
		click("Pick")
		click("AtAll")
		assert ui.target == (1,2) and ui.scope != "pick"
		click("Close")
		chat.composeGroup(0,4,True)
		ui = chat._window
		assert ui.limit == 800 and ui.order and ui.target == (1,2)
		assert "CivaiPick" not in ui.screen.labels and "CivaiAtAll" not in ui.screen.labels
		ui.handleInput(Input(Flags.KB_2,shift=True))
		ui.edit(u"All Hold the port")
		assert ui.text == u"@All Hold the port"
		click("History")
		assert calls[-1] == (None,False,4,None)
		click("Type")
		B.Group.participants = [1]
		click("Send")
		assert chat.active() and not sent
		B.Group.participants = [1,2]
		B.Group.leader = False
		click("Send")
		assert chat.active() and not sent and "Leadership changed" in ui.screen.labels["CivaiHint"]
		click("OpenAlliances")
		assert not chat.active() and calls[-1] == "council"
		chat.composeGroup(0,4)
		ui = chat._window
		assert not ui.order and not ui.text
		stamp = (0,None,B.g_worldRevision,301,True,ui.room)
		click("Close")
		class Insert:
			def getButtonClicked(self):
				return 0
			def getEditBoxString(self, index):
				return index == 0 and u"Can you help?" or u""
		chat.nativeApply(0,stamp,Insert())
		ui = chat._window
		assert ui.alliance == 4 and ui.text == u"Can you help?" and not ui.order
		click("Send")
		assert sent.pop() == (None,u"Can you help?",4,False)
		assert chat._window.scope == "thread"
		click("Close")
		B.Group.leader = True
		chat.composeGroup(0,4,True)
		assert chat._window.text == u"@All Hold the port"
		click("Send")
		assert sent.pop() == (None,u"Hold the port",4,True)
		for i in (1,2):
			log = open(os.path.join(B.seatDir(i),"chat.jsonl"),"ab")
			try:
				log.write(B.toJson({"turn":301,"group":True,"from":"claude","to":"all",
					"shown_to":[0],"text":"Duplicate receipt"})+"\n")
			finally:
				log.close()
		mine = [row[5] for row in chat.messages(B,0,1)]
		assert calls[-1] == (1,False,None,None)
		research = [row[5] for row in chat.researchMessages(B,0)]
		assert mine.count(u"My room") == 1 and u"Other room" not in mine
		assert research.count(u"Other room") == 1 and u"Duplicate receipt" not in (mine + research)
		log = open(os.path.join(B.OUT_DIR,B.Group.LOG),"ab")
		try:
			for age,group,extra in [(1,[0,1,2],{}),(2,[0,1,2],{}),(3,[0,1,2],{"broadcast":True}),
					(4,[1,2,3],{}),(5,[0,1,3],{}),(6,[0,1,2],{"alliance":4})]:
				data = {"turn":290+age,"from":1,"group":group,"text":u"Membership"}
				data.update(extra)
				log.write(B.toJson(data)+"\n")
		finally:
			log.close()
		assert chat.recentGroups(B,0) == [(292,(1,2))]
		B.agentPlayers = lambda:[1]
		assert not chat.recentGroups(B,0)
		assert not B.Live.pending and not sent and len(B.events) == begin
	finally:
		if saved is None:
			del B.Group
		else:
			B.Group = saved
		B.agentPlayers = agents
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


def verifyClipboard(B):
	"""Use only a mock clipboard. No OS interaction or real game messages."""
	chat, g = B.Chat, B.gc.getGame()
	chat.reset()
	B.Live.reset()
	before = len(B.events)
	B.chatBegin()
	ui = chat._window
	def click(action):
		ui.handleInput(Input("Civai" + action))
	def ctrl(key):
		ui.handleInput(Input(key, ctrl=True))
		ui.handleInput(Input(key, ctrl=True, down=False))
	def point(x, row, down):
		# Pointer reports unscaled client coordinates, not local panel offsets.
		g.pointer = ((1024-chat.WIDTH)//2+36+x, (768-chat.HEIGHT)//2+100+23*row+8,
			1024, 768, down, False)
		ui.update(0.04)
	def selection():
		return ui.text[min(ui.cursor,ui.anchor):max(ui.cursor,ui.anchor)]
	for action in ("SelectAll", "Copy", "Paste", "Cut"):
		assert "Civai" + action in ui.screen.labels
	# Selecting text alone must neither read nor write the clipboard.
	ui.edit(u"abcdef\nghij")
	point(11, 0, False)
	point(11, 0, True)
	point(42, 0, True)
	point(42, 0, False)
	assert selection() == u"bcd", (ui.anchor, ui.cursor)
	assert g.reads == g.writes == 0
	click("Copy")
	assert g.clipboard == u"bcd" and g.writes == 1
	# A press and release within one frame must still select the full drag.
	point(11, 0, False)
	start = g.pointer[:2] + (False,)
	point(21, 1, False)
	g.pointer += (start,)
	ui.update(0.04)
	assert selection() == u"bcdef\ngh"
	g.pointer = g.pointer[:6]
	ui.update(0.04)
	assert selection() == u"bcdef\ngh"
	# Reverse selection spans a hard newline. Replacing it preserves both ends.
	point(21, 1, True)
	point(32, 0, True)
	point(32, 0, False)
	assert selection() == u"def\ngh"
	click("Copy")
	assert g.clipboard == u"def\ngh"
	g.clipboard = u"\u97f3\r\n\r\nZ"
	click("Paste")
	assert ui.text == u"abc\u97f3\n\nZij" and ui.anchor == ui.cursor == 7
	assert g.reads == 1
	click("SelectAll")
	assert selection() == ui.text
	g.copyOK = False
	click("Cut")
	assert ui.text == u"abc\u97f3\n\nZij" and selection() == ui.text
	g.copyOK = True
	click("Cut")
	assert g.clipboard == u"abc\u97f3\n\nZij" and not ui.text
	# The shortcuts must execute once per press, even when BtS also sends key-up.
	g.clipboard = u"west"
	ctrl(Flags.KB_V)
	assert g.reads == 2 and ui.text == u"west"
	ui.handleInput(Input(Flags.KB_LEFT, shift=True))
	ui.handleInput(Input(Flags.KB_LEFT, shift=True))
	assert selection() == u"st"
	ui.handleInput(Input(Flags.KB_RIGHT, shift=True))
	assert selection() == u"t"
	ctrl(Flags.KB_C)
	assert g.clipboard == u"t"
	ctrl(Flags.KB_X)
	assert ui.text == u"wes" and ui.cursor == ui.anchor == 3
	ctrl(Flags.KB_A)
	ui.handleInput(Input(Flags.KB_A))
	assert ui.text == u"a"
	ctrl(Flags.KB_A)
	for status in (u"empty", u"busy", u"error", u"long"):
		g.pasteStatus = status
		g.clipboard = u""
		click("Paste")
		assert ui.text == selection() == u"a"
	g.pasteStatus = u"ok"
	# Count hard line endings once. Soft wraps never enter copied text.
	n = B.Live.CHAT_LIMIT
	g.clipboard = u"q"*n + u"!"
	click("Paste")
	assert selection() == ui.text == u"a"
	g.clipboard = u"m"*(n-2) + u"\r\nZ"
	click("Paste")
	assert ui.text == u"m"*(n-2) + u"\nZ" and ui.offset > 0
	ctrl(Flags.KB_A)
	ctrl(Flags.KB_C)
	assert g.clipboard == ui.text
	# Pasting into a private draft cannot silently pick a different leader or send.
	click("Pick")
	ui.handleInput(Input([k for k, i in ui.choices.items() if i == 2][0]))
	click("SelectAll")
	g.clipboard = u"@Rome Do not forward."
	click("Paste")
	assert ui.target == 2 and ui.text == g.clipboard and not B.Live.pending
	click("Send")
	assert chat.active() and ui.target == 2 and not B.Live.pending
	# Only visible rows may be copied. Paging updates which record each button uses.
	reads = g.reads
	click("History")
	click("Mail")
	assert ui.history and len(ui.letters) > chat.PAGE
	for i, suffix in enumerate("ABCDE"):
		assert "CivaiCopyRow" + suffix in ui.screen.labels
		click("CopyRow" + suffix)
		assert g.clipboard == ui.letters[i][5]
	click("Older")
	click("CopyRowA")
	assert g.clipboard == ui.letters[chat.PAGE][5]
	click("Research")
	writes = g.writes
	click("CopyRowA")
	ctrl(Flags.KB_V)
	assert g.reads == reads and g.writes == writes
	assert len(B.events) == before and not B.Live.pending
	chat.reset()


def verifyPilot(B):
	class Pilot:
		ORDER_LIMIT = 1500
		driving, rev, text, reject = False, 0, u"Protect our coast.", False
		def enabled(self, b):
			return self.driving
		def owns(self, b, seat):
			return self.driving and seat == 0
		def include(self, b, others):
			if self.driving:
				return others + [0]
			return others
		def workDir(self, b, seat, path):
			return path
		def toggle(self, b, h):
			assert b is B and h == 0
			self.driving = not self.driving
			self.rev += 1
		def revision(self, b):
			return self.rev
		def orders(self, b):
			return self.text
		def direct(self, b, h, text):
			assert b is B and h == 0 and self.driving
			if self.reject:
				raise ValueError("Test rejected.")
			self.text, self.rev = text, self.rev + 1
			sent.append(text)

	chat, g = B.Chat, B.gc.getGame()
	pilot, sent = Pilot(), []
	before, saved = len(B.events), getattr(B, "Pilot", None)
	native, turn, screen = chat.native, g.getGameTurn, B.CyGInterfaceScreen
	fallback, notices, notice, log = [], [], B.Live.notice, B.log
	chat.reset()
	B.Live.reset()
	try:
		B.Pilot = pilot
		chat.native = lambda *args:fallback.append(args)
		chat.showOrders(0)
		assert not chat.active()
		pilot.toggle(B, 0)
		B.chatBegin()
		chat._window.edit(u"Public draft")
		chat._window.close()
		chat.showOrders(0)
		ui = chat._window
		assert ui.text == pilot.text and ui.scope == "pilot"
		assert "CivaiPick" not in ui.screen.labels and "CivaiSend" not in ui.screen.labels
		assert "CivaiApplyOrders" in ui.screen.labels and "CivaiReclaim" in ui.screen.labels
		ui.handleInput(Input("CivaiNewLine"))
		ui.handleInput(Input(Flags.KB_2, shift=True))
		g.clipboard = u"Rome keep the peace.\r\n\u5148\u53d1\u5c55\u79d1\u6280"
		ui.handleInput(Input("CivaiPaste"))
		text = pilot.text + u"\n@" + g.clipboard.replace(u"\r\n",u"\n")
		assert ui.text == text and u"Draft" in ui.screen.labels["CivaiStatus"]
		for key in ("CivaiNative", "CivaiSend", "CivaiHistory", "CivaiType", "CivaiPick", "CivaiAll"):
			ui.handleInput(Input(key))
		assert chat.active() and ui.scope == "pilot" and not sent and not fallback and not B.Live.pending
		ui.handleInput(Input(Flags.KB_ESCAPE))
		assert not chat.active()
		B.chatBegin()
		assert chat._window.text == u"Public draft"
		chat._window.handleInput(Input("CivaiApplyOrders"))
		chat._window.close()
		chat.showOrders(0)
		ui = chat._window
		assert ui.text == text and not sent
		pilot.reject = True
		ui.handleInput(Input("CivaiApplyOrders"))
		assert chat.active() and "Test rejected" in ui.screen.labels["CivaiHint"] and not sent
		pilot.reject = False
		g.getGameTurn = lambda:302
		ui.handleInput(Input("CivaiApplyOrders"))
		ui.handleInput(Input("CivaiApplyOrders"))
		assert not chat.active() and sent == [text] and pilot.driving
		chat.showOrders(0)
		ui = chat._window
		assert ui.text == text and u"Current" in ui.screen.labels["CivaiStatus"]
		ui.handleInput(Input("CivaiClearOrders"))
		assert not ui.text and pilot.text == text
		ui.edit(u"x"*1500)
		ui.edit(u"!")
		assert len(ui.text) == 1500
		ui.handleInput(Input("CivaiRevertOrders"))
		assert ui.text == text
		ui.handleInput(Input("CivaiClearOrders"))
		ui.handleInput(Input("CivaiApplyOrders"))
		assert sent == [text, u""] and not chat.active()
		chat.showOrders(0)
		ui = chat._window
		ui.edit(u"Outdated draft")
		pilot.toggle(B, 0)
		pilot.toggle(B, 0)
		ui.handleInput(Input("CivaiApplyOrders"))
		assert not chat.active() and sent == [text, u""]
		chat.showOrders(0)
		assert chat._window.text == u""
		chat._window.handleInput(Input("CivaiReclaim"))
		assert not chat.active() and not pilot.driving
		pilot.toggle(B, 0)
		chat.showOrders(0)
		pilot.toggle(B, 0)
		chat._window.update(0.01)
		assert not chat.active()
		# A screen error must not launch the public chat fallback.
		pilot.toggle(B, 0)
		B.CyGInterfaceScreen = lambda *args:None
		B.Live.notice = B.log = notices.append
		chat.showOrders(0)
		assert notices and not chat.active() and not fallback
		assert not B.Live.pending and len(B.events) == before
		# Label the human's delegated messages separately in History.
		old = B.actAs(0)
		try:
			B.writeChat("claude",u"Hold the pass.",u"Augustus (Rome)",[0])
			B.writeChat("claude",u"Visible announcement",u"all",[0])
			B.writeChat("claude",u"Unseen",u"Ragnar (Russia)",[])
			B.writeChat("player",u"Public draft",u"all",[0])
		finally:
			B.actAs(old)
		rows = [r[5] for r in chat.messages(B,0) if r[4].startswith(u"GPT Pilot to ")]
		assert sorted(rows) == [u"Hold the pass.",u"Visible announcement"]
		assert u"Hold the pass." in [r[5] for r in chat.messages(B,0,1)]
		assert u"Hold the pass." not in [r[5] for r in chat.messages(B,0,2)]
	finally:
		B.Pilot, chat.native, g.getGameTurn, B.CyGInterfaceScreen = saved, native, turn, screen
		B.Live.notice, B.log = notice, log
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
	verifyClipboard(B)
	verifyPilot(B)
	verifyGroups(B)
	print "Python 2.4 verified editor, clipboard, private recipients, @all, multi-select, alliance orders, drafts, history, pilot and delivery."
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

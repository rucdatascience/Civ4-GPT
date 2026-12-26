"""Human GPT correspondence. Stock Beyond the Sword screens, Python 2.4."""
import os
import sys
import time

SCREEN = 5926
WIDTH, HEIGHT = 844, 516
VISIBLE, PAGE = 13, 5
NATIVE_ROWS = 6
drafts = {}
_window = None


def bridge():
	return sys.modules["ClaudeBridge"]


def active():
	# BtS destroys the native screen on hide. Even isActive() on that wrapper
	# can raise a C++ exception. Both explicit and engine closes clear _window.
	return _window is not None


def reset():
	drafts.clear()
	if active():
		_window.close()


def playable(B, human):
	if not B.gameReady():
		return False
	g = B.gc.getGame()
	return (not g.isGameMultiPlayer() and human == g.getActivePlayer() and
		0 <= human < B.gc.getMAX_CIV_PLAYERS() and human in B.humanPlayers())


def addressee(B, human, word):
	# Never turn an ambiguous @name into a broadcast or guess between leaders.
	word = word.lower().strip(u",:.!?")
	if not word or not playable(B, human):
		return None
	exact, prefix = set(), set()
	for i in B.agentPlayers():
		if not B.Live.valid(B, human, i):
			continue
		p = B.gc.getPlayer(i)
		names = [B.realName(i), p.getName(), p.getCivilizationShortDescription(0), p.getCivilizationAdjective(0)]
		for name in names:
			for token in name.lower().replace(u"(", u" ").replace(u")", u" ").split():
				if token == word:
					exact.add(i)
				elif token.startswith(word):
					prefix.add(i)
	found = exact or prefix
	if len(found) == 1:
		return list(found)[0]
	return None


def send(B, human, seat, text, revision, turn):
	"""Return an actionable error to the editor. Empty string means sent."""
	if not playable(B, human) or revision != B.g_worldRevision or turn != B.gc.getGame().getGameTurn():
		return u"The game has changed. Reopen Chat before sending."
	if len(text) > B.Live.CHAT_LIMIT:
		return u"Message too long. Shorten the draft before sending."
	text = B.Live.clean(text, True)
	if not text:
		return u"Write a message first."
	if seat is not None:
		if not B.Live.valid(B, human, seat):
			return u"That leader is no longer available."
		if B.Live.current(B, B.Live.pending.get(seat)):
			return u"Waiting for this leader's previous response. Your draft is saved."
		B.asSeatOf(seat, B.writeChat, "player", text, "you")
		B.asSeatOf(seat, B.writeEvent, "message_from_player", {"text":text, "via":"private", "private":True})
		B.Live.add(human, seat, "chat", [], [], text)
		B.Live.notice(u"Private message sent to %s." % B.realName(seat))
	else:
		targets = B.agentPlayers()
		if text.startswith(u"@"):
			parts = text[1:].split(None, 1)
			if len(parts) < 2 or addressee(B, human, parts[0]) is None:
				return u"Unknown or ambiguous @name. Use a civilization name followed by your message."
			targets = [addressee(B, human, parts[0])]
		if not text.startswith(u"!") and not (text.startswith(u"@") and parts[1].startswith(u"!")):
			if not [i for i in targets if B.Live.valid(B, human, i)]:
				return u"You have not met any active GPT leaders yet."
			if [i for i in targets if B.Live.current(B, B.Live.pending.get(i))]:
				return u"Waiting for an earlier reply. Your draft is saved."
		B.forEachSeat(B.receiveHumanChat, human, text, "popup")
		if not text.startswith(u"!"):
			B.Live.notice(u"Message sent.")
	return u""


def plain(text):
	# Never render chat or imported player names as interface markup.
	return (u"%s" % text).replace(u"<", u"(").replace(u">", u")")


def _failureRecord(B, row):
	# Independent of the agent inboxes. Never embed failed orders in a model's context.
	f = open(os.path.join(B.OUT_DIR, "failed-say.jsonl"), "ab")
	try:
		f.write(B.toJson(row) + "\n")
	finally:
		f.close()


def failed(B, seat, args):
	"""Only the failed game's message belongs here, never the exception or request body."""
	try:
		if not (0 <= seat < B.gc.getMAX_CIV_PLAYERS()) or B.gc.getPlayer(seat).isHuman():
			return
		target = args.get("to")
		if not isinstance(target, (int, long, basestring)):
			target = u"all"
		if isinstance(args.get("text"), basestring) and args["text"].strip():
			_failureRecord(B, {"turn":B.gc.getGame().getGameTurn(), "time":time.strftime("%H:%M:%S"),
				"from":seat, "to":target, "text":args["text"], "status":"failed"})
	except Exception:
		B.log("Failed message unavailable in local research history.")


def rewind(B, now):
	try:
		if os.path.isfile(os.path.join(B.OUT_DIR, "failed-say.jsonl")):
			_failureRecord(B, {"from":"system", "turn":now, "rewind_to":now})
	except Exception:
		B.log("Could not mark the rewind in local research history.")


def _recorded(B, path, turn):
	if not os.path.isfile(path):
		return []
	rows = []
	f = open(path, "rb")
	try:
		for seq, line in enumerate(f):
			try:
				d = B.fromJson(line)
			except Exception:
				continue
			if not isinstance(d, dict) or not isinstance(d.get("turn"), (int, long)):
				continue
			t = d["turn"]
			if d.get("from") == "system" and d.get("rewind_to") == t:
				rows = [(n, old) for n, old in rows if old["turn"] < t]
			elif t <= turn and isinstance(d.get("text"), basestring) and d["text"].strip():
				rows.append((seq, d))
	finally:
		f.close()
	return rows


def researchMessages(B, human):
	"""Read the sender once. Receipt copies establish delivery, never comprehension."""
	if not playable(B, human) or not B.seatsConfigured():
		return []
	turn = B.gc.getGame().getGameTurn()
	names, civs, private, shared = {}, {}, {}, {}
	for i in range(B.gc.getMAX_CIV_PLAYERS()):
		p = B.gc.getPlayer(i)
		if not p.isEverAlive():
			continue
		civs[i] = p.getCivilizationShortDescription(0)
		names[i] = u"%s (%s)" % (B.realName(i), civs[i])
	toHuman = names[human]
	sends, out, misses = [], [], {}
	for n, d in _recorded(B, os.path.join(B.OUT_DIR, "failed-say.jsonl"), turn):
		i, target = d.get("from"), d.get("to", "all")
		if d.get("status") != "failed" or not isinstance(i, (int,long)) or i == human or i not in names:
			continue
		if isinstance(target, (int,long)):
			target = names.get(target, u"Seat %d" % target)
		elif not isinstance(target, basestring):
			continue
		key = (d["turn"], i, target, d["text"])
		misses[key] = misses.get(key, 0)+1
		title = u"[Failed] %s to %s" % (civs[i], target)
		out.append((d["turn"], plain(d.get("time", "")), i, n, plain(title), plain(d["text"])))
	for i in names:
		if i == human:
			continue
		path = os.path.join(B.seatDir(i), "chat.jsonl")
		for n, d in _recorded(B, path, turn):
			src, dst = d.get("from"), d.get("to")
			if not isinstance(src, basestring) or not isinstance(dst, basestring):
				continue
			t, text = d["turn"], d["text"]
			if src == "claude":
				if dst not in ("private human reply", toHuman):
					sends.append((t, plain(d.get("time", "")), i, n, dst, text))
			elif src != "player" and dst in ("you", "all"):
				if dst == "you":
					key = (t, src, names[i], text)
					private[key] = private.get(key, 0)+1
				else:
					copies = shared.setdefault((t, src, text), {})
					copies[i] = copies.get(i, 0)+1
	for t, stamp, i, n, dst, text in sends:
		status = u"Unconfirmed"
		if dst == "all":
			copies = shared.get((t, names[i], text), {})
			readers = [r for r in copies if copies[r] > 0]
			if readers:
				status = u"Broadcast / %d GPT inboxes" % len(readers)
				for r in readers:
					copies[r] -= 1
		else:
			key = (t, names[i], dst, text)
			if private.get(key, 0):
				private[key] -= 1
				status = u"Private / delivered"
		# A failed broadcast may leave a sender row even when no one could hear it.
		key = (t, i, dst, text)
		if status == u"Unconfirmed" and misses.get(key, 0):
			misses[key] -= 1
			continue
		title = u"[%s] %s to %s" % (status, civs[i], dst)
		out.append((t, stamp, i, n, plain(title), plain(text)))
	out.sort(reverse=True)
	return out


def messages(B, human, seat=None):
	"""Filter each observer file before merging. Old public lines lack delivery evidence."""
	if not playable(B, human):
		return []
	me = B.gc.getPlayer(human)
	team = B.gc.getTeam(me.getTeam())
	turn = B.gc.getGame().getGameTurn()
	legacyTarget = u"%s (%s)" % (B.realName(human), me.getCivilizationShortDescription(0))
	taken = {}
	for i in range(B.gc.getMAX_CIV_PLAYERS()):
		p = B.gc.getPlayer(i)
		if p.isEverAlive():
			name = u"%s (%s)" % (B.realName(i), p.getCivilizationShortDescription(0))
			taken[name] = taken.get(name, 0) + 1
	out, seen = [], set()
	for i in range(B.gc.getMAX_CIV_PLAYERS()):
		if i == human or seat is not None and i != seat:
			continue
		p = B.gc.getPlayer(i)
		if not p.isEverAlive() or p.isHuman() or not team.isHasMet(p.getTeam()):
			continue
		path = os.path.join(B.seatDir(i), "chat.jsonl")
		name = plain(p.getCivilizationShortDescription(0))
		for seq, d in _recorded(B, path, turn):
			t = d["turn"]
			who, target = d.get("from"), d.get("to")
			if who == "player" and target in ("you", "all"):
				title = u"You to " + (target == "all" and u"all" or name)
			elif who == "claude":
				if "shown_to" in d:
					if not isinstance(d["shown_to"], list) or human not in d["shown_to"]:
						continue
				elif target != "private human reply" and not (target == legacyTarget and taken[legacyTarget] == 1):
					continue
				title = name + (target == "all" and u" to all" or u" to you")
			else:
				continue
			entry = (t, plain(d.get("time", "")), i, seq, title, plain(d["text"]))
			if entry[4] == u"You to all":
				key = (entry[0], entry[1], entry[5])
				if key in seen:
					continue
				seen.add(key)
			out.append(entry)
	out.sort(reverse=True)
	return out


def wrap(text, width, measure):
	"""Logical offsets survive soft wrapping. Only typed line breaks enter the prompt."""
	rows = []
	start, size, space = 0, 0, -1
	at = 0
	while at < len(text):
		ch = text[at]
		if ch == u"\n":
			rows.append((start, at))
			at += 1
			start, size, space = at, 0, -1
			continue
		size += measure(ch)
		if size > width and at > start:
			if space >= start:
				at = space + 1
			rows.append((start, at))
			start, size, space = at, 0, -1
			continue
		if ch == u" ":
			space = at
		at += 1
	rows.append((start, at))
	return rows


def keymap(types):
	result = {}
	def put(code, normal, shifted):
		key = getattr(types, "KB_" + code, None)
		if key is not None:
			result[int(key)] = (normal, shifted)
	for c in u"ABCDEFGHIJKLMNOPQRSTUVWXYZ":
		put(str(c), c.lower(), c)
	for digit, upper in zip(u"0123456789", u")!@#$%^&*("):
		put(str(digit), digit, upper)
		put("NUMPAD" + str(digit), digit, digit)
	for key in "ESCAPE BACKSPACE RETURN NUMPADENTER TAB DELETE HOME END UP DOWN LEFT RIGHT PGUP PGDN".split():
		put(key, key, key)
	for key, chars in [("SPACE",u"  "),("MINUS",u"-_"),("EQUALS",u"=+"),("LBRACKET",u"[{"),
		("RBRACKET",u"]}"),("SEMICOLON",u";:"),("APOSTROPHE",u"'\""),("BACKSLASH",u"\\|"),
		("COMMA",u",("),("PERIOD",u".)"),("SLASH",u"/?"),("AT",u"@@"),("NUMPADPERIOD",u".."),
		("NUMPADMINUS",u"--"),("NUMPADPLUS",u"++"),("NUMPADSLASH",u"//"),("NUMPADSTAR",u"**")]:
		put(key, chars[0], chars[1])
	return result


class Window:
	def __init__(self, B, human, seat, history):
		self.B, self.human, self.seat = B, human, seat
		self.rev, self.turn = B.g_worldRevision, B.gc.getGame().getGameTurn()
		self.key = (self.rev, human, seat)
		self.text, self.cursor = drafts.get(self.key, (u"", 0))
		self.offset = 0
		self.widths = {}
		self.keys = keymap(B.InputTypes)
		self.history = history
		self.screen = B.CyGInterfaceScreen("CivaiChatScreen", SCREEN)

	def show(self):
		import CvScreensInterface
		CvScreensInterface.HandleInputMap[SCREEN] = self
		CvScreensInterface.HandleCloseMap[SCREEN] = self
		s = self.screen
		s.showScreen(self.B.PopupStates.POPUPSTATE_IMMEDIATE, False)
		# Own dismissal while typing. Some BtS screens also use Return to
		# resume the game, so text entry never depends on that key.
		if hasattr(s, "setCloseOnEscape"):
			s.setCloseOnEscape(False)
		if hasattr(s, "setCloseOnEnter"):
			s.setCloseOnEnter(False)
		s.showWindowBackground(False)
		s.setDimensions((s.getXResolution()-WIDTH)//2, (s.getYResolution()-HEIGHT)//2, WIDTH, HEIGHT)
		s.addPanel("CivaiBox", "", "", True, False, 0, 0, WIDTH, HEIGHT, self.B.PanelStyles.PANEL_STYLE_MAIN)
		s.addPanel("CivaiPaper", "", "", True, False, 22, 85, WIDTH-44, 322, self.B.PanelStyles.PANEL_STYLE_IN)
		self.button("CivaiClose", u"Close", 695, 120)
		self.mode(self.history)

	def button(self, name, title, x, w):
		B = self.B
		self.screen.setButtonGFC(name, title, "", x, 453, w, 37, B.WidgetTypes.WIDGET_GENERAL, -1, -1,
			B.ButtonStyles.BUTTON_STYLE_STANDARD)

	def label(self, name, text, y, size=3):
		B = self.B
		self.screen.setLabel(name, "Background", u"<font=%d>%s</font>" % (size, text), 1, 36, y, -0.1,
			B.FontTypes.GAME_FONT, B.WidgetTypes.WIDGET_GENERAL, -1, -1)

	def mode(self, history, scope="mail"):
		self.history, self.scope = history, scope
		self.letters = []
		s = self.screen
		for item in ("History", "Type", "Native", "NewLine", "Send", "Older", "Newer", "Letters",
				"Research", "Reveal", "Failures"):
			s.deleteWidget("Civai" + item)
		for row in range(VISIBLE):
			s.deleteWidget("CivaiLine%d" % row)
		if history and scope == "warning":
			self.button("CivaiHistory", u"My mail", 29, 145)
			self.button("CivaiReveal", u"Reveal", 503, 145)
			self.label("CivaiCaption", u"Research view    /    Spoilers", 18, 4)
			self.label("CivaiHint", u"Single player only", 54, 2)
			self.label("CivaiLine0", u"This reveals private messages between GPT leaders, including", 135)
			self.label("CivaiLine1", u"unmet rivals, secret alliances and plans that could affect your game.", 165)
			self.label("CivaiLine2", u"Failed sends may contain proposals no one else received.", 220)
			self.label("CivaiLine3", u"Viewing this record sends no messages and changes no agreements.", 250)
			self.label("CivaiStatus", u"Choose Reveal to continue, or My mail to return.", 415, 2)
			return
		if history:
			self.button("CivaiNewer", u"Newer", 344, 145)
			self.button("CivaiOlder", u"Older", 503, 145)
			if scope in ("research", "failures"):
				self.button("CivaiHistory", u"My mail", 29, 145)
				self.button("CivaiFailures", scope == "research" and u"Failed only" or u"All GPT", 190, 140)
				self.label("CivaiCaption", u"Research    /    GPT diplomacy", 18, 4)
				self.label("CivaiHint", u"Delivered means a copy reached a GPT inbox. A leader may still be deciding.", 54, 2)
				self.letters = researchMessages(self.B, self.human)
				if scope == "failures":
					self.letters = [r for r in self.letters if r[4].startswith(u"[Failed]")]
			else:
				self.button("CivaiType", u"Write", 29, 145)
				self.button("CivaiResearch", u"Research", 190, 140)
				self.label("CivaiCaption", u"GPT correspondence", 18, 4)
				self.label("CivaiHint", u"Newest first    |    Page Up / Down to browse    |    Scroll to read longer letters", 54, 2)
				self.letters = messages(self.B, self.human, self.seat)
			self.page(0)
		else:
			self.button("CivaiHistory", u"History", 29, 145)
			self.button("CivaiNative", u"Insert text", 190, 140)
			self.button("CivaiNewLine", u"New line", 344, 145)
			self.button("CivaiSend", u"Send", 503, 145)
			title = u"All known GPT leaders    /    @Leader for private messages"
			if self.seat is not None:
				title = u"Private talks with %s" % plain(self.B.realName(self.seat))
			self.label("CivaiCaption", title, 18, 3)
			self.label("CivaiHint", u"New line or Tab to break a line    |    Arrows to edit    |    Click Send    |    Close keeps a draft", 54, 2)
			self.paint()

	def page(self, offset):
		self.offset = max(0, min(offset, ((len(self.letters)-1)//PAGE)*PAGE))
		rows = self.letters[self.offset:self.offset+PAGE]
		body = u"\n\n".join([u"<font=3><color=255,210,128,255>T%d   %s    %s</color></font>\n<font=3>%s</font>" %
			(t, stamp, title, text) for t, stamp, i, seq, title, text in rows])
		if not body:
			body = u"No messages recorded in this view."
		self.screen.deleteWidget("CivaiLetters")
		self.screen.addMultilineText("CivaiLetters", body, 37, 98, WIDTH-74, 289, self.B.WidgetTypes.WIDGET_GENERAL, -1, -1, 1)
		self.label("CivaiStatus", u"Page %d / %d    |    %d messages" %
			(self.offset//PAGE+1, max(1, (len(self.letters)+PAGE-1)//PAGE), len(self.letters)), 415, 2)

	def measure(self, ch):
		if not self.widths.has_key(ch):
			w = self.B.CyInterface().determineWidth(u"<font=3>%s</font>" % ch)
			self.widths[ch] = max(5, w + 1)
		return self.widths[ch]

	def paint(self, error=u""):
		self.rows = wrap(self.text, WIDTH-104, self.measure)
		self.row = len([a for a,b in self.rows if a <= self.cursor])-1
		self.offset = max(0, min(self.row, max(self.offset, self.row-VISIBLE+1), len(self.rows)-VISIBLE))
		for n in range(VISIBLE):
			row = n + self.offset
			line = u""
			if row < len(self.rows):
				a, b = self.rows[row]
				line = self.text[a:b]
				if row == self.row:
					line = self.text[a:self.cursor] + u"<color=255,210,100,255>|</color>" + self.text[self.cursor:b]
			self.label("CivaiLine%d" % n, line, 100 + n*23)
		self.label("CivaiStatus", error or u"%d / %d characters    |    Line %d / %d" %
			(len(self.text), self.B.Live.CHAT_LIMIT, self.row+1, len(self.rows)), 415, 2)

	def edit(self, key):
		a, b = self.rows[self.row]
		n = self.cursor
		if key == "BACKSPACE":
			if n > 0:
				self.text = self.text[:n-1] + self.text[n:]
				n -= 1
		elif key == "DELETE":
			self.text = self.text[:n] + self.text[n+1:]
		elif key in ("LEFT", "RIGHT"):
			n = max(0, min(len(self.text), n + (key == "LEFT" and -1 or 1)))
		elif key in ("HOME", "END", "UP", "DOWN", "PGUP", "PGDN"):
			jump = {"HOME":0, "END":0, "UP":-1, "DOWN":1, "PGUP":-VISIBLE, "PGDN":VISIBLE}[key]
			row = max(0, min(len(self.rows)-1, self.row+jump))
			left, right = self.rows[row]
			if row+1 < len(self.rows) and right == self.rows[row+1][0]:
				right -= 1
			if key == "HOME":
				n = left
			elif key == "END":
				n = right
			else:
				n = min(right, left+n-a)
		else:
			if key in ("RETURN", "NUMPADENTER", "TAB"):
				key = u"\n"
			if len(self.text) + len(key) > self.B.Live.CHAT_LIMIT:
				self.paint(u"Message limit reached. Edit the current draft or send it first.")
				return
			self.text = self.text[:n] + key + self.text[n:]
			n += len(key)
		self.cursor = n
		drafts[self.key] = (self.text, n)
		self.paint()

	def submit(self):
		error = send(self.B, self.human, self.seat, self.text, self.rev, self.turn)
		if error:
			self.paint(error)
		else:
			drafts.pop(self.key, None)
			self.close()

	def handleInput(self, event):
		B = self.B
		if self is not _window or self.rev != B.g_worldRevision or not playable(B, self.human):
			return 0
		if event.getNotifyCode() == B.NotifyCode.NOTIFY_CHARACTER:
			# Civ sends both the key press and the key release for a screen.
			if event.getID() == 0 or event.isAltKeyDown():
				return 1
			pair = self.keys.get(event.getData())
			if not pair:
				return 1
			key = pair[int(bool(event.isShiftKeyDown()))]
			if key == "ESCAPE":
				self.close()
			elif self.history:
				if self.scope != "warning" and key in ("PGUP", "PGDN"):
					self.page(self.offset + (key == "PGUP" and -PAGE or PAGE))
			elif not event.isCtrlKeyDown():
				self.edit(key)
			return 1
		if event.getNotifyCode() != B.NotifyCode.NOTIFY_CLICKED:
			return 0
		action = event.getFunctionName()
		if action == "CivaiClose":
			self.close()
		elif action == "CivaiResearch" and self.history and self.scope == "mail":
			self.mode(True, "warning")
		elif action == "CivaiReveal" and self.history and self.scope == "warning":
			self.mode(True, "research")
		elif action == "CivaiFailures" and self.scope in ("research", "failures"):
			self.mode(True, self.scope == "research" and "failures" or "research")
		elif action == "CivaiHistory" or action == "CivaiType":
			self.offset = 0
			self.mode(action == "CivaiHistory")
		elif action in ("CivaiNewer", "CivaiOlder") and self.history and self.scope != "warning":
			self.page(self.offset + (action == "CivaiNewer" and -PAGE or PAGE))
		elif action == "CivaiNewLine" and not self.history:
			self.edit(u"\n")
		elif action == "CivaiSend" and not self.history:
			self.submit()
		elif action == "CivaiNative" and not self.history:
			self.close()
			native(B, self.human, self.seat, True)
		return 1

	def update(self, delta):
		pass

	def close(self):
		screen = self.screen
		self.onClose()
		if screen is not None:
			try:
				screen.hideScreen()
			except Exception, err:
				self.B.log("Chat screen already closed: %s" % err)

	def onClose(self):
		global _window
		if _window is self:
			_window = None
		self.screen = None
		self.scope = "mail"
		self.letters = []
		screens = sys.modules.get("CvScreensInterface")
		if screens:
			for key in ("HandleInputMap", "HandleCloseMap"):
				handlers = getattr(screens, key, {})
				if handlers.get(SCREEN) is self:
					del handlers[SCREEN]


def native(B, human, seat, insert):
	# Keep access to native edit controls for keyboard layouts the key events cannot express.
	import Popup
	popup = Popup.PyPopup(B.CHAT_EVENT_ID, B.EventContextTypes.EVENTCONTEXT_ALL)
	popup.setSize(800, 465)
	popup.setHeaderString(insert and u"Insert text at the cursor" or u"Message to GPT leaders")
	popup.setBodyString(u"Each box starts a new line. Leave unused rows empty.")
	for i in range(NATIVE_ROWS):
		popup.createEditBox(u"", i)
		popup.setEditBoxMaxCharCount(B.Live.CHAT_LIMIT, 66, i)
	popup.addButton(insert and u"Insert in draft" or u"Send")
	popup.addButton(u"Cancel")
	popup.setUserData((human, seat, B.g_worldRevision, B.gc.getGame().getGameTurn(), insert))
	popup.launch(False)


def nativeApply(human, data, result):
	B = bridge()
	if not data or len(data) != 5 or not playable(B, human):
		return 0
	owner, seat, rev, turn, insert = data
	if owner != human or rev != B.g_worldRevision or turn != B.gc.getGame().getGameTurn():
		return 0
	if result.getButtonClicked() == 0:
		value = plain(u"\n".join([result.getEditBoxString(i) or u"" for i in range(NATIVE_ROWS)]).rstrip(u"\n"))
		if insert:
			key = (rev, human, seat)
			text, n = drafts.get(key, (u"", 0))
			if len(text) + len(value) <= B.Live.CHAT_LIMIT:
				drafts[key] = (text[:n] + value + text[n:], n+len(value))
			else:
				B.Live.notice(u"Not inserted. This would exceed the message limit.")
		else:
			error = send(B, human, seat, value, rev, turn)
			if error:
				B.Live.notice(error)
	if insert:
		compose(human, seat)
	return 0


def display(human, seat, history):
	global _window
	B = bridge()
	if not playable(B, human) or active():
		return
	if seat is not None and not B.Live.valid(B, human, seat):
		return
	try:
		_window = Window(B, human, seat, history)
		_window.show()
	except Exception, err:
		B.log("Chat screen unavailable: %s" % err)
		if active():
			_window.close()
		if not history:
			native(B, human, seat, False)
		else:
			B.Live.notice(u"Could not open correspondence. Try again on the map.")


def compose(human, seat=None):
	display(human, seat, False)


def showHistory():
	display(bridge().gc.getGame().getActivePlayer(), None, True)

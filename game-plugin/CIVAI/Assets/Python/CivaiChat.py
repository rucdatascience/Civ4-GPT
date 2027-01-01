"""Human GPT correspondence. Stock Beyond the Sword screens, Python 2.4."""
import os
import sys
import time
import CivaiNotices as Notices
import CivaiJournal as Journal

SCREEN = 5926
WIDTH, HEIGHT = 844, 516
VISIBLE, PAGE = 13, 5
NATIVE_ROWS = 6
drafts = {}
targets = {}
PICK_SIZE = 12
ORDER_LIMIT = 800
CLIP_BUTTONS = (("Copy", u"Copy", 86), ("Cut", u"Cut", 76), ("Paste", u"Paste", 88),
	("SelectAll", u"Select all", 116))
COPY_ROWS = ["CivaiCopyRow" + chr(65+n) for n in range(PAGE)]
_window = None


def bridge():
	return sys.modules["ClaudeBridge"]


def active():
	# BtS destroys the native screen on hide. Even isActive() on that wrapper
	# can raise a C++ exception. Both explicit and engine closes clear _window.
	return _window is not None


def reset():
	drafts.clear()
	targets.clear()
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


def anyAddress(text):
	for word in text.split():
		if word.startswith(u"@") or word.startswith(u"\uff20"):
			return True
	return False


def allPrefix(text):
	words = text.split(None, 1)
	if not words:
		return False
	word = words[0].lower().rstrip(u",:\uff0c\uff1a")
	return word[:1] in (u"@", u"\uff20") and word[1:] in (u"all", u"\uff41\uff4c\uff4c")


def groupSend(B, human, audience, text, revision, turn, alliance=None, order=False):
	# A room's recipients are immutable between opening and sending. A new
	# member must never silently receive a draft meant for the old group.
	if not playable(B, human) or revision != B.g_worldRevision or turn != B.gc.getGame().getGameTurn():
		return u"The game has changed. Reopen Chat before sending."
	if order and alliance is None:
		return u"Open your alliance to issue an order."
	if len(text) > B.Live.CHAT_LIMIT or order and len(text) > ORDER_LIMIT:
		return u"Message too long. Shorten the draft before sending."
	text = B.Live.clean(text, True)
	if allPrefix(text):
		words = text.split(None, 1)
		text = len(words) > 1 and words[1].strip() or u""
	if not text:
		return u"Write a message first."
	if text.startswith(u"@") or text.startswith(u"\uff20"):
		return u"Use @ Leader for a private message. @all addresses this group."
	try:
		to = None
		if alliance is not None:
			if tuple(sorted(B.Group.recipients(B, human, alliance))) != audience:
				return u"Alliance membership changed. Reopen the alliance to review recipients."
		elif audience is not None:
			if not audience or [i for i in audience if not B.Live.valid(B, human, i)]:
				return u"A recipient is unavailable. Review the group before sending."
			to = list(audience)
		return B.Group.send(B, human, to, text, revision, turn, alliance, order)
	except ValueError, err:
		return plain(err)


def send(B, human, seat, text, revision, turn):
	"""Return an actionable error to the editor. Empty string means sent."""
	if not playable(B, human) or revision != B.g_worldRevision or turn != B.gc.getGame().getGameTurn():
		return u"The game has changed. Reopen Chat before sending."
	if len(text) > B.Live.CHAT_LIMIT:
		return u"Message too long. Shorten the draft before sending."
	text = B.Live.clean(text, True)
	# An IME can supply a full-width at sign. Never let a private
	# address fall through to the public broadcast path.
	if text.startswith(u"\uff20"):
		text = u"@" + text[1:]
	if allPrefix(text):
		if seat is not None:
			return u"This is a private draft. Select a group or use @all in public Chat."
		return groupSend(B, human, None, text, revision, turn)
	if seat is not None and text.startswith(u"@"):
		parts = text[1:].split(None, 1)
		if len(parts) < 2 or addressee(B, human, parts[0]) != seat:
			return u"Address differs from the selected leader. Use @ Leader to change the recipient."
		text = parts[1].strip()
	if not text:
		return u"Write a message first."
	if seat is None and not text.startswith(u"@") and anyAddress(text):
		return u"Choose a private recipient with @ Leader before sending."
	if seat is not None:
		if not B.Live.valid(B, human, seat):
			return u"That leader is no longer available."
		if text.lower() == u"!go" or text.lower().startswith(u"!accept") or text.lower().startswith(u"!decline"):
			B.asSeatOf(seat, B.receiveHumanChat, human, text, "popup")
			return u""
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
			if d.get("group"):
				continue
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
	if hasattr(B, "Group"):
		out.extend(B.Group.history(B, human, None, True))
	out.sort(reverse=True)
	return out


def recentGroups(B, human):
	"""Only rooms you participated in with exactly the same reachable seats."""
	if not playable(B, human) or not hasattr(B.Group, "LOG"):
		return []
	path = os.path.join(B.OUT_DIR,B.Group.LOG)
	records = _recorded(B,path,B.gc.getGame().getGameTurn())
	seen, rooms = set(), []
	known = set([i for i in B.agentPlayers() if B.Live.valid(B,human,i)])
	for seq, d in reversed(records):
		group = d.get("group")
		if (not isinstance(group,list) or human not in group or len(group) < 3
			or "alliance" in d or d.get("broadcast") or d.get("from") not in group
			or [i for i in group if type(i) not in (int,long) or (i != human and i not in known)]):
			continue
		room = tuple(sorted([i for i in group if i != human]))
		if len(set(group)) != len(group) or room in seen:
			continue
		seen.add(room)
		rooms.append((d["turn"],room))
	return rooms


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
	# The pilot's own confirmed on-screen messages are in the human seat's
	# file. Never copy private orders or another civilization's receipts.
	if B.seatsConfigured():
		for seq, d in _recorded(B, os.path.join(B.seatDir(human), "chat.jsonl"), turn):
			if d.get("group"):
				continue
			target, shown = d.get("to"), d.get("shown_to")
			if d.get("from") != "claude" or not isinstance(shown, list) or human not in shown:
				continue
			if not isinstance(target, basestring) or not target:
				continue
			if seat is not None:
				contact = u"%s (%s)" % (B.realName(seat), B.gc.getPlayer(seat).getCivilizationShortDescription(0))
				if target != contact or taken.get(contact) != 1:
					continue
			out.append((d["turn"], plain(d.get("time", "")), human, seq, u"GPT Pilot to " + plain(target), plain(d["text"])))
	for i in range(B.gc.getMAX_CIV_PLAYERS()):
		if i == human or seat is not None and i != seat:
			continue
		p = B.gc.getPlayer(i)
		if not p.isEverAlive() or p.isHuman() or not team.isHasMet(p.getTeam()):
			continue
		path = os.path.join(B.seatDir(i), "chat.jsonl")
		name = plain(p.getCivilizationShortDescription(0))
		for seq, d in _recorded(B, path, turn):
			if d.get("group"):
				continue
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
	if hasattr(B, "Group"):
		out.extend(B.Group.history(B, human, seat))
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


def draftKey(revision, human, seat, room):
	if room is not None:
		return (revision, human, "room", room)
	return (revision, human, seat)


class Window:
	def __init__(self, B, human, seat, history, pilot=False, room=None):
		self.B, self.human, self.seat = B, human, seat
		self.rev, self.turn = B.g_worldRevision, B.gc.getGame().getGameTurn()
		self.pilot = pilot
		self.room, self.alliance, self.order = room, None, False
		self.multi = False
		if pilot:
			# Keep the private draft over a turn change, never across a new
			# delegation or in the public chat draft. Only Apply calls direct.
			self.key = (self.rev, human, "pilot", B.Pilot.revision(B))
			for key in drafts.keys():
				if key[2] == "pilot" and key != self.key:
					del drafts[key]
			orders = B.Pilot.orders(B)
			self.text, self.cursor = drafts.get(self.key, (orders, len(orders)))
			self.limit = B.Pilot.ORDER_LIMIT
			self.hint = u"Apply replaces your current orders. Clear then Apply to cancel. Close keeps a draft."
		else:
			self.key = draftKey(self.rev, human, seat, room)
			self.text, self.cursor = drafts.get(self.key, (u"", 0))
			self.limit = B.Live.CHAT_LIMIT
		# Keep the address with the draft even when the native input popup
		# closes and reopens this window. Never infer it from a button label.
		self.target = targets.get(self.key, seat)
		if room is not None:
			self.alliance, self.order, self.target = room
			if self.order:
				self.limit = ORDER_LIMIT
		self.shift = set()
		self.ctrl = set()
		self.anchor = self.cursor
		self.buttons = (False, False)
		self.dragging = False
		self.scrollDelay = 0
		self.popup = None
		self.choices = {}
		self.stream = None
		self.category = "all"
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
		self.res = (s.getXResolution(), s.getYResolution())
		self.origin = ((self.res[0]-WIDTH)//2, (self.res[1]-HEIGHT)//2)
		s.setDimensions(self.origin[0], self.origin[1], WIDTH, HEIGHT)
		s.addPanel("CivaiBox", "", "", True, False, 0, 0, WIDTH, HEIGHT, self.B.PanelStyles.PANEL_STYLE_MAIN)
		s.addPanel("CivaiPaper", "", "", True, False, 22, 85, WIDTH-44, 322, self.B.PanelStyles.PANEL_STYLE_IN)
		self.button("CivaiClose", u"Close", 695, 120)
		self.mode(self.history)

	def button(self, name, title, x, w, y=453, h=37):
		B = self.B
		self.screen.setButtonGFC(name, title, "", x, y, w, h, B.WidgetTypes.WIDGET_GENERAL, -1, -1,
			B.ButtonStyles.BUTTON_STYLE_STANDARD)

	def label(self, name, text, y, size=3):
		B = self.B
		self.screen.setLabel(name, "Background", u"<font=%d>%s</font>" % (size, text), 1, 36, y, -0.1,
			B.FontTypes.GAME_FONT, B.WidgetTypes.WIDGET_GENERAL, -1, -1)

	def leader(self, seat):
		p = self.B.gc.getPlayer(seat)
		return u"%s  /  %s  (#%d)" % (plain(p.getCivilizationShortDescription(0)),
			plain(self.B.realName(seat)), seat)

	def fit(self, text, width):
		if self.textWidth(text) <= width:
			return text
		left, right = 0, len(text)
		while right - left > 1:
			mid = (left + right)//2
			if self.textWidth(text[:mid] + u"...") <= width:
				left = mid
			else:
				right = mid
		return text[:left] + u"..."

	def canBroadcast(self):
		return self.seat is None and self.target in (None, "all") and not self.pilot

	def canOpenCouncil(self):
		pilot = getattr(self.B, "Pilot", None)
		return not pilot or not pilot.enabled(self.B)

	def isGroup(self):
		return isinstance(self.target, tuple)

	def roomTitle(self):
		if self.alliance is not None:
			return u"Alliance #%d    /    %s" % (self.alliance, self.order and u"Leader order" or u"Group chat")
		return u"Group    /    %d leaders" % len(self.target)

	def beginPick(self, multi):
		if self.room is not None or self.pilot:
			return
		self.multi = multi
		self.chosen = set()
		if self.isGroup():
			self.chosen.update(self.target)
		elif isinstance(self.target, (int,long)):
			self.chosen.add(self.target)
		self.pick()

	def pick(self, query=u"", offset=0):
		self.mode(False, "pick")
		self.query = query
		B = self.B
		rows = []
		for i in B.agentPlayers():
			if not B.Live.valid(B, self.human, i):
				continue
			p = B.gc.getPlayer(i)
			label = self.leader(i)
			names = [B.realName(i), p.getName(), p.getCivilizationShortDescription(0),
				p.getCivilizationAdjective(0), unicode(i)]
			if query and not [w for name in names for w in name.lower().split() if w.startswith(query.lower())]:
				continue
			rows.append((label, i))
		rows.sort()
		self.results = [i for label,i in rows]
		self.offset = max(0, min(offset, ((len(rows)-1)//PICK_SIZE)*PICK_SIZE))
		if self.multi:
			title = u"Group    /    %d selected    /    %s|" % (len(self.chosen), plain(query))
			hint = u"Click to add or remove leaders. Choose Use group to review your draft before sending."
			self.button("CivaiUseGroup", u"Use group (%d)" % len(self.chosen), 636, 174, 13, 39)
			self.button("CivaiClearGroup", u"Clear", 527, 101, 13, 39)
		else:
			title = u"Private message    /    @%s|" % plain(query)
			hint = u"Click a leader or type a name. Space or Enter selects one match."
			self.button("CivaiGroup", u"Group", 679, 131, 13, 39)
		self.label("CivaiCaption", self.fit(title, 475), 18, 3)
		self.label("CivaiHint", hint, 54, 2)
		for n, (label, seat) in enumerate(rows[self.offset:self.offset+PICK_SIZE]):
			# BtS strips trailing digits from widget names.
			key = "CivaiTo" + chr(65 + seat)
			self.choices[key] = seat
			if self.multi:
				label = (seat in self.chosen and u"[x]  " or u"[  ]  ") + label
			if self.textWidth(label) > 342:
				label = self.fit(label, 266) + u" (#%d)" % seat
			self.button(key, label, 36+(n%2)*393, 379, 99+(n//2)*50, 43)
		if not rows:
			if not self.multi and self.canBroadcast() and query.lower() == u"all":
				self.label("CivaiLine0", u"Space or Enter to address all contacted GPT leaders.", 181, 3)
			else:
				self.label("CivaiLine0", query and u"No match. Use Backspace to edit the name." or
					u"No living GPT leaders have been contacted yet.", 181, 3)
		self.label("CivaiStatus", u"%d contacts    |    Page %d / %d    |    Back keeps your message unchanged" %
			(len(rows), self.offset//PICK_SIZE+1, max(1,(len(rows)+PICK_SIZE-1)//PICK_SIZE)), 415, 2)
		self.button("CivaiBack", u"Back", 29, 145)
		if self.multi:
			self.button("CivaiKnown", self.query and u"Select matches" or u"Select all", 186, 155)
		elif self.target is not None and self.seat is None:
			self.button("CivaiAll", u"To everyone", 186, 155)
		elif self.seat is None:
			self.button("CivaiAtAll", u"@all", 186, 155)
		if self.offset:
			self.button("CivaiPrev", u"Previous", 355, 143)
		if self.offset + PICK_SIZE < len(rows):
			self.button("CivaiNext", u"Next", 510, 140)

	def address(self, target):
		if self.room is not None or self.pilot:
			return
		if isinstance(target, (int,long)) and not self.B.Live.valid(self.B, self.human, target):
			self.pick(self.query)
			self.label("CivaiStatus", u"That leader is unavailable. Choose another recipient.", 415, 2)
			return
		self.target = target
		targets[self.key] = target
		self.mode(False)

	def choose(self, seat):
		if not self.multi:
			self.address(seat)
			return
		if seat in self.chosen:
			self.chosen.remove(seat)
		else:
			self.chosen.add(seat)
		if self.query:
			self.pick()
		else:
			self.pick(self.query, self.offset)

	def useGroup(self):
		seats = tuple(sorted(self.chosen))
		if not seats:
			self.label("CivaiStatus", u"Select at least one leader.", 415, 2)
		elif [i for i in seats if not self.B.Live.valid(self.B, self.human, i)]:
			self.label("CivaiStatus", u"One or more leaders are unavailable. Clear and select again.", 415, 2)
		elif len(seats) == 1:
			self.address(seats[0])
		else:
			self.address(seats)

	def pickKey(self, key):
		if key == "ESCAPE" or (key == "BACKSPACE" and not self.query):
			self.mode(False)
		elif key == "BACKSPACE":
			self.pick(self.query[:-1])
		elif key in ("PGUP", "PGDN"):
			self.pick(self.query, self.offset + (key == "PGUP" and -PICK_SIZE or PICK_SIZE))
		elif key in (u" ", "RETURN", "NUMPADENTER", "TAB"):
			if self.multi and not self.query and key in ("RETURN", "NUMPADENTER"):
				self.useGroup()
			elif not self.multi and self.query.lower() == u"all" and self.canBroadcast():
				self.address("all")
			elif len(self.results) == 1:
				self.choose(self.results[0])
			else:
				self.label("CivaiStatus", u"Click one matching leader, or edit the search with Backspace.", 415, 2)
		elif len(key) == 1 and len(self.query) < 28 and key != u"@":
			self.pick(self.query + key)

	def stopPointer(self):
		# Drop any queued press before switching between picker, editor and
		# history. Hidden screens must never keep a native mouse listener.
		try:
			self.B.gc.getGame().civaiEndEditor()
		except AttributeError:
			pass
		self.dragging = False
		self.buttons = (False,False)

	def mode(self, history, scope="mail"):
		self.stopPointer()
		self.hideMenu()
		self.history, self.scope = history, scope
		self.stream = None
		self.offset = 0
		for name in self.choices:
			self.screen.deleteWidget(name)
		self.choices = {}
		self.letters = []
		s = self.screen
		for tag, label, w in CLIP_BUTTONS:
			s.deleteWidget("Civai"+tag)
		for name in COPY_ROWS + ["CivaiCopyHint"]:
			s.deleteWidget(name)
		for item in ("History", "Type", "Native", "NewLine", "Send", "Older", "Newer", "Letters",
				"Research", "Reveal", "Failures", "Pick", "Prev", "Next", "Back", "All",
				"Group", "UseGroup", "ClearGroup", "Known", "AtAll", "OpenAlliances", "Thread", "Inbox",
				"Mail", "Notices", "Combined", "Events", "Private", "Every", "Diplomacy", "War", "Empire", "Orders"):
			s.deleteWidget("Civai" + item)
		for row in range(VISIBLE):
			s.deleteWidget("CivaiLine%d" % row)
		if self.pilot:
			self.scope = "pilot"
			self.button("CivaiRevertOrders", u"Revert", 29, 145)
			self.button("CivaiClearOrders", u"Clear", 190, 140)
			self.button("CivaiNewLine", u"New line", 344, 145)
			self.button("CivaiApplyOrders", u"Apply", 503, 145)
			self.button("CivaiReclaim", u"Take Back", 627, 178, 13, 39)
			self.clipBar(425, 410, "Civai")
			self.label("CivaiCaption", u"GPT Pilot    /    Private orders for your civilization", 18, 3)
			self.label("CivaiHint", self.hint, 54, 2)
			self.paint()
			return
		if scope == "pick":
			return
		if history and scope == "warning":
			self.button("CivaiHistory", u"My history", 29, 145)
			self.button("CivaiReveal", u"Reveal", 503, 145)
			self.label("CivaiCaption", u"Research view    /    Spoilers", 18, 4)
			self.label("CivaiHint", u"Single player only", 54, 2)
			self.label("CivaiLine0", u"Reveal private messages, orders and world events, including", 135)
			self.label("CivaiLine1", u"unmet rivals, secret alliances and plans that could affect your game.", 165)
			self.label("CivaiLine2", u"Failed sends may contain proposals no one else received.", 220)
			self.label("CivaiLine3", u"Viewing this record sends no messages and changes no agreements.", 250)
			self.label("CivaiStatus", u"Choose Reveal to continue, or My history to return.", 415, 2)
			return
		if history:
			self.button("CivaiNewer", u"Newer", 470, 95)
			self.button("CivaiOlder", u"Older", 576, 95)
			if scope == "thread":
				self.threadSerial = getattr(self.B.Group, "serial", 0)
				self.button("CivaiType", u"Write", 29, 122)
				self.button("CivaiInbox", u"All history", 165, 138)
				self.label("CivaiCaption", self.roomTitle() + u"    /    History", 18, 3)
				self.label("CivaiHint", u"Live replies on page 1    |    Write to reply    |    Page Up / Down to browse", 54, 2)
				seats = None
				if self.alliance is None:
					seats = list(self.target)
				self.letters = self.B.Group.history(self.B, self.human, None, False, self.alliance, seats)
			elif scope == "events":
				self.button("CivaiHistory", u"My history", 29, 123)
				self.button("CivaiPrivate", u"GPT mail", 164, 130)
				self.label("CivaiCaption", u"World events", 17, 3)
				for tag, label, x, w in (("Every","All",220,72),("Diplomacy","Diplomacy",300,135),
						("War","War",443,85),("Empire","Empire",536,113),("Orders","Orders",657,136)):
					self.button("Civai"+tag, unicode(label), x, w, 12, 36)
				self.label("CivaiHint", u"%s    |    Newest first    |    An order can fail. Check its result before counting it." %
					self.category.title(), 54, 2)
				self.stream = Journal.stream(self.B, self.human, self.category)
			elif scope in ("research", "failures"):
				self.button("CivaiHistory", u"My history", 29, 123)
				self.button("CivaiFailures", scope == "research" and u"Failed only" or u"All GPT", 164, 130)
				self.button("CivaiEvents", u"World events", 306, 148)
				self.label("CivaiCaption", u"Research    /    GPT diplomacy", 18, 4)
				self.label("CivaiHint", u"Delivered means a copy reached a GPT inbox. A leader may still be deciding.", 54, 2)
				self.letters = researchMessages(self.B, self.human)
				if scope == "failures":
					self.letters = [r for r in self.letters if r[4].startswith(u"[Failed]")]
			else:
				self.button("CivaiType", u"Write", 29, 122)
				self.button("CivaiResearch", u"Research", 165, 138)
				if self.isGroup():
					self.button("CivaiThread", u"Group", 315, 138)
				self.button("CivaiCombined", u"All", 428, 92, 12, 36)
				self.button("CivaiMail", u"Chat", 532, 110, 12, 36)
				self.button("CivaiNotices", u"Game log", 654, 150, 12, 36)
				title = {"mail":u"All", "chat":u"Chat", "notices":u"Game log"}[scope]
				self.label("CivaiCaption", u"History    /    " + title, 18, 4)
				self.label("CivaiHint", u"Newest first    |    Page Up / Down to browse    |    Research reveals hidden events", 54, 2)
				if scope != "notices":
					self.letters = messages(self.B, self.human, self.seat)
				if scope != "chat":
					self.letters.extend(Notices.messages(self.B, self.human))
					self.letters.sort(key=lambda r:(r[0], r[1]), reverse=True)
			self.page(0)
		else:
			self.button("CivaiHistory", u"History", 29, 145)
			self.button("CivaiNative", u"Insert text", 190, 140)
			self.button("CivaiNewLine", u"New line", 344, 145)
			self.button("CivaiSend", self.order and u"Issue order" or u"Send", 503, 145)
			if self.room is None:
				self.button("CivaiPick", u"@ Leader", 376, 112, 13, 39)
				self.button("CivaiGroup", u"Group", 495, 94, 13, 39)
				if self.canBroadcast():
					self.button("CivaiAtAll", u"@all", 596, 80, 13, 39)
			if self.canOpenCouncil():
				self.button("CivaiOpenAlliances", u"Alliances", 683, 130, 13, 39)
			self.clipBar(425, 410, "Civai")
			title = u"To all known GPT leaders"
			self.hint = u"@ for a leader    |    Group for several leaders    |    Enter for a new line"
			if self.isGroup():
				title = self.roomTitle()
				names = [plain(self.B.gc.getPlayer(i).getCivilizationShortDescription(0)) for i in self.target]
				self.hint = self.fit(u"@all in this group    /    " + u", ".join(names), 765)
			elif self.target == "all":
				title = u"@all    /    Known GPT leaders"
			elif self.target is not None:
				title = u"Private    /    @" + self.leader(self.target)
			self.label("CivaiCaption", self.fit(title, self.room and 620 or 327), 18, 3)
			self.label("CivaiHint", self.hint, 54, 2)
			self.hasError = False
			self.paint()

	def page(self, offset):
		# Read just the next page and one lookahead row. Event and model
		# traces can be hundreds of MB even on a small map.
		while self.stream is not None and len(self.letters) <= offset + PAGE:
			try:
				self.letters.append(self.stream.next())
			except StopIteration:
				self.stream = None
			except Exception, err:
				self.B.log("Game history: %s" % err)
				self.stream = None
		self.offset = max(0, min(offset, ((len(self.letters)-1)//PAGE)*PAGE))
		rows = self.letters[self.offset:self.offset+PAGE]
		body = u"\n\n".join([u"<font=3><color=255,210,128,255>[%d]   T%d   %s    %s</color></font>\n<font=3>%s</font>" %
			(index+1, t, stamp, title, text) for index,(t, stamp, i, seq, title, text) in enumerate(rows)])
		for i, name in enumerate(COPY_ROWS):
			self.screen.deleteWidget(name)
			if i < len(rows):
				self.button(name, unicode(i+1), 536+55*i, 50, 410, 33)
		if rows:
			self.screen.setLabel("CivaiCopyHint", "Background", u"<font=2>Copy text</font>", 1, 439, 416,
				-0.1, self.B.FontTypes.GAME_FONT, self.B.WidgetTypes.WIDGET_GENERAL, -1, -1)
		if not body:
			body = u"No messages recorded in this view."
		self.screen.deleteWidget("CivaiLetters")
		self.screen.addMultilineText("CivaiLetters", body, 37, 98, WIDTH-74, 289, self.B.WidgetTypes.WIDGET_GENERAL, -1, -1, 1)
		if self.stream is not None:
			status = u"Page %d    |    Older events available" % (self.offset//PAGE+1)
		else:
			status = u"Page %d / %d    |    %d records" % (self.offset//PAGE+1,
				max(1,(len(self.letters)+PAGE-1)//PAGE), len(self.letters))
		self.label("CivaiStatus", status, 415, 2)

	def clipBar(self, x, y, prefix):
		for tag, label, w in CLIP_BUTTONS:
			self.button(prefix+tag, label, x, w, y, 33)
			x += w + 6

	def hideMenu(self):
		if self.popup is not None:
			self.popup = None
			for tag, label, w in CLIP_BUTTONS:
				self.screen.deleteWidget("CivaiMenu"+tag)

	def clipStatus(self, text):
		self.label("CivaiStatus", text, 415, 2)

	def selected(self):
		return min(self.anchor, self.cursor), max(self.anchor, self.cursor)

	def copyText(self, value):
		if not value:
			self.clipStatus(u"No text selected.")
			return False
		try:
			ok = self.B.gc.getGame().civaiCopyText(value)
		except Exception:
			ok = False
		self.clipStatus(ok and u"Copied to clipboard." or u"Copy failed. Please try again.")
		return ok

	def clipboard(self, action):
		# Never read the system clipboard in update(), on focus, or on a
		# history page. Paste changes the local draft, never a live offer.
		self.hideMenu()
		a,b = self.selected()
		if action == "SelectAll":
			self.anchor = 0
			self.place(len(self.text), True)
		elif action in ("Copy","Cut"):
			if self.copyText(self.text[a:b]) and action == "Cut":
				self.replace(u"")
		elif action == "Paste":
			try:
				status, value = self.B.gc.getGame().civaiPasteText()
			except Exception:
				status, value = "error", u""
			if status != "ok" or not value:
				self.clipStatus({"empty":u"No text on the clipboard.", "busy":u"Clipboard busy. Try again.",
					"long":u"Too long. Draft unchanged."}.get(status, u"Paste unavailable. Try again."))
				return
			value = value.replace(u"\r\n", u"\n").replace(u"\r", u"\n").replace(u"\t", u"    ")
			# Keep line breaks and printable text. Never interpret a pasted
			# string like BACKSPACE as a keyboard event or as UI markup.
			value = u"".join([ch for ch in value if ch == u"\n" or ord(ch) >= 32])
			if value:
				self.replace(value)
			else:
				self.clipStatus(u"No printable text.")

	def measure(self, ch):
		if not self.widths.has_key(ch):
			w = self.textWidth(ch)
			self.widths[ch] = max(5, w + 1)
		return self.widths[ch]

	def textWidth(self, value):
		if not value:
			return 0
		return self.B.CyInterface().determineWidth(u"<font=3>%s</font>" % plain(value))

	def paint(self, error=u""):
		if self.isGroup() and self.room is None:
			targets[self.key] = self.target
		self.rows = wrap(self.text, WIDTH-104, self.measure)
		self.row = len([a for a,b in self.rows if a <= self.cursor])-1
		self.offset = max(0, min(self.row, max(self.offset, self.row-VISIBLE+1), len(self.rows)-VISIBLE))
		start,end = self.selected()
		for n in range(VISIBLE):
			row = n + self.offset
			line = u""
			if row < len(self.rows):
				a,b = self.rows[row]
				line = plain(self.text[a:b])
				if start == end and row == self.row:
					k = self.cursor-a
					line = line[:k] + u"<color=255,210,100,255>|</color>" + line[k:]
				elif start < b and end > a:
					i,j = max(0,start-a), min(b,end)-a
					line = line[:i] + u"<color=255,211,72,255>" + line[i:j] + u"</color>" + line[j:]
			self.label("CivaiLine%d" % n, line, 100+n*23)
		info = u"%d / %d    |    Line %d / %d" % (len(self.text), self.limit, self.row+1, len(self.rows))
		if start != end:
			info = u"%d selected    |    %d / %d" % (end-start, len(self.text), self.limit)
		elif self.pilot:
			state = self.text == self.B.Pilot.orders(self.B) and u"Current" or u"Draft"
			info = state + u"    |    " + info
		if error:
			self.label("CivaiHint", error, 54, 2)
		elif getattr(self,"hasError",False):
			self.label("CivaiHint", self.hint, 54, 2)
		self.hasError = bool(error)
		self.clipStatus(info)

	def place(self, n, extend=False):
		self.cursor = max(0,min(n,len(self.text)))
		if not extend:
			self.anchor = self.cursor
		drafts[self.key] = (self.text, self.cursor)
		self.paint()

	def replace(self, value):
		a,b = self.selected()
		if len(self.text)-(b-a)+len(value) > self.limit:
			self.clipStatus(u"Too long. Draft unchanged (max %d)." % self.limit)
			return
		self.text = self.text[:a]+value+self.text[b:]
		self.place(a+len(value))

	def endOfRow(self, row):
		right = self.rows[row][1]
		if row+1 < len(self.rows) and right == self.rows[row+1][0]:
			right -= 1
		return right

	def edit(self, key, extend=False):
		n = self.cursor
		if key in ("BACKSPACE","DELETE"):
			if n == self.anchor:
				self.anchor = max(0,min(len(self.text),n+(key == "BACKSPACE" and -1 or 1)))
			self.replace(u"")
		elif key in ("LEFT", "RIGHT"):
			if not extend and n != self.anchor:
				n = self.selected()[int(key == "RIGHT")]
			else:
				n += key == "LEFT" and -1 or 1
			self.place(n, extend)
		elif key in ("HOME", "END", "UP", "DOWN", "PGUP", "PGDN"):
			jump = {"HOME":0,"END":0,"UP":-1,"DOWN":1,"PGUP":-VISIBLE,"PGDN":VISIBLE}[key]
			row = max(0, min(len(self.rows)-1, self.row+jump))
			left, right = self.rows[row][0], self.endOfRow(row)
			if key == "HOME":
				n = left
			elif key == "END":
				n = right
			else:
				n = min(right, left+n-self.rows[self.row][0])
			self.place(n, extend)
		else:
			if key in ("RETURN","NUMPADENTER","TAB"):
				key = u"\n"
			self.replace(key)

	def hit(self, x, y):
		# Match real glyph widths. Adding the conservative wrapping widths
		# together would make the pointer drift on long proportional lines.
		row = min(len(self.rows)-1, self.offset+max(0,min(VISIBLE-1,(y-98)//23)))
		a,b = self.rows[row]
		x -= 36
		if x <= 0:
			return a
		lo, hi = a, b
		while lo < hi:
			mid = (lo+hi)//2
			if self.textWidth(self.text[a:mid+1]) < x:
				lo = mid+1
			else:
				hi = mid
		if lo < b and 2*x > self.textWidth(self.text[a:lo])+self.textWidth(self.text[a:lo+1]):
			lo += 1
		return lo

	def pointer(self, sample, delta):
		if not sample:
			self.buttons = (True,True)
			self.dragging = False
			self.shift.clear()
			self.ctrl.clear()
			self.hideMenu()
			return
		x,y,w,h,left,right = sample
		x = x*self.res[0]//w-self.origin[0]
		y = y*self.res[1]//h-self.origin[1]
		wasLeft,wasRight = self.buttons
		self.buttons = left,right
		inside = 22 <= x < WIDTH-22 and 85 <= y < 407
		if right and not wasRight:
			self.dragging = False
			self.hideMenu()
			if inside:
				if self.cursor == self.anchor:
					self.place(self.hit(x,y))
				mx = max(25,min(x,WIDTH-413))
				my = y+8
				if my > 366:
					my = y-43
				self.popup = (mx,my)
				self.clipBar(mx,my,"CivaiMenu")
			return
		if left and not wasLeft:
			if self.popup is not None:
				mx,my = self.popup
				if mx <= x <= mx+384 and my <= y <= my+33:
					return
				self.hideMenu()
			if inside:
				self.dragging = True
				self.scrollDelay = 0
				self.place(self.hit(x,y), bool(self.shift))
		elif self.dragging:
			self.dragging = left
			if left and (y < 85 or y >= 407):
				self.scrollDelay -= min(0.1,delta)
				if self.scrollDelay <= 0:
					self.offset = max(0,min(len(self.rows)-VISIBLE,self.offset+(y<85 and -1 or 1)))
					self.scrollDelay = 0.08
			else:
				self.scrollDelay = 0
			n = self.hit(x,y)
			if n != self.cursor:
				self.place(n, True)

	def submit(self):
		if self.pilot:
			return
		if self.isGroup():
			error = groupSend(self.B, self.human, self.target, self.text, self.rev, self.turn, self.alliance, self.order)
		elif self.target == "all":
			error = groupSend(self.B, self.human, None, self.text, self.rev, self.turn)
		else:
			error = send(self.B, self.human, self.target, self.text, self.rev, self.turn)
		if error:
			self.paint(error)
		else:
			drafts.pop(self.key, None)
			targets.pop(self.key, None)
			if self.isGroup() and not self.order:
				self.text, self.cursor, self.anchor = u"", 0, 0
				self.mode(True, "thread")
			else:
				self.close()

	def pilotCurrent(self):
		B = self.B
		return (self.rev == B.g_worldRevision and playable(B, self.human) and B.Pilot.enabled(B)
			and self.key[3] == B.Pilot.revision(B))

	def pilotButton(self, action):
		B = self.B
		try:
			if action == "CivaiNewLine":
				self.edit(u"\n")
			elif action in ("CivaiRevertOrders", "CivaiClearOrders"):
				self.text = u""
				if action == "CivaiRevertOrders":
					self.text = B.Pilot.orders(B)
				self.place(len(self.text))
			elif action in ("CivaiApplyOrders", "CivaiReclaim"):
				if action == "CivaiReclaim":
					B.Pilot.toggle(B, self.human)
				else:
					B.Pilot.direct(B, self.human, self.text)
				drafts.pop(self.key, None)
				self.close()
		except ValueError, err:
			self.paint(plain(err))
		except Exception:
			self.paint(u"Could not update GPT Pilot. Check the map controls and try again.")

	def handleInput(self, event):
		B = self.B
		if self is not _window:
			return 0
		if self.pilot and not self.pilotCurrent():
			self.close()
			return 1
		if self.rev != B.g_worldRevision or not playable(B, self.human):
			return 0
		if event.getNotifyCode() == B.NotifyCode.NOTIFY_CHARACTER:
			# Civ sends both the key press and the key release for a screen.
			code = event.getData()
			if code in (getattr(B.InputTypes, "KB_LSHIFT", None), getattr(B.InputTypes, "KB_RSHIFT", None)):
				if event.getID():
					self.shift.add(code)
				else:
					self.shift.discard(code)
				return 1
			if code in (getattr(B.InputTypes, "KB_LCONTROL", None), getattr(B.InputTypes, "KB_RCONTROL", None)):
				if event.getID():
					self.ctrl.add(code)
				else:
					self.ctrl.discard(code)
				return 1
			if event.getID() == 0 or event.isAltKeyDown():
				return 1
			pair = self.keys.get(event.getData())
			if not pair:
				return 1
			shift = bool(self.shift or event.isShiftKeyDown())
			ctrl = self.ctrl or event.isCtrlKeyDown()
			key = pair[int(shift)]
			if self.scope == "pick":
				if not ctrl:
					self.pickKey(key)
				return 1
			menu = self.popup is not None
			self.hideMenu()
			if key == "ESCAPE":
				if not menu:
					self.close()
			elif self.history:
				if self.scope != "warning" and key in ("PGUP", "PGDN"):
					self.page(self.offset + (key == "PGUP" and -PAGE or PAGE))
			elif ctrl:
				action = {"a":"SelectAll","x":"Cut","c":"Copy","v":"Paste"}.get(key.lower())
				if action and not shift:
					self.clipboard(action)
			elif not self.pilot and not self.isGroup() and key == u"@" and (not self.cursor or self.text[self.cursor-1].isspace()):
				self.beginPick(False)
			else:
				self.edit(key, shift)
			return 1
		if event.getNotifyCode() != B.NotifyCode.NOTIFY_CLICKED:
			return 0
		action = event.getFunctionName()
		if action == "CivaiClose":
			self.close()
		elif self.scope == "pick":
			if action in self.choices:
				self.choose(self.choices[action])
			elif action == "CivaiGroup" and not self.multi:
				self.beginPick(True)
			elif action == "CivaiUseGroup" and self.multi:
				self.useGroup()
			elif action == "CivaiKnown" and self.multi:
				self.chosen.update(self.results)
				self.pick(self.query, self.offset)
			elif action == "CivaiClearGroup" and self.multi:
				self.chosen.clear()
				self.pick(self.query, self.offset)
			elif action == "CivaiAtAll" and not self.multi and self.canBroadcast():
				self.address("all")
			elif action == "CivaiAll" and not self.multi and self.seat is None:
				self.address(None)
			elif action == "CivaiBack":
				self.mode(False)
			elif action in ("CivaiPrev", "CivaiNext"):
				self.pick(self.query, self.offset + (action == "CivaiPrev" and -PICK_SIZE or PICK_SIZE))
		elif action in COPY_ROWS and self.history and self.scope != "warning":
			i = self.offset + COPY_ROWS.index(action)
			if i < len(self.letters):
				self.copyText(self.letters[i][5])
		elif not self.history and action.replace("CivaiMenu","Civai") in ("CivaiCopy","CivaiCut","CivaiPaste","CivaiSelectAll"):
			if not action.startswith("CivaiMenu") or self.popup is not None:
				if action.startswith("CivaiMenu"):
					# BtS may deliver a button action before the next frame.
					self.stopPointer()
					self.buttons = (True,True)
				self.clipboard(action.replace("CivaiMenu","Civai")[5:])
		elif self.pilot:
			# Ignore chat, native popup and history events, even if one was
			# queued just before the previous correspondence screen closed.
			self.pilotButton(action)
		elif action == "CivaiOpenAlliances" and not self.history and self.canOpenCouncil():
			self.close()
			try:
				B.Group.openCouncil(B, self.human)
			except ValueError, err:
				B.Live.notice(plain(err))
		elif action in ("CivaiPick", "CivaiGroup") and not self.history:
			self.beginPick(action == "CivaiGroup")
		elif action == "CivaiAtAll" and not self.history and self.canBroadcast():
			self.address("all")
		elif action == "CivaiThread" and self.isGroup() and self.history and self.scope in ("mail", "chat", "notices"):
			self.mode(True, "thread")
		elif action == "CivaiInbox" and self.history and self.scope == "thread":
			self.mode(True)
		elif action == "CivaiResearch" and self.history and self.scope in ("mail","chat","notices"):
			self.mode(True, "warning")
		elif action in ("CivaiCombined", "CivaiNotices", "CivaiMail") and self.history and self.scope in ("mail","chat","notices"):
			self.mode(True, {"CivaiCombined":"mail", "CivaiNotices":"notices", "CivaiMail":"chat"}[action])
		elif action == "CivaiPrivate" and self.scope == "events":
			self.mode(True, "research")
		elif action == "CivaiEvents" and self.scope in ("research","failures"):
			self.category = "all"
			self.mode(True, "events")
		elif self.scope == "events" and action in ("CivaiEvery","CivaiDiplomacy","CivaiWar","CivaiEmpire","CivaiOrders"):
			self.category = action == "CivaiEvery" and "all" or action[5:].lower()
			self.mode(True, "events")
		elif action == "CivaiReveal" and self.history and self.scope == "warning":
			self.mode(True, "research")
		elif action == "CivaiFailures" and self.scope in ("research", "failures"):
			self.mode(True, self.scope == "research" and "failures" or "research")
		elif action == "CivaiHistory" or action == "CivaiType":
			self.offset = 0
			if action == "CivaiHistory" and not self.history and self.isGroup():
				self.mode(True, "thread")
			else:
				self.mode(action == "CivaiHistory")
		elif action in ("CivaiNewer", "CivaiOlder") and self.history and self.scope != "warning":
			self.page(self.offset + (action == "CivaiNewer" and -PAGE or PAGE))
		elif action == "CivaiNewLine" and not self.history:
			self.edit(u"\n")
		elif action == "CivaiSend" and not self.history:
			self.submit()
		elif action == "CivaiNative" and not self.history:
			self.close()
			native(B, self.human, self.seat, True, self.room)
		return 1

	def update(self, delta):
		if self is not _window or self.screen is None or self.scope == "pick":
			return
		if self.history:
			# Keep older pages stable while reading. New lines arrive on the
			# same game thread, so there is no per-frame disk polling.
			if (self.scope == "thread" and not self.offset and self.rev == self.B.g_worldRevision
				and self.threadSerial != getattr(self.B.Group, "serial", 0)):
				self.mode(True, "thread")
			return
		if self.pilot and not self.pilotCurrent():
			self.close()
			return
		if self.rev != self.B.g_worldRevision:
			return
		try:
			sample = self.B.gc.getGame().civaiChatPointer()
		except Exception:
			# Older DLLs still support keyboard editing.
			return
		if sample and len(sample) == 7:
			# The UI can draw as slowly as 30 Hz. A fast drag may already be
			# finished by the time we get the next cursor position.
			x,y,menu = sample[6]
			sample = sample[:6]
			self.buttons = (False, False)
			self.dragging = False
			self.pointer((x,y,sample[2],sample[3],not menu,menu), 0)
		self.pointer(sample, delta)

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
		self.stopPointer()
		if _window is self:
			_window = None
		self.screen = None
		self.stream = None
		self.scope = "mail"
		self.letters = []
		screens = sys.modules.get("CvScreensInterface")
		if screens:
			for key in ("HandleInputMap", "HandleCloseMap"):
				handlers = getattr(screens, key, {})
				if handlers.get(SCREEN) is self:
					del handlers[SCREEN]


def native(B, human, seat, insert, room=None):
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
	data = (human, seat, B.g_worldRevision, B.gc.getGame().getGameTurn(), insert)
	if room is not None:
		data += (room,)
	popup.setUserData(data)
	popup.launch(False)


def nativeApply(human, data, result):
	B = bridge()
	if not data or len(data) not in (5,6) or not playable(B, human):
		return 0
	owner, seat, rev, turn, insert = data[:5]
	room = None
	if len(data) == 6:
		if not insert:
			return 0
		room = data[5]
	if owner != human or rev != B.g_worldRevision or turn != B.gc.getGame().getGameTurn():
		return 0
	if result.getButtonClicked() == 0:
		value = plain(u"\n".join([result.getEditBoxString(i) or u"" for i in range(NATIVE_ROWS)]).rstrip(u"\n"))
		if insert:
			key = draftKey(rev, human, seat, room)
			text, n = drafts.get(key, (u"", 0))
			limit = room and room[1] and ORDER_LIMIT or B.Live.CHAT_LIMIT
			if len(text) + len(value) <= limit:
				drafts[key] = (text[:n] + value + text[n:], n+len(value))
			else:
				B.Live.notice(u"Not inserted. This would exceed the message limit.")
		else:
			error = send(B, human, seat, value, rev, turn)
			if error:
				B.Live.notice(error)
	if insert:
		display(human, seat, False, False, room)
	return 0


def display(human, seat, history, pilot=False, room=None, chooseGroup=False):
	global _window
	B = bridge()
	if not playable(B, human) or active():
		return
	if pilot and (history or seat is not None or not B.Pilot.enabled(B)):
		return
	if seat is not None and not B.Live.valid(B, human, seat):
		return
	try:
		_window = Window(B, human, seat, history, pilot, room)
		_window.show()
		if chooseGroup:
			_window.beginPick(True)
	except Exception, err:
		B.log("Chat screen unavailable: %s" % err)
		if active():
			_window.close()
		if pilot:
			B.Live.notice(u"Could not open private orders. Try Orders again on the map.")
		elif room is not None or chooseGroup or targets.get((B.g_worldRevision,human,seat),seat) != seat:
			B.Live.notice(u"Could not reopen your addressed draft. Try Chat again on the map.")
		elif not history:
			native(B, human, seat, False)
		else:
			B.Live.notice(u"Could not open correspondence. Try again on the map.")


def compose(human, seat=None):
	display(human, seat, False)


def composeGroup(human, alliance_id, order=False, targets=None):
	"""Open exactly the requested room. No native public fallback on errors."""
	B = bridge()
	if not playable(B, human) or active():
		return
	if alliance_id is None and order:
		raise ValueError("Orders require an alliance.")
	if alliance_id is None and targets is None:
		display(human, None, False, chooseGroup=True)
		return
	if alliance_id is not None:
		targets = B.Group.recipients(B, human, alliance_id)
	audience = tuple(sorted(set(targets)))
	if not audience:
		raise ValueError("No other members are available.")
	if alliance_id is None and [i for i in audience if not B.Live.valid(B, human, i)]:
		raise ValueError("One or more leaders are unavailable.")
	display(human, None, False, False, (alliance_id, bool(order), audience))


def showOrders(human):
	display(human, None, False, True)


def showHistory():
	display(bridge().gc.getGame().getActivePlayer(), None, True)

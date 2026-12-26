"""The active human's turn log, kept outside every GPT seat and briefing.

The DLL copies the human's native queue. Never reconstruct it from the
omniscient replay, another player's turn log, or a controller transcript.
"""
import os
import re
import time

_labels = (u"Game", u"Notice", u"Major event", u"Event", u"Chat", u"Combat", u"Quest")
_markup = re.compile(ur"</?(?:font|color|link|img|highlight|u|b|i)(?:[ =][^<>]*)?>", re.I)
_state = {}
_lastPoll = None


def reset():
	global _lastPoll
	_state.clear()
	_lastPoll = None


def _plain(value):
	if not isinstance(value, basestring):
		return u""
	if not isinstance(value, unicode):
		value = value.decode("latin-1")
	text = _markup.sub(u"", value).replace(u"<", u"(").replace(u">", u")")
	return text.replace(u"\x00", u"").strip()


def _active(B):
	if not B.gameReady():
		return None
	game = B.gc.getGame()
	i = game.getActivePlayer()
	if game.isGameMultiPlayer() or not 0 <= i < B.gc.getMAX_CIV_PLAYERS():
		return None
	p = B.gc.getPlayer(i)
	if p.isHuman() and p.isAlive():
		return int(i)
	return None


def _warn(B):
	if not _state.get("warned"):
		_state["warned"] = True
		try:
			B.log("Local turn history may be incomplete. Play can continue.")
		except Exception:
			pass


def _apply(data):
	turn = data.get("turn")
	if not isinstance(turn, (int, long)) or turn < 0:
		return
	if data.get("rewind_to") == turn:
		_state["rows"] = [r for r in _state["rows"] if r[0] < turn]
		_state["seen"] = dict([(k,v) for k,v in _state["seen"].items() if k[0] < turn])
		_state["snapshot"] = None
		return
	text = _plain(data.get("text"))
	if not text:
		return
	kind = data.get("kind")
	if isinstance(kind, (int, long)) and 0 <= kind < len(_labels):
		title = _labels[kind]
		key = (turn, kind, text)
		_state["seen"][key] = _state["seen"].get(key, 0) + 1
	else:
		title = _plain(data.get("label")) or u"Civ4-GPT"
	rows = _state["rows"]
	rows.append((turn, _plain(data.get("time")), _state["human"], len(rows), title, text))


def _open(B, human):
	path = os.path.join(B.OUT_DIR, "human-notices-%d.jsonl" % human)
	key = (path, B.g_worldRevision)
	if _state.get("key") == key:
		return
	_state.clear()
	_state.update({"key":key, "path":path, "human":human, "rows":[], "seen":{}, "snapshot":None})
	if not os.path.isfile(path):
		return
	f = open(path, "rb")
	try:
		for line in f:
			_state["brokenTail"] = not line.endswith("\n")
			try:
				entry = B.fromJson(line)
				if isinstance(entry, dict):
					_apply(entry)
			except Exception:
				# A partially written row must not hide the rest of the archive.
				continue
	finally:
		f.close()


def _append(B, entries):
	if not entries:
		return
	for entry in entries:
		_apply(entry)
	if _state.get("blocked"):
		return
	try:
		B.ensureDir()
		buf = "".join([B.toJson(e) + "\n" for e in entries])
		f = open(_state["path"], "ab")
		try:
			if _state.get("brokenTail"):
				f.write("\n")
				_state["brokenTail"] = False
			f.write(buf)
		finally:
			f.close()
	except Exception:
		_state["blocked"] = True
		_warn(B)


def rewind(B, now):
	"""Keep the previous branch on disk but omit it from subsequent views."""
	try:
		human = _active(B)
		if human is None or now != B.gc.getGame().getGameTurn():
			return
		_open(B, human)
		_append(B, [{"turn":now, "rewind_to":now}])
	except Exception:
		_warn(B)


def note(B, human, text, label=u"Civ4-GPT"):
	"""Record a notice or agreed terms already presented to the local player."""
	try:
		if human is None or _active(B) != human or not _plain(text):
			return
		_open(B, human)
		_append(B, [{"turn":int(B.gc.getGame().getGameTurn()), "time":time.strftime("%H:%M:%S"),
			"label":_plain(label), "text":_plain(text)}])
	except Exception:
		_warn(B)


def capture(B):
	try:
		human = _active(B)
		if human is None:
			return
		_open(B, human)
		game = B.gc.getGame()
		if not hasattr(game, "civaiTurnLog"):
			return
		turn = game.getGameTurn()
		current = game.civaiTurnLog()
		if _state["snapshot"] == current:
			return
		# Native entries carry a turn, not a wall clock. Do not assign the
		# moment of loading a save to messages already present in it.
		stamp = u""
		if _state["snapshot"] is not None:
			stamp = time.strftime("%H:%M:%S")
		counts, pending = {}, []
		for t, kind, raw in current:
			if not (0 <= t <= turn and 0 <= kind < len(_labels)):
				continue
			text = _plain(raw)
			if not text:
				continue
			# The same combat line can genuinely occur several times.
			key = (t, kind, text)
			counts[key] = counts.get(key, 0) + 1
			if counts[key] > _state["seen"].get(key, 0):
				pending.append({"turn":t, "time":stamp, "kind":kind, "text":text})
		_append(B, pending)
		_state["snapshot"] = current
	except Exception:
		_warn(B)


def poll(B):
	global _lastPoll
	now = time.clock()
	if _lastPoll is not None and 0 <= now - _lastPoll < 1.0:
		return
	_lastPoll = now
	capture(B)


def messages(B, human):
	try:
		if human is None or _active(B) != human:
			return []
		_open(B, human)
		capture(B)
		now = B.gc.getGame().getGameTurn()
		rows = [r for r in _state["rows"] if r[0] <= now]
		rows.sort(key=lambda r:(r[0], r[3]), reverse=True)
		return rows
	except Exception:
		_warn(B)
		return []

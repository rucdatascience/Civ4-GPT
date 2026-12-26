"""Run human-only history through the bridge's real Python 2.4 JSON codec."""
import os
import shutil
import sys
import tempfile
import types


class Context:
	turn = 12
	active = 0
	multi = False
	alive = True
	calls = 0
	def getGame(self):
		return self
	def isFinalInitialized(self):
		return True
	def getActivePlayer(self):
		return self.active
	def getGameTurn(self):
		return self.turn
	def getMAX_CIV_PLAYERS(self):
		return 3
	def getPlayer(self, i):
		assert i == self.active
		return self
	def isGameMultiPlayer(self):
		return self.multi
	def isHuman(self):
		return self.active == 0
	def isAlive(self):
		return self.alive
	def civaiTurnLog(self):
		self.calls += 1
		return self.queue[:]


def verify(B, N):
	g = B.gc
	path = os.path.join(B.OUT_DIR, "human-notices-0.jsonl")
	def view():
		return [r[5] for r in N.messages(B, 0)]
	event = (12, 5, u"Defeated a <color=255,20,20,255>tank</color>.")
	g.queue = [(10, 2, u"New age"), event, event, (13, 0, u"Future")]
	N.reset()
	N.poll(B)
	N.poll(B)
	assert g.calls == 1
	rows = N.messages(B, 0)
	assert len(rows) == 3 and rows[0][4] == u"Combat"
	assert rows[0][1] == u"" and rows[0][0] == 12
	assert view() == [u"Defeated a tank.", u"Defeated a tank.", u"New age"]
	g.queue.append(event)
	assert view().count(u"Defeated a tank.") == 3
	N.note(B, 1, u"Secret", u"GPT")
	assert not N.messages(B, 1)
	g.multi = True
	assert not view()
	g.multi = False
	g.alive = False
	assert not view()
	g.alive = True
	g.active = 1
	assert not N.messages(B, 1)
	g.active = 0
	assert not [r for r in os.listdir(B.OUT_DIR) if r.startswith("p")]
	assert "Secret" not in open(path,"rb").read()
	# Expiring native messages survive a restart. Overlay notices have no
	# native event id, so even two visually identical ones are meaningful.
	g.queue = []
	N.note(B, 0, u"Peace <tag>\n\u548c\u5e73", u"<font=4>Deal</font>")
	N.note(B, 0, u"Peace <tag>\n\u548c\u5e73", u"Deal")
	N.reset()
	rows = N.messages(B, 0)
	assert len(rows) == 6 and rows[0][4:] == (u"Deal",u"Peace (tag)\n\u548c\u5e73")
	assert rows[0][3] > rows[1][3]
	g.queue = [event]
	assert len(view()) == 6
	g.turn = 13
	N.note(B, 0, u"On discarded branch", u"Notice")
	g.turn = 12
	B.g_worldRevision = "branch2"
	N.rewind(B, 12)
	g.queue = [(10, 2, u"New age"), event]
	assert view() == [u"Defeated a tank.", u"New age"]
	g.turn = 14
	g.queue = [(14, 3, u"New event")]
	assert view() == [u"New event", u"Defeated a tank.", u"New age"]
	f = open(path, "ab")
	try:
		f.write("broken line\n{")
	finally:
		f.close()
	N.reset()
	N.note(B, 0, u"Recovered", u"News")
	N.reset()
	assert view() == [u"Recovered", u"New event", u"Defeated a tank.", u"New age"]
	# Logging failure must leave the game and in-memory history available.
	B.OUT_DIR = os.path.join(B.OUT_DIR, "separate")
	g.queue = []
	assert not view()
	def unavailable():
		raise IOError("disk full")
	B.ensureDir = unavailable
	N.note(B, 0, u"Still playing", u"Notice")
	assert view() == [u"Still playing"]
	N.reset()


parent = os.path.realpath(tempfile.gettempdir())
home = os.path.realpath(tempfile.mkdtemp(prefix="civai-notices-", dir=parent))
saved = dict([(key, sys.modules.get(key)) for key in ("ClaudeBridge", "CvPythonExtensions")])
oldRoot = os.environ.get("CIVAI_BRIDGE_DIR")
sys.path.insert(0, os.environ["CIVAI_VERIFY_PLUGIN"])
try:
	os.environ["CIVAI_BRIDGE_DIR"] = home
	ext = types.ModuleType("CvPythonExtensions")
	ext.CyGlobalContext = Context
	sys.modules["CvPythonExtensions"] = ext
	B = types.ModuleType("ClaudeBridge")
	sys.modules["ClaudeBridge"] = B
	B.__file__ = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "ClaudeBridge.py")
	execfile(B.__file__, B.__dict__)
	import CivaiNotices
	verify(B, CivaiNotices)
	print "Human turn log verified, including duplicate notices, privacy, persistence, rewind and disk errors."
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
	if os.path.dirname(home) == parent and os.path.basename(home).startswith("civai-notices-"):
		shutil.rmtree(home)

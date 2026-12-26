"""Exercise the journal against real bridge JSON codecs and isolated archives."""
import os
import shutil
import sys
import tempfile
import types


class Context:
	def getGame(self):
		return self
	def isGameMultiPlayer(self):
		return False
	def getActivePlayer(self):
		return 0
	def getGameTurn(self):
		return 100
	def getPlayer(self, i):
		return self
	def getCivilizationShortDescription(self, language):
		return u"Rome"
	def getMAX_CIV_PLAYERS(self):
		return 18


def verify(B, journal, home):
	def write(path, rows):
		path = os.path.join(home, path)
		os.makedirs(os.path.dirname(path))
		f = open(path, "wb")
		try:
			for d in rows:
				f.write(B.toJson(d)+"\n")
			f.write("{incomplete")
		finally:
			f.close()
	def read(category="all"):
		return list(journal.stream(B, 0, category))
	def text(rows):
		return "\n".join([r[4]+r[5] for r in rows])
	write("bridge/p1/events.jsonl", [
		{"kind":"proposal", "turn":94, "time":"10:00:01", "text":"Open borders?"},
		{"kind":"combat", "turn":95, "winner":"discarded"},
		{"kind":"rewind", "turn":95, "to_turn":95},
		{"kind":"deal_done", "turn":96, "time":"10:00:01", "got":["iron"], "with":"<test>"},
		{"kind":"new_kind", "turn":99, "time":"10:00:00", "note":"unknown event"},
		{"kind":"war_declared", "turn":101, "team":"future"}])
	write("bridge/p2/events.jsonl", [
		{"kind":"revolt", "turn":100, "time":"11:00:00", "subject":2, "master":1}])
	write("bridge/research/engine.jsonl", [
		{"kind":"event", "turn":91, "data":{"event":"combatResult","winner":"discarded"}},
		{"kind":"branch", "turn":92, "data":{"reason":"new"}},
		{"kind":"event", "turn":93, "actor":"human", "player":0, "data":{"event":"unitMove","to":[2,3]}},
		{"kind":"event", "turn":95, "data":{"event":"techAcquired","tech":"discarded"}},
		{"kind":"branch", "turn":95, "data":{"reason":"load"}},
		{"kind":"event", "turn":96, "actor":"native_ai", "player":3, "data":{"event":"cityBuilt","city":{"owner":3}}},
		{"kind":"tribute_complied", "turn":97, "actor":"gpt", "player":2,
			"data":{"master":1,"subject":2,"item":{"kind":"city","name":"Tribute Port"}}},
		{"kind":"snapshot", "turn":99, "data":{"bulk":"x" * 120000}},
		{"kind":"deal", "turn":99, "actor":"engine", "data":{"first":0,"second":2,"second_gives":["peace"]}},
		{"kind":"event", "turn":99, "time_ms":1700000000000L, "data":{"event":"combatResult","winner":{"owner":2}}}])
	write("research/gpt.jsonl", [
		{"kind":"world", "turn":92, "world_revision":"A"},
		{"kind":"tool_request", "turn":93, "world_revision":"A", "player":2, "command":"build","args":{"item":"forge"}},
		{"kind":"tool_request", "turn":95, "world_revision":"A", "player":2, "command":"move","args":{"item":"discarded"}},
		{"kind":"world", "turn":95, "world_revision":"B"},
		{"kind":"model_request", "turn":96, "player":2, "prompt":"confidential"},
		{"kind":"model_response", "turn":96, "player":2, "usage":{"total_tokens":999}, "output":"confidential"},
		{"kind":"model_error", "turn":96, "player":2, "reason":"timeout"},
		{"kind":"tool_request", "turn":97, "player":2, "seq":10, "command":"move",
			"args":{"x":5,"y":7,"authorization":"confidential","prompt":"confidential"}},
		{"kind":"tool_result", "turn":97, "player":2, "tool_id":10, "command":"move","ok":True,"result":{"done":True}},
		{"kind":"order_result", "turn":97, "player":2, "command":"move","outcome":"acknowledged"},
		{"kind":"turn_outcome", "turn":98, "player":2, "confirmed_orders":7},
		{"kind":"tool_request", "turn":99, "timestamp":"2026-12-25T13:52:49.609Z", "player":2,
			"command":"live_reply","args":{"text":"Counteroffer","api_key":"confidential"}},
		{"kind":"tool_request", "turn":99, "command":"say", "args":{"text":"sk-abcdefghijklmnopqrstuvwxyz"}}])
	allRows = read()
	assert [r[0] for r in allRows] == sorted([r[0] for r in allRows], reverse=True)
	assert allRows[0][0:3] == (100, "11:00:00", 2)
	assert [r for r in allRows if "live reply" in r[4] and len(r[1]) == 8]
	allText = text(allRows)
	for term in ("Observed by", "new kind", "Engine", "Native AI", "GPT", "Human", "(test)", "forge", "999",
		"Attempt #10", "receipt #10", "acknowledged", "confirmed orders=7", "timeout", "Counteroffer"):
		assert term in allText, term
	for term in ("discarded", "future", "confidential", "<test>", "sk-abc", "snapshot"):
		assert term not in allText, term
	for category, term in [("war","combat result"),("diplomacy","Open borders?"),("diplomacy","Counteroffer"),
			("diplomacy","tribute complied"),("empire","Tribute Port"),
			("empire","city built"),("orders","unit move"),("orders","receipt #10")]:
		filtered = text(read(category))
		assert term in filtered and "discarded" not in filtered and "future" not in filtered
	assert "combat result" not in text(read("diplomacy"))
	assert not list(journal.stream(B, 1, "all"))
	partial = journal.stream(B, 0)
	partial.next()
	B.g_worldRevision = "changed"
	assert not list(partial)


home = tempfile.mkdtemp(prefix="civai-journal-")
previous = sys.modules.get("CvPythonExtensions")
oldRoot = os.environ.get("CIVAI_BRIDGE_DIR")
sys.path.insert(0, os.environ["CIVAI_VERIFY_PLUGIN"])
try:
	os.environ["CIVAI_BRIDGE_DIR"] = os.path.join(home, "bridge")
	ext = types.ModuleType("CvPythonExtensions")
	ext.CyGlobalContext = Context
	sys.modules["CvPythonExtensions"] = ext
	import CivaiJournal
	B = types.ModuleType("ClaudeBridge")
	B.__file__ = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "ClaudeBridge.py")
	execfile(B.__file__, B.__dict__)
	B.gameReady = B.seatsConfigured = lambda: True
	B.humanPlayers = lambda: [0]
	verify(B, CivaiJournal, home)
	print "Verified lazy research journal, filters, branches, receipts, privacy and partial writes."
finally:
	sys.path.pop(0)
	if previous is None:
		del sys.modules["CvPythonExtensions"]
	else:
		sys.modules["CvPythonExtensions"] = previous
	if oldRoot is None:
		del os.environ["CIVAI_BRIDGE_DIR"]
	else:
		os.environ["CIVAI_BRIDGE_DIR"] = oldRoot
	if os.path.basename(home).startswith("civai-journal-") and os.path.dirname(os.path.realpath(home)) == os.path.realpath(tempfile.gettempdir()):
		shutil.rmtree(home)

"""Run the actual group, council, negotiation, history and bridge code with BtS 2.4."""
import os
import sys
import shutil
import tempfile
import types


class Seat:
	def __init__(self,i): self.i = i
	def isAlive(self): return True
	isEverAlive = isTurnActive = isAlive
	def isMinorCiv(self): return False
	def isHuman(self): return self.i == 0
	def isClaude(self): return self.i in [1,2,3,4]
	def getTeam(self): return self.i
	def isHasMet(self,t): return self.i != 4 and t != 4
	def isAtWar(self,t): return False
	def getName(self): return u"Leader %d" % self.i
	def getCivilizationShortDescription(self,n): return u"Civ %d" % self.i


class World:
	raw = "scenario"
	def getGame(self): return self
	def getGameTurn(self): return 11
	def getTurnYear(self,t): return t
	def getActivePlayer(self): return 0
	def isGameMultiPlayer(self): return False
	def getMAX_CIV_PLAYERS(self): return 6
	def getPlayer(self,i): return Seat(i)
	getTeam = getPlayer
	def getScriptData(self): return self.raw
	def setScriptData(self,text): self.raw = text
	def addImmediateMessage(self,line,unused): messages.append(line)


def dispatch(i,cmd,args):
	B.g_dispatchSeat[0] = i
	try:
		return B.asSeatOf(i,B.COMMANDS[cmd],args)
	finally:
		B.g_dispatchSeat[0] = None


def reject(i,cmd,args):
	try:
		dispatch(i,cmd,args)
	except ValueError:
		return
	raise AssertionError("Invalid group action was accepted.")


def verify():
	rev = B.g_worldRevision
	G,L,A = B.Group,B.Live,B.Alliance
	assert G.send(B,0,[1,4],u"Unmet",rev,11)
	assert G.send(B,0,[1,5],u"Stock AI",rev,11)
	assert G.send(B,0,[],u"Nobody",rev,11)
	assert G.send(B,0,[1,2],u"Old",rev,10)
	assert not G.history(B,0)
	L.history[(1,0)] = [{"response":"PRIVATE"}]
	assert not G.send(B,0,[2,1],u"@all Hold the port",rev,11)
	assert sorted(L.pending) == [1,2]
	t1,t2 = L.pending[1]["id"],L.pending[2]["id"]
	d = dispatch(1,"live_read",{"id":t1})
	assert d["group"] == [0,1,2] and d["message"] == "Hold the port"
	assert "PRIVATE" not in B.toJson(d) and "recent_diplomacy" not in d and "catalog" not in d
	assert dispatch(1,"live_reply",{"id":t1,"decision":"counter","text":"Terms"}).get("retry")
	assert dispatch(1,"live_reply",{"id":t1,"decision":"reply","text":"Arriving."})["delivered"]
	assert dispatch(2,"live_read",{"id":t2})["recent"][-1] == {"from":1,"text":"Arriving."}
	assert len(dispatch(2,"chat",{})) == 2 and not dispatch(3,"chat",{})
	assert len(B.Chat.messages(B,0)) == 2
	assert len(G.history(B,0,None,False,None,[1,2])) == 2
	assert not G.history(B,0,None,False,None,[2,3])
	assert dispatch(1,"group_say",{"targets":[2,3],"text":"Private meeting"})["group"] == [1,2,3]
	assert len(G.history(B,0)) == 2 and len(G.history(B,0,None,True)) == 3
	for audience in ({"targets":[]},{"targets":None},{"targets":[2,2]},{"all":1},{"all":True,"targets":[2]},{"alliance":0},{"targets":[2,True]}):
		audience["text"] = "Never broadcast"
		reject(1,"group_say",audience)
	assert not G.send(B,0,None,u"@all Gather",rev,11)
	assert L.pending[2]["id"] == t2 and sorted(L.pending) == [1,2,3]
	assert G.history(B,0)[0][5] == u"Gather"
	L.reset()
	p = G.action(B,0,{"op":"propose","kind":"both","targets":[1,2]})["id"]
	assert dispatch(1,"alliance",{"op":"list"})["alliances"][0]["invited"] == [1]
	assert not dispatch(3,"alliance",{"op":"list"})["alliances"]
	reject(1,"group_say",{"alliance":p,"text":"Still outside"})
	for i in (1,2):
		dispatch(i,"alliance",{"op":"accept","id":p})
		dispatch(i,"alliance",{"op":"vote","id":p,"candidate":0})
	assert A.view(B,0)[0]["leader"] == 0
	assert not G.send(B,0,None,u"@all Guard the strait",rev,11,p,True)
	assert A.view(B,2)[0]["orders"][0]["text"] == "Guard the strait"
	assert not A.view(B,3)
	assert dispatch(2,"inbox",{"since":0})["events"][-1]["kind"] == "alliance_update"
	assert not G.send(B,0,None,u"Who has ships?",rev,11,p)
	t1 = L.pending[1]["id"]
	dispatch(2,"alliance",{"op":"leave","id":p})
	reject(1,"live_reply",{"id":t1,"decision":"reply","text":"Stale audience"})
	assert G.recipients(B,0,p) == [1]
	reject(2,"group_say",{"alliance":p,"text":"Outsider"})
	assert [r for r in G.history(B,0,None,False,p) if u"Guard the strait" in r[5]]
	G.rewind(B,11)
	assert not G.history(B,0,None,True)


home = tempfile.mkdtemp(prefix="civai-group-")
original = sys.modules["ClaudeBridge"]
try:
	B = types.ModuleType("ClaudeBridge")
	sys.modules["ClaudeBridge"] = B
	B.__file__ = original.__file__
	execfile(B.__file__,B.__dict__)
	B.OUT_DIR = home
	B.gc = World()
	messages = []
	B.CyInterface = lambda:B.gc
	B.realName = lambda i:Seat(i).getName()
	B.gameReady = B.engineReady = B.engineControl = B.selectionReady = B.seatsConfigured = lambda:True
	B.agentPlayers = lambda:[1,2,3,4]
	B.noteAttention = lambda kind:None
	B.research = lambda *args:None
	B.Live.reset()
	B.actAs(None)
	verify()
	print "Python 2.4 verified scoped group chat, live replies, authenticated commands, history and rewind."
finally:
	sys.modules["ClaudeBridge"] = original
	original.Live.reset()
	if os.path.basename(home).startswith("civai-group-"):
		shutil.rmtree(home)

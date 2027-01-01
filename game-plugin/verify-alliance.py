"""Exercise the saved charter, ballots and actual changeWar queue in BtS Python."""
from ClaudeBridge import fromJson,toJson
import CivaiAlliance as A
import CivaiOrbit as O
import CivaiUltimatum as T


class Stub:
	def __init__(self,**kw): self.__dict__.update(kw)


class Game:
	turn = 45
	raw = "scenario\x0a\xfe"
	fail = False
	def getGameTurn(self): return self.turn
	def getActivePlayer(self): return 0
	def getScriptData(self): return self.raw
	def setScriptData(self,value):
		if not self.fail: self.raw = value
	def isGameMultiPlayer(self): return False


class Player:
	alive,active = True,True
	def __init__(self,i): self.i = i
	def isAlive(self): return self.alive
	def isMinorCiv(self): return False
	def getTeam(self): return (self.i+1)%6
	def isHuman(self): return self.i == 0
	def isClaude(self): return 0 < self.i < 5
	def isTurnActive(self): return self.active


class Team:
	def __init__(self,i): self.i = i
	def isHuman(self): return self.i == 1
	def getLeaderID(self): return (self.i-1)%6
	def isHasMet(self,t): return set([self.i,t]) not in unmet
	def isDefensivePact(self,t): return set([self.i,t]) in pacts
	def isVassal(self,t): return (self.i,t) in vassals
	def isAtWar(self,t): return set([self.i,t]) in battles
	def canDeclareWar(self,t): return not self.isAtWar(t) and self.i not in blocked and self.isHasMet(t)


def change(a,b):
	battles.append(set([a,b]))
	A.war(B,True,a,b)


def declare(args):
	seat = acting[0]
	target = args["player"]
	assert 0 < seat < 5 and players[seat].isAlive()
	assert teams[team(seat)].canDeclareWar(team(target))
	declared.append((seat,target))
	change(team(seat),team(target))


def asSeat(seat, fn, *args):
	prev = acting[0]
	acting[0] = seat
	try: return fn(*args)
	finally: acting[0] = prev


def act(seat,op,**args):
	args["op"] = op
	if seat == 0:
		return A.act(B,seat,args)
	return asSeat(seat,A.act,B,seat,args)


def reject(fn,*args,**kwargs):
	raw = game.raw
	count = len(notes)
	try:
		fn(*args,**kwargs)
	except ValueError:
		assert game.raw == raw and count == len(notes)
		return
	raise AssertionError("Expected rejection.")


def charter(kind,members):
	key = act(members[0],"propose",kind=kind,targets=members[1:])["id"]
	for i in members[1:]:
		act(i,"accept",id=key)
	return key


def row(seat,key):
	return [r for r in A.view(B,seat) if r["id"] == key][0]


def fresh():
	game.raw = "scenario\x0a\xfe"
	A.reset()
	del declared[:],battles[:],blocked[:],notes[:],unmet[:]
	del pacts[:],vassals[:]
	for p in players:
		p.alive = True


game = Game()
players = [Player(i) for i in range(6)]
teams = [Team(i) for i in range(6)]
gc = Stub(getPlayer=lambda i:players[i],getTeam=lambda t:teams[t],getGame=lambda:game,
	getMAX_CIV_PLAYERS=lambda:6,getMAX_CIV_TEAMS=lambda:6)
acting = [None]
declared,battles,blocked,notes,unmet = [],[],[],[],[]
pacts,vassals = [],[]
team = lambda i: players[i].getTeam()
B = Stub(gc=gc,Tribute=T,Orbit=O,gameReady=lambda:True,g_worldRevision="branch",fromJson=fromJson,toJson=toJson,
	Pilot=Stub(enabled=lambda B:False,acting=lambda B,s:False),isAgent=lambda s:0 < s < 5,selectionReady=lambda:True,
	engineControl=lambda:True,g_dispatchSeat=acting,getClaudePlayer=lambda:acting[0],realName=lambda s:u"Leader %d" % s,
	Group=Stub(notify=lambda B,ids,text,ident:notes.append((ids,text,ident))),log=lambda s:None,
	asSeatOf=asSeat,cmdWar=declare)

fresh()
T._store(B,4,{"token":"original"})
O._write(B,O._read(B))
suffix = game.raw[game.raw.index(O.MARK):]
for targets in ([],[0],[1,1],[1,True],[1,6],[1,5],["1"],[1,-1]):
	reject(act,0,"propose",kind="both",targets=targets)
unmet.append(set([team(1),team(2)]))
reject(act,0,"propose",kind="both",targets=[1,2])
del unmet[:]
reject(act,0,"propose",kind="all",targets=[1])
reject(A.act,B,1,{"op":"propose","kind":"both","targets":[3]})
players[0].active = False
reject(act,0,"propose",kind="both",targets=[1])
players[0].active = True
game.fail = True
reject(act,0,"propose",kind="both",targets=[1])
game.fail = False
k = act(0,"propose",kind="both",targets=[1,2,3])["id"]
assert game.raw.startswith("scenario\x0a\xfe"+A.MARK) and game.raw.endswith(suffix)
assert row(1,k)["invited"] == [1] and not A.view(B,4)
reject(act,0,"propose",kind="both",targets=[3,2,1])
reject(act,4,"accept",id=k)
reject(act,1,"vote",id=k,candidate=0)
reject(act,0,"vote",id=k,candidate=0)
reject(act,1,"invite",id=k,targets=[4])
reject(act,1,"accept",id=True)
act(1,"accept",id=k)
act(2,"accept",id=k)
act(0,"vote",id=k,candidate=1)
assert not row(3,k)["votes"] and row(1,k)["leader"] == -1
reject(act,2,"vote",id=k,candidate=3)
act(2,"vote",id=k,candidate=1)
assert row(0,k)["leader"] == 1
reject(act,0,"order",id=k,text=u"Invalid leader")
reject(act,1,"order",id=k,text=u"@all   ")
reject(act,1,"order",id=k,text=u"x"*801)
act(1,"order",id=k,text=u"@all Hold <position> \u5907\u6218")
assert notes[-1][0] == [0,1,2] and notes[-1][2] == k
assert row(0,k)["orders"][0]["text"] == u"Hold (position) \u5907\u6218"
assert not row(3,k)["orders"]
act(3,"decline",id=k)
assert not A.view(B,3)
act(2,"invite",id=k,targets=[3])
act(3,"accept",id=k)
assert not row(3,k)["orders"] and row(1,k)["orders"]
archive = game.raw
act(2,"leave",id=k)
act(1,"invite",id=k,targets=[2])
act(2,"accept",id=k)
assert not row(2,k)["orders"] and row(0,k)["orders"]  # re-entry does not restore withdrawn orders
for n in range(4):
	act(1,"order",id=k,text=u"Sector %d" % n)
assert [o["text"] for o in row(2,k)["orders"]] == ["Sector 1","Sector 2","Sector 3"]
game.raw = archive
A.reset()
act(2,"vote",id=k,candidate=1)
act(2,"vote",id=k,candidate=0)
act(0,"vote",id=k,candidate=0)
assert row(2,k)["leader"] == 1
act(3,"vote",id=k,candidate=0)
assert row(2,k)["leader"] == 0 and not row(2,k)["orders"]
reject(act,1,"order",id=k,text=u"old leader")
act(0,"order",id=k,text=u"guard")
act(0,"leave",id=k)
assert row(3,k)["members"] == [1,2,3] and row(3,k)["leader"] == -1
assert not row(3,k)["orders"] and not A.view(B,0)
act(2,"leave",id=k)
act(1,"leave",id=k)
assert row(3,k)["members"] == [3]
act(3,"invite",id=k,targets=[2])
act(3,"leave",id=k)
assert not A.view(B,2)
game.raw = archive
A.reset()
assert act(2,"status")[0]["orders"] and row(2,k)["leader"] == 1
T._store(B,4,{"token":"updated"})
O._write(B,O._read(B))
game.turn += 2
assert row(1,k)["orders"]
game.turn += 1
A.tick(B)
assert not row(1,k)["orders"] and T._load(B)[1]["4"]["token"] == "updated"
players[1].alive = False
A.dirty()
A.tick(B)
assert row(0,k)["members"] == [0,2,3] and row(0,k)["leader"] == -1
game.raw = "original"+A.MARK+"{}"
reject(act,0,"propose",kind="defense",targets=[3])
game.raw = archive.replace('"members":[0,1,2,3]', '"members":[0,1,2,999]')
reject(A.view,B,0)

# Check both directions on real team IDs, including a native opponent.
for kind in ("offense","defense","both"):
	for attacking in (False,True):
		fresh()
		k = charter(kind,[1,0,2,3])
		blocked.append(team(3))
		if attacking: change(team(1),team(5))
		else: change(team(5),team(1))
		assert not declared
		A.tick(B)
		A.tick(B)
		if kind == "both" or (kind=="offense") == attacking:
			assert declared == [(2,5)] and [a for a,t,i in notes if "personally" in t]
		else:
			assert not declared

fresh()
key = charter("offense",[0,1])
other = charter("both",[1,2])
change(team(0),team(5))
A.tick(B)
A.tick(B)
assert declared == [(1,5)]  # no recursive chain through second pact
fresh()
key = charter("defense",[0,1,2])
other = charter("both",[1,3])
change(team(3),team(0))
act(2,"leave",id=key)
A.tick(B)
assert not declared  # conflicting membership and voluntary exit
fresh()
key = charter("defense",[0,1,2])
other = charter("both",[1,3])
vassals.append((team(5),team(3)))
pacts.append(set([team(5),team(2)]))
change(team(5),team(0))
A.tick(B)
assert not declared  # the target's master is an ally, the other seat has a native pact
fresh()
key = charter("defense",[0,1,2])
unmet.append(set([team(5),team(2)]))
change(team(5),team(0))
A.tick(B)
assert declared == [(1,5)] and not [s for audience,s,i in notes if 2 in audience and "Leader 5" in s]
fresh()
key = charter("offense",[0,1,2])
change(team(0),team(5))
del battles[:]
A.war(B,False,team(5),team(0))
change(team(5),team(0))
A.tick(B)
assert not declared  # the second war is defensive, not offensive
fresh()
key = charter("both",[0,1,2,3])
change(team(3),team(0))
A.tick(B)
assert row(0,key)["members"] == [0,1,2] and declared == [(1,3),(2,3)]
fresh()
key = charter("both",[0,1,2])
change(team(0),team(5))
del battles[:]
A.war(B,False,team(0),team(5))
A.tick(B)
assert not declared
change(team(0),team(5))
A.reset()
A.tick(B)
assert not declared
A.reset()
print "Python 2.4 verified alliance membership, privacy, succession, directives, war commitments and save isolation."

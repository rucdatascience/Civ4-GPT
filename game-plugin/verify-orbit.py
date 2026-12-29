"""Test the actual bridge JSON and satellite rules inside BtS Python 2.4."""
import CivaiOrbit as O
import CivaiUltimatum as U
from ClaudeBridge import toJson, fromJson, validateArguments


class Stub:
	def __init__(self,**kw):
		self.__dict__.update(kw)


def reject(fn,*args):
	try:
		fn(*args)
	except ValueError:
		return
	raise AssertionError("Operation should have been rejected.")


class Plot:
	def __init__(self):
		self.count = [0,0,0]
	def getVisibilityCount(self,t):
		return self.count[t]
	def changeVisibilityCount(self,t,d,i):
		assert i == -1 and self.count[t]+d >= 0
		self.count[t] += d
	def isNone(self):
		return False


class City:
	def __init__(self):
		self.queue = [-1]
		self.disorder = False
	def getOwner(self): return 0
	def getTeam(self): return 1
	def getName(self): return u"Alpha"
	def getID(self): return 210
	def getX(self): return 2
	def getY(self): return 3
	def isNone(self): return False
	def getProductionProcess(self): return self.queue[0]
	def getYieldRate(self,kind): return 80
	def isDisorder(self): return self.disorder
	def canMaintain(self,i,again): return i in (3,4)
	def pushOrder(self,t,i,ai,save,pop,append,force):
		assert t==3 and not (save or pop or append or force)
		self.queue.insert(0,i)
	def popOrder(self,k,finish,choose):
		assert not finish and choose and k==0
		self.queue.pop(0)


class Player:
	def __init__(self,i):
		self.i = i
	def getTeam(self): return (1,2,0)[self.i]
	def isAlive(self): return True
	def isHuman(self): return self.i == 0
	def isTurnActive(self): return True
	def getCivilizationShortDescription(self,index): return u"Civ %d" % self.i
	def firstCity(self,x):
		if self.i == 0: return city,1
		return None,1
	def nextCity(self,i,x): return None,1


class Game:
	raw = "scenario data"
	fail = False
	def isGameMultiPlayer(self): return False
	def isFinalInitialized(self): return True
	def getActivePlayer(self): return 0
	def getScriptData(self): return self.raw
	def setScriptData(self,s):
		if not self.fail: self.raw = s
	def getGameSpeedType(self): return 0


g = Game()
city = City()
teams = [Stub(war=False,tech=False) for i in range(3)]
def team(i):
	t = teams[i]
	return Stub(isAtWar=lambda j:t.war, isHasTech=lambda k:t.tech, isHasMet=lambda j: i!=0 and j!=0)
tiles = dict([((x,y),Plot()) for x in range(12) for y in range(10)])
m = Stub(getGridWidth=lambda:12,getGridHeight=lambda:10,isWrapX=lambda:True,isWrapY=lambda:False,
	plot=lambda x,y:tiles[(x,y)])
info = {"TECH_SATELLITES":35,"PROCESS_CIVAI_SATELLITE":3,"PROCESS_CIVAI_ASAT":4}
gc = Stub(getPlayer=Player,getTeam=team,getGame=lambda:g,getMAX_CIV_PLAYERS=lambda:3,
	getGameSpeedInfo=lambda i:Stub(getTrainPercent=lambda:100),getInfoTypeForString=lambda n:info[n])
events = []
B = Stub(gc=gc,Tribute=U, toJson=toJson,fromJson=fromJson, OrderTypes=Stub(ORDER_MAINTAIN=3),
	Pilot=Stub(enabled=lambda B:False,acting=lambda B,s:False), YieldTypes=Stub(YIELD_PRODUCTION=1),
	CyMap=lambda:m, gameReady=lambda:True, isAgent=lambda i:False, log=lambda text:None,
	Notices=Stub(note=lambda *a:None), CyInterface=lambda:Stub(addImmediateMessage=lambda *a:None),
	research=lambda *a:events.append(a), engineControl=lambda:True, g_dispatchSeat=[1],getClaudePlayer=lambda:1)
assert O.footprint(m,0,0).count((11,0))==1 and (0,9) not in O.footprint(m,0,0)
tiny=Stub(getGridWidth=lambda:2,getGridHeight=lambda:2,isWrapX=lambda:True,isWrapY=lambda:True)
assert len(O.footprint(tiny,0,0))==4
assert not O.produce(B,city) and not O.view(B,0)["tech"]
build = {"op":"build","kind":"satellite","city":210}
reject(O.act,B,0,build)
reject(validateArguments,"orbit",{"op":"deorbit","id":1,"owner":0})
teams[1].tech = True
U._store(B,2,{"token":"preserve me"})
def manufacture(kind):
	O.act(B,0,{"op":"build","kind":kind,"city":210})
	reject(O.act,B,0,build)
	city.disorder=True
	assert O.produce(B,city)
	city.disorder=False
	assert O.produce(B,city)
	if len(city.queue)>1:
		assert O.view(B,0)["cities"][0][kind]>=80
		assert O.produce(B,city)
	assert city.queue==[-1] and not O.produce(B,city)
manufacture("satellite")
manufacture("satellite")
manufacture("asat")
assert U._load(B)[1]["2"]["token"] == "preserve me"
U._store(B,2,{"token":"new choice"})
assert O.view(B,0)["satellites"]==2 and O.view(B,0)["asat"]==1
tiles[(0,3)].count[1]=1
launch={"op":"launch","x":0,"y":3}
reject(O.act,B,0,{"op":"launch","x":True,"y":4})
g.fail=True
reject(O.act,B,0,launch)
assert tiles[(0,3)].count==[0,1,0] and O.view(B,0)["satellites"]==2
g.fail=False
O.act(B,0,launch)
reject(O.act,B,0,launch)
O.act(B,0,{"op":"launch","x":1,"y":3})
assert tiles[(0,3)].count==[0,3,0] and tiles[(11,3)].count[1]==2
assert not O.view(B,2)["targets"] and len(O.view(B,1)["targets"])==2
assert O.view(B,0)["satellites"]==0
backup = g.raw
before = dict([(k,list(v.count)) for k,v in tiles.items()])
reject(O.command,B,{"op":"deorbit","id":1})
reject(O.act,B,0,{"op":"strike","id":1})
O.act(B,0,{"op":"deorbit","id":1})
assert tiles[(0,3)].count==[0,2,0] and O.view(B,0)["asat"]==1
assert events[-1][1]=="orbit_deorbit"
reject(O.act,B,0,{"op":"deorbit","id":1})
# Reload both native plot counts and script bytes, without adding sight.
g.raw=backup
for k,v in tiles.items(): v.count=before[k]
assert len(O.view(B,0)["own"])==2 and tiles[(0,3)].count==[0,3,0]
talk={"me":1,"human":0}
O.negotiation(B,talk)
assert [r["id"] for r in talk["orbit"]["counterparty"]]==[1,2]
assert talk["orbit"]["own"]==[] and len(talk["orbit"])==3
unknown={"me":2,"human":0}
O.negotiation(B,unknown)
assert "orbit" not in unknown
old={"turn":4,"from":0,"text":"deorbit #2"}
undo={"turn":4,"from":"system","rewind_to":4}
fresh={"turn":4,"from":0,"text":u"\u64a4\u661f #1"}
later={"turn":5,"from":0,"text":"deorbit #1"}
spam=[{"turn":4,"from":"claude","text":"Update."} for i in range(20)]
assert O.chatWindow([old,undo,fresh]+spam+[later],4)==[fresh]+spam[-16:]
assert O.currentBranch([old,{"kind":"rewind","to_turn":4},fresh,later],4)==[fresh]
s=O._read(B)
O._stock(s[1],1)["asat"]=1
O._stock(s[1],1)["satellite"]=1
O._write(B,s)
teams[2].tech=True
O.command(B,launch)
withdraw={"op":"deorbit","id":3}
reject(O.act,B,0,withdraw)
talk={"me":1,"human":0}
O.negotiation(B,talk)
assert talk["orbit"]["own"]==[{"id":3,"owner":1,"x":0,"y":3}]
assert tiles[(0,3)].count==[0,3,1]
assert "voluntarily deorbited" in O.command(B,withdraw)["detail"]
assert tiles[(0,3)].count==[0,3,0] and O.view(B,1)["asat"]==1
assert O.view(B,1)["satellites"]==0 and not O.view(B,1)["own"]
assert events[-1][1]=="orbit_deorbit" and events[-1][3]==1
reject(O.command,B,withdraw)
strike={"op":"strike","id":2}
reject(O.command,B,strike)
assert O.view(B,1)["asat"]==1
teams[2].war=True
O.command(B,strike)
assert events[-1][1]=="orbit_strike" and tiles[(0,3)].count[1]==2 and O.view(B,1)["asat"]==0
reject(O.command,B,{"op":"strike","id":1})
O.eliminated(B,0)
assert tiles[(0,3)].count==[0,1,0] and tiles[(11,3)].count[1]==0
assert not O.view(B,0)["own"] and U._load(B)[1]["2"]["token"]=="new choice"
print "Python 2.4 verified production, mixed saves, sight, reload, deorbit, ASAT and elimination."

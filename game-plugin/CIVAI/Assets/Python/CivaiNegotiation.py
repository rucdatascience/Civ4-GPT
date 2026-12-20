# In-memory, turn-bound human diplomacy. Nothing here advances a game turn.
import sys
import CivaiTradeTerms as Terms

CHAT = 5920
REPLY = 5921
pending = {}
active = {}
serial = [0]
history = {}

def bridge():
	return sys.modules["ClaudeBridge"]

def reset():
	pending.clear()
	active.clear()
	history.clear()

def notice(text):
	bridge().CyInterface().addImmediateMessage(text, "")

def clean(text):
	return (u"%s" % text).replace(u"<", u"(").replace(u">", u")").replace(u"\n", u" ").replace(u"\r", u" ").strip()[:600]

def valid(B, human, seat):
	if not B.gameReady() or human != B.gc.getGame().getActivePlayer() or not B.isAgent(seat):
		return False
	a, b = B.gc.getPlayer(human), B.gc.getPlayer(seat)
	return a.isAlive() and a.isHuman() and b.isAlive() and b.isClaude() and not b.isHuman() and B.gc.getTeam(b.getTeam()).isHasMet(a.getTeam())

def current(B, row):
	return row and row["revision"] == B.g_worldRevision and row["turn"] == B.gc.getGame().getGameTurn() and valid(B, row["human"], row["seat"])

def contactSerial(human, seat):
	row = pending.get(seat)
	if row and row["human"] == human:
		return row["id"]
	return 0

def add(human, seat, mode, gives, wants, message=u""):
	B = bridge()
	human, seat = int(human), int(seat)
	if not valid(B,human,seat):
		return
	serial[0] += 1
	active.pop(seat, None)
	pending[seat] = {"human":human, "seat":seat, "id":serial[0], "revision":B.g_worldRevision,
		"turn":B.gc.getGame().getGameTurn(), "mode":mode, "gives":list(gives), "wants":list(wants), "message":clean(message)}
	B.log("live diplomacy: received %s #%d for player %d" % (mode, serial[0], seat))

def requests(B):
	result = []
	for seat,row in pending.items():
		if current(B,row):
			result.append({"player":seat, "id":row["id"]})
		else:
			del pending[seat]
			notice(u"Negotiation expired on turn change. Please make a new offer.")
	return result

def require(B,args):
	row = pending.get(B.getClaudePlayer())
	if not current(B,row) or row["id"] != args.get("id"):
		raise ValueError("stale diplomatic request")
	return row

def describe(B,items,owner):
	return u", ".join([u"%s" % B.itemText(it,owner) for it in items]) or u"nothing"

def read(args):
	B = bridge()
	row = require(B,args)
	seat,human = row["seat"],row["human"]
	p = B.gc.getPlayer(seat)
	h = B.gc.getPlayer(human)
	econ = B.collectMyEmpire(seat)
	d = {"me":seat, "human":human, "turn":row["turn"], "world_revision":row["revision"],
		"id":row["id"], "mode":row["mode"], "message":row["message"], "leader":B.realName(seat),
		"civilization":p.getCivilizationShortDescription(0), "counterparty":h.getCivilizationShortDescription(0),
		"your_gold":econ["gold"], "net_gold":econ["gold_per_turn"], "your_research":econ["research"],
		"your_cities":len(econ["cities"]), "your_score":B.gc.getGame().getPlayerScore(seat),
		"human_score":B.gc.getGame().getPlayerScore(human), "recent":history.get((seat,human),[])[-4:]}
	try:
		summary = B.sovereigntyBrief()
		if isinstance(summary, dict):
			d["sovereignty"] = summary
	except Exception:
		pass  # Ordinary negotiation still works if the strategy summary is unavailable.
	try:
		d["existing_deals"] = [{"you_pay":g,"you_receive":r} for deal,other,g,r in B.ourDeals() if other==human][:8]
	except:
		pass
	try:
		d["catalog"] = Terms.catalog(B,seat,human,row["gives"],row["wants"])
	except Exception, err:
		B.log("live diplomacy catalog unavailable: %s" % err)
		d["catalog"] = {"original_available":False, "note":"Incomplete catalog; do not invent terms. Explain the missing requirement."}
	d["human_offers"] = describe(B,row["gives"],human)
	d["human_requests"] = describe(B,row["wants"],seat)
	return d

def validated(B,row,reply):
	return Terms.resolve(B,row["seat"],row["human"],row["gives"],row["wants"],reply["decision"],
		reply.get("gpt_gives",[]),reply.get("human_gives",[]))

def respond(args):
	B = bridge()
	row = require(B,args)
	seat,human = row["seat"],row["human"]
	choice = args.get("decision")
	if choice not in ("accept","decline","reply","counter") or not isinstance(args.get("text"), basestring):
		raise ValueError("invalid diplomatic reply")
	if choice == "accept" and row["mode"] != "offer":
		return {"retry":"A price inquiry is not consent. Send a counteroffer."}
	if choice != "counter" and (args.get("gpt_gives") or args.get("human_gives")):
		raise ValueError("unexpected revised terms")
	text = clean(args["text"])
	if not text:
		raise ValueError("empty diplomatic message")
	binding = choice in ("accept","counter")
	body = text
	if binding:
		try:
			gives,wants = validated(B,row,args)
		except Exception, err:
			return {"retry":clean(err)}
		benefits = []
		for item in wants:
			if item[0] == "vassal":
				body += u"\n\n%s becomes your voluntary vassal. You become the master." % B.realName(seat)
			elif item[0] == "surrender":
				body += u"\n\n%s capitulates to you and becomes your vassal. This ends your war." % B.realName(seat)
			else:
				benefits.append(item)
		if benefits or gives:
			body += u"\n\nYou receive: %s\nYou give: %s" % (describe(B,benefits,seat),describe(B,gives,human))
		body += u"\n\nOnly Confirm deal carries out this trade."
		row["terms"] = (gives,wants)
	row["reply"] = args
	import Popup as PyPopup
	popup = PyPopup.PyPopup(REPLY,B.EventContextTypes.EVENTCONTEXT_ALL)
	titles = {"accept":"Agrees to your terms", "counter":"Counteroffer", "decline":"Declines", "reply":"Private reply"}
	popup.setHeaderString(u"%s - %s" % (B.realName(seat),titles[choice]))
	popup.setBodyString(body)
	if binding:
		popup.addButton(u"Confirm deal")
	popup.addButton(u"Negotiate further")
	popup.addButton(u"Close")
	popup.setUserData((row["id"],seat))
	active[seat] = row
	popup.launch(False)
	del pending[seat]
	hist = history.setdefault((seat,human),[])
	hist.append({"turn":row["turn"],"human":row["message"],"decision":choice,"response":body,"status":"not confirmed"})
	del hist[:-4]
	B.writeChat("claude",text,"private human reply")
	B.writeEvent("live_reply",{"id":row["id"],"decision":choice,"to":human})
	B.log("live diplomacy: %s #%d for player %d" % (choice,row["id"],seat))
	return {"delivered":True}

def failed(args):
	B = bridge()
	row = require(B,args)
	del pending[row["seat"]]
	notice(u"%s could not reply. No deal was made. Please try again." % B.realName(row["seat"]))
	return {"closed":True}

def compose(human,seat):
	B = bridge()
	if not valid(B,human,seat):
		return
	import Popup as PyPopup
	popup = PyPopup.PyPopup(CHAT,B.EventContextTypes.EVENTCONTEXT_ALL)
	popup.setHeaderString(u"Private talks with %s" % B.realName(seat))
	popup.setBodyString(u"Ask for a price, suggest new terms or discuss a strategy. No trade takes effect without confirmation.")
	popup.createEditBox(u"")
	popup.setEditBoxMaxCharCount(380,60)
	popup.addButton(u"Send")
	popup.addButton(u"Cancel")
	popup.setUserData((seat,B.g_worldRevision,B.gc.getGame().getGameTurn()))
	popup.launch(False)

def chatApply(human,data,result):
	B = bridge()
	seat,rev,turn = data
	if result.getButtonClicked()!=0 or rev != B.g_worldRevision or turn != B.gc.getGame().getGameTurn() or not valid(B,human,seat):
		return 0
	text = clean(result.getEditBoxString(0))
	if text:
		B.asSeatOf(seat, B.writeChat, "player", text, "you")
		add(human,seat,"chat",[],[],text)
		notice(u"Private message sent. Awaiting a reply from %s." % B.realName(seat))
	return 0

def replyApply(human,data,result):
	B = bridge()
	n,seat = data
	row = active.get(seat)
	if not row or row["id"]!=n or row["human"]!=human or not current(B,row):
		notice(u"This response has expired. No deal was made.")
		return 0
	del active[seat]
	button = result.getButtonClicked()
	binding = row.has_key("terms")
	hist = history.get((seat,human),[])
	if hist:
		hist[-1]["status"] = "not agreed"
	if binding and button==0:
		prev = B.actAs(seat)
		try:
			try:
				gives,wants = validated(B,row,row["reply"])
				if (gives,wants) != row["terms"]:
					raise ValueError("Terms have changed")
				B.executeDeal(human,seat,gives,wants)
			except Exception, err:
				notice(u"Deal not completed: %s" % clean(err))
				return 0
			if hist:
				hist[-1]["status"] = "deal completed"
			B.writeEvent("deal_done",{"with":B.pname(human),"live":n,"gave":[B.itemText(x,seat) for x in wants],
				"got":[B.itemText(x,human) for x in gives]})
			notice(u"Deal concluded with %s." % B.realName(seat))
		finally:
			B.actAs(prev)
	elif (binding and button==1) or (not binding and button==0):
		compose(human,seat)
	return 0

def begin(argsList=-1):
	return 0

def install(em,CvUtil):
	for key,name,fn in ((CHAT,"CivaiPrivate",chatApply),(REPLY,"CivaiTerms",replyApply)):
		em.Events[key] = (name,fn,begin)
		if key not in CvUtil.SilentEvents:
			CvUtil.SilentEvents.append(key)

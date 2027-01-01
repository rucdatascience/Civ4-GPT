"""BtS Python 2.4. One fixed audience per message. Chat never executes orders."""
import os
import time

LOG = "group-chat.jsonl"
serial = 0


def openCouncil(B, human):
	B.AllianceUI.route(B, human, ("home",))


def _id(n):
	return type(n) in (int,long) and n > 0


def _plain(B, text):
	return B.Chat.plain(text).replace(u"\x00", u"")


def _text(B, text, limit):
	if not isinstance(text,basestring) or len(text) > limit:
		raise ValueError("Message must contain 1 to %d characters." % limit)
	text = B.Live.clean(text,True).replace(u"\x00",u"").strip()
	if B.Chat.allPrefix(text):
		text = (text.split(None,1) + [u""])[1].strip()
	if not text:
		raise ValueError("Write a message first.")
	return text


def _append(B,path,row):
	f = open(path,"ab")
	try:
		f.write(B.toJson(row) + "\n")
	finally:
		f.close()


def _record(B,row,actor,kind):
	global serial
	try:
		B.ensureDir()
		_append(B,os.path.join(B.OUT_DIR,LOG),row)
		if B.gc.getGame().getActivePlayer() in row["group"]:
			serial += 1
	except Exception:
		B.log("Group history unavailable.")
	B.research("group",kind,row,actor)


def rewind(B,turn):
	path = os.path.join(B.OUT_DIR,LOG)
	if os.path.isfile(path):
		_append(B,path,{"from":"system","turn":turn,"rewind_to":turn})


def _valid(B,i):
	return type(i) in (int,long) and 0 <= i < B.gc.getMAX_CIV_PLAYERS()


def _heard(B,speaker,i):
	if i == speaker or not _valid(B,i):
		return False
	p = B.gc.getPlayer(i)
	return (p.isAlive() and (p.isHuman() or (B.isAgent(i) and p.isClaude())) and
		B.gc.getTeam(B.gc.getPlayer(speaker).getTeam()).isHasMet(p.getTeam()))


def recipients(B,seat,alliance):
	if _id(alliance):
		for row in B.Alliance.view(B,seat):
			if row["id"] == alliance and seat in row["members"]:
				return sorted([i for i in row["members"] if i != seat])
	raise ValueError("Alliance unavailable or you are not a member.")


def _audience(B,speaker,targets,alliance):
	if alliance is not None:
		if targets is not None:
			raise ValueError("Select an alliance or a group of leaders.")
		targets = recipients(B,speaker,alliance)
	elif targets is None:
		targets = [i for i in range(B.gc.getMAX_CIV_PLAYERS()) if _heard(B,speaker,i)]
	if not isinstance(targets,list) or not targets or len(targets) >= B.gc.getMAX_CIV_PLAYERS():
		raise ValueError("Select at least one other available GPT or human leader.")
	if [i for i in targets if not _heard(B,speaker,i)] or len(set(targets)) != len(targets):
		raise ValueError("Every recipient must be a different leader you have met.")
	return sorted(targets + [speaker])


def _room(group,alliance):
	if alliance is not None:
		return u"Alliance #%d" % alliance
	return u"Group " + u", ".join([u"P%d" % i for i in group])


def _civ(B,i):
	return _plain(B,B.gc.getPlayer(i).getCivilizationShortDescription(0))


def _display(B,human,title,text):
	try:
		line = (title + u": " + text).replace(u"\n", u" ")
		if len(line) > 190:
			line = line[:187] + u"..."
		B.CyInterface().addImmediateMessage(line, "")
		B.Notices.note(B,human,text,title)
	except Exception:
		B.log("Group notification unavailable. Check History.")


def _seatCopy(B,row,sender,who,owner):
	copy = dict(row)
	copy["from"] = who
	if sender == owner:
		copy["from"] = "claude"
	_append(B,B.CHAT_FILE,copy)
	if sender == owner:
		return
	kind = "message_from_leader"
	if who == "player":
		kind = "message_from_player"
	copy["private"] = True
	copy["via"] = "group"
	B.writeEvent(kind,copy)


def _deliver(B,sender,group,text,alliance=None,humanInput=False,broadcast=False):
	room = _room(group,alliance)
	if broadcast:
		room = u"@all"
	label = _plain(B,B.realName(sender))
	who = label
	if humanInput:
		who = "player"
	row = {"from":sender,"from_id":sender,"turn":B.gc.getGame().getGameTurn(),
		"time":time.strftime("%H:%M:%S"),"group":group,"text":text,"to":room,
		"shown_to":[i for i in group if B.gc.getPlayer(i).isHuman()]}
	if alliance is not None:
		row["alliance"] = alliance
	if broadcast:
		row["broadcast"] = True
	if B.Pilot.owns(B,sender) and not humanInput:
		row["pilot"] = True
	controlled = B.controlledPlayers()
	delivered = []
	for i in group:
		# asSeatOf would fall through to another seat for a nondelegated human.
		if i in controlled:
			B.asSeatOf(i,_seatCopy,B,row,sender,who,i)
		if i == sender:
			continue
		if i in row["shown_to"]:
			_display(B,i,room + u" / " + label,text)
		delivered.append(i)
	_record(B,row,sender,"group_chat")
	return {"shown":True,"to":room,"group":group,"read_by":delivered,"turn":row["turn"]}


def notify(B,recipients,text,alliance_id):
	"""Trusted state changes only. Chat text never reaches this entry point."""
	group = sorted(set([i for i in recipients if _valid(B,i)]))
	text = _plain(B,text)
	title = _room(group,alliance_id)
	data = {"alliance":alliance_id, "text":text}
	row = {"from":"council","group":group,"turn":B.gc.getGame().getGameTurn(),
		"time":time.strftime("%H:%M:%S"),"to":title,"alliance":alliance_id,"text":text}
	_record(B,row,None,"alliance_update")
	for i in group:
		try:
			if B.gc.getPlayer(i).isHuman():
				_display(B,i,title,text)
			if i in B.controlledPlayers():
				B.asSeatOf(i,B.writeEvent,"alliance_update",dict(data))
		except Exception:
			B.log("Could not display alliance update to seat %d." % i)


def action(B,seat,args):
	result = B.Alliance.act(B,seat,args)
	B.research("alliance","alliance_action",dict(args),seat)
	return result


def send(B,human,targets,text,revision,turn,alliance=None,order=False):
	try:
		if (not B.Chat.playable(B,human) or revision != B.g_worldRevision
			or turn != B.gc.getGame().getGameTurn()):
			raise ValueError("The game has changed. Reopen Chat before sending.")
		group = _audience(B,human,targets,alliance)
		text = _text(B,text,order and 800 or B.Live.CHAT_LIMIT)
		if order:
			if not _id(alliance) or B.Pilot.enabled(B) or not B.gc.getPlayer(human).isTurnActive():
				raise ValueError("Take control on your turn to issue an alliance order.")
			action(B,human,{"op":"order","id":alliance,"text":text})
			return u""
		_deliver(B,human,group,text,alliance,True,targets is None and alliance is None)
		busy = 0
		for i in group:
			if i == human:
				continue
			# Never displace a live deal or a previous reply with a broadcast.
			if B.Live.current(B,B.Live.pending.get(i)) or B.Live.current(B,B.Live.active.get(i)):
				busy += 1
				continue
			B.Live.add(human,i,"chat",[],[],text)
			ticket = B.Live.pending.get(i)
			if ticket:
				ticket["group"] = list(group)
				if alliance is not None:
					ticket["alliance"] = alliance
		status = u"Sent to %d leaders." % (len(group)-1)
		if busy:
			status += u" %d busy. They received the message without interrupting negotiations." % busy
		B.Live.notice(status)
		return u""
	except ValueError, err:
		return _plain(B,err)


def _liveAudience(B,ticket):
	# The human hosts the exact original room, even across first contacts.
	human = ticket["human"]
	a = ticket.get("alliance")
	group = ticket["group"]
	current = [i for i in group if i != human]
	if a is not None:
		current = None
	if ticket["seat"] not in group or _audience(B,human,current,a) != group:
		raise ValueError("Room membership changed. No reply was sent.")
	return group


def liveView(B,ticket):
	group = _liveAudience(B,ticket)
	me, human = ticket["seat"], ticket["human"]
	view = {"me":me,"human":human,"id":ticket["id"],"turn":ticket["turn"],
		"world_revision":ticket["revision"],"mode":"chat","group":group,
		"leader":B.realName(me),"civilization":_civ(B,me),"counterparty":_civ(B,human),
		"message":ticket["message"],"participants":[[i,_civ(B,i)] for i in group]}
	if "alliance" in ticket:
		view["alliance"] = ticket["alliance"]
	# No private transcripts, deal catalog, commander instructions or seat briefing.
	recent = []
	for d in B.readSeatTail(B.CHAT_FILE,24):
		if (d.get("group") == group and d.get("alliance") == ticket.get("alliance")
			and ticket["turn"]-2 <= d.get("turn",-1) <= ticket["turn"]):
			recent.append({"from":d.get("from_id"),"text":d.get("text",u"")[:380]})
	if recent and recent[-1]["from"] == human and recent[-1]["text"] == ticket["message"][:380]:
		recent.pop()
	view["recent"] = recent[-5:]
	return view


def liveReply(B,ticket,reply):
	if reply.get("decision") != "reply" or reply.get("gpt_gives") or reply.get("human_gives"):
		return {"retry":"Group chat accepts text replies only. Negotiate deals privately."}
	group = _liveAudience(B,ticket)
	text = _text(B,reply.get("text"),800)
	_deliver(B,ticket["seat"],group,text,ticket.get("alliance"))
	del B.Live.pending[ticket["seat"]]
	return {"delivered":True}


def _acting(B,seat):
	if (not B.engineControl() or B.g_dispatchSeat[0] != seat or
		(B.gc.getPlayer(seat).isHuman() and not B.Pilot.acting(B,seat))):
		raise ValueError("Only the assigned GPT seat can send this order.")


def command(B,seat,args):
	_acting(B,seat)
	if args == {"op":"list"}:
		return {"alliances":B.Alliance.view(B,seat)}
	if args.get("op") not in ("propose","accept","decline","vote","leave","invite","order"):
		raise ValueError("Unknown alliance action.")
	if args["op"] == "order":
		args = dict(args)
		args["text"] = _text(B,args.get("text"),800)
	return action(B,seat,args)


def say(B,seat,args):
	_acting(B,seat)
	try:
		keys = set(args)
		if (keys not in (set(["all","text"]),set(["targets","text"]),set(["alliance","text"]))
			or ("all" in args and args["all"] is not True)
			or ("targets" in args and not isinstance(args["targets"],list))
			or ("alliance" in args and not _id(args["alliance"]))):
			raise ValueError("Choose exactly one audience: targets, alliance or all=true.")
		group = _audience(B,seat,args.get("targets"),args.get("alliance"))
		text = _text(B,args["text"],800)
		return _deliver(B,seat,group,text,args.get("alliance"),False,"all" in args)
	except ValueError:
		B.Chat.failed(B,seat,{"to":u"group %s" % args.get("alliance",args.get("targets","@all")),
			"text":args.get("text")})
		raise


def history(B,human,seat=None,research=False,alliance=None,targets=None):
	out = []
	path = os.path.join(B.OUT_DIR,LOG)
	for seq,d in B.Chat._recorded(B,path,B.gc.getGame().getGameTurn()):
		group = d.get("group")
		if not isinstance(group,list) or not group or [i for i in group if not _valid(B,i)]:
			continue
		if not research and human not in group or seat is not None and seat not in group:
			continue
		if alliance is not None and alliance != d.get("alliance"):
			continue
		if targets is not None and ("alliance" in d or sorted(list(targets)+[human]) != group):
			continue
		sender = d.get("from")
		if sender == "council":
			sender = -1
			who = u"Council"
		elif _valid(B,sender) and sender in group:
			who = _civ(B,sender)
			if sender == human:
				who = d.get("pilot") and u"Your pilot" or u"You"
		else:
			continue
		room = _room(group,d.get("alliance"))
		if "alliance" not in d:
			room = u", ".join([_civ(B,i) for i in group if i != sender])
			if d.get("broadcast"):
				room = u"@all / " + room
		title = who + u" / " + room
		# Same-second replies in this single log sort by append sequence.
		out.append((d["turn"],_plain(B,d.get("time","")),-1,seq,_plain(B,title),_plain(B,d["text"])))
	out.sort(reverse=True)
	return out

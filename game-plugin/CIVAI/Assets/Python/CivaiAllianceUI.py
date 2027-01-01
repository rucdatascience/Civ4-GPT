"""Single-player alliance council. Only Council holds native popup state."""
CHARTERS = (("defense",u"Mutual defense"), ("offense",u"Joint offense"), ("both",u"Defense and offense"))
LABEL = dict(CHARTERS)
TERMS = {
	"defense":u"Call allies when another civilization attacks a member.",
	"offense":u"Call allies when a member declares war on another civilization.",
	"both":u"Call allies both when a member attacks and when a member is attacked."}
WAR = u"GPT allies join eligible wars under game rules. You decide whether to join each war yourself."


def _button(label, *args):
	return (label, ("alliance", args))


def _get(rows, ident):
	for row in rows:
		if row["id"] == ident:
			return row
	raise ValueError("This alliance is no longer available.")


def _snapshot(row):
	if row is None:
		return None
	return (row["kind"], tuple(row["members"]), tuple(row["invited"]), row["leader"])


def _commit(label, row, op, **kwargs):
	kwargs["op"] = op
	if row is not None:
		kwargs["id"] = row["id"]
	return _button(label, "commit", kwargs, _snapshot(row))


def _names(B, seats):
	return u", ".join([B.Council.plain(B.realName(i))[:22] for i in seats])


def _title(row):
	return u"#%d   /   %s" % (row["id"],LABEL[row["kind"]])


def _leader(B, row):
	if row["leader"] < 0:
		return u"None elected"
	return B.Council.name(B, row["leader"])


def _home(B, human, rows, page=0):
	invites = [r for r in rows if human in r["invited"]]
	joined = [r for r in rows if human in r["members"]]
	body = u"%d memberships   /   %d invitations\n\nYou can join more than one alliance. Only members vote, read group chat and receive orders." % (len(joined),len(invites))
	choices = []
	for row in invites + joined:
		label = _title(row)
		if human in row["invited"]:
			label = u"Invite   " + label
		elif len(row["members"]) == 1:
			label += u"   /   Solo"
		else:
			label += u"   /   %d members" % len(row["members"])
			if row["orders"]:
				label += u"   /   %d orders" % len(row["orders"])
		choices.append(_button(label,"detail",row["id"]))
	options = B.Council.pages(choices,page,"alliance",("home",),4)
	options += [_button(u"Propose an alliance","charter"), _button(u"New group chat","group"),
		_button(u"Recent group chats","recent",0)]
	B.Council.menu(B,human,u"Alliances   /   Ctrl + Shift + A",body,options)


def _recent(B,human,page):
	choices = []
	for turn, members in B.Chat.recentGroups(B,human):
		label = _names(B,members)
		if len(label) > 33:
			label = label[:29] + u"..."
		choices.append(_button(u"T%d   /   %s (%d)" % (turn,label,len(members)),"resume",members))
	text = u"Reopen a group with the same recipients. Use History in Chat to read the conversation."
	if not choices:
		text = u"No groups with all recipients still available. Alliance chat is in each alliance's menu."
	options = B.Council.pages(choices,page,"alliance",("recent",))
	B.Council.menu(B,human,u"Recent group chats",text,options+[_button(u"Back","home")])


def _charter(B,human):
	body = u"Defense answers attacks on members. Offense supports wars started by members.\n\n" + WAR
	options = [_button(label,"select",key,None,(),0) for key,label in CHARTERS]
	B.Council.menu(B,human,u"Choose a charter",body,options+[_button(u"Back","home")])


def _eligible(B,human,roster,seat):
	return (seat not in roster and B.Live.valid(B,human,seat)
		and B.Alliance._compatible(B,roster,seat))


def _invitations(B,human,rows,review,kind,ident,selected,page):
	row = None
	roster = [human]
	if ident is not None:
		row = _get(rows,ident)
		if human not in row["members"] or row["kind"] != kind:
			raise ValueError("Membership changed. Review the alliance again.")
		roster = row["members"] + row["invited"]
	for i in selected:
		if not _eligible(B,human,roster,i):
			raise ValueError("A selected leader is unavailable. Reopen the invitation list.")
		roster.append(i)
	if review:
		if not selected:
			raise ValueError("Choose a leader before reviewing invitations.")
		body = TERMS[kind] + u"\n" + WAR
		if row is not None:
			body += u"\n\nMembers: " + _names(B,row["members"])
		body += u"\n\nInvite: " + _names(B,selected) + u"\nEach leader must agree before joining."
		options = [_button(u"Edit recipients","select",kind,ident,selected,page)]
		if row is None:
			options.append(_commit(u"Send invitations",None,"propose",kind=kind,targets=list(selected)))
		else:
			options.append(_commit(u"Send invitations",row,"invite",targets=list(selected)))
		B.Council.menu(B,human,u"Review   /   "+LABEL[kind],body,options)
		return
	body = u"Choose one or more GPT leaders. Everyone must have met and be at peace with each other."
	choices = []
	for i in B.agentPlayers():
		if i in selected:
			updated = tuple([s for s in selected if s != i])
			mark = u"[x] "
		elif _eligible(B,human,roster,i):
			updated = selected+(i,)
			mark = u"[  ] "
		else:
			continue
		choices.append(_button(mark+B.Council.name(B,i)[:38],"select",kind,ident,updated,page))
	if selected:
		body += u"\n\nSelected: " + _names(B,selected)
	elif not choices:
		body += u"\n\nNo eligible contacts yet."
	# Paging data stores IDs, never game pointers. Changing the set can
	# shrink the candidate list, so the page is clamped by Council.pages.
	options = B.Council.pages(choices,page,"alliance",("select",kind,ident,selected),4)
	if selected:
		options.append(_button(u"Review invitations (%d)" % len(selected),"review",kind,ident,selected,page))
	if row is None:
		options.append(_button(u"Back to charters","charter"))
	else:
		options.append(_button(u"Back to alliance","detail",ident))
	B.Council.menu(B,human,u"Invite leaders   /   "+LABEL[kind],body,options)


def _detail(B,human,row):
	ident, members = row["id"], row["members"]
	body = TERMS[row["kind"]] + u"\n\nLeader: " + _leader(B,row)
	body += u"\nMembers: " + _names(B,members)
	options = []
	if human in row["invited"]:
		body += u"\n\n" + WAR + u" You may leave at any time."
		options += [_commit(u"Accept invitation",row,"accept"), _commit(u"Decline invitation",row,"decline")]
	else:
		if row["invited"]:
			body += u"\nInvited: " + _names(B,row["invited"])
		if len(members) > 1:
			options.append(_button(u"Alliance chat   /   @all","chat",ident))
			if human == row["leader"]:
				options.append(_button(u"Issue a group order","order",ident))
			if row["orders"]:
				options.append(_button(u"Active orders (%d)" % len(row["orders"]),"orders",ident,0))
			options.append(_button(u"Elect or replace leader","vote",ident,0))
		else:
			body += u"\n\nChat and voting open when another leader joins."
		options.append(_button(u"Invite more leaders","select",row["kind"],ident,(),0))
		options.append(_button(u"Leave alliance...","leave",ident))
	B.Council.menu(B,human,_title(row),body,options+[_button(u"All alliances","home")])


def _ballot(B,human,row,page):
	ident, members, votes = row["id"], row["members"], row["votes"]
	if len(members) < 2:
		raise ValueError("At least two members must be present to vote.")
	body = u"Leader: %s\n%d votes elect a leader. You can change your vote at any time. Changing leaders cancels previous orders." % (_leader(B,row),len(members)//2+1)
	if str(human) in votes:
		body += u"\n\nYour vote: " + B.Council.name(B,votes[str(human)])
	choices = []
	for i in members:
		label = u"Vote for %s   (%d)" % (B.Council.name(B,i)[:31],votes.values().count(i))
		choices.append(_commit(label,row,"vote",candidate=i))
	options = B.Council.pages(choices,page,"alliance",("vote",ident),5)
	B.Council.menu(B,human,u"Leadership vote   /   #%d" % ident,body,options+[_button(u"Back","detail",ident)])


def _orders(B,human,row,page):
	# Long orders must remain readable even at minimum BtS resolution.
	parts = []
	for order in reversed(row["orders"]):
		text = B.Council.plain(order["text"])
		title = u"Order #%d   /   T%d to T%d\n%s\n\n" % (order["id"],order["turn"],order["expires"],B.Council.name(B,order["issuer"]))
		for start in range(0,len(text),320):
			parts.append(title+text[start:start+320])
	if not parts:
		raise ValueError("There are no active orders.")
	page = min(max(page,0),len(parts)-1)
	options = []
	if page:
		options.append(_button(u"Previous","orders",row["id"],page-1))
	if page+1 < len(parts):
		options.append(_button(u"Next","orders",row["id"],page+1))
	options.append(_button(u"Back","detail",row["id"]))
	B.Council.menu(B,human,u"Active orders   /   %d of %d" % (page+1,len(parts)),parts[page],options)


def _leave(B,human,row):
	body = u"You will stop receiving this alliance's messages and orders. Leaving does not end ongoing wars."
	if len(row["members"]) == 1:
		body += u"\n\nYou are the last member. The alliance and pending invitations will close."
	else:
		body += u"\n\nOther members stay together."
		if row["leader"] == human:
			body += u" Your orders expire and the remaining members can elect a new leader."
	B.Council.menu(B,human,u"Leave alliance #%d?" % row["id"],body,[
		_button(u"Stay","detail",row["id"]), _commit(u"Confirm departure",row,"leave")])


def route(B,human,data):
	# Council.apply checks turn, world revision and single-use popup serial.
	# Recheck control, membership and leadership before each new action.
	if (human is None or human != B.Council.localHuman(B) or B.Pilot.enabled(B)
		or not B.gc.getPlayer(human).isTurnActive() or B.Chat.active()):
		raise ValueError("Open Alliances on your turn with GPT Pilot off.")
	rows = B.Alliance.view(B,human)
	action = data[0]
	if action == "home":
		_home(B,human,rows,*data[1:])
	elif action == "group":
		B.Chat.composeGroup(human,None)
	elif action == "recent":
		_recent(B,human,data[1])
	elif action == "resume":
		B.Chat.composeGroup(human,None,False,data[1])
	elif action == "charter":
		_charter(B,human)
	elif action in ("select","review"):
		_invitations(B,human,rows,action=="review",*data[1:])
	elif action == "commit":
		args, snapshot = data[1:]
		if snapshot is not None and _snapshot(_get(rows,args["id"])) != snapshot:
			raise ValueError("The roster or leader changed. Review this alliance again.")
		result = B.Group.action(B,human,args)
		fresh = B.Alliance.view(B,human)
		if args["op"] in ("leave","decline"):
			_home(B,human,fresh)
		else:
			_detail(B,human,_get(fresh,result["id"]))
	else:
		row = _get(rows,data[1])
		if action == "detail":
			_detail(B,human,row)
		elif human not in row["members"]:
			raise ValueError("Accept the invitation before using member controls.")
		elif action == "vote":
			_ballot(B,human,row,data[2])
		elif action == "orders":
			_orders(B,human,row,data[2])
		elif action == "leave":
			_leave(B,human,row)
		elif action in ("chat","order"):
			if action == "order" and row["leader"] != human:
				raise ValueError("Only the elected leader may issue orders.")
			B.Chat.composeGroup(human,row["id"],action=="order")
		else:
			raise ValueError("Unknown alliance action.")

"""Orbit on the BtS map. Python 2.4. Target selection never spends an asset."""

KINDS = (("satellite", u"Recon Satellite"), ("asat", u"ASAT Missile"))
# Only primitive IDs survive a mouse event, never native CyPlot pointers.
_cursor = None


def reset():
	global _cursor
	_cursor = None


def _stamp(B, human):
	return (B.g_worldRevision, human, B.gc.getGame().getGameTurn())


def _allowed(B, human):
	ui = B.CyInterface()
	return (human is not None and human == B.Council.localHuman(B)
		and not B.Pilot.enabled(B) and B.gc.getPlayer(human).isTurnActive()
		and not ui.isCityScreenUp() and not B.CyEngine().isGlobeviewUp()
		and ui.getShowInterface() == B.InterfaceVisibility.INTERFACE_SHOW
		and not B.Chat.active())


def selecting(B):
	if _cursor is None:
		return False
	human = _cursor[1]
	if not _allowed(B, human) or _stamp(B, human) != _cursor:
		reset()
		return False
	return True


def _valid(B, x, y):
	world = B.CyMap()
	return 0 <= x < world.getGridWidth() and 0 <= y < world.getGridHeight()


def mouse(B, em, argsList):
	if _cursor is None:
		return 0
	try:
		event, mx, my, x, y, consumed, screens = argsList
		if not selecting(B) or consumed or B.CyInterface().isFocused():
			return 0
		if event == em.EventRButtonDown:
			B.Council.openButton(B, "CivaiOrbit")
			return 1
		if event != em.EventLButtonDown or not _valid(B, x, y):
			return 0
		human = _cursor[1]
		reset()
		route(B, human, ("reviewLaunch", x, y))
	except Exception, err:
		reset()
		B.log("Orbit targeting: %s" % err)
		B.Council.notice(B, u"Target selection canceled. Reopen Orbit to try again.")
	return 1


def _button(label, *data):
	# Council owns popup serial numbers, turn/reload validation and Close.
	return (label, ("orbit", data))


def _find(rows, key):
	for row in rows:
		if row["id"] == key:
			return row
	raise ValueError("That asset is no longer available. Open Orbit again.")


def _cityLabel(B, row, costs):
	label = B.Council.plain(row["name"])[:21]
	kind = row["active"]
	if kind in ("satellite", "asat"):
		item = (kind == "satellite" and u"SAT" or u"ASAT")
		return u"%s   %s %d/%d" % (label, item, row[kind], costs[kind])
	return u"%s   %d hammers/turn" % (label, row["rate"])


def _identity(row):
	return (row["id"], row["owner"], row["x"], row["y"])


def _asset(B, row):
	civ = B.gc.getPlayer(row["owner"]).getCivilizationShortDescription(0)
	return u"#%d  %s  (%d, %d)" % (row["id"], B.Council.plain(civ)[:18], row["x"], row["y"])


def _execute(B, human, args):
	message = B.Orbit.act(B, human, args)
	# Orbit records all actions and announces orbital changes itself.
	if message and args["op"] == "build":
		B.CyInterface().addImmediateMessage(B.Council.plain(message), "")


def _request(B, human, item):
	# Never send automatically or repurpose an existing draft. The same
	# recipient key may have been redirected with @ before the window closed.
	seat = item["owner"]
	if not B.Live.valid(B, human, seat):
		raise ValueError("This civilization cannot receive GPT messages.")
	key = (B.g_worldRevision, human, seat)
	if B.Chat.drafts.get(key, (u"", 0))[0]:
		if B.Chat.targets.get(key, seat) != seat:
			raise ValueError("Finish your other draft first. It was left unchanged.")
		B.Council.notice(B, u"Your existing draft was kept. Ask about satellite #%d." % item["id"])
	else:
		text = u"Please deorbit your satellite #%d over (%d, %d). Will you agree?" % (item["id"], item["x"], item["y"])
		B.Chat.targets[key] = seat
		B.Chat.drafts[key] = (text, len(text))
	B.Chat.compose(human, seat)


def _home(B, human, view):
	text = u"Ready: %d satellites, %d ASAT missiles.\nIn orbit: %d satellites.\n\n" % (
		view["satellites"], view["asat"], len(view["own"]))
	if view["tech"]:
		text += u"Pick a tile for continuous vision (radius %d). One ASAT missile destroys one hostile satellite during war." % view["radius"]
	else:
		text += u"Research Satellites to build recon satellites and anti-satellite (ASAT) missiles in your cities."
	options = []
	if view["satellites"] and view["tech"]:
		options.append(_button(u"Launch satellite on map", "pick"))
	if view["tech"] and view["cities"]:
		options.append(_button(u"City production", "list", "cities", 0))
	for key, label in (("own", u"Your satellites"), ("targets", u"Foreign satellites / ASAT")):
		if view[key]:
			options.append(_button(u"%s (%d)" % (label, len(view[key])), "list", key, 0))
	B.Council.menu(B, human, u"Orbit   /   Ctrl + Shift + O", text, options)


def _list(B, human, view, key, page):
	if key == "cities":
		title = u"Orbital production"
		costs = view["costs"]
		body = u"Choose a city to check progress or start production. SAT: %d hammers. ASAT: %d hammers." % (costs["satellite"], costs["asat"])
		choices = [_button(_cityLabel(B, city, costs), "city", city["id"], page) for city in view[key]]
	else:
		title = (key == "own" and u"Your satellites" or u"Foreign satellites")
		body = u"Select a satellite to locate it on the map."
		if key == "targets":
			body += u"\nASAT missiles ready: %d. Only wartime targets can be hit." % view["asat"]
		choices = []
		for row in view[key]:
			label = _asset(B, row)
			if key == "targets" and row["war"]:
				label += u"   WAR"
			choices.append(_button(label, "sat", key, _identity(row), page))
	options = B.Council.pages(choices, page, "orbit", ("list", key))
	B.Council.menu(B, human, title, body, options + [_button(u"Back", "home")])


def _city(B, human, view, cityID, page):
	city = _find(view["cities"], cityID)
	title = B.Council.plain(city["name"])[:28]
	body = u"Output: %d hammers per turn.\nBuild one, then resume the existing queue.\n" % city["rate"]
	options = [_button(u"Back", "list", "cities", page)]
	for kind, label in KINDS:
		body += u"\n%s: %d/%d" % (label, city[kind], view["costs"][kind])
		if city["active"] == kind:
			body += u"   (building)"
		elif not city["active"]:
			options.append(_button(u"Build " + label, "build", cityID, kind))
	B.Council.menu(B, human, title, body, options)


def _satellite(B, human, view, action, key, identity, page):
	item = _find(view[key], identity[0])
	if _identity(item) != identity or not _valid(B, item["x"], item["y"]):
		raise ValueError("The target has changed. Reopen Orbit.")
	if action == "locate":
		B.CyCamera().JustLookAtPlot(B.CyMap().plot(item["x"], item["y"]))
		B.Council.notice(B, u"Satellite " + _asset(B, item))
		return
	if action == "request" and key == "targets":
		_request(B, human, item)
		return
	attack = (key == "targets" and item["war"] and view["asat"] > 0 and view["tech"])
	if action == "strike" or action == "deorbit":
		if (action == "strike" and not attack) or (action == "deorbit" and key != "own"):
			raise ValueError("This orbital action is no longer available.")
		_execute(B, human, {"op":action, "id":item["id"]})
		return
	body = u"Satellite %s\nVision radius: %d tiles." % (_asset(B, item), view["radius"])
	options = [_button(u"Back", "list", key, page), _button(u"Locate on map", "locate", key, identity, page)]
	if key == "own":
		body += u"\n\nDeorbit permanently destroys your satellite. No refund, no ASAT missile required."
		options.append(_button(u"Deorbit #%d permanently" % item["id"], "deorbit", key, identity, page))
	else:
		if B.Live.valid(B, human, item["owner"]):
			options.append(_button(u"Draft deorbit request in Chat", "request", key, identity, page))
		if attack:
			body += u"\n\nFire one ASAT missile to destroy this satellite? You have %d." % view["asat"]
			options.append(_button(u"Fire ASAT at #%d" % item["id"], "strike", key, identity, page))
		else:
			body += u"\n\nFiring requires war with this civilization and a ready ASAT missile."
	B.Council.menu(B, human, u"Orbital tracking", body, options)


def route(B, human, data):
	global _cursor
	if not _allowed(B, human):
		raise ValueError("Open Orbit on the main map during your turn with GPT Pilot off.")
	view = B.Orbit.view(B, human)
	action = data[0]
	if action == "home":
		_home(B, human, view)
	elif action == "pick":
		if not view["satellites"] or not view["tech"]:
			raise ValueError("No satellite is ready to launch.")
		_cursor = _stamp(B, human)
		B.Council.notice(B, u"Orbit: left-click a map tile to review. Right-click, Esc or Cancel to stop.")
	elif action == "reviewLaunch":
		x, y = data[1:]
		if not view["satellites"] or not view["tech"] or not _valid(B, x, y):
			raise ValueError("Cannot launch here. Reopen Orbit.")
		text = u"Deploy one satellite over (%d, %d)?\n\nThis fixed position gives continuous vision within %d tiles until the satellite is destroyed." % (x, y, view["radius"])
		B.Council.menu(B, human, u"Confirm orbit", text, [
			_button(u"Pick another tile", "pick"),
			_button(u"Launch at (%d, %d)" % (x, y), "launch", x, y)])
	elif action == "list":
		_list(B, human, view, *data[1:])
	elif action == "city":
		_city(B, human, view, *data[1:])
	elif action in ("sat", "locate", "request", "strike", "deorbit"):
		_satellite(B, human, view, *data)
	elif action == "launch":
		_execute(B, human, {"op":"launch", "x":data[1], "y":data[2]})
	elif action == "build":
		_execute(B, human, {"op":"build", "city":data[1], "kind":data[2]})

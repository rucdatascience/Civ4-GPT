"""CIVAI map controls and human treaty decisions, for BtS Python 2.4."""
import sys
import CivaiUltimatum as Ult

EVENT = 5925
BUTTONS = (("CivaiTalk", u"Chat", 56), ("CivaiHistoryMap", u"History", 72),
	("CivaiTreaties", u"Vassals", 76), ("CivaiPilot", u"GPT Pilot", 94),
	("CivaiTakeBack", u"Take Back", 94), ("CivaiPilotOrders", u"Orders", 72),
	("CivaiOrbit", u"Orbit", 72), ("CivaiAlliances", u"Alliances", 94))
PAGE = 5
CITY_PAGE = 4
TRIBUTE = (
	("city", u"City", u"Cede city", u"If accepted, the city changes hands immediately."),
	("resource", u"Resource", u"Supply resource", u"If accepted, the master receives one copy for the normal duration of a resource trade."),
	("gold", u"Gold", u"Pay gold", u"If accepted, the master receives a single payment."),
	("tech", u"Technology", u"Share technology", u"If accepted, the master's team learns the technology permanently."))
# Store no CyDeal or CyPlayer pointers between frames. A dismissed or replaced
# popup has no effect even when a later deal reuses the same native slot.
_pending = None
_serial = 0
_alerted = None


def localHuman(B):
	game = B.gc.getGame()
	if not B.gameReady() or game.isGameMultiPlayer() or not B.engineReady():
		return None
	h = game.getActivePlayer()
	if 0 <= h < B.gc.getMAX_CIV_PLAYERS():
		p = B.gc.getPlayer(h)
		if p.isHuman() and p.isAlive():
			return h
	return None


def notice(B, text):
	B.CyInterface().addImmediateMessage(text, "")
	if hasattr(B, "Notices"):
		B.Notices.note(B, B.gc.getGame().getActivePlayer(), text, u"Council")


def plain(text):
	# Player and city names can be edited. Never render them as button markup.
	return (u"%s" % text).replace(u"<", u"(").replace(u">", u")").replace(u"\n", u" ").replace(u"\r", u" ")


def name(B, seat):
	return plain(u"%s (%s)" % (B.realName(seat), B.gc.getPlayer(seat).getCivilizationShortDescription(0)))


def menu(B, human, title, body, options):
	global _pending, _serial
	import Popup
	options = list(options) + [(u"Close", None)]
	popup = Popup.PyPopup(EVENT, B.EventContextTypes.EVENTCONTEXT_ALL)
	popup.setHeaderString(title)
	popup.setBodyString(body)
	for label, command in options:
		popup.addButton(label)
	_serial += 1
	_pending = (_serial, human, B.g_worldRevision, B.gc.getGame().getGameTurn(), options)
	popup.setUserData((_serial,))
	popup.launch(False)


def pages(choices, page, action, args=(), size=PAGE):
	if page < 0 or page * size >= len(choices):
		page = 0
	items = choices[page*size:(page+1)*size]
	if page:
		items.append((u"Previous", (action, args+(page-1,))))
	if (page + 1) * size < len(choices):
		items.append((u"More...", (action, args+(page+1,))))
	return items


def treaties(B, human, page=0):
	if not B.gc.getPlayer(human).isTurnActive():
		notice(B, u"Open Vassals on your turn.")
		return
	demand = Ult.pending(B, human)
	if demand:
		ultimatum(B, human, demand)
		return
	rows = B.Politics.humanOptions(B, human)
	choices = []
	subject = False
	for info in rows:
		other = info["other"]
		if info["role"] == "master":
			if info.get("kind") == "surrender" and B.isAgent(other):
				choices.append((u"Demand tribute from " + name(B, other), ("tribute", info)))
			label = u"Release " + name(B, other)
			action = "release"
		else:
			label = u"Your master: " + name(B, other)
			action = "subject"
			subject = True
		choices.append((label, (action, info)))
	if not subject:
		for seat in B.agentPlayers():
			kind = B.Politics.humanSubmission(B, human, seat)
			if kind:
				label = (kind == "surrender" and u"Capitulate to " or u"Offer vassalage to ") + name(B, seat)
				choices.append((label, ("submit", {"other":seat, "kind":kind})))
	if choices:
		text = u"Choose a treaty to review. No changes are made until you confirm."
	else:
		text = u"No active vassal treaties or legal offers. Meet an independent GPT leader with vassal trading enabled."
	menu(B, human, u"Vassal treaties", text, pages(choices, page, "page"))


def tributeMenu(B, human, info):
	blocked = Ult.block(B, human, info)
	options = []
	body = u"Your vassal is %s.\n\n" % name(B, info["other"])
	if blocked:
		body += plain(blocked)
	else:
		body += u"Choose a category. You can demand several cities together. Your vassal can comply or rise up and declare war."
		for kind, title, label, effect in TRIBUTE:
			options.append((title, ("tributePage", (info, kind, 0))))
	options.append((u"Back", ("page", (0,))))
	menu(B, human, u"Demand tribute", body, options)


def terms(kind):
	for key, title, label, effect in TRIBUTE:
		if key == kind:
			return title, label, effect
	raise ValueError("Unknown tribute type. Open Vassals again.")


def lastCity(item):
	return item["kind"] == "city" and bool(item.get("last_city"))


def describe(item):
	kind = item["kind"]
	if kind == "gold":
		return u"%d gold" % item["amount"]
	title = plain(item["name"])
	if kind == "city":
		if lastCity(item):
			title = u"LAST CITY  " + title
		return u"%s  (pop. %d, %d,%d)" % (title, item["pop"], item["x"], item["y"])
	if kind == "resource":
		return u"%s  (%d available)" % (title, item["copies"])
	return title


def cityKey(city):
	return (city["id"], city["x"], city["y"], city.get("acquired"), lastCity(city))


def cityPicker(B, human, info, items, page, selected):
	# Keep the draft only in the popup callbacks. Dismissing the popup
	# leaves no selection behind for another vassal or another save.
	if page < 0 or page * CITY_PAGE >= len(items):
		page = 0
	choices = []
	for item in items:
		if item in selected:
			label = u"[x] "
			changed = tuple([city for city in selected if city != item])
		else:
			label = u"[ ] "
			changed = selected + (item,)
		choices.append((label + describe(item), ("tributePage", (info, "city", page, changed))))
	options = pages(choices, page, "cityPage", (info, selected), CITY_PAGE)
	if selected:
		item = Ult.cityBundle(list(selected))
		options.append((u"Review selection (%d)" % len(selected), ("reviewDemand", (info, item, page))))
		options.append((u"Clear selection", ("tributePage", (info, "city", page))))
	else:
		options.append((u"Select all (%d)" % len(items), ("tributePage", (info, "city", page, tuple(items)))))
	options.append((u"Back", ("tribute", info)))
	body = u"%s   |   %d of %d selected   |   Page %d/%d\n\nClick a city to select or deselect it. Review before sending one demand for the entire selection." % (
		name(B, info["other"]), len(selected), len(items), page+1, (len(items)+CITY_PAGE-1)//CITY_PAGE)
	menu(B, human, u"Demand tribute / Cities", body, options)


def tributeItems(B, human, info, kind, page, selected=()):
	title, label, effect = terms(kind)
	items = Ult.items(B, human, info, kind)
	if kind == "city":
		# Never silently drop a lost city or substitute one that reused its ID.
		items = [dict(c) for c in items]
		live = dict([(cityKey(c), c) for c in items])
		if [c for c in selected if cityKey(c) not in live]:
			raise ValueError("A selected city changed. Reopen Vassals and review the new list.")
		if len(items) > 1:
			return cityPicker(B, human, info, items, page, tuple([live[cityKey(c)] for c in selected]))
	choices = [(describe(item), ("reviewDemand", (info, dict(item), page))) for item in items]
	body = u"Demand from %s.\n\n%s" % (name(B, info["other"]), effect)
	if [item for item in items if lastCity(item)]:
		body += u"\n\nTaking the LAST CITY permanently eliminates this vassal."
	if not choices:
		body += u"\n\nNothing eligible in this category. Choose another category."
	options = pages(choices, page, "tributePage", (info, kind))
	options.append((u"Back", ("tribute", info)))
	menu(B, human, u"Demand tribute / " + title, body, options)


def cityList(cities, part, action, args):
	# Keep even a large demand readable on a 1024 x 768 screen.
	start = part * PAGE
	rows = [describe(c) for c in cities[start:start+PAGE]]
	options = []
	if start:
		options.append((u"Previous cities", (action, args+(part-1,))))
	if start + PAGE < len(cities):
		options.append((u"More cities...", (action, args+(part+1,))))
	text = u"%d cities (page %d/%d)\n%s" % (len(cities), part+1, (len(cities)+PAGE-1)//PAGE,
		u"\n".join(rows))
	return text, options


def reviewDemand(B, human, info, item, page, part=0):
	title, label, effect = terms(item["kind"])
	button = u"Send ultimatum"
	cities = item.get("cities")
	if cities:
		listing, options = cityList(cities, part, "reviewDemand", (info, item, page))
		body = u"Demand from %s\n\n%s\n\nOne ultimatum covers ALL %d cities. Your vassal can cede all of them or keep them and declare WAR." % (
			name(B, info["other"]), listing, len(cities))
		options.append((u"Back", ("tributePage", (info, "city", page, tuple(cities)))))
		options.append((u"Send ultimatum for %d cities" % len(cities), ("sendDemand", (info, item))))
		return menu(B, human, u"Review ultimatum", body, options)
	if lastCity(item):
		effect = u"This is their LAST CITY. Compliance permanently eliminates their civilization."
		button = u"Send LAST CITY ultimatum"
	body = u"Demand %s from %s?\n\n%s\n\nYour vassal can comply or break the treaty and declare WAR. Nothing changes hands until they comply." % (
		describe(item), name(B, info["other"]), effect)
	selection = item["kind"] == "city" and (item,) or ()
	menu(B, human, u"Review ultimatum", body, [
		(u"Back", ("tributePage", (info, item["kind"], page, selection))),
		(button, ("sendDemand", (info, item)))])


def demandKey(B, human, demand):
	# Snapshot the consequence displayed, even if a live item later changes
	# in place. A routine cession must never become consent to elimination.
	item = demand["item"]
	cities = ()
	if item["kind"] == "city":
		cities = tuple([cityKey(c) for c in item.get("cities", [item])])
	return (B.g_worldRevision, human, demand["token"], lastCity(item), cities)


def ultimatum(B, human, demand, choice=None, part=0):
	global _alerted
	title, label, effect = terms(demand["item"]["kind"])
	key = demandKey(B, human, demand)
	final = lastCity(demand["item"])
	if final:
		effect = u"This is your LAST CITY. Giving it up permanently eliminates your civilization and ends your game."
		label = u"Give up my LAST CITY"
	cities = demand["item"].get("cities")
	navigation = []
	if cities:
		title = u"Cities"
		label = u"Cede all %d cities" % len(cities)
		listing, navigation = cityList(cities, part, "reviewReply", (key, choice))
		body = u"Your master %s demands the following %s\n\nOne decision covers ALL %d cities. Refuse to keep them and declare WAR." % (
			name(B, demand["master"]), listing, len(cities))
	else:
		body = u"Your master %s demands %s.\n\n%s" % (
			name(B, demand["master"]), describe(demand["item"]), effect)
	if choice is None:
		if final:
			body += u"\n\nRise up to keep the city and declare WAR on your master."
		elif not cities:
			body += u"\n\nComply and remain a vassal, or refuse and declare WAR."
		body += u" Close to decide later from Vassals."
		options = [(label, ("reviewReply", (key, "comply"))),
			(u"Rise up and declare war", ("reviewReply", (key, "revolt")))]
	else:
		if choice == "comply" and final:
			body += u"\n\nSurrender your last city and end your game now?"
			button = u"Surrender and end my game"
		elif choice == "comply" and cities:
			body += u"\n\nTransfer all %d cities now and remain a vassal?" % len(cities)
			button = u"Confirm transfer of %d cities" % len(cities)
		elif choice == "comply":
			body += u"\n\nComply now and remain a vassal?"
			button = u"Confirm tribute"
		else:
			body += u"\n\nRefuse, break the treaty and declare WAR? Other members of your master's bloc may join the war."
			button = u"Confirm revolt and war"
		options = [(u"Back", ("reviewReply", (key, None))), (button, ("answerDemand", (key, choice)))]
	menu(B, human, u"Ultimatum / " + title, body, navigation + options)
	_alerted = key


def alert(B, human, ui):
	if not B.gc.getPlayer(human).isTurnActive():
		return False
	demand = Ult.pending(B, human)
	if not demand:
		return False
	# Keep the HUD reminder after dismissal, without interrupting another
	# popup, draft, or trade. Reopen the exact request from Vassals.
	if demandKey(B, human, demand) != _alerted:
		chat = sys.modules.get("CivaiChat")
		busy = _pending and _pending[1:4] == (human, B.g_worldRevision, B.gc.getGame().getGameTurn())
		if not busy and not ui.isFocused() and not (chat and chat.active()) and not targeting(B):
			ultimatum(B, human, demand)
	return True


def subjectMenu(B, human, info):
	other = info["other"]
	text = u"Your master is %s.\n\n%s" % (name(B, other), info["reason"])
	options = []
	if B.isAgent(other):
		options.append((u"Request peaceful release", ("request", info)))
	if info["can_leave"]:
		options.append((u"Leave peacefully", ("leave", info)))
	if info["armed_revolt"]:
		options.append((u"Revolt and declare war", ("revolt", info)))
	elif info.get("revolt_block"):
		text += u"\n\nRevolt: %s" % info["revolt_block"]
	options.append((u"Back", ("page", (0,))))
	menu(B, human, u"Independence", text, options)


def confirm(B, human, action, info):
	other = name(B, info["other"])
	if action == "submit":
		body = u"Offer to become a vassal of %s. You keep your cities and take your own turns. Your master controls war and peace. Your existing vassals may become independent." % other
		if info["kind"] == "surrender":
			body += u" Capitulation ends your war with this leader."
		body += u"\n\nThe leader must agree. Review the final terms before signing."
		label = u"Send offer"
	elif action == "release":
		body = u"Grant %s independence immediately? This ends your vassal treaty without declaring war." % other
		label = u"Release peacefully"
	elif action == "leave":
		body = u"End your treaty with %s and become independent without declaring war?" % other
		label = u"Confirm independence"
	elif action == "revolt":
		body = u"Break the treaty and declare WAR on %s? Other members of their bloc may join the war." % other
		label = u"Confirm revolt and war"
	else:
		raise ValueError("Unknown treaty action.")
	menu(B, human, u"Review treaty", body, [(u"Back", ("page", (0,))), (label, ("confirm", (action, info)))])


def execute(B, human, action, info):
	other = info["other"]
	if action == "submit":
		kind = B.Politics.humanSubmission(B, human, other)
		if not kind or kind != info["kind"]:
			raise ValueError("The terms have changed. Open Vassals again.")
		if B.Live.current(B, B.Live.pending.get(other)) or B.Live.current(B, B.Live.active.get(other)):
			raise ValueError("Finish your current negotiation with this leader first.")
		B.Live.add(human, other, "offer", [(kind, -1)], [])
		if not B.Live.contactSerial(human, other):
			raise ValueError("This leader is unavailable.")
		notice(B, u"Offer sent. Wait for the leader's reply before ending your turn.")
		return
	args = (B, human, info["revision"], info["turn"], info["deal"], other)
	if action == "request":
		B.Politics.requestRelease(*args)
		notice(B, u"Your request for independence was sent to your master.")
		return
	result = B.Politics.humanAction(*(args + (action,)))
	if result.get("warning"):
		notice(B, u"%s" % result["warning"])
	elif result.get("war"):
		notice(B, u"Your revolt has begun. You are at war with your former master.")
	elif action == "release":
		notice(B, u"%s is now independent." % name(B, other))
	else:
		notice(B, u"You are now independent.")


def apply(playerID, userData, popupReturn):
	global _pending
	B = sys.modules["ClaudeBridge"]
	if not _pending or not userData or userData[0] != _pending[0]:
		return 0
	serial, human, revision, turn, options = _pending
	_pending = None
	index = popupReturn.getButtonClicked()
	if not 0 <= index < len(options) or not options[index][1]:
		return 0
	action, data = options[index][1]
	try:
		if (playerID != human or human != localHuman(B) or revision != B.g_worldRevision
			or turn != B.gc.getGame().getGameTurn() or not B.gc.getPlayer(human).isTurnActive()):
			if action == "orbit":
				raise ValueError("The orbital window expired. Reopen Orbit on your turn.")
			if action == "alliance":
				raise ValueError("This window expired. Reopen Alliances on your turn.")
			raise ValueError("The treaty window expired. Open Vassals again on your turn.")
		if action == "orbit":
			B.OrbitUI.route(B, human, data)
		elif action == "alliance":
			B.AllianceUI.route(B, human, data)
		elif action == "page":
			treaties(B, human, data[0])
		elif action == "tribute":
			tributeMenu(B, human, data)
		elif action == "tributePage":
			tributeItems(B, human, *data)
		elif action == "cityPage":
			info, selected, page = data
			tributeItems(B, human, info, "city", page, selected)
		elif action == "reviewDemand":
			reviewDemand(B, human, *data)
		elif action == "sendDemand":
			Ult.demand(B, human, *data)
		elif action in ("reviewReply", "answerDemand"):
			key, choice = data[:2]
			current = Ult.pending(B, human)
			if not current or demandKey(B, human, current) != key:
				raise ValueError("This ultimatum expired. Reopen Vassals.")
			if action == "reviewReply":
				ultimatum(B, human, current, *data[1:])
			elif choice == "comply" and lastCity(current["item"]):
				Ult.answer(B, human, current, choice, True)
			else:
				Ult.answer(B, human, current, choice)
		elif action == "subject":
			subjectMenu(B, human, data)
		elif action == "request":
			execute(B, human, action, data)
		elif action == "confirm":
			execute(B, human, data[0], data[1])
		else:
			confirm(B, human, action, data)
	except ValueError, err:
		notice(B, u"%s" % err)
	except Exception, err:
		if action == "alliance":
			B.log("alliance menu: %s" % err)
			notice(B, u"Reopen Alliances to review the current roster.")
		elif action == "orbit":
			B.log("orbital menu: %s" % err)
			notice(B, u"Reopen Orbit to check the current status of your assets.")
		else:
			B.log("vassal menu: %s" % err)
			notice(B, u"Could not complete this request. Reopen Vassals to review active treaties.")
	return 0


def targeting(B):
	return hasattr(B, "OrbitUI") and B.OrbitUI.selecting(B)


def openButton(B, button):
	global _pending
	try:
		h = localHuman(B)
		if h is None:
			return
		if targeting(B):
			B.OrbitUI.reset()
			if button == "CivaiOrbit":
				notice(B, u"Launch canceled. Your satellite is still in reserve.")
				return
		if button == "CivaiOrbit":
			B.OrbitUI.route(B, h, ("home",))
		elif button == "CivaiAlliances":
			B.Group.openCouncil(B, h)
		elif button == "CivaiTreaties":
			treaties(B, h)
		elif button == "CivaiHistoryMap":
			import CivaiChat
			CivaiChat.showHistory()
		elif button == "CivaiTalk":
			B.chatBegin()
		elif button in ("CivaiPilot", "CivaiTakeBack"):
			# Two names for one location. A delayed Take Back click must
			# never reactivate a pilot who has already returned control.
			if B.Pilot.enabled(B) == (button == "CivaiTakeBack"):
				_pending = None
				B.Pilot.toggle(B, h)
		elif button == "CivaiPilotOrders" and B.Pilot.enabled(B):
			import CivaiChat
			CivaiChat.showOrders(h)
	except ValueError, err:
		notice(B, plain(err))
	except Exception, err:
		B.log("map controls: %s" % err)
		notice(B, u"This GPT control is unavailable. Please try again on the main map.")


def shortcut(B, em, args):
	if args[0] == em.EventKeyDown and targeting(B) and int(args[1]) == int(B.InputTypes.KB_ESCAPE):
		openButton(B, "CivaiOrbit")
		return True
	if args[0] != em.EventKeyDown or not (em.bCtrl and em.bShift) or em.bAlt:
		return False
	button = {int(B.InputTypes.KB_H):"CivaiHistoryMap", int(B.InputTypes.KB_V):"CivaiTreaties"}.get(int(args[1]))
	if hasattr(B, "OrbitUI") and int(args[1]) == int(B.InputTypes.KB_O):
		button = "CivaiOrbit"
	if hasattr(B, "AllianceUI") and int(args[1]) == int(B.InputTypes.KB_A):
		button = "CivaiAlliances"
	chat = sys.modules.get("CivaiChat")
	if button and (not chat or not chat.active()) and not B.CyInterface().isFocused():
		openButton(B, button)
		return True
	return False


def paint(B, main):
	import CvScreenEnums
	screen = B.CyGInterfaceScreen("MainInterface", CvScreenEnums.MAIN_INTERFACE)
	ui = B.CyInterface()
	human = localHuman(B)
	visible = (human is not None and ui.getShowInterface() == B.InterfaceVisibility.INTERFACE_SHOW
		and not ui.isCityScreenUp() and not B.CyEngine().isGlobeviewUp())
	pilot = visible and B.Pilot.enabled(B)
	picking = targeting(B)
	try:
		waiting = visible and not pilot and alert(B, human, ui)
	except Exception, err:
		# A stale request during a reload must not hide the map controls.
		waiting = False
		if getattr(main, "_civaiAlertError", None) != B.g_worldRevision:
			B.log("tribute alert: %s" % err)
			main._civaiAlertError = B.g_worldRevision
	res = screen.getXResolution()
	state = (visible, waiting, pilot, picking, B.g_worldRevision, res, screen.getYResolution())
	if state == getattr(main, "_civaiHud", None):
		return
	# Research choices start at the left edge of the centered 450px bar.
	# Keep both pilot buttons clear of it and of the commerce sliders on
	# smaller displays. The switch stays in place across both states.
	x, y = 58, 25
	stack = False
	for key, label, width in BUTTONS:
		# Orbit and Orders share the same slot. The pilot owns orbital
		# operations until the human explicitly takes control back.
		if (not visible or (key == "CivaiPilot" and pilot)
				or (key == "CivaiAlliances" and (pilot or not hasattr(B, "AllianceUI")))
				or (key in ("CivaiTakeBack", "CivaiPilotOrders") and not pilot)
				or (key == "CivaiOrbit" and (pilot or not hasattr(B, "OrbitUI")))):
			screen.hide(key)
			continue
		if key in ("CivaiPilot", "CivaiTakeBack") and x + width + 2 + 72 > res//2 - 228:
			x, y, stack = 176, 50, True
		if key == "CivaiAlliances" and not stack and x + width > res//2 - 228:
			x, y, stack = 176, 50, True
		if waiting and key == "CivaiTreaties":
			label = u"Vassals !"
		if picking and key == "CivaiOrbit":
			label = u"Cancel"
		if stack:
			width = 94
		screen.setButtonGFC(key, u"<font=2>%s</font>" % label, "", x, y, width, 23,
			B.WidgetTypes.WIDGET_GENERAL, -1, -1, B.ButtonStyles.BUTTON_STYLE_STANDARD)
		screen.show(key)
		if stack:
			y += 25
		else:
			x += width + 2
	main._civaiHud = state


def install(em, CvUtil):
	import CvScreensInterface
	em.Events[EVENT] = ("CivaiCouncil", apply, lambda args=-1: 0)
	if EVENT not in CvUtil.SilentEvents:
		CvUtil.SilentEvents.append(EVENT)
	main = CvScreensInterface.mainInterface
	if getattr(main, "_civaiMapControls", False):
		main._civaiHud = None
		return
	stockUpdate, stockInput, stockScreen = main.updateScreen, main.handleInput, main.interfaceScreen

	def update():
		result = stockUpdate()
		B = sys.modules["ClaudeBridge"]
		try:
			paint(B, main)
		except Exception, err:
			if not getattr(main, "_civaiError", False):
				B.log("map buttons: %s" % err)
				main._civaiError = True
		return result

	def handle(event):
		B = sys.modules["ClaudeBridge"]
		if event.getNotifyCode() == B.NotifyCode.NOTIFY_CLICKED:
			for key, label, width in BUTTONS:
				if event.getFunctionName() == key:
					openButton(B, key)
					return 1
		return stockInput(event)

	def rebuild():
		main._civaiHud = None
		return stockScreen()

	main.interfaceScreen, main.updateScreen, main.handleInput = rebuild, update, handle
	main._civaiMapControls = True

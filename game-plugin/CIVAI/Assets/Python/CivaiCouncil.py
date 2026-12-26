"""CIVAI map controls and human treaty decisions, for BtS Python 2.4."""
import sys

EVENT = 5925
BUTTONS = (("CivaiTalk", u"Chat", 56), ("CivaiHistoryMap", u"History", 72),
	("CivaiTreaties", u"Vassals", 76))
PAGE = 5
# Store no CyDeal or CyPlayer pointers between frames. A dismissed or replaced
# popup has no effect even when a later deal reuses the same native slot.
_pending = None
_serial = 0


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


def name(B, seat):
	return u"%s (%s)" % (B.realName(seat), B.gc.getPlayer(seat).getCivilizationShortDescription(0))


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


def treaties(B, human, page=0):
	if not B.gc.getPlayer(human).isTurnActive():
		notice(B, u"Open Vassals on your turn.")
		return
	rows = B.Politics.humanOptions(B, human)
	choices = []
	subject = False
	for info in rows:
		other = info["other"]
		if info["role"] == "master":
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
	if page * PAGE >= len(choices):
		page = 0
	items = choices[page*PAGE:(page+1)*PAGE]
	if page:
		items.append((u"Previous", ("page", page-1)))
	if (page + 1) * PAGE < len(choices):
		items.append((u"More...", ("page", page+1)))
	menu(B, human, u"Vassal treaties", text, items)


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
	options.append((u"Back", ("page", 0)))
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
	menu(B, human, u"Review treaty", body, [(u"Back", ("page", 0)), (label, ("confirm", (action, info)))])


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
	try:
		if (playerID != human or human != localHuman(B) or revision != B.g_worldRevision
			or turn != B.gc.getGame().getGameTurn() or not B.gc.getPlayer(human).isTurnActive()):
			raise ValueError("The treaty window expired. Open Vassals again on your turn.")
		action, data = options[index][1]
		if action == "page":
			treaties(B, human, data)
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
		B.log("vassal menu: %s" % err)
		notice(B, u"Could not complete this request. Reopen Vassals to review active treaties.")
	return 0


def openButton(B, button):
	try:
		h = localHuman(B)
		if h is None:
			return
		if button == "CivaiTreaties":
			treaties(B, h)
		elif button == "CivaiHistoryMap":
			import CivaiChat
			CivaiChat.showHistory()
		elif button == "CivaiTalk":
			B.chatBegin()
	except Exception, err:
		B.log("map controls: %s" % err)
		notice(B, u"This GPT control is unavailable. Please try again on the main map.")


def shortcut(B, em, args):
	if args[0] != em.EventKeyDown or not (em.bCtrl and em.bShift) or em.bAlt:
		return False
	button = {int(B.InputTypes.KB_H):"CivaiHistoryMap", int(B.InputTypes.KB_V):"CivaiTreaties"}.get(int(args[1]))
	chat = sys.modules.get("CivaiChat")
	if button and (not chat or not chat.active()) and not B.CyInterface().isFocused():
		openButton(B, button)
		return True
	return False


def paint(B, main):
	import CvScreenEnums
	screen = B.CyGInterfaceScreen("MainInterface", CvScreenEnums.MAIN_INTERFACE)
	ui = B.CyInterface()
	visible = (localHuman(B) is not None and ui.getShowInterface() == B.InterfaceVisibility.INTERFACE_SHOW
		and not ui.isCityScreenUp() and not B.CyEngine().isGlobeviewUp())
	state = (visible, B.g_worldRevision, screen.getXResolution(), screen.getYResolution())
	if state == getattr(main, "_civaiHud", None):
		return
	# Beside the turn log, below the treasury and above the commerce controls.
	x = 58
	for key, label, width in BUTTONS:
		if visible:
			screen.setButtonGFC(key, u"<font=2>%s</font>" % label, "", x, 25, width, 23,
				B.WidgetTypes.WIDGET_GENERAL, -1, -1, B.ButtonStyles.BUTTON_STYLE_STANDARD)
			screen.show(key)
		else:
			screen.hide(key)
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

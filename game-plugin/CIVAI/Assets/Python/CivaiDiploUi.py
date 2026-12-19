# Route a human's stock diplomacy buttons through the native CIVAI callbacks.
import sys

from CvPythonExtensions import CyGlobalContext, CyInterface


gc = CyGlobalContext()

PROPOSAL_BUTTONS = (
	"USER_DIPLOCOMMENT_PROPOSE",
	"USER_DIPLOCOMMENT_SUGGEST_PEACE",
	"USER_DIPLOCOMMENT_ASK",
	"USER_DIPLOCOMMENT_DEMAND",
	"USER_DIPLOCOMMENT_DEMAND_TEAM",
	"USER_DIPLOCOMMENT_VASSAL_TRIBUTE",
	"USER_DIPLOCOMMENT_GIFT",
)
PRICE_BUTTONS = (
	"USER_DIPLOCOMMENT_OFFER",
	"USER_DIPLOCOMMENT_COMPLETE_DEAL",
	"USER_DIPLOCOMMENT_FISH_FOR_DEAL",
	"USER_DIPLOCOMMENT_OFFER_PEACE",
)
CHAT_COMMENT = "USER_DIPLOCOMMENT_SOMETHING_ELSE"
CHAT_BUTTON_DATA = -9108


def controlledContact(screen):
	bridge = sys.modules.get("ClaudeBridge")
	if bridge is None or not bridge.engineReady():
		return None
	human = gc.getGame().getActivePlayer()
	seat = screen.getWhoTradingWith()
	limit = gc.getMAX_CIV_PLAYERS()
	if human == seat or not (0 <= human < limit and 0 <= seat < limit):
		return None
	p = gc.getPlayer(human)
	other = gc.getPlayer(seat)
	if not p.isAlive() or not p.isHuman() or not other.isAlive() or other.isHuman():
		return None
	if not other.isClaude() or not bridge.isAgent(seat):
		return None
	return bridge, human, seat


def submit(screen, bridge, human, seat, button):
	inquiry = button in PRICE_BUTTONS
	serial = bridge.liveContactSerial(human, seat)
	try:
		if inquiry:
			empty = screen.ourOfferEmpty() and screen.theirOfferEmpty()
			screen.counterPropose()
			if empty and bridge.liveContactSerial(human, seat) <= serial:
				bridge.livePriceQuery(human, seat, button == "USER_DIPLOCOMMENT_OFFER_PEACE")
		else:
			# For a GPT seat the DLL reports the table and returns false. Do not
			# call stock handlers, which treat false as a refusal or even a war.
			screen.offerDeal()
	except Exception, error:
		bridge.log("CIVAI diplomacy submission failed: %s" % error)
	if bridge.liveContactSerial(human, seat) > serial:
		screen.closeScreen()
		CyInterface().addImmediateMessage(u"Sent to the GPT leader. Awaiting a reply.", "")
	else:
		CyInterface().addImmediateMessage(u"The request could not be sent. Your trade table is still open.", "")


def install():
	"""Install once on the stock diplomacy class, independent of screen instances."""
	import CvDiplomacy
	diplomacy = CvDiplomacy.CvDiplomacy
	if getattr(diplomacy, "_civaiNativeDiploInstalled", False):
		return

	stockResponse = diplomacy.handleUserResponse
	stockChoices = diplomacy.determineResponses

	def handleUserResponse(self, eComment, iData1, iData2):
		if not 0 <= eComment < gc.getNumDiplomacyInfos():
			return stockResponse(self, eComment, iData1, iData2)
		button = gc.getDiplomacyInfo(eComment).getType()
		chat = button == CHAT_COMMENT and iData1 == CHAT_BUTTON_DATA
		if not chat and button not in PROPOSAL_BUTTONS and button not in PRICE_BUTTONS:
			return stockResponse(self, eComment, iData1, iData2)
		contact = controlledContact(self.diploScreen)
		if contact is None:
			if chat:
				return
			return stockResponse(self, eComment, iData1, iData2)
		bridge, human, seat = contact
		if chat:
			if hasattr(bridge, "livePrivateChat"):
				self.diploScreen.closeScreen()
				bridge.livePrivateChat(human, seat)
			return
		submit(self.diploScreen, bridge, human, seat, button)

	def determineResponses(self, eComment):
		result = stockChoices(self, eComment)
		contact = controlledContact(self.diploScreen)
		if contact is not None and hasattr(contact[0], "livePrivateChat"):
			comment = self.getCommentID(CHAT_COMMENT)
			if comment >= 0:
				self.diploScreen.addUserComment(comment, CHAT_BUTTON_DATA, -1, "Chat / negotiate", ())
		return result

	diplomacy.handleUserResponse = handleUserResponse
	diplomacy.determineResponses = determineResponses
	diplomacy._civaiNativeDiploInstalled = True

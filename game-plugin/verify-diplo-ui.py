# Offline fixture for running CivaiDiploUi with Python 2.4.
import os
import sys
import types

BUTTONS = [
	"USER_DIPLOCOMMENT_PROPOSE", "USER_DIPLOCOMMENT_DEMAND",
	"USER_DIPLOCOMMENT_VASSAL_TRIBUTE", "USER_DIPLOCOMMENT_GIFT",
	"USER_DIPLOCOMMENT_COMPLETE_DEAL", "USER_DIPLOCOMMENT_OFFER_PEACE",
	"USER_DIPLOCOMMENT_SOMETHING_ELSE", "USER_DIPLOCOMMENT_ACCEPT",
]


class Player:
	def __init__(self, number):
		self.number = number

	def isAlive(self):
		return True

	def isHuman(self):
		return self.number == 0

	def isClaude(self):
		return self.number == 1


class Context:
	def getGame(self):
		return self

	def getActivePlayer(self):
		return 0

	def getMAX_CIV_PLAYERS(self):
		return 3

	def getPlayer(self, number):
		return Player(number)

	def getNumDiplomacyInfos(self):
		return len(BUTTONS)

	def getDiplomacyInfo(self, number):
		return Comment(BUTTONS[number])


class Comment:
	def __init__(self, name):
		self.name = name

	def getType(self):
		return self.name


class Screen:
	def __init__(self, seat):
		self.seat = seat
		self.history = []
		self.buttons = []
		self.capture = True
		self.empty = False
		self.fail = False

	def getWhoTradingWith(self):
		return self.seat

	def addUserComment(self, comment, data1, data2, text, args):
		# The native screen takes char*, not a Python 2 unicode object.
		assert type(text) is str
		self.buttons.append((comment, data1, text))

	def ourOfferEmpty(self):
		return self.empty

	theirOfferEmpty = ourOfferEmpty

	def offerDeal(self):
		self.history.append("offer")
		if self.fail:
			raise ValueError("fixture submission failed")
		if self.capture:
			bridge.serial += 1
		return False

	def counterPropose(self):
		self.history.append("inquiry")
		if self.capture:
			bridge.serial += 1
		return False

	def closeScreen(self):
		self.history.append("closed")


class Diplomacy:
	def __init__(self, screen):
		self.diploScreen = screen

	def getCommentID(self, name):
		return BUTTONS.index(name)

	def handleUserResponse(self, comment, data1, data2):
		self.diploScreen.history.append(("stock", comment))
		return "stock response"

	def determineResponses(self, comment):
		self.diploScreen.buttons[:] = []
		return "stock options"


class Interface:
	def addImmediateMessage(self, text, icon):
		bridge.messages.append(text)


def fallback(human, seat, peace):
	bridge.queries.append((human, seat, peace))
	bridge.serial += 1


def choose(screen, name, data=-1):
	return Diplomacy(screen).handleUserResponse(BUTTONS.index("USER_DIPLOCOMMENT_" + name), data, -1)


def verify():
	Ui.install()
	installed = Diplomacy.handleUserResponse.im_func
	Ui.install()
	assert installed is Diplomacy.handleUserResponse.im_func
	stock = Screen(2)
	assert choose(stock, "PROPOSE") == "stock response"
	assert stock.history == [("stock", 0)]
	assert Diplomacy(stock).determineResponses(0) == "stock options" and not stock.buttons
	for name in ("PROPOSE", "DEMAND", "VASSAL_TRIBUTE", "GIFT"):
		screen = Screen(1)
		choose(screen, name)
		assert screen.history == ["offer", "closed"]
		assert "Awaiting a reply" in bridge.messages[-1]
	screen = Screen(1)
	assert choose(screen, "ACCEPT") == "stock response"
	assert screen.history == [("stock", BUTTONS.index("USER_DIPLOCOMMENT_ACCEPT"))]
	screen = Screen(1)
	choose(screen, "COMPLETE_DEAL")
	assert screen.history == ["inquiry", "closed"] and not bridge.queries
	screen = Screen(1)
	screen.capture = False
	choose(screen, "COMPLETE_DEAL")
	assert screen.history == ["inquiry"] and not bridge.queries
	assert "still open" in bridge.messages[-1]
	screen = Screen(1)
	screen.capture, screen.empty = False, True
	choose(screen, "OFFER_PEACE")
	assert screen.history == ["inquiry", "closed"] and bridge.queries == [(0, 1, True)]
	screen = Screen(1)
	screen.fail = True
	choose(screen, "VASSAL_TRIBUTE")
	assert screen.history == ["offer"] and bridge.errors
	assert Diplomacy(screen).determineResponses(0) == "stock options"
	assert Diplomacy(screen).determineResponses(0) == "stock options" and len(screen.buttons) == 1
	comment, data, label = screen.buttons[0]
	assert "Chat / negotiate" == label
	Diplomacy(screen).handleUserResponse(comment, data, -1)
	assert screen.history == ["offer", "closed"] and bridge.chats == [(0, 1)]
	assert choose(screen, "SOMETHING_ELSE") == "stock response"


extensions = types.ModuleType("CvPythonExtensions")
extensions.CyGlobalContext = Context
extensions.CyInterface = Interface
sys.modules["CvPythonExtensions"] = extensions
diplomacyModule = types.ModuleType("CvDiplomacy")
diplomacyModule.CvDiplomacy = Diplomacy
sys.modules["CvDiplomacy"] = diplomacyModule
bridge = types.ModuleType("ClaudeBridge")
bridge.serial = 0
bridge.queries, bridge.chats, bridge.messages, bridge.errors = [], [], [], []
bridge.engineReady = lambda: True
bridge.isAgent = lambda i: i == 1
bridge.liveContactSerial = lambda human, seat: bridge.serial
bridge.livePrivateChat = lambda human, seat: bridge.chats.append((human, seat))
bridge.livePriceQuery = fallback
bridge.log = lambda msg: bridge.errors.append(msg)
sys.modules["ClaudeBridge"] = bridge
Ui = types.ModuleType("CivaiDiploUi")
execfile(os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "CivaiDiploUi.py"), Ui.__dict__)
verify()
print "Python 2.4 verified native diplomacy proposals, price inquiries, and private chat."

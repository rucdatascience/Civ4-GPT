"""Offline tests for the negotiation catalog and current-state trade validation."""

import os
import sys
import types
import unittest


terms = {}
source = os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "CivaiTradeTerms.py")
file = open(source, "r")
try:
	eval(compile(file.read(), source, "exec"), terms)
finally:
	file.close()


class City:
	def __init__(self, owner):
		self.owner = owner

	def isNone(self):
		return False

	def getOwner(self):
		return self.owner


class Player:
	def __init__(self, number, gold, rate):
		self.number, self.gold, self.rate = number, gold, rate
		self.cities = {}

	def isAlive(self):
		return True

	def isHuman(self):
		return self.number == 0

	def getTeam(self):
		return self.number

	def getGold(self):
		return self.gold

	def AI_maxGoldPerTurnTrade(self, other):
		return self.rate

	def getCity(self, number):
		return self.cities.get(number)


class Team:
	def __init__(self, number):
		self.contacts = set([0, 1, 2])
		self.war = set()

	def isHasMet(self, team):
		return team in self.contacts

	def isAtWar(self, team):
		return team in self.war


class Bridge:
	def __init__(self):
		self.gc = self
		self.players = [Player(0, 70, 8), Player(1, 90, 5), Player(2, 10, 1)]
		self.players[0].cities[8] = City(0)
		self.players[1].cities[8] = City(1)
		self.players[1].cities[9] = City(1)
		self.teams = [Team(i) for i in range(3)]
		self.legal = {
			0: set([("tech", 1), ("resource", 0), ("open_borders", -1), ("map", -1), ("city", 8)]),
			1: set([("tech", 2), ("resource", 1), ("open_borders", -1), ("city", 8), ("city", 9), ("war", 2)]),
		}

	def getMAX_CIV_PLAYERS(self):
		return len(self.players)

	def getPlayer(self, number):
		return self.players[number]

	def getTeam(self, number):
		return self.teams[number]

	def getNumTechInfos(self):
		return 3

	def getNumBonusInfos(self):
		return 2

	def checkItem(self, giver, taker, item):
		if item[0] == "peace" and self.teams[giver].isAtWar(taker):
			return
		if item[0] not in ("gold", "gold_per_turn") and item not in self.legal[giver]:
			raise ValueError("Unavailable")

	def itemText(self, item, owner):
		return "%s %s from %s" % (item[0], item[1], owner)


class TradeTermsTests(unittest.TestCase):
	def setUp(self):
		self.bridge = Bridge()
		self.gives = [("tech", 1), ("gold", 10)]
		self.wants = [("tech", 2), ("city", 8)]

	def catalog(self):
		return terms["catalog"](self.bridge, 1, 0, self.gives, self.wants)

	def resolve(self, decision, gpt, human):
		return terms["resolve"](self.bridge, 1, 0, self.gives, self.wants, decision, gpt, human)

	def test_catalog_shows_directions_and_ranges(self):
		catalog = self.catalog()
		gpt = dict([(row["id"], row) for row in catalog["gpt_gives"]])
		human = dict([(row["id"], row) for row in catalog["human_gives"]])
		self.assertEqual(catalog["requested_gpt_gives"], ["tech:2", "city:8"])
		self.assertEqual(catalog["offered_human_gives"], ["tech:1", "gold:10"])
		self.assertEqual(gpt["city:8"]["label"], "city 8 from 1")
		self.assertEqual((gpt["gold:amount"]["min"], gpt["gold:amount"]["max"]), (1, 90))
		self.assertEqual(human["gold_per_turn:amount"]["max"], 8)
		self.assert_("resource:0" in human and "map" in human and "open_borders" in gpt)
		self.assert_("city:9" not in gpt and "war:2" not in gpt and "city:8" not in human)
		self.assert_("tech:1" not in gpt and "tech:2" not in human)

	def test_accept_preserves_original_sides(self):
		self.assertEqual(self.resolve("accept", ["gold:3"], ["map"]), (self.gives, self.wants))
		self.bridge.players[1].cities[8].owner = 0
		self.assertEqual(self.catalog()["original_available"], False)
		self.assertRaises(ValueError, self.resolve, "accept", [], [])

	def test_counter_uses_live_ranges_and_rejects_duplicate_or_unknown_terms(self):
		self.assertEqual(self.resolve("counter", ["tech:2", "gold_per_turn:5"], ["gold:70"]),
			([("gold", 70)], [("tech", 2), ("gold_per_turn", 5)]))
		for bad in (["gold:1", "gold:2"], ["gold:0"], ["gold:-1"], ["gold:01"], ["gold:91"],
				["gold:amount"], ["gold_per_turn:6"], ["tech:2147483647"], ["tech:1"], ["city:9"], ["war:2"]):
			self.assertRaises(ValueError, self.resolve, "counter", bad, ["gold:1"])
		self.bridge.players[0].gold = 5
		self.assertRaises(ValueError, self.resolve, "accept", [], [])

	def test_mutual_treaties_and_wartime_terms(self):
		self.assertRaises(ValueError, self.resolve, "counter", ["open_borders"], [])
		self.assertEqual(self.resolve("counter", ["open_borders"], ["open_borders"]),
			([("open_borders", -1)], [("open_borders", -1)]))
		self.bridge.teams[0].war.add(1)
		self.bridge.teams[1].war.add(0)
		self.assertRaises(ValueError, self.resolve, "accept", [], [])
		self.assertEqual(self.resolve("counter", ["peace"], ["peace", "gold:4"]),
			([("peace", -1), ("gold", 4)], [("peace", -1)]))

	def test_specialised_terms_stay_with_their_original_owner_and_visible_target(self):
		self.wants = [("war", 2)]
		self.assertEqual(self.resolve("counter", ["war:2"], ["gold:6"]),
			([("gold", 6)], [("war", 2)]))
		self.assertRaises(ValueError, self.resolve, "counter", [], ["war:2"])
		self.bridge.teams[1].contacts.remove(2)
		self.assert_("war:2" not in [row["id"] for row in self.catalog()["gpt_gives"]])
		self.assertRaises(ValueError, self.resolve, "accept", [], [])

	def test_submission_is_directional_and_rechecked_after_chat(self):
		self.gives, self.wants = [], []
		for side in (0, 1):
			self.bridge.legal[side].update([("vassal", -1), ("surrender", -1)])
		for legal, wrong in [("vassal", "surrender"), ("surrender", "vassal")]:
			catalog = self.catalog()
			gpt = [row["id"] for row in catalog["gpt_gives"]]
			human = [row["id"] for row in catalog["human_gives"]]
			self.assert_(legal in gpt and wrong not in gpt)
			self.assert_(legal in human and wrong not in human)
			self.assertEqual(self.resolve("counter", [legal], ["gold:6"]), ([("gold", 6)], [(legal, -1)]))
			self.assertRaises(ValueError, self.resolve, "counter", [wrong], [])
			self.assertEqual(self.resolve("counter", [], [legal]), ([(legal,-1)], []))
			self.assertRaises(ValueError, self.resolve, "counter", [], [wrong])
			self.gives = [(legal,-1)]
			self.assertEqual(self.resolve("accept", [], []), (self.gives, []))
			self.gives = []
			self.wants = [(legal, -1)]
			self.assertEqual(self.resolve("accept", [], []), ([], self.wants))
			self.bridge.legal[1].remove((legal, -1))
			self.assertEqual(self.catalog()["original_available"], False)
			self.assertRaises(ValueError, self.resolve, "accept", [], [])
			self.assertRaises(ValueError, self.resolve, "counter", [legal], [])
			self.wants = []
			self.bridge.teams[0].war.add(1)
			self.bridge.teams[1].war.add(0)

	def test_no_conflicting_treaties_even_in_original_terms(self):
		self.bridge.legal[0].update([("vassal", -1), ("permanent_alliance", -1)])
		self.bridge.legal[1].update([("vassal", -1), ("surrender", -1), ("permanent_alliance", -1)])
		for give, want in [(["vassal", "vassal"], []), (["vassal"], ["vassal"]), ([], ["vassal", "vassal"]),
				(["permanent_alliance"], ["vassal", "permanent_alliance"])]:
			self.gives, self.wants = terms["parseIds"](give), terms["parseIds"](want)
			self.assertRaises(ValueError, self.resolve, "accept", [], [])
			self.assertRaises(ValueError, self.resolve, "counter", want, give)
		self.bridge.teams[0].war.add(1)
		self.bridge.teams[1].war.add(0)
		self.assertRaises(ValueError, self.resolve, "counter", ["peace", "surrender"], ["peace"])
		self.assertRaises(ValueError, self.resolve, "counter", ["surrender", "vassal"], [])

	def test_live_submission_needs_current_confirmation_and_fresh_legality(self):
		# Load only the two negotiation modules with local stand-ins for the game UI.
		class Popup:
			def __init__(self, *args):
				self.buttons = []
			def setHeaderString(self, title):
				pass
			def setBodyString(self, text):
				self.body = text
			def addButton(self, button):
				self.buttons.append(button)
			def setUserData(self, data):
				self.data = data
			def launch(self, immediate):
				popups.append(self)
		class Click:
			def __init__(self, button):
				self.button = button
			def getButtonClicked(self):
				return self.button

		B = self.bridge
		B.legal[1].add(("vassal", -1))
		B.g_worldRevision, B.turn = "original", 7
		B.getGame = lambda: B
		B.getGameTurn = lambda: B.turn
		B.getActivePlayer = lambda: 0
		B.getClaudePlayer = lambda: 1
		B.getPlayerScore = lambda seat: 100
		B.gameReady = lambda: True
		B.isAgent = lambda seat: seat == 1
		B.players[1].isClaude = lambda: True
		for p in B.players:
			p.getCivilizationShortDescription = lambda unused: "Test"
		B.collectMyEmpire = lambda seat: {"gold":90, "gold_per_turn":5, "research":"Test", "cities":[]}
		B.realName = B.pname = lambda seat: "Leader"
		B.EventContextTypes, B.EVENTCONTEXT_ALL = B, 0
		B.log = B.writeChat = B.writeEvent = B.actAs = lambda *args: None
		deals, popups = [], []
		B.executeDeal = lambda *args: deals.append(args)
		saved = dict([(key, sys.modules.get(key)) for key in ("Popup", "CivaiTradeTerms")])
		try:
			sys.modules["Popup"] = types.ModuleType("Popup")
			sys.modules["Popup"].PyPopup = Popup
			sys.modules["CivaiTradeTerms"] = types.ModuleType("CivaiTradeTerms")
			sys.modules["CivaiTradeTerms"].__dict__.update(terms)
			live = {}
			execfile(os.path.join(os.environ["CIVAI_VERIFY_PLUGIN"], "CivaiNegotiation.py"), live)
			live["bridge"], live["notice"] = lambda: B, lambda text: None
			for action in ["close", "expired", "revoked", "confirm"]:
				live["add"](0, 1, "chat", [], [], "What would you offer?")
				args = {"id":live["contactSerial"](0, 1), "decision":"counter", "text":"Offer",
					"gpt_gives":["vassal"], "human_gives":[]}
				if action == "close":
					self.assert_("sovereignty" not in live["read"](args))
				else:
					B.sovereigntyBrief = lambda: {"crisis":True}
					self.assertEqual(live["read"](args)["sovereignty"], {"crisis":True})
				self.assert_(live["respond"](args)["delivered"])
				popup = popups[-1]
				self.assertEqual(popup.buttons[0], "Confirm deal")
				self.assert_("Leader becomes your voluntary vassal" in popup.body)
				self.assertEqual(deals, [])
				if action == "expired":
					B.turn += 1
				if action == "revoked":
					B.legal[1].remove(("vassal", -1))
				live["replyApply"](0, popup.data, Click(action == "close" and 2 or 0))
				B.legal[1].add(("vassal", -1))
			self.assertEqual(deals, [(0, 1, [], [("vassal", -1)], 0)])
			live["replyApply"](0, popup.data, Click(0))
			self.assertEqual(len(deals), 1)
			B.legal[0].add(("surrender", -1))
			for i in (0, 1):
				B.teams[i].war.add(1-i)
			for choice in [2, 0]:
				live["add"](0, 1, "offer", [("surrender", -1)], [])
				args = {"id":live["contactSerial"](0, 1), "decision":"accept", "text":"I accept",
					"gpt_gives":[], "human_gives":[]}
				self.assert_(live["respond"](args)["delivered"])
				popup = popups[-1]
				self.assert_("YOU become a vassal of Leader" in popup.body)
				self.assertEqual(len(deals), 1)
				live["replyApply"](0, popup.data, Click(choice))
			self.assertEqual(deals[1], (0, 1, [("surrender", -1)], [], 0))
		finally:
			for key, module in saved.items():
				if module is None:
					sys.modules.pop(key, None)
				else:
					sys.modules[key] = module


result = unittest.TextTestRunner(verbosity=2).run(unittest.TestLoader().loadTestsFromTestCase(TradeTermsTests))
if not result.wasSuccessful():
	raise AssertionError("Trade terms verification failed")

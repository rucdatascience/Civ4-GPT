"""Read-only, spoiler-only timeline of the current match. Python 2.4."""
import os
import re
import time


# Some events belong in two filters. The unfiltered stream also shows new
# event kinds added by future bridge versions.
GROUPS = {
	"diplomacy": set("""firstContact first_contact changeWar war_declared peace_made
		vassalState submission revolt independence release_request release_requested independence_requested
		diplomacy proposal proposal_answered gift_received playerGoldTrade unexplained_change
		message_from_player message_from_leader say undelivered offer answer cancel
		group_say group_chat alliance alliance_update alliance_action
		war release_vassal demand_tribute answer_tribute tribute_demand tribute_complied tribute_revolt tribute_void
		proposals native_deal chat inbox relations tradeable offers votes""".split()),
	"war": set("""changeWar war_declared peace_made revolt tribute_revolt combat combat_animal combatResult
		unitKilled unitPillage unitPromoted city_changed_hands cityAcquired cityRazed city_razed
		nukeExplosion espionage_against_us setPlayerAlive victory war raze odds espionage""".split()),
	"empire": set("""cityBuilt city_founded cityAcquired cityAcquiredAndKept cityGrowth cityRazed
		city_changed_hands city_razed cityHurry hurried cityBuildingUnit cityBuildingBuilding
		city_queue_done buildingBuilt building_built projectBuilt project_built unitBuilt unit_built
		techAcquired techSelected tech_learned greatPersonBorn great_person goldenAge golden_age
		endGoldenAge improvementBuilt improvementDestroyed improvement_built routeBuilt
		cultureExpansion borders_expanded plotFeatureRemoved goodyReceived goody_hut victory
		spaceship_launched treasury_empty budget_suspended playerChangeStateReligion
		playerGoldTrade tribute_complied build research budget city hurry work civics spaceship""".split()),
	"orders": set("""unitMove selectionGroupPushMission unitBuildImprovement unitGifted
		unitPromoted unitSpreadReligionAttempt unit_done unit_arrived unit_disbanded unit_waiting
		ai_change_undone job_interrupted order_failed civai_notice techSelected cityBuildingUnit
		cityBuildingBuilding cityHurry auto_ready player_waiting""".split())
}
CONTROLLER = set("""world tool_request tool_result order_result model_error model_response
	turn_outcome turn_budget session_recovery session_reset job_start job_end""".split())
SKIP = set("catalog snapshot map_chunk map_end".split())
PRIVATE = re.compile(r"^(?:authorization|api[_-]?key|access_token|refresh_token|password|credentials|"
	r"encrypted_content|thread_id|account_id|environment|env|reasoning|prompt|policy|instructions|"
	r"schemas?|mailbox_id|world_revision|run_id|call_id|_.*)$", re.I)
SECRET = re.compile(r"\b(?:sk-[a-z0-9_-]{12,}|gh[pousr]_[a-z0-9_]{20,}|Bearer\s+[a-z0-9_.-]{8,}"
	r"|(?:OPENAI_API_KEY|OPENAI_ORG_ID|GITHUB_TOKEN)\s*=\s*\S+)", re.I)
KIND = re.compile(r'"kind"\s*:\s*"(\w+)"')
EVENT = re.compile(r'"event"\s*:\s*"(\w+)"')
COMMAND = re.compile(r'"command"\s*:\s*"(\w+)"')
CAMEL = re.compile(r"([a-z])([A-Z])")
BLOCK = 32768


def _backwards(path):
	# Snapshot the file length. No open file or borrowed native object is
	# retained by a paused iterator while the player is looking at a page.
	try:
		end = os.path.getsize(path)
	except OSError:
		return
	suffix = ""
	while end:
		start = max(0, end - BLOCK)
		try:
			f = open(path, "rb")
			try:
				f.seek(start)
				chunk = f.read(end-start)
			finally:
				f.close()
		except IOError:
			return
		if len(chunk) != end-start:
			return
		end = start
		parts = (chunk + suffix).split("\n")
		# A snapshot or prompt can be larger than a block. Keep only its
		# prefix so the kind is still visible without accumulating megabytes.
		suffix = parts[0][:BLOCK]
		for line in reversed(parts[1:]):
			if line.strip():
				yield line
	if suffix.strip():
		yield suffix


def _matches(category, tag, controller):
	if category == "all" or tag in GROUPS[category]:
		return True
	if category == "orders":
		return controller or tag.startswith("claude_")
	if category == "diplomacy":
		return tag.startswith("deal") or tag.startswith("live_")
	if category == "empire":
		return tag.startswith("religion") or tag.startswith("corporation")
	return False


def _stamp(d):
	if "time_ms" in d:
		t = d["time_ms"] / 1000.0
	elif "timestamp" in d:
		# The runner writes UTC. The game writes local clock strings.
		s = d["timestamp"]
		t = time.mktime((int(s[:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]),
			int(s[14:16]), int(s[17:19]), 0, 0, 0)) - time.timezone
	else:
		return unicode(d.get("time", ""))
	return unicode(time.strftime("%H:%M:%S", time.localtime(t)))


def _value(v, nested=False):
	if isinstance(v, dict):
		result = u", ".join([u"%s=%s" % (k.replace("_", " "), _value(v[k], True))
			for k in sorted(v) if not PRIVATE.match(k)])
		if nested:
			return u"(" + result + u")"
		return result
	if isinstance(v, list):
		return u"[" + u", ".join([_value(item, True) for item in v]) + u"]"
	return unicode(v)


def _safe(text):
	return SECRET.sub(u"[redacted]", text.replace(u"<", u"(").replace(u">", u")"))


def _name(B, i):
	if type(i) in (int, long) and 0 <= i < B.gc.getMAX_CIV_PLAYERS():
		return u" %s (#%d)" % (B.gc.getPlayer(i).getCivilizationShortDescription(0), i)
	if type(i) in (int, long) and i >= 0:
		return u" #%d" % i
	return u""


def _controller(d):
	kind = d["kind"]
	command = d.get("command", "")
	if kind == "tool_request":
		return u"Attempt #%s / %s" % (d.get("seq"), command), d.get("args", {})
	if kind == "tool_result":
		status = d.get("reason", "failed")
		if d.get("ok"):
			# An acknowledgement may only mean an order was queued.
			status = "receipt"
		title = u"%s / %s #%s" % (command, status, d.get("tool_id", "?"))
		return title, d.get("result", {})
	fields = ("command", "outcome", "elapsed_ms", "usage", "reason", "status", "mode", "requests",
		"ok", "confirmed_orders", "limited", "retried", "parallel_limit", "total_ms",
		"opening_ms", "follow_up_ms", "request_id", "selection_ready", "human_eliminated")
	return kind, dict((k, d[k]) for k in fields if k in d)


def _read(B, path, source, now, category):
	"""Branch markers affect older rows only, including when filtering."""
	controller = source == "gpt"
	ceiling = now
	revision = None
	start = now + 1
	seq = 0
	fresh = False
	for raw in _backwards(path):
		if fresh:
			break
		seq -= 1
		try:
			match = KIND.search(raw)
			if not match:
				continue
			kind = match.group(1)
			# The nested tribute item may precede the root kind in the
			# Python 2.4 serializer. Classify the record, not the item.
			if kind in ("city","resource","tech","gold"):
				kind = B.fromJson(raw).get("kind", kind)
			if kind in SKIP or (controller and kind not in CONTROLLER):
				continue
			tag = kind
			if controller:
				match = COMMAND.search(raw)
				if match:
					tag = match.group(1)
				# The archive retains full results and model output. The UI
				# only needs the receipt or token counts for these large rows.
				if kind == "tool_result" and len(raw) > 2500:
					pos = raw.find(',"result":')
					if pos > 0 and '"ok":' in raw[:pos]:
						raw = raw[:pos] + ',"result":"Details in local archive"}'
				if kind == "model_response":
					pos = raw.find(',"output":')
					if pos > 0:
						raw = raw[:pos] + "}"
			elif kind == "event":
				match = EVENT.search(raw)
				if match:
					tag = match.group(1)
			show = _matches(category, tag, controller)
			if not show and kind not in ("rewind", "branch", "world"):
				continue
			d = B.fromJson(raw)
			turn = d["turn"]
			if type(turn) not in (int, long):
				continue
			data = d.get("data", {})
			allowed = turn <= ceiling
			if kind in ("rewind", "branch"):
				ceiling = min(ceiling, turn-1)
				fresh = kind == "branch" and data.get("reason") == "new"
			if controller and d.get("world_revision"):
				rev = d["world_revision"]
				if revision and revision != rev:
					ceiling = min(ceiling, start-1)
					allowed = turn <= ceiling
				revision = rev
				start = min(start, turn)
			if not show or not allowed:
				continue
			who = d.get("player")
			if controller:
				label = u"GPT" + _name(B, who)
				tag, data = _controller(d)
			elif source == "engine":
				role = d.get("actor", "engine")
				label = {"human":u"Human", "gpt":u"GPT", "native_ai":u"Native AI",
					"engine":u"Engine", "barbarian":u"Barbarian"}.get(role, u"Unknown") + _name(B, who)
				data.pop("event", None)
				tag = CAMEL.sub(r"\1 \2", tag).lower()
			else:
				who = source
				label = u"Observed by" + _name(B, source)
				data = dict((k,v) for k,v in d.items() if k not in ("turn","year","time","kind"))
			if type(who) not in (int, long):
				who = -1
			title = u"%s   /   %s" % (label, tag.replace("_", " ").replace("claude ", "GPT "))
			body = _value(data)
			if not body:
				body = u"Turn %d" % turn
			row = (turn, _safe(_stamp(d)), who, d.get("seq", seq), _safe(title), _safe(body))
		except Exception:
			# An interrupted final write must not hide the rest of a match.
			continue
		yield row


def stream(B, human, category="all"):
	"""Lazily merge engine, observer and controller evidence, newest first."""
	if category != "all" and category not in GROUPS:
		return
	if not B.gameReady() or not B.seatsConfigured():
		return
	game = B.gc.getGame()
	if game.isGameMultiPlayer() or game.getActivePlayer() != human or human not in B.humanPlayers():
		return
	now, revision = game.getGameTurn(), B.g_worldRevision
	del game
	root = os.path.normpath(B.OUT_DIR)
	controller = root
	if os.path.basename(root).lower() == "bridge":
		controller = os.path.dirname(root)
	files = [("engine", os.path.join(root, "research", "engine.jsonl")),
		("gpt", os.path.join(controller, "research", "gpt.jsonl"))]
	for i in range(B.gc.getMAX_CIV_PLAYERS()):
		files.append((i, os.path.join(root, "p%d" % i, "events.jsonl")))
	sources = []
	for source, path in files:
		rows = _read(B, path, source, now, category)
		try:
			sources.append((rows.next(), rows))
		except StopIteration:
			pass
	while sources and B.g_worldRevision == revision:
		index = max([(sources[i][0][:2], i) for i in range(len(sources))])[1]
		row, rows = sources.pop(index)
		yield row
		try:
			sources.append((rows.next(), rows))
		except StopIteration:
			pass

"""Read-only conquest briefing for one CIVAI seat."""


def _label(value, limit=28):
	text = u" ".join(unicode(value or u"").split())
	return text[:limit]


def _leader(row):
	if row.get("human"):
		return _label(row.get("civ") or u"Human player")
	return _label(row.get("name") or row.get("civ") or u"Known rival")


def _team_flag(team, method, target):
	check = getattr(team, method, None)
	return check is not None and check(target)


def _visible_cities(player, our_team_id):
	visible = []
	city, cursor = player.firstCity(False)
	while city is not None and not city.isNone():
		# In fog, current city names and capital status can differ from last observation.
		if city.isVisible(our_team_id, False):
			visible.append((not city.isCapital(), _label(city.getName(), 22), city.getX(), city.getY()))
		city, cursor = player.nextCity(cursor, False)
	return visible


def _rivals(B, known, our_team, our_team_id):
	team_names = {our_team_id: u"us"}
	for row in known:
		team_names.setdefault(row["team"], _leader(row))
	rows = []
	for rival in known:
		player_id = rival["id"]
		team_id = rival["team"]
		other = B.gc.getTeam(team_id)
		at_war = our_team.isAtWar(team_id)
		if at_war:
			status = u"at war"
		elif _team_flag(our_team, "isForcePeace", team_id):
			status = u"forced peace active"
		elif _team_flag(our_team, "canDeclareWar", team_id):
			status = u"at peace; can declare"
		else:
			status = u"at peace; cannot declare now"
		attitude = _label(rival.get("their_attitude_to_me"), 28).replace(u"ATTITUDE_", u"")
		if attitude and not rival.get("human"):
			status += u", " + attitude.replace(u"_", u" ").lower()
		if _team_flag(our_team, "isVassal", team_id):
			status += u", our master"
		elif _team_flag(other, "isVassal", our_team_id):
			status += u", our vassal"
		else:
			for master_id in sorted(team_names):
				if master_id != team_id and master_id != our_team_id and _team_flag(other, "isVassal", master_id):
					status += u", vassal of " + _label(team_names[master_id], 18)
					break
		cities = _visible_cities(B.gc.getPlayer(player_id), our_team_id)
		cities.sort()
		places = []
		for ordinary, name, x, y in cities[:2]:
			if not ordinary:
				name += u" capital"
			places.append(u"%s (%d,%d)" % (name, x, y))
		text = u"%s: %s" % (_leader(rival), status)
		if places:
			text += u". " + u", ".join(places)
		rows.append((not at_war, not cities, player_id, text))
	rows.sort()
	return [row[3] for row in rows]


def _military(B, player, state, empire):
	domain = B.DomainTypes
	land, ready, wounded, siege, sea, air, berths = (0, 0, 0, 0, 0, 0, 0)
	positions = {}
	for snapshot in state.get("my_units", []):
		unit = player.getUnit(snapshot["id"])
		if unit is None or unit.isNone():
			continue
		where = unit.getDomainType()
		if where == domain.DOMAIN_SEA:
			sea += int(unit.canFight())
			berths += max(0, unit.cargoSpaceAvailable(-1, domain.DOMAIN_LAND))
		elif where == domain.DOMAIN_AIR:
			air += int(unit.canAirAttack())
		elif where == domain.DOMAIN_LAND and unit.canFight():
			land += 1
			damage = snapshot["damage"]
			wounded += int(damage > 0)
			onboard = unit.isCargo()
			can_attack = unit.canAttack() and not onboard
			ready += int(can_attack and snapshot["moves"] > 0 and damage <= 25)
			siege += int(unit.bombardRate() > 0 or unit.collateralDamage() > 0)
			if not onboard:
				pos = snapshot["x"], snapshot["y"]
				positions[pos] = positions.get(pos, 0) + 1
	readiness = u"Land %d (%d attack-ready, %d wounded, %d siege/bombard); sea %d; air %d; free troop berths %d." % (
		land, ready, wounded, siege, sea, air, berths)
	if "gold" in empire and "gold_per_turn" in empire:
		readiness += u" Treasury %d, %+d/turn; unit supply %d." % (
			empire["gold"], empire["gold_per_turn"], empire.get("finances", {}).get("unit_supply", 0))
	rallies = [(-count, x, y) for (x, y), count in positions.items() if count > 1]
	rallies.sort()
	cities = empire.get("cities", [])
	city_at = dict([((city["x"], city["y"]), city) for city in cities])
	places = []
	for count, x, y in rallies[:2]:
		city = city_at.get((x, y))
		name = city and (_label(city["name"], 22) + u" ") or u""
		places.append(u"%s(%d,%d) %d land units" % (name, x, y, -count))
	if not places:
		for city in cities:
			if city.get("capital"):
				places.append(u"Capital %s (%d,%d); no land stack seen" %
					(_label(city["name"], 22), city["x"], city["y"]))
				break
	return readiness, places


def _threats(state, known):
	names = dict([(row["id"], _leader(row)) for row in known])
	priority = {"inside": 0, "near": 1, "elsewhere": 2}
	area = {"inside": u"inside borders", "near": u"near borders"}
	stacks = []
	for group in state.get("foreign_seen", []):
		if not group.get("war") or not group.get("units"):
			continue
		units = group["units"]
		zone = group.get("where", "elsewhere")
		owner = names.get(group["owner"], u"Hostile")
		x, y = group["x"], group["y"]
		note = u"%s (%d,%d): %d units, %s" % (owner, x, y, len(units), _label(units[0], 20))
		if zone in area:
			note += u"; " + area[zone]
		stacks.append((priority.get(zone, 2), -len(units), x, y, note))
	stacks.sort()
	return [row[4] for row in stacks[:3]]


def brief(B, state):
	result = {"objective": u"Pursue world domination through conquest, rebuilding and diplomacy. Continue the campaign after any official result while turns remain playable."}
	me = state.get("me", -1)
	if me < 0:
		return result
	player = B.gc.getPlayer(me)
	our_team_id = player.getTeam()
	our_team = B.gc.getTeam(our_team_id)
	met = [row for row in state.get("players", []) if row.get("met") and "team" in row]
	known = [row for row in met if row["team"] != our_team_id and not row.get("barbarian")
		and our_team.isHasMet(row["team"])]
	game = B.gc.getGame()
	winner = game.getWinner()
	if winner >= 0:
		winner_name = u"an unmet team"
		if winner == our_team_id:
			winner_name = u"our team"
		else:
			for row in known:
				if row["team"] == winner:
					winner_name = _leader(row)
					break
		victory = game.getVictory()
		method = u"official victory"
		if victory >= 0:
			method = _label(B.gc.getVictoryInfo(victory).getDescription(), 40)
		result["official_result"] = u"%s won by %s. Keep pursuing conquest." % (winner_name, method)
	result["readiness"], result["rally"] = _military(B, player, state, state.get("my_empire", {}))
	rivals = _rivals(B, known, our_team, our_team_id)
	# Keep the briefing short even in a crowded scenario.
	shown = []
	budget = 800
	for row in rivals[:6]:
		if len(row) > budget:
			break
		shown.append(row)
		budget -= len(row) + 4
	result["rivals"] = shown
	if len(rivals) > len(shown):
		result["more_known_rivals"] = len(rivals) - len(shown)
	result["visible_threats"] = _threats(state, known)
	result["planning"] = u"Cover threatened cities first. Scout a viable approach, then assemble combined arms and transport for the next target."
	return result

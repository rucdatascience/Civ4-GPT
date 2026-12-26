"""Read a Beyond the Sword v4 replay into plain Python values.

Follows CvReplayInfo::write and CvReplayMessage::write. The result contains
unedited in-game names, event text, and a possibly local mod directory.
Redact before sharing. No filesystem operations beyond reading the input.

Player IDs in a replay are *compact indices* into players. In the two seven
civilization games, 0..6 match occupied seats, 7 denotes barbarians (slot 18).
Negative values are intentionally retained, e.g. unowned plots and no winner.
Stock 3.19 enum names are provided for readability. Keep numeric IDs if using
another mod that reorders the XML tables.
"""
from hashlib import sha256
from pathlib import Path
import re
import zlib
from struct import Struct


LEADERS = """BARBARIAN ALEXANDER ASOKA AUGUSTUS BISMARCK BOUDICA BRENNUS
CATHERINE CHARLEMAGNE CHURCHILL CYRUS DARIUS DE_GAULLE ELIZABETH FREDERICK
GANDHI GENGHIS_KHAN GILGAMESH HAMMURABI HANNIBAL HATSHEPSUT HUAYNA_CAPAC
ISABELLA JOAO JULIUS_CAESAR JUSTINIAN KUBLAI_KHAN LINCOLN LOUIS_XIV MANSA_MUSA
CHINESE_LEADER MEHMED MONTEZUMA NAPOLEON PACAL PERICLES PETER QIN_SHI_HUANG
RAMESSES RAGNAR FRANKLIN_ROOSEVELT SALADIN SHAKA SITTING_BULL STALIN SULEIMAN
SURYAVARMAN TOKUGAWA VICTORIA WANGKON WASHINGTON WILLEM_VAN_ORANJE ZARA_YAQOB""".split()
VICTORIES = "SCORE TIME CONQUEST DOMINATION CULTURAL SPACE_RACE DIPLOMATIC".split()
ERA = "ANCIENT CLASSICAL MEDIEVAL RENAISSANCE INDUSTRIAL MODERN FUTURE".split()
SPEED = "MARATHON EPIC NORMAL QUICK".split()
DIFFICULTY = "SETTLER CHIEFTAIN WARLORD NOBLE PRINCE MONARCH EMPEROR IMMORTAL DEITY".split()
WORLD = "DUEL TINY SMALL STANDARD LARGE HUGE".split()
MESSAGE_KINDS = ("major_event", "city_founded", "plot_owner_change")
WIN = re.compile(r"\bhas won an? (Space Race|Domination|Conquest|Time|Cultural|Diplomatic|Score) Victory\b", re.I)
I32 = Struct("<i")


def named(table, key, prefix=""):
    return prefix + table[key] if 0 <= key < len(table) else None


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, n):
        if n < 0 or n > len(self.data) - self.pos:
            raise ValueError("Truncated replay at byte %d" % self.pos)
        self.pos += n
        return self.data[self.pos-n:self.pos]

    def integer(self):
        return I32.unpack(self.take(4))[0]

    def count(self, limit):
        n = self.integer()
        if not 0 <= n <= limit:
            raise ValueError("Invalid record count at byte %d" % (self.pos - 4))
        return n

    def wide(self):
        return self.take(self.count(1_000_000) * 2).decode("utf-16-le")


def _parse_replay(path):
    """Return all replay messages and all recorded turn histories, inclusive."""
    data = Path(path).read_bytes()
    r = Reader(data)
    i = r.integer
    version = i()
    if version != 4:
        raise ValueError("Expected a v4 Beyond the Sword replay")
    meta = dict(version=version, active_player=i(), difficulty_id=i(),
                leader_name=r.wide(), civ_description=r.wide(),
                civ_short_description=r.wide(), civ_adjective=r.wide(),
                map_script=r.wide(), world_size_id=i(), climate_id=i(),
                sea_level_id=i(), era_id=i(), game_speed_id=i(),
                game_option_ids=[i() for _ in range(r.count(2048))],
                victory_ids=[i() for _ in range(r.count(2048))],
                active_player_victory_id=i())
    meta.update(difficulty=named(DIFFICULTY, meta["difficulty_id"], "HANDICAP_"),
                world_size=named(WORLD, meta["world_size_id"], "WORLDSIZE_"),
                era=named(ERA, meta["era_id"], "ERA_"),
                game_speed=named(SPEED, meta["game_speed_id"], "GAMESPEED_"),
                victories=[named(VICTORIES, x, "VICTORY_") for x in meta["victory_ids"]])
    messages = []
    victory = None
    for seq in range(1, r.count(min(2_000_000, len(data) // 28)) + 1):
        turn, kind, x, y, player, text, color = i(), i(), i(), i(), i(), r.wide(), i()
        msg = dict(seq=seq, turn=turn, kind=named(MESSAGE_KINDS, kind), type_id=kind,
                   player=player, x=x, y=y, text=text, color=color)
        messages.append(msg)
        # The serialized victory ID is -1 when the viewing player lost.
        # Use the native game-won message to identify another victor.
        match = WIN.search(text) if kind == 0 else None
        if match:
            victory = dict(turn=turn, player=player, message_seq=seq,
                           type="VICTORY_" + match.group(1).upper().replace(" ", "_"))
    meta.update(initial_turn=i(), start_year=i(), final_turn=i(),
                final_date=r.wide(), calendar_id=i(), normalized_score=i())
    first, last = meta["initial_turn"], meta["final_turn"]
    if not 0 <= first <= last:
        raise ValueError("Invalid turn range")
    if victory and victory["turn"] != last:
        raise ValueError("Game-won message is not on the final replay turn")
    win_type = named(VICTORIES, meta["active_player_victory_id"], "VICTORY_")
    if win_type:
        if victory and victory["type"] != win_type:
            raise ValueError("Victory message and active player's victory disagree")
        if not victory:
            victory = dict(turn=last, player=meta["active_player"], message_seq=None,
                           type=win_type)
    players, scores = [], []
    for player in range(r.count(512)):
        leader_id, color = i(), i()
        players.append(dict(player=player, leader_id=leader_id,
                            leader=named(LEADERS, leader_id, "LEADER_"), color=color))
        if r.count(1_000_000) != last - first + 1:
            raise ValueError("Score history has the wrong number of turns")
        for turn in range(first, last+1):
            scores.append(dict(turn=turn, player=player, score=i(), economy=i(),
                               industry=i(), agriculture=i()))
    scores.sort(key=lambda row: (row["turn"], row["player"]))
    meta.update(width=i(), height=i())
    # Stock BtS stores one final minimap snapshot. Do not export image bytes.
    pixels = r.take(512 * 512 // 2)
    meta["minimap_sha256"] = sha256(pixels).hexdigest()
    meta["multiplayer"] = bool(r.take(1)[0])
    meta["mod_name"] = r.take(r.count(65536)).decode("latin-1")
    if r.pos != len(data):
        raise ValueError("Unexpected trailing replay data")
    if not 0 <= meta["active_player"] < len(players):
        raise ValueError("Invalid active replay player")
    if any(not (-1 <= m["player"] < len(players) and first <= m["turn"] <= last)
           for m in messages):
        raise ValueError("Replay contains out-of-range player or turn")
    return dict(metadata=meta, players=players, scores=scores, messages=messages,
                victory=victory)


# Save extension, verified on these two games. CvPlayer writes turn maps in
# native hash-table order, so do not infer turn numbers from byte positions.
_FIELDS = ("score", "economy", "industry", "agriculture", "power", "culture", "espionage")
_GAME_HEADER = Struct("<23i5B6i")
_PAIR = Struct("<ii")
_MSG = Struct("<6i")


def _payload(path, first, minimum_turn):
    raw = Path(path).read_bytes()
    for candidate in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", raw[:65536]):
        pos = candidate.start() - 4
        if pos < 0 or I32.unpack_from(raw, pos)[0] != 65536:
            continue
        stream = zlib.decompressobj()
        buf = bytearray()
        try:
            # Civ4 uses a sequence of size-prefixed chunks of ONE stream.
            # Z_SYNC_FLUSH doesn't set stream.eof. Check against game data below.
            while pos + 4 <= len(raw):
                n = I32.unpack_from(raw, pos)[0]
                pos += 4
                if not 0 < n <= 65536 or pos + n > len(raw):
                    break
                buf.extend(stream.decompress(raw[pos:pos+n], 128*1024*1024-len(buf)))
                if len(buf) >= 128*1024*1024:
                    raise ValueError("Save exceeds parser limit")
                pos += n
                if n < 65536:
                    break
        except zlib.error:
            continue
        if len(buf) < _GAME_HEADER.size:
            continue
        fields = _GAME_HEADER.unpack_from(buf)
        if fields[0] == 1 and fields[2] == first and minimum_turn <= fields[1]+fields[2] < 100000:
            return buf, fields
    raise ValueError("Expected a matching, post-victory BtS save")


def _extend_messages(data, result, last):
    rows, first = result["messages"], result["metadata"]["initial_turn"]
    packed = bytearray()
    for m in rows:
        s = m["text"].encode("utf-16-le")
        packed.extend(_MSG.pack(m["turn"], m["type_id"], m["x"], m["y"],
                                m["player"], len(s)//2))
        packed.extend(s)
        packed.extend(I32.pack(m["color"]))
    # Only use this extension when the ENTIRE official log matches exactly.
    index = data.find(packed)
    if not packed or index < 4 or data.find(packed, index+1) >= 0:
        raise ValueError("The official replay log is not a unique prefix of this save")
    r = Reader(data)
    r.pos = index-4
    size = r.count(2_000_000)
    if size < len(rows):
        raise ValueError("Saved replay log is shorter than the official replay")
    r.pos += len(packed)
    for seq in range(len(rows)+1, size+1):
        turn, kind, x, y, player = (r.integer() for _ in range(5))
        text, color = r.wide(), r.integer()
        if not first <= turn <= last or kind not in (0, 1, 2):
            raise ValueError("Unexpected saved replay record")
        # The archive has seven human/AI slots and a compressed barbarian entry.
        if player == 18 and result["players"][-1]["leader_id"] == 0:
            player = len(result["players"])-1
        if not -1 <= player < len(result["players"]):
            raise ValueError("Saved replay contains an unmapped player")
        rows.append(dict(seq=seq, turn=turn, kind=MESSAGE_KINDS[kind], type_id=kind,
                         player=player, x=x, y=y, text=text, color=color))


def _maps(data, first, last):
    n = last-first+1
    offsets = set()
    # CvGame::updateScore writes every regular slot, even if not occupied.
    # Barbarian seats have no score map, but their other six histories exist.
    for marker in (I32.pack(n), _PAIR.pack(0, n-1)):
        for candidate in re.finditer(re.escape(marker), data):
            offsets.add(candidate.start())
    for offset in sorted(offsets):
        pos = offset
        maps = []
        for _ in _FIELDS:
            if pos+4 > len(data):
                break
            length = I32.unpack_from(data, pos)[0]
            pos += 4
            if not 0 <= length <= n or pos + length*8 > len(data):
                break
            if not maps and length not in (0, n):
                break
            pairs = dict(_PAIR.iter_unpack(data[pos:pos+8*length]))
            pos += 8*length
            if len(pairs) != length or any(t < first or t > last for t in pairs):
                break
            if len(maps) >= 2 and pairs.keys() != maps[1].keys():
                break
            maps.append(pairs)
        if len(maps) == len(_FIELDS) and maps[1]:
            yield offset, maps


def _extend_scores(data, result, last):
    meta = result["metadata"]
    first = meta["initial_turn"]
    candidates = list(_maps(data, first, last))
    rows, previous = [], -1
    for seat in result["players"]:
        player = seat["player"]
        official = [r for r in result["scores"] if r["player"] == player]
        # Verify all four official curves, for every turn and every seat,
        # before adding the save-only series and post-victory turns.
        matches = [(pos, maps) for pos, maps in candidates
                   if all(maps[j].get(r["turn"], 0) == r[key]
                          for r in official for j, key in enumerate(_FIELDS[:4]))]
        if len(matches) != 1 or matches[0][0] <= previous:
            raise ValueError("Ambiguous or inconsistent score history for player %d" % player)
        previous, maps = matches[0]
        for t in range(first, last+1):
            row = dict(turn=t, player=player)
            # The engine getters return zero for a missing turn, e.g. after
            # elimination. Expose this distinction for statistical analysis.
            row.update({k: m.get(t, 0) for k, m in zip(_FIELDS, maps)})
            row["defaulted"] = [k for k, m in zip(_FIELDS, maps) if t not in m]
            rows.append(row)
    result["scores"] = sorted(rows, key=lambda row: (row["turn"], row["player"]))


def parse(path, save_path=None):
    """Read a replay. Optionally extend it using a matched saved game.

    metadata.final_turn and final_date always refer to the official replay.
    metadata.recorded_through_turn is the end of available saved history.
    Use seq > metadata.replay_message_count to identify save-only messages.
    Supply a save for power, culture, espionage, and defaulted metrics.
    """
    result = _parse_replay(path)
    meta = result["metadata"]
    meta.update(recorded_through_turn=meta["final_turn"],
                replay_message_count=len(result["messages"]),
                replay_score_count=len(result["scores"]))
    if save_path is None:
        return result
    data, header = _payload(save_path, meta["initial_turn"], meta["final_turn"])
    last = header[1]+header[2]
    outcome = result["victory"]
    if outcome and named(VICTORIES, header[-2], "VICTORY_") != outcome["type"]:
        raise ValueError("Victory type mismatch")
    _extend_messages(data, result, last)
    _extend_scores(data, result, last)
    meta.update(recorded_through_turn=last, saved_winner_team=header[-3],
                saved_victory_id=header[-2], saved_game_state=header[-1],
                saved_cities=header[8], saved_population=header[9])
    return result


def check_archive(directory):
    """Match archive projections to native replay and save bytes."""
    import json
    directory = Path(directory)
    meta = json.loads((directory / 'manifest.json').read_bytes())
    saves = json.loads((directory / 'checkpoints.json').read_bytes())
    selected = max(saves, key=lambda row: (row['turn'], row['kind'] == 'manual'))
    path = (directory / selected['file']).resolve()
    if path.parent != (directory / 'checkpoints').resolve() or path.suffix != '.CivBeyondSwordSave':
        raise ValueError('Unexpected checkpoint path')
    result = parse(directory / 'official.CivBeyondSwordReplay', path)
    if result['victory'] != meta.get('native_victory', meta['victory']):
        raise ValueError('Victory mismatch')
    for key, file in [('messages', 'replay.ndjson'), ('scores', 'scores.ndjson')]:
        rows = [json.loads(line) for line in (directory / file).read_bytes().splitlines()]
        if len(rows) != len(result[key]):
            raise ValueError('Record count mismatch for ' + key)
        for i, (decoded, actual) in enumerate(zip(result[key], rows), 1):
            p = decoded['player']
            if p >= 0:
                decoded['player'] = next(s['player'] for s in meta['players'] if s['replay_index'] == p)
            if any(actual.get(k) != v for k, v in decoded.items()):
                raise ValueError('%s mismatch at line %d' % (file, i))
        print('Verified', len(rows), key)


if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser(description='Cross-check archived BtS events and score histories.')
    cli.add_argument('directory', type=Path, help='Match directory with a native replay and score histories')
    check_archive(cli.parse_args().directory)

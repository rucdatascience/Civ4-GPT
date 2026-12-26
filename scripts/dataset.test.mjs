import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { join } from 'node:path';
import { test } from 'node:test';
import { readRows, verify } from './archive.mjs';

const base = join(import.meta.dirname, '..', 'game-data');
const folders = (await readdir(base, { withFileTypes: true })).filter(entry => entry.isDirectory());
assert.ok(folders.length, 'Missing match folders in game-data');

function checkReport(markdown, meta) {
  const text = markdown.replace(/<!--[\s\S]*?-->/g, '').trim();
  // The export also has a title, a roster and a turn range. Those alone are not a report.
  assert.doesNotMatch(text, /Draft for review|Cite decisive events by world_revision|Confirm victory, branch boundaries|^\s*(?:TODO|TBD|FIXME|待补充|待撰写)\s*$/im);
  assert.doesNotMatch(meta.sharing ?? '', /^Local draft\b/i, 'Review the sharing statement before publication');
  assert.ok(meta.sharing?.trim(), 'Describe consent and sharing limits');
  assert.ok(meta.submitted_by_github, 'Give the public GitHub username of the contributor');
  assert.ok(text.includes('https://github.com/'+meta.submitted_by_github), 'Link to the contributor in the report');
  for (const p of meta.players.filter(p=>p.actor==='human')) {
    if (p.player_handle) assert.ok(text.includes(p.player_handle), 'Credit the human player in the report');
    else assert.ok(['withheld','unknown'].includes(p.handle_status), 'Provide a public nickname or document why it is unavailable');
    if (p.github_login) assert.ok(text.includes('https://github.com/'+p.github_login), 'Link the credited human player');
  }
  const prose = text.split(/\r?\n/).filter(line => !/^\s*(?:#|[-*] Seat \d+|Recorded turn range )/.test(line)).join('\n');
  assert.match(prose, /\p{L}/u, 'Missing match narrative');
  const numbers = prose.match(/\d+/g) ?? [];
  assert.ok(numbers.some(n => +n >= meta.first_turn && +n <= meta.last_turn), 'Cite a recorded turn in the report');
}

async function checkProjections(dir, meta, seats) {
  const json = async name => JSON.parse(await readFile(join(dir, name + '.json'), 'utf8'));
  const settings = await json('settings');
  const saves = await json('checkpoints');
  const { first_turn: first, last_turn: last } = meta;
  const victory = meta.native_victory ?? meta.victory;
  assert.deepEqual([settings.initial_turn, settings.recorded_through_turn], [first, last]);
  assert.equal(seats.get(settings.active_player)?.actor, 'human');
  const totals = { checkpoints: saves.length, checkpoint_turns: new Set(saves.map(s => s.turn)).size,
    replay_messages: 0, official_messages: 0, observations: 0, chat_copies: 0, score_rows: 0, metered_requests: 0 };
  async function* rows(name) {
    for await (const row of readRows(join(dir, name + '.ndjson'))) {
      assert.ok(Number.isSafeInteger(row.turn) && first <= row.turn && row.turn <= last, name + ' turn out of range');
      yield row;
    }
  }

  let previous = first, result;
  for await (const row of rows('replay')) {
    assert.equal(row.seq, ++totals.replay_messages, 'Replay sequence differs from native order');
    assert.ok(row.turn >= previous, 'Replay turns must be ordered');
    previous = row.turn;
    assert.equal(row.source, row.seq <= settings.replay_message_count ? 'replay' : 'save_extension');
    if (row.source === 'replay') totals.official_messages++;
    assert.ok(row.player === -1 || seats.has(row.player));
    assert.equal(row.controller, row.player === -1 ? 'engine' : seats.get(row.player).actor);
    if (row.seq === victory?.message_seq) result = row;
  }
  assert.equal(totals.official_messages, settings.replay_message_count);
  if (victory) {
    assert.ok(result && result.source === 'replay' && result.kind === 'major_event', 'Missing official victory event');
    assert.deepEqual([result.turn, result.player], [victory.turn, victory.player]);
    assert.equal(settings.final_turn, victory.turn);
    assert.equal(settings.saved_winner_team, seats.get(victory.player).team ?? victory.player);
    assert.equal(settings.victories[settings.victory_ids.indexOf(settings.saved_victory_id)], victory.type);
    for (const save of saves) {
      if (save.turn < victory.turn) assert.equal(save.winner_team, -1);
      // A save on the winning turn can precede the victory event.
      if (save.turn > victory.turn || save.winner_team >= 0)
        assert.deepEqual([save.winner_team, save.victory_id], [settings.saved_winner_team, settings.saved_victory_id]);
    }
  } else assert.equal(settings.saved_winner_team, -1, 'Manifest omits a recorded victory');

  // Each file and observer has its own sequence. Reloading can rewind the turn.
  for (const [file, key] of [['observations', 'observations'], ['chat', 'chat_copies']]) {
    const ids = new Map();
    for await (const row of rows(file)) {
      totals[key]++;
      assert.equal(seats.get(row.observer)?.actor, 'gpt', 'Unknown observer in ' + file);
      assert.ok(Number.isSafeInteger(row.seq) && row.seq > (ids.get(row.observer) ?? 0), 'Invalid observer sequence in ' + file);
      ids.set(row.observer, row.seq);
      if (row.player !== null) assert.equal(row.actor, seats.get(row.player)?.actor);
      if (file === 'chat') assert.ok(row.recipient === 'all' || seats.has(row.recipient));
      else {
        assert.ok(Number.isSafeInteger(row.segment) && row.segment > 0);
        assert.equal(row.raw_turn, row.turn + Number(row.kind === 'player_turn_begins'));
      }
    }
  }
  const seen = new Set();
  for await (const row of rows('scores')) {
    assert.ok(seats.has(row.player));
    assert.equal(row.controller, seats.get(row.player).actor);
    const key = row.turn + '/' + row.player;
    assert.ok(!seen.has(key), 'Duplicate score ' + key);
    seen.add(key);
  }
  totals.score_rows = seen.size;
  assert.equal(seen.size, seats.size * (last - first + 1), 'Missing seat-turn scores');
  let low = Infinity, high = -Infinity;
  for await (const row of rows('usage')) {
    totals.metered_requests++;
    assert.equal(seats.get(row.player)?.actor, 'gpt');
    low = Math.min(low, row.turn);
    high = Math.max(high, row.turn);
  }
  if (totals.metered_requests) assert.deepEqual(meta.usage_turn_range, [low, high]);
  if (meta.source === 'historical') return assert.deepEqual(meta.totals, totals);
  assert.equal(victory.turn, meta.victory.turn);
  assert.equal(settings.saved_winner_team, meta.victory.team);
  assert.equal(settings.saved_victory_id, meta.victory.victory);
  assert.equal(totals.checkpoints, meta.totals.checkpoints);
  assert.equal(totals.checkpoint_turns, meta.capture.checkpoint_turns);
  assert.equal(totals.metered_requests, meta.totals.usage);
  assert.equal(totals.replay_messages, meta.projections.replay);
  assert.equal(totals.score_rows, meta.projections.scores);
  assert.equal(totals.observations, meta.projections.observations);
  assert.equal(totals.chat_copies, meta.projections.chat);
}

async function checkDiplomacy(dir, meta) {
  // Keep the public index tied to the controller's actual reply and delivery receipt.
  const jobs = new Map();
  for await (const row of readRows(join(dir, 'gpt.ndjson'))) {
    if (row.mode !== 'diplomacy') continue;
    const key = row.run_id + '/' + (row.job_id ?? row.seq);
    if (row.kind === 'job_start') jobs.set(key, {start: row});
    const job = jobs.get(key);
    if (row.kind === 'model_response') job.response = row;
    if (row.kind === 'tool_result' && row.command === 'live_reply') job.receipt = row;
  }
  assert.equal(jobs.size, meta.projections.diplomacy_jobs);
  let delivered = 0;
  for await (const row of readRows(join(dir, 'diplomacy.ndjson'))) {
    const key = meta.harness_version.run_id + '/' + row.job_id;
    const {start, response, receipt} = jobs.get(key);
    assert.deepEqual([row.player, row.turn], [start.player, start.turn]);
    assert.equal(row.response_seq, response?.seq ?? null);
    assert.deepEqual(row.generated, response?.negotiation ?? null);
    assert.equal(row.delivery_seq, receipt?.seq ?? null);
    assert.equal(row.delivered, Boolean(receipt?.ok && receipt.result?.delivered));
    if (row.delivered) delivered++;
    jobs.delete(key);
  }
  assert.equal(jobs.size, 0);
  assert.equal(delivered, meta.projections.delivered_live_replies);
}

for (const { name } of folders) {
  const dir = join(base, name);
  test(name + ' has a reviewed report and consistent match evidence', async () => {
    const meta = JSON.parse(await readFile(join(dir, 'manifest.json'), 'utf8'));
    assert.equal(meta.id, name);
    assert.ok(Number.isSafeInteger(meta.first_turn) && Number.isSafeInteger(meta.last_turn) &&
      meta.first_turn >= 0 && meta.first_turn <= meta.last_turn);
    checkReport(await readFile(join(dir, 'README.md'), 'utf8'), meta);
    if ((await readdir(dir)).includes('README.zh-CN.md')) checkReport(await readFile(join(dir, 'README.zh-CN.md'), 'utf8'), meta);
    const seats = new Map(meta.players.map(p => [p.player, p]));
    assert.ok(seats.size && seats.size === meta.players.length, 'Missing or duplicate seats');
    if (meta.source === 'historical') return checkProjections(dir, meta, seats);
    assert.equal(meta.source, 'live');
    // The exporter uses the last recorded victory, even when earlier branches won too.
    let victory = null;
    for await (const row of readRows(join(dir, 'engine.ndjson'))) {
      if (row.kind === 'event' && row.data.event === 'victory')
        victory = {turn: row.turn, world_revision: row.world_revision, seq: row.seq, ...row.data};
    }
    assert.deepEqual(meta.victory, victory);
    if (meta.native_victory) await checkProjections(dir, meta, seats);
    if (meta.projections?.diplomacy_jobs) await checkDiplomacy(dir, meta);
  });
  // Includes native saves, file hashes, live record counts and IDs per branch/run.
  test(name + ' passes archive verification', async () => { await verify(dir); });
}

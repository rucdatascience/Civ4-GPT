import assert from 'node:assert/strict';
import { mkdtemp, readdir, readFile, realpath, rename, rm, writeFile } from 'node:fs/promises';
import { basename, dirname, join } from 'node:path';
import { test } from 'node:test';
import { setTimeout as sleep } from 'node:timers/promises';
import { gameIdentity, openMailbox, sessionResetNeeded } from './civai-runner.mjs';

const worldRevision = 'fd8d9050-01ff-4bc4-99b5-80a5caf55e7f';
const nextRevision = 'b18e2fc5-1c1c-4774-a23d-3d603ef1dbb1';

function ping() {
  return {
    game_ready: true, engine_ready: true, selection_ready: true,
    world_revision: worldRevision, turn: 40, year: -2400, era: 'ERA_ANCIENT', pending_players: [1],
    seats: [
      { player: 1, civ_id: 'CIVILIZATION_CHINA', leader_id: 'LEADER_QIN_SHI_HUANG', controlled: true,
        civilization: 'Chinese Empire', leader: 'Qin Shi Huang', active: true, ready: false, era: 'ERA_ANCIENT' },
      { player: 4, civ_id: 'CIVILIZATION_EGYPT', leader_id: 'LEADER_HATSHEPSUT', controlled: false,
        civilization: 'Egyptian Empire', leader: 'Hatshepsut', active: false, ready: false, era: 'ERA_ANCIENT' },
    ],
  };
}

test('session identity ignores turn progress, eras, and the order of seats', () => {
  const previous = ping();
  const state = {
    ...previous, turn: 41, year: -2360, era: 'ERA_CLASSICAL', pending_players: [],
    seats: previous.seats.toReversed().map((seat) => ({ ...seat, active: false, ready: true, era: 'ERA_CLASSICAL' })),
  };
  const identity = gameIdentity(previous);
  assert.equal(typeof identity, 'string');
  assert(identity.length > 0);
  assert.equal(gameIdentity(state), identity);
});

test('world revision and canonical seat changes each identify a new session', () => {
  const previous = ping();
  const changes = [
    ['world revision', { ...previous, world_revision: nextRevision }],
    ...Object.entries({ player: 3, civ_id: 'CIVILIZATION_ROME', leader_id: 'LEADER_MAO_ZEDONG', controlled: false })
      .map(([key, value]) => [key, { ...previous, seats: [{ ...previous.seats[0], [key]: value }, previous.seats[1]] }]),
  ];
  for (const [change, state] of changes) {
    assert.notEqual(gameIdentity(state), gameIdentity(previous), change);
    assert.equal(sessionResetNeeded(previous, state), true, change);
  }
});

test('first ping, readiness loss, and turn rewind reset the runner session', () => {
  const previous = ping();
  assert.equal(sessionResetNeeded(undefined, previous), true);
  for (const readiness of ['game_ready', 'engine_ready', 'selection_ready']) {
    assert.equal(sessionResetNeeded(previous, { ...previous, [readiness]: false }), true, readiness);
  }
  assert.equal(sessionResetNeeded(previous, { ...previous, turn: previous.turn - 1 }), true);
});

test('same or increasing turns preserve an active session', () => {
  const previous = ping();
  for (const turn of [previous.turn, previous.turn + 1, previous.turn + 8]) {
    const state = { ...previous, turn, seats: previous.seats.toReversed() };
    assert.equal(sessionResetNeeded(previous, state), false, `turn ${turn}`);
  }
});

test('local mailbox includes the world revision only when the caller supplies it', async (t) => {
  const root = await realpath(import.meta.dirname);
  const directory = await realpath(await mkdtemp(join(root, '.session-mailbox-')));
  assert.equal(dirname(directory), root);
  assert(basename(directory).startsWith('.session-mailbox-'));
  t.after(() => rm(directory, { recursive: true, force: true }));

  const exchange = await openMailbox(directory, 5000);
  const inbox = join(directory, 'in');
  const outbox = join(directory, 'out');
  const answerRequest = async () => {
    const deadline = performance.now() + 4000;
    while (performance.now() < deadline) {
      const file = (await readdir(inbox)).find((name) => name.endsWith('.json'));
      if (file) {
        const request = JSON.parse(await readFile(join(inbox, file), 'utf8'));
        assert.equal(file, `${request.id}.json`);
        const temporary = join(outbox, `${request.id}.tmp`);
        const result = { received: request.cmd };
        await writeFile(temporary, JSON.stringify({ id: request.id, ok: true, result }), { flag: 'wx' });
        await rename(temporary, join(outbox, file));
        return request;
      }
      await sleep(10);
    }
    assert.fail('No request appeared in the temporary inbox.');
  };

  const args = { x: 11, y: 8 };
  const [result, bound] = await Promise.all([
    exchange('tile', args, 1, 40, worldRevision), answerRequest(),
  ]);
  assert.deepEqual(result, { received: 'tile' });
  assert.deepEqual(bound, { id: bound.id, cmd: 'tile', args, player: 1, turn: 40, world_revision: worldRevision });

  const [pingResult, unbound] = await Promise.all([exchange('ping'), answerRequest()]);
  assert.deepEqual(pingResult, { received: 'ping' });
  assert.deepEqual(unbound, { id: unbound.id, cmd: 'ping', args: {} });
});

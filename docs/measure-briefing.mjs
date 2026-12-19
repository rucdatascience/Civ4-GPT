import assert from 'node:assert/strict';
import { playTurn } from '../model-runner/civai-runner.mjs';

const types = ['UNIT_INFANTRY', 'UNIT_ARTILLERY', 'UNIT_TANK', 'UNIT_WORKER'];
const units = Array.from({ length: 100 }, (_, index) => ({
  id: index + 1,
  type: types[index % types.length],
  x: 2 + index % 20,
  y: 12 + Math.floor(index / 20),
  moves: index % 3,
  damage: index % 7 === 0 ? 20 : 0,
  level: 1 + index % 3,
  job: index % 4 === 3 ? 'WORKER' : 'NONE',
  waiting: false,
  target: index % 4 === 3 ? [18, 27] : null,
  missions_queued: index % 4 === 3 ? 1 : 0,
  automated: false,
  claimed: true,
  group: index + 1,
}));

const seat = { player: 1, model: 'gpt-fixture' };
const turn = 180;
const snapshot = { me: seat.player, turn, my_units: units };
let packed;
await playTurn(seat, turn, async (command) => {
  if (command === 'brief') return snapshot;
  assert.equal(command, 'ready');
  return {};
}, async (_model, [observation]) => {
  const { my_unit_columns, my_units } = JSON.parse(observation.content.split('\n').at(-1));
  packed = { my_unit_columns, my_units };
  const decoded = my_units.map((row) => Object.fromEntries(my_unit_columns.map((key, index) => [key, row[index]])));
  assert.deepEqual(decoded, units);
  return { output: [{ type: 'function_call', name: 'ready', arguments: '{}', call_id: 'fixture' }] };
}, () => {});

const size = (value) => Buffer.byteLength(JSON.stringify(value), 'utf8');
const before = size({ my_units: units });
const after = size(packed);
console.log(`100 units | named fields: ${before} bytes | shared columns: ${after} bytes | ${((1 - after / before) * 100).toFixed(1)}% smaller`);

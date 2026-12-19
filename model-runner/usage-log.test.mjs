import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, rmdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { createUsageLog } from './usage-log.mjs';

async function localLog(t) {
  const directory = await mkdtemp(join(tmpdir(), 'civai-usage-test-'));
  const filename = join(directory, 'token-usage.jsonl');
  t.after(async () => {
    await rm(filename, { force: true });
    await rmdir(directory);
  });
  const warnings = [];
  return { directory, filename, warnings, record: createUsageLog(directory, (message) => warnings.push(message)) };
}

test('each measured request appends one UTC row with usage metadata only', async (t) => {
  const { filename, warnings, record } = await localLog(t);
  const usage = {
    inputTokens: 140, cachedInputTokens: 100, outputTokens: 37, reasoningOutputTokens: 12, totalTokens: 177,
  };
  const before = Date.now();
  record({
    player: 2, turn: 14, usage: { ...usage, requestId: 'unused-id', messages: ['unused content'] },
    diplomacy: true, rotated: false, prompt: 'unused prompt', threadId: 'unused thread ID',
  });
  record({ player: 2, turn: 14, usage, diplomacy: false, rotated: true });
  const file = await readFile(filename, 'utf8');
  assert(file.endsWith('\n'));
  const rows = file.trimEnd().split('\n').map((line) => JSON.parse(line));
  assert.equal(rows.length, 2);
  for (const [index, { timestamp, ...recorded }] of rows.entries()) {
    const time = Date.parse(timestamp);
    assert(time >= before && time <= Date.now());
    assert.equal(timestamp, new Date(time).toISOString());
    assert.deepEqual(recorded, {
      player: 2, turn: 14, ...usage, diplomacy: index === 0, rotated: index === 1,
    });
  }
  assert.deepEqual(warnings, []);
});

test('missing or invalid optional fields are omitted while measured zero is preserved', async (t) => {
  const { filename, record } = await localLog(t);
  record({
    player: 0, turn: 0, diplomacy: false, rotated: 'false',
    usage: { inputTokens: 22, cachedInputTokens: 0, outputTokens: 4, reasoningOutputTokens: -1, totalTokens: '26' },
  });
  const { timestamp, ...row } = JSON.parse(await readFile(filename, 'utf8'));
  assert.match(timestamp, /Z$/);
  assert.deepEqual(row, { player: 0, turn: 0, inputTokens: 22, cachedInputTokens: 0, outputTokens: 4, diplomacy: false });
});

test('events without valid measurements or turn coordinates do not open a log', async (t) => {
  const { filename, warnings, record } = await localLog(t);
  record(undefined);
  record({ player: 1, turn: 3 });
  record({ player: 1, turn: 3, usage: { totalTokens: NaN, cachedInputTokens: null, outputTokens: Infinity } });
  record({ player: '1', turn: 3, usage: { totalTokens: 1 } });
  record({ player: 1, turn: -3, usage: { totalTokens: 1 } });
  await assert.rejects(readFile(filename), { code: 'ENOENT' });
  assert.deepEqual(warnings, []);
});

test('an unavailable log path and a throwing warning handler do not interrupt play', async (t) => {
  const { directory } = await localLog(t);
  const warnings = [];
  const record = createUsageLog(join(directory, 'missing'), (message) => {
    warnings.push(message);
    throw new Error('The warning handler is unavailable.');
  });
  const usage = { player: 2, turn: 14, usage: { totalTokens: 3 }, diplomacy: false, rotated: false };
  assert.doesNotThrow(() => record(usage));
  assert.doesNotThrow(() => record(usage));
  assert.deepEqual(warnings, ['CIVAI could not write the local token usage log.']);
});

import assert from 'node:assert/strict';
import { fork } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, readdir, rename, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const runner = fileURLToPath(new URL('./civai-runner.mjs', import.meta.url));
const state = {
  game_ready: true, engine_ready: true, selection_ready: true,
  world_revision: 'offline-world', turn: 40, pending_players: [1],
  seats: [{ player: 1, controlled: true, active: true, ready: false }],
};
const defeated = { ...state, human_eliminated: true, diplomacy: [{ player: 1, id: 42 }] };

// Use the actual CLI and mailbox with an in-process provider that never starts Codex.
const providerStub = `
  export function openCodexSessionProvider() {
    let pending;
    const provider = async () => {
      process.send('planning');
      return new Promise((resolve, reject) => { pending = reject; });
    };
    provider.reset = async () => {
      if (pending) {
        pending(new Error('Stale game session.'));
        pending = undefined;
        process.send('cancelled');
      } else {
        process.send('reset');
      }
    };
    return provider;
  }
  export const openCodexProvider = openCodexSessionProvider;
`;
const providerUrl = 'data:text/javascript,' + encodeURIComponent(providerStub);
const preload = 'data:text/javascript,' + encodeURIComponent(`
  import { registerHooks } from 'node:module';
  registerHooks({
    resolve(specifier, context, next) {
      if (specifier === './codex-provider.mjs' || specifier === './codex-session.mjs') {
        return next(${JSON.stringify(providerUrl)}, context);
      }
      return next(specifier, context);
    },
  });
`);

async function waitFor(check, description) {
  const deadline = performance.now() + 3500;
  while (performance.now() < deadline) {
    const value = await check();
    if (value) return value;
    await sleep(12);
  }
  assert.fail('Timed out waiting for ' + description);
}

async function startRunner(t, flags = []) {
  const directory = await mkdtemp(join(tmpdir(), 'civai-elimination-'));
  const inbox = join(directory, 'in');
  const outbox = join(directory, 'out');
  let child;
  let exited;
  t.after(async () => {
    try {
      child?.kill();
      await exited;
    } finally {
      await rm(directory, { recursive: true, force: true });
    }
  });
  await Promise.all([mkdir(inbox), mkdir(outbox)]);
  const seats = join(directory, 'seats.json');
  await writeFile(seats, JSON.stringify({ seats: [{ player: 1, provider: 'openai', model: 'gpt-test' }] }));

  child = fork(runner, ['--bridge', directory, '--seats', seats, ...flags], {
    execArgv: ['--import', preload],
    env: { ...process.env, NODE_OPTIONS: '', OPENAI_API_KEY: '', CIVAI_GPT_PROVIDER: 'chatgpt', CIVAI_ROLE_SESSIONS: '1' },
    silent: true,
  });
  exited = once(child, 'close');
  const events = [];
  let output = '';
  child.on('message', (event) => events.push(event));
  for (const stream of [child.stdout, child.stderr]) {
    stream.setEncoding('utf8').on('data', (chunk) => { output += chunk; });
  }
  async function answer(command, result) {
    const file = await waitFor(async () => (await readdir(inbox)).find((name) => name.endsWith('.json')),
      command + ' mailbox request');
    const request = JSON.parse(await readFile(join(inbox, file), 'utf8'));
    assert.equal(request.cmd, command);
    const response = join(outbox, file);
    await writeFile(response + '.tmp', JSON.stringify({ id: request.id, ok: true, result }));
    await rename(response + '.tmp', response);
    // The runner removes its request only after consuming the reply.
    await waitFor(async () => !(await readdir(inbox)).includes(file), command + ' mailbox response');
  }
  return { answer, events, exited, output: () => output, child, inbox };
}

test('an already defeated game schedules neither pending turns nor diplomatic replies', async (t) => {
  const run = await startRunner(t, ['--once']);
  await run.answer('ping', defeated);
  await waitFor(async () => {
    assert.deepEqual(await readdir(run.inbox), [], 'defeated game must not receive another request');
    return run.child.exitCode !== null || run.child.signalCode;
  }, 'runner exit');
  assert.deepEqual(await run.exited, [0, null], run.output());
  assert.deepEqual(run.events, ['reset']);
});

test('live defeat cancels an in-flight decision once and leaves subsequent defeated pings idle', async (t) => {
  const run = await startRunner(t);
  await run.answer('ping', state);
  await run.answer('brief', { me: 1, turn: state.turn, world_revision: state.world_revision });
  await waitFor(() => run.events.includes('planning'), 'initial seat planning');
  await run.answer('ping', defeated);
  await waitFor(() => run.events.includes('cancelled'), 'cancellation of in-flight planning');
  await run.answer('ping', defeated);
  await run.answer('ping', defeated);
  assert.deepEqual(run.events, ['reset', 'planning', 'cancelled']);
});

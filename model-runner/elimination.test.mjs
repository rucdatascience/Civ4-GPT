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
    const pending = new Map();
    const provider = async (_model, _input, {player}) => {
      process.send('planning');
      return new Promise((resolve, reject) => { pending.set(player, {resolve,reject}); });
    };
    process.on('message', player => {
      const job=pending.get(player);
      if (!job) return;
      pending.delete(player);
      job.resolve({output:[{type:'function_call',name:'ready',call_id:'test',arguments:'{}'}]});
    });
    process.channel.unref();
    provider.reset = async () => {
      if (!pending.size) process.send('reset');
      for (const job of pending.values()) {
        job.reject(new Error('Stale game session.'));
        process.send('cancelled');
      }
      pending.clear();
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

async function startRunner(t, flags = [], players = [1]) {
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
  await writeFile(seats, JSON.stringify({ seats: players.map(player=>({ player, provider:'openai', model:'gpt-test' })) }));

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
  return { answer, outbox, events, exited, output: () => output, child, inbox };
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

test('nine opponents share six initial places and a defeat cancels all active and waiting work',{timeout:15000},async t=>{
  const players=Array.from({length:9},(_,i)=>i+1);
  const world={...state,pending_players:players,seats:players.map(player=>({...state.seats[0],player}))};
  const run=await startRunner(t,[],players);
  await run.answer('ping',world);
  const admitted=new Set();
  async function receive(){
    const file=await waitFor(async()=>(await readdir(run.inbox)).find(n=>n.endsWith('.json')),'batch request');
    const req=JSON.parse(await readFile(join(run.inbox,file),'utf8'));
    let result;
    if(req.cmd==='brief'){
      assert.ok(!admitted.has(req.player),'same seat started twice');
      admitted.add(req.player);
      result={me:req.player,turn:world.turn,world_revision:world.world_revision,briefing:{}};
    } else if(req.cmd==='ping') result=world;
    else assert.equal(req.cmd,'ready');
    const target=join(run.outbox,file);
    await writeFile(target+'.tmp',JSON.stringify({ok:true,id:req.id,result:result??{}}));
    await rename(target+'.tmp',target);
    await waitFor(async()=>!(await readdir(run.inbox)).includes(file),'batch acknowledgement');
    return req.cmd;
  }
  while(admitted.size<6) await receive();
  await waitFor(()=>run.events.filter(e=>e==='planning').length===6,'six active opponents');
  assert.equal(await receive(),'ping');
  const first=admitted.values().next().value;
  run.child.send(first);
  while(admitted.size<7) await receive();
  await waitFor(()=>run.events.filter(e=>e==='planning').length===7,'seventh seat admitted');
  await run.answer('ping',{...world,human_eliminated:true});
  await waitFor(()=>run.events.filter(e=>e==='cancelled').length===6,'six active tasks cancelled');
  await run.answer('ping',{...world,human_eliminated:true});
  assert.equal(run.events.filter(e=>e==='planning').length,7);
});

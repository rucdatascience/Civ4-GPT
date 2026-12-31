import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, realpath, rm, unlink, utimes, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gameEnvironment, matchPaths, start, withMatchLock } from './civai-windows.mjs';
import { awaitGameSelection, confirmOpenMatch, gameLaunch, gameLifetime } from './civai-play.mjs';

const setupDir = dirname(fileURLToPath(import.meta.url));
const launcher = join(setupDir, 'civai-windows.mjs');
const fixture = await realpath(await mkdtemp(join(tmpdir(), 'civai-launcher-check ')));
const root = join(fixture, 'match data');
const match = join(root, 'alpha');
const bridge = join(match, 'bridge');
const picks = join(bridge, 'models.json');
const seats = join(match, 'seats.json');

function launch(args, success = true) {
  const call = spawnSync(process.execPath, [launcher, ...args, '--matches-root', root], {
    encoding: 'utf8',
    env: { SystemRoot: process.env.SystemRoot, PATH: process.env.PATH },
    shell: false, windowsHide: true,
  });
  if (call.error) throw call.error;
  assert.equal(call.status === 0, success, call.stderr || call.stdout);
  return call.stdout.trim();
}

try {
  assert.equal(launch(['prepare', 'alpha']), bridge);
  assert.equal(await readFile(join(bridge, 'config.txt'), 'utf8'), 'players = auto\nmulti = yes\nexec = off\n');
  assert.equal(JSON.parse(launch(['status', 'alpha'])).modelSelection, 'waiting');
  launch(['sync', 'alpha'], false);
  launch(['prepare', '../outside'], false);
  const executable = join(fixture, 'Game Folder', 'Civ4BeyondSword.exe');
  const game = gameLaunch(executable, bridge, { OPENAI_API_KEY: 'synthetic placeholder', PATH: 'test' });
  assert.deepEqual(game.args, ['mod=\\CIVAI']);
  assert.equal(game.options.cwd, dirname(executable));
  assert.equal(game.options.env.CIVAI_BRIDGE_DIR, bridge);
  assert.equal(game.options.env.OPENAI_API_KEY, undefined);

  const mod = join(fixture, 'staged mods', 'CIVAI');
  await mkdir(join(mod, 'Assets', 'Python'), { recursive: true });
  await writeFile(join(mod, 'CIVAI.ini'), '[CONFIG]\n');
  await writeFile(join(mod, 'Assets', 'Python', 'ClaudeBridge.py'), '# synthetic bridge\n');
  launch(['activate', 'alpha', '--mod-dir', mod]);
  assert.equal(await readFile(join(mod, 'bridge-root.txt'), 'utf8'), `${bridge}\n`);
  assert.deepEqual(gameEnvironment(bridge, {
    PATH: 'test', OPENAI_API_KEY: 'synthetic placeholder', CIV_DEV: '1',
  }), { PATH: 'test', CIVAI_BRIDGE_DIR: bridge });

  const assignments = { 4: 'gpt', 2: 'builtin', 1: 'gpt', done: true };
  await writeFile(picks, JSON.stringify(assignments));
  launch(['prepare', 'alpha']);
  assert.equal(launch(['sync', 'alpha']), seats);
  const expected = {
    seats: [
      { player: 1, key: 'gpt1', provider: 'openai' },
      { player: 4, key: 'gpt4', provider: 'openai' },
    ],
  };
  assert.deepEqual(JSON.parse(await readFile(seats, 'utf8')), expected);
  assert.deepEqual(JSON.parse(launch(['status', 'alpha'])).gptSlots, [1, 4]);
  const liveMatch = { picks };
  const signal = new AbortController().signal;
  const engineReady = { game_ready: true, engine_ready: true, selection_ready: true };
  // The first process exits before Steam starts the actual game.
  const observe = gameLifetime(0);
  for (let elapsed = 5_000; elapsed < 45_000; elapsed += 5_000) {
    assert.equal(observe(false, elapsed), 'waiting');
  }
  assert.equal(observe(true, 45_000), 'waiting');
  assert.equal(observe(true, 108_000), 'waiting');
  assert.equal(observe(false, 175_000), 'waiting');
  assert.equal(observe(undefined, 180_000), 'waiting');
  assert.equal(observe(false, 185_000), 'waiting');
  assert.equal(observe(false, 190_000), 'waiting');
  assert.equal(observe(true, 195_000), 'waiting');
  assert.equal(observe(false, 200_000), 'waiting');
  assert.equal(observe(false, 205_000), 'waiting');
  assert.equal(observe(false, 210_000), 'closed');
  const noGame = gameLifetime(0);
  assert.equal(noGame(false, 179_999), 'waiting');
  assert.equal(noGame(false, 180_000), 'timeout');

  const loaded = { ...engineReady, world_revision: 'test-save', human_eliminated: false };
  await confirmOpenMatch(async command => {
    assert.equal(command, 'ping');
    return loaded;
  });
  for (const invalid of [
    { game_ready: false }, { engine_ready: false }, { selection_ready: false },
    { human_eliminated: true }, { world_revision: null },
  ]) {
    await assert.rejects(confirmOpenMatch(async () => ({ ...loaded, ...invalid })), /playable CIVAI save/);
  }
  const paths = matchPaths(root, 'alpha');
  await withMatchLock(paths, async () => {
    await assert.rejects(withMatchLock(paths, async () => assert.fail('duplicate controller')),
      /already has a controller lock/);
  });
  assert.equal(JSON.parse(launch(['status', 'alpha'])).controllerPid, undefined);
  console.log('Passed: Steam handoff, shutdown checks, active save validation and duplicate controller guard.');

  if (process.platform === 'win32') {
    const status = () => JSON.parse(launch(['status', 'alpha']));
    const mustBlock = () => assert.rejects(withMatchLock(paths, () => assert.fail('duplicate owner')),
      /already has a controller lock/);
    // A launcher killed inside the operation never reaches its finally block.
    const crash = spawnSync(process.execPath, ['--input-type=module', '-e', `
      import { matchPaths, withMatchLock } from ${JSON.stringify(pathToFileURL(launcher).href)};
      await withMatchLock(matchPaths(process.argv[1], 'alpha'), () => process.exit(31));
    `, root], { windowsHide: true, encoding: 'utf8' });
    assert.equal(crash.status, 31, crash.stderr);
    const abandoned = await readFile(paths.lock, 'utf8');
    assert.equal(Number(abandoned), crash.pid);
    assert.equal(status().controllerState, 'stale');
    // The parent may have exited without taking its runner with it.
    const runner = spawn(process.execPath, ['-e', 'setInterval(()=>{}, 10000)', '--',
      '--bridge', bridge, '--seats', seats], { windowsHide: true, stdio: 'ignore' });
    await once(runner, 'spawn');
    try {
      await mustBlock();
      assert.equal(await readFile(paths.lock, 'utf8'), abandoned);
    } finally {
      const stopped = once(runner, 'close');
      runner.kill();
      await stopped;
    }
    await withMatchLock(paths, async () => {
      assert.equal(Number(await readFile(paths.lock, 'utf8')), process.pid);
      launch(['sync', 'alpha'], false);
    });
    assert.equal(status().controllerPid, undefined);

    // A legacy live PID must be protected even without the pipe. If the
    // process started much later than the file, Windows reused its PID.
    await writeFile(paths.lock, String(process.pid));
    await mustBlock();
    const old = new Date(Date.now() - (process.uptime() + 120) * 1000);
    await utimes(paths.lock, old, old);
    await withMatchLock(paths, async () => {});
    await writeFile(paths.lock, '');
    await mustBlock();
    await utimes(paths.lock, old, old);
    await withMatchLock(paths, async () => {
      await unlink(paths.lock);
      await writeFile(paths.lock, 'replacement');
    });
    assert.equal(await readFile(paths.lock, 'utf8'), 'replacement');
    await mustBlock();
    await unlink(paths.lock);
    await assert.rejects(withMatchLock(paths, async () => { throw new Error('test failure'); }), /test failure/);
    assert.equal(status().controllerPid, undefined);
    console.log('Passed: crash recovery, orphan runner, live and reused PIDs, contention and safe release.');
  }

  const selected = await awaitGameSelection(liveMatch, async (command) => {
    assert.equal(command, 'ping');
    return engineReady;
  }, signal);
  assert.deepEqual(selected, expected.seats);
  await assert.rejects(awaitGameSelection(liveMatch, async () => ({
    ...engineReady, engine_ready: false,
  }), signal), /full-control game engine/);

  await writeFile(picks, JSON.stringify({ 1: 'deepseek', done: true }));
  launch(['sync', 'alpha'], false);
  assert.deepEqual(JSON.parse(await readFile(seats, 'utf8')), expected);
  await writeFile(picks, JSON.stringify(assignments));

  assert.equal(launch(['prepare', 'bravo']), join(root, 'bravo', 'bridge'));
  assert.equal(JSON.parse(launch(['status', 'bravo'])).modelSelection, 'waiting');

  for (const player of [1, 4]) {
    const directory = join(bridge, `p${player}`);
    await mkdir(directory);
    await writeFile(join(directory, 'state_latest.json'), JSON.stringify({ player, turn: 0 }));
  }
  const fakeRunner = join(fixture, 'mock controller.mjs');
  await writeFile(fakeRunner, `
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
const [bridgeFlag, bridge, seatsFlag, seatsFile] = process.argv.slice(2);
assert.equal(bridgeFlag, '--bridge');
assert.equal(seatsFlag, '--seats');
const { seats } = JSON.parse(await readFile(seatsFile, 'utf8'));
for (const seat of seats) {
  const directory = join(bridge, 'p' + seat.player);
  const state = JSON.parse(await readFile(join(directory, 'state_latest.json'), 'utf8'));
  assert.equal(state.player, seat.player);
  assert.equal(seat.model, 'gpt-test');
  await writeFile(join(directory, 'test-observed.json'), JSON.stringify({ seat, turn: state.turn }));
}
`);
  launch(['start', 'alpha', '--runner', fakeRunner, '--model', 'gpt-test']);
  for (const player of [1, 4]) {
    const observed = await readFile(join(bridge, `p${player}`, 'test-observed.json'), 'utf8');
    assert.equal(JSON.parse(observed).seat.player, player);
  }
  assert.equal(JSON.parse(launch(['status', 'alpha'])).controllerPid, undefined);
  console.log('Passed: separate match folders, two selected GPT seats, and offline runner handoff.');
  await writeFile(picks,JSON.stringify({1:'builtin',4:'builtin',done:true}));
  assert.deepEqual(await awaitGameSelection(liveMatch, async ()=>engineReady,signal),[]);
  await assert.rejects(start(paths,fakeRunner,'gpt-test',signal),/No GPT opponents/);
  await start(paths,fakeRunner,'gpt-test',signal,{allowPilot:true});
  assert.deepEqual(JSON.parse(await readFile(seats,'utf8')),{seats:[],pilot:{provider:'openai',model:'gpt-test'}});
  console.log('Passed: pilot-only standby with no GPT opponents and no predefined human slot.');
} finally {
  await rm(fixture, { recursive: true, force: true });
}

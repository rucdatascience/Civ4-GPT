import { execFile, spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { appendFile, lstat, readFile, realpath } from 'node:fs/promises';
import { basename, dirname, join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { openMailbox } from '../model-runner/civai-runner.mjs';
import { startCheckpoints } from './checkpoints.mjs';
import {
  buildSeats, defaultMatches, defaultRunner, gameEnvironment, matchPaths, prepare, readPicks,
  requireAbsolute, requireMatch, start, withMatchLock, writeAtomic,
} from './civai-windows.mjs';

const usage = 'Usage: node civai-play.mjs new|resume [MATCH] --game-exe "C:\\path\\Civ4BeyondSword.exe" [--model GPT_ID]';
const tasklist = promisify(execFile);

async function gameAlreadyOpen() {
  const windowsRoot = process.env.SystemRoot || process.env.WINDIR;
  if (!windowsRoot) return undefined;
  const exe = join(windowsRoot, 'System32', 'tasklist.exe');
  try {
    const { stdout } = await tasklist(exe, [
      '/fi', 'IMAGENAME eq Civ4BeyondSword.exe', '/fo', 'csv', '/nh',
    ], { timeout: 5_000, windowsHide: true, shell: false });
    return /^\s*"Civ4BeyondSword\.exe",/im.test(stdout);
  } catch {
    return undefined;
  }
}

export function gameLaunch(executable, mailbox, env = process.env) {
  return {
    args: ['mod=\\CIVAI'],
    options: {
      cwd: dirname(executable), env: gameEnvironment(mailbox, env),
      shell: false, detached: true, stdio: 'ignore',
    },
  };
}

export async function awaitGameSelection(match, exchange, signal) {
  while (!signal.aborted) {
    let state;
    try {
      state = await exchange('ping');
    } catch (error) {
      if (!error.message.startsWith('Game mailbox did not respond.')) throw error;
    }
    if (state?.game_ready && !state.engine_ready) {
      throw new Error('CIVAI loaded without its full-control game engine.');
    }
    if (state?.game_ready && !state.human_eliminated && state.engine_ready && state.selection_ready) {
      const choices = await readPicks(match, true);
      if (choices?.done === true) return buildSeats(choices);
    }
    await sleep(850, undefined, { signal });
  }
  signal.throwIfAborted();
}

// Steam can take tens of seconds to start a replacement process. Do not
// interpret that gap as a game exit. A failed tasklist probe is inconclusive.
export function gameLifetime(startedAt = Date.now()) {
  let confirmed = false;
  let misses = 0;
  return function observe(running, now = Date.now()) {
    if (running === true) confirmed = true;
    if (running !== false) {
      misses = 0;
      return 'waiting';
    }
    if (!confirmed) return now - startedAt >= 180_000 ? 'timeout' : 'waiting';
    return ++misses >= 3 ? 'closed' : 'waiting';
  };
}

export async function confirmOpenMatch(exchange) {
  // Only a fresh reply from the requested match can identify a running game.
  const state = await exchange('ping');
  if (!state?.game_ready || !state.engine_ready || !state.selection_ready ||
      !state.world_revision || state.human_eliminated) {
    throw new Error('Load a playable CIVAI save for this match and select Resume again.');
  }
}

async function play(match, executable, activeMatch, identifier, mode, values) {
  const existing = await gameAlreadyOpen();
  if (existing && mode !== 'resume') throw new Error('Close Beyond the Sword before starting a new match.');
  if (existing === undefined) console.warn('Windows did not report whether Beyond the Sword was already open.');

  const controller = new AbortController();
  const interrupt = () => controller.abort();
  process.once('SIGINT', interrupt);
  process.once('SIGTERM', interrupt);
  const observe = gameLifetime();
  const closed = new Error('Beyond the Sword has closed.');
  let checkExit, child, checkpoints, probing = false;
  const record = event => appendFile(join(match.directory, 'launcher.log'),
    new Date().toISOString() + ' ' + event + '\n').catch(() => {});
  function watchExit() {
    if (checkExit || controller.signal.aborted) return;
    void record('Monitoring game after process handoff');
    checkExit = setInterval(async () => {
      if (probing || controller.signal.aborted) return;
      probing = true;
      try {
        const result = observe(await gameAlreadyOpen());
        if (result === 'closed') controller.abort(closed);
        if (result === 'timeout') controller.abort(new Error(
          'No game appeared within 3 minutes. If Steam is still starting, select Resume once the save loads.'));
      } finally {
        probing = false;
      }
    }, 5_000);
    checkExit.unref();
  }
  try {
    await record(mode + (existing ? ' attach' : ' launch'));
    const exchange = await openMailbox(match.bridge, existing ? 8_000 : 2_500);
    if (existing) await confirmOpenMatch(exchange);
    checkpoints = await startCheckpoints(match.directory);
    if (existing) {
      observe(true);
      watchExit();
      console.log('Reconnecting GPT to the open game.');
    } else {
      const game = gameLaunch(executable, match.bridge);
      child = spawn(executable, game.args, game.options);
      child.once('exit', watchExit);
      await once(child, 'spawn');
      child.unref();
      console.log(mode === 'resume'
        ? 'Load this match in Beyond the Sword.'
        : 'Start a Custom Game and pick GPT for the opponents you want it to control.');
    }
    await writeAtomic(activeMatch, identifier + '\n');
    console.log('CIVAI match ' + identifier);
    const seats = await awaitGameSelection(match, exchange, controller.signal);
    controller.signal.throwIfAborted();
    observe(true);
    await record('Bridge ready, GPT seats: ' + seats.length);
    // Keep the mailbox and checkpoint recorder alive even with all opponents
    // on the native AI. The pilot needs an explicit in-game handoff to act.
    await start(match, values.runner ?? defaultRunner, values.model, controller.signal, {allowPilot:true});
    await record('Controller finished');
  } catch (error) {
    if (!controller.signal.aborted) {
      await record('Launcher error: ' + (error.code || error.name));
      throw error;
    }
    const reason = controller.signal.reason;
    await record(reason.message);
    if (reason === closed) console.log(closed.message);
    else if (reason?.name !== 'AbortError') throw reason;
  } finally {
    child?.removeListener('exit', watchExit);
    clearInterval(checkExit);
    process.removeListener('SIGINT', interrupt);
    process.removeListener('SIGTERM', interrupt);
    await checkpoints?.close();
  }
}

async function main(args) {
  if (args.length === 0 || args.includes('--help')) {
    console.log(usage);
    return;
  }
  const { positionals, values } = parseArgs({
    args, allowPositionals: true, options: {
      'game-exe': { type: 'string' }, 'matches-root': { type: 'string' },
      runner: { type: 'string' }, model: { type: 'string' },
    },
  });
  const [mode, requestedMatch] = positionals;
  if (process.platform !== 'win32' || positionals.length > 2 || !['new', 'resume'].includes(mode)) {
    throw new Error(usage);
  }
  const executable = await realpath(requireAbsolute(values['game-exe'] ?? process.env.CIVAI_BTS_EXE, '--game-exe'));
  if (basename(executable).toLowerCase() !== 'civ4beyondsword.exe' || !(await lstat(executable)).isFile()) {
    throw new Error('Select the installed Civ4BeyondSword.exe.');
  }
  const mod = join(dirname(executable), 'Mods', 'CIVAI');
  for (const path of [join(mod, 'CIVAI.ini'), join(mod, 'Assets', 'CvGameCoreDLL.dll')]) {
    if (!(await lstat(path)).isFile()) throw new Error(`CIVAI is incomplete: ${path}`);
  }
  const root = requireAbsolute(values['matches-root'] ?? defaultMatches, '--matches-root');
  const active = join(root, 'active-match.txt');
  const identifier = requestedMatch ?? (mode === 'new'
    ? `match-${randomUUID().slice(0, 12)}`
    : (await readFile(active, 'utf8').catch((error) => {
      if (error.code === 'ENOENT') throw new Error('There is no last active CIVAI match. Specify its match ID.');
      throw error;
    })).trim());
  const match = matchPaths(root, identifier);
  if (mode === 'new') {
    const prior = await lstat(match.directory).catch((error) => {
      if (error.code !== 'ENOENT') throw error;
      return undefined;
    });
    if (prior) throw new Error('This match already exists. Use resume or choose a new match ID.');
    await prepare(root, match);
  }
  await requireMatch(root, match);
  await withMatchLock(match, () => play(match, executable, active, identifier, mode, values));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

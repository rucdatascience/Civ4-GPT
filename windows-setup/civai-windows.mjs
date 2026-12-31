import { execFile, spawn } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { createServer } from 'node:net';
import {
  lstat, mkdir, readFile, realpath, rename, unlink, writeFile,
} from 'node:fs/promises';
import { basename, dirname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';

const setupDir = dirname(fileURLToPath(import.meta.url));
const defaultMatches = join(setupDir, 'matches');
const defaultRunner = join(setupDir, '..', 'model-runner', 'civai-runner.mjs');
const bridgeSettings = 'players = auto\nmulti = yes\nexec = off\n';
const usage = `Usage: node civai-windows.mjs COMMAND MATCH [options]

  prepare                 Create a match and its empty mailbox
  activate --mod-dir DIR  Set this match on a specific CIVAI mod
  bridge                  Print the match's mailbox path
  sync [--model MODEL]    Build a seat list from the completed in-game selection
  status                  Report model-selection and runner status
  start [--runner FILE] [--model MODEL]
                          Run the model controller in the foreground

All commands accept --matches-root DIR (default: matches beside this script).
`;

function requireAbsolute(path, label) {
  if (!path || !isAbsolute(path) || /[\r\n]/.test(path)) {
    throw new Error(`${label} must be an absolute local path.`);
  }
  return resolve(path);
}

async function requirePlainDirectory(path, label) {
  const entry = await lstat(path);
  if (!entry.isDirectory() || entry.isSymbolicLink()) {
    throw new Error(`${label} must be a normal directory: ${path}`);
  }
  return path;
}

async function readPlainFile(path, limit = 16_384) {
  const entry = await lstat(path);
  if (!entry.isFile() || entry.isSymbolicLink() || entry.size > limit) {
    throw new Error(`Expected a normal file of at most ${limit} bytes: ${path}`);
  }
  return (await readFile(path, 'utf8')).replace(/^\uFEFF/, '');
}

async function createIfMissing(path, contents) {
  try {
    await writeFile(path, contents, { flag: 'wx', mode: 0o600 });
  } catch (error) {
    if (error.code !== 'EEXIST') throw error;
    await readPlainFile(path);
  }
}

async function writeAtomic(path, contents) {
  const temporary = join(dirname(path), `.${basename(path)}.${randomUUID()}.tmp`);
  await writeFile(temporary, contents, { flag: 'wx', mode: 0o600 });
  try {
    await rename(temporary, path);
  } catch (error) {
    await unlink(temporary).catch(() => {});
    throw error;
  }
}

function matchPaths(root, identifier) {
  if (!/^[a-z0-9][a-z0-9_-]{0,47}$/i.test(identifier) ||
      /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/i.test(identifier)) {
    throw new Error('Match ID must be a short name with letters, digits, hyphens or underscores.');
  }
  const directory = join(root, identifier);
  const bridge = join(directory, 'bridge');
  return {
    directory, bridge,
    config: join(bridge, 'config.txt'),
    picks: join(bridge, 'models.json'),
    seats: join(directory, 'seats.json'),
    lock: join(directory, 'controller.lock'),
  };
}

export function gameEnvironment(mailbox, env = process.env) {
  const directory = requireAbsolute(mailbox, 'Mailbox');
  const childEnv = Object.fromEntries(
    Object.entries(env).filter(([key]) =>
      !/^(openai_.*|civai_bridge_dir|civai_bridge_root|civ_dev)$/i.test(key)),
  );
  return { ...childEnv, CIVAI_BRIDGE_DIR: directory };
}

async function prepare(root, match) {
  await mkdir(root, { recursive: true });
  await requirePlainDirectory(root, 'Matches root');
  await mkdir(match.directory).catch((error) => {
    if (error.code !== 'EEXIST') throw error;
  });
  await requirePlainDirectory(match.directory, 'Match');
  await mkdir(match.bridge).catch((error) => {
    if (error.code !== 'EEXIST') throw error;
  });
  await requirePlainDirectory(match.bridge, 'Mailbox');
  await createIfMissing(match.config, bridgeSettings);
}

async function requireMatch(root, match) {
  await requirePlainDirectory(root, 'Matches root');
  await requirePlainDirectory(match.directory, 'Match');
  await requirePlainDirectory(match.bridge, 'Mailbox');
  const settings = new Map();
  for (const line of (await readPlainFile(match.config)).split(/\r?\n/)) {
    const matchLine = /^\s*(players|multi|exec)\s*=\s*(\S+)\s*$/.exec(line);
    if (!matchLine) continue;
    const [, name, value] = matchLine;
    if (settings.has(name)) throw new Error(`Duplicate mailbox setting: ${name}`);
    settings.set(name, value);
  }
  for (const [name, value] of [['players', 'auto'], ['multi', 'yes'], ['exec', 'off']]) {
    if (settings.get(name) !== value) throw new Error(`Mailbox requires ${name} = ${value}.`);
  }
}

async function activate(match, modDirectory) {
  const mod = await realpath(requireAbsolute(modDirectory, '--mod-dir'));
  if (basename(mod).toLowerCase() !== 'civai') throw new Error('--mod-dir must be a CIVAI folder.');
  await readPlainFile(join(mod, 'CIVAI.ini'));
  const bridgeScript = join(mod, 'Assets', 'Python', 'ClaudeBridge.py');
  if (!(await lstat(bridgeScript)).isFile()) throw new Error('CIVAI bridge script is missing.');
  const pointer = join(mod, 'bridge-root.txt');
  await readPlainFile(pointer).catch((error) => {
    if (error.code !== 'ENOENT') throw error;
  });
  await writeAtomic(pointer, `${await realpath(match.bridge)}\n`);
  console.log(`Activated ${match.bridge}`);
}

async function readPicks(match, retry = false) {
  for (let attempt = 0; attempt < (retry ? 5 : 1); attempt++) {
    try {
      const contents = await readPlainFile(match.picks);
      const choices = JSON.parse(contents);
      if (!choices || Array.isArray(choices) || typeof choices !== 'object') {
        throw new Error('The game wrote an invalid model-selection object.');
      }
      return choices;
    } catch (error) {
      if (error.code === 'ENOENT') return undefined;
      if (!(error instanceof SyntaxError)) throw error;
      if (!retry || attempt === 4) return undefined;
      await new Promise((accept) => setTimeout(accept, 50));
    }
  }
}

function buildSeats(choices, model) {
  if (choices?.done !== true) {
    throw new Error('The game has not finished picking models for this match.');
  }
  if (model && !/^gpt-[a-z0-9.-]{1,64}$/.test(model)) {
    throw new Error('Invalid OpenAI model identifier.');
  }
  const seats = [];
  for (const [position, agent] of Object.entries(choices)) {
    if (position === 'done') continue;
    if (!/^(?:[0-9]|1[0-7])$/.test(position)) {
      throw new Error(`Invalid player slot in the model selection: ${position}`);
    }
    if (agent === 'builtin') continue;
    if (agent !== 'gpt') throw new Error(`Unsupported model selection for player ${position}.`);
    const seat = { player: Number(position), key: `gpt${position}`, provider: 'openai' };
    if (model) seat.model = model;
    seats.push(seat);
  }
  seats.sort((left, right) => left.player - right.player);
  return seats;
}

function busy(match, detail) {
  return new Error(`Match already has a controller lock: ${match.lock} (${detail}).`);
}

// A Windows pipe belongs to the process, so a crash cannot leave a second
// stale lock. Serialize the entire check/reclaim cycle across launchers.
async function guardMatch(match) {
  if (process.platform !== 'win32') return;
  const key = (await realpath(dirname(match.lock))).toLowerCase();
  const id = createHash('sha256').update(key).digest('hex');
  const guard = createServer(socket => socket.destroy());
  try {
    const ready = once(guard, 'listening');
    guard.listen('\\\\.\\pipe\\civai-match-' + id);
    await ready;
    return guard;
  } catch (error) {
    if (error.code === 'EADDRINUSE') throw busy(match, 'another launcher is active');
    throw error;
  }
}

// A runner can outlive its launcher. Ask Windows about the recorded owner
// AND any node runner bound to this match. Only return a state, never argv.
const probeController = String.raw`
$ErrorActionPreference = 'Stop'
$owner = [int]$env:CIVAI_LOCK_OWNER
$written = [long]$env:CIVAI_LOCK_WRITTEN
$bridge = $env:CIVAI_LOCK_BRIDGE.Replace('/', '\')
$state = 'stale'
foreach ($p in (Get-CimInstance Win32_Process -Filter "Name='node.exe' OR ProcessId=$owner" -Property ProcessId,CreationDate,CommandLine,Name)) {
  if ($owner -gt 0 -and $p.ProcessId -eq $owner) {
    if (!$p.CreationDate -or ([DateTimeOffset]$p.CreationDate).ToUnixTimeMilliseconds() -le ($written + 2000)) {
      $state = 'active'
    }
  }
  if ($p.Name -ne 'node.exe' -or !$p.CommandLine) { continue }
  $cmd = $p.CommandLine.Replace('/', '\')
  if ($cmd.Contains('--bridge') -and $cmd.IndexOf($bridge, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    $state = 'runner'
  }
}
Write-Output $state
`;

async function inspectController(match) {
  let stat;
  try {
    stat = await lstat(match.lock, { bigint: true });
  } catch (error) {
    if (error.code === 'ENOENT') return;
    throw error;
  }
  const raw = await readPlainFile(match.lock, 64);
  const pid = /^[1-9]\d{0,9}\s*$/.test(raw) ? Number(raw) : 0;
  const abandonedEmpty = raw === '' && Date.now() - Number(stat.mtimeMs) > 30_000;
  if ((!pid && !abandonedEmpty) || pid > 2_147_483_647) {
    return { stat, state: 'unverified' };
  }
  if (process.platform !== 'win32') {
    // Keep the original exclusive-create behavior outside Windows.
    return { stat, pid, state: 'unverified' };
  }
  try {
    const exe = join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe');
    const { stdout } = await promisify(execFile)(exe, [
      '-NoProfile', '-NonInteractive', '-Command', probeController,
    ], {
      windowsHide: true, shell: false, timeout: 10_000,
      env: { ...process.env, CIVAI_LOCK_OWNER: String(pid), CIVAI_LOCK_WRITTEN: String(stat.mtimeMs),
        CIVAI_LOCK_BRIDGE: match.bridge },
    });
    const state = stdout.trim();
    if (['active', 'runner', 'stale'].includes(state)) return { stat, pid, state };
  } catch {
    // Missing process information is not evidence that the previous owner exited.
  }
  return { stat, pid, state: 'unverified' };
}

async function sameLock(path, original) {
  const current = await lstat(path, { bigint: true }).catch(error => {
    if (error.code !== 'ENOENT') throw error;
  });
  return current?.isFile() && current.dev === original.dev && current.ino === original.ino &&
    current.mtimeNs === original.mtimeNs && current.size === original.size;
}

async function withMatchLock(match, operation) {
  const guard = await guardMatch(match);
  try {
    const prior = await inspectController(match);
    if (prior) {
      if (prior.state !== 'stale') throw busy(match, prior.state === 'unverified'
        ? 'could not verify the previous owner' : 'a controller is still running');
      if (!await sameLock(match.lock, prior.stat)) throw busy(match, 'owner changed');
      await unlink(match.lock);
      console.warn('Recovered an interrupted CIVAI session. The previous controller has exited.');
    }
    // Keep the PID-only format and exclusive create for older installations.
    try {
      await writeFile(match.lock, `${process.pid}\n`, { flag: 'wx', mode: 0o600 });
    } catch (error) {
      if (error.code === 'EEXIST') throw busy(match, 'another controller is starting');
      throw error;
    }
    const owned = await lstat(match.lock, { bigint: true });
    try {
      return await operation();
    } finally {
      if (await sameLock(match.lock, owned)) await unlink(match.lock);
    }
  } finally {
    if (guard) await new Promise(resolve => guard.close(resolve));
  }
}

async function synchronize(match, model, allowPilot = false) {
  const choices = await readPicks(match, true);
  const seats = buildSeats(choices, model);
  const pilot = !seats.length && allowPilot ? {provider:'openai',model} : undefined;
  await writeAtomic(match.seats, `${JSON.stringify({ seats, pilot }, null, 2)}\n`);
  return seats;
}

async function start(match, runner, requestedModel, signal, {allowPilot = false} = {}) {
  const executable = await realpath(requireAbsolute(runner, '--runner'));
  if (!(await lstat(executable)).isFile() || !executable.endsWith('.mjs')) {
    throw new Error('The controller must be a Node .mjs file.');
  }
  const seats = await synchronize(match, requestedModel, allowPilot);
  if (!seats.length && !allowPilot) throw new Error('No GPT opponents were selected.');
  if (seats.length) console.log(`Starting ${seats.length} GPT seats: ${seats.map((seat) => seat.player).join(', ')}`);
  else console.log('All opponents use game AI. GPT Pilot will wait for an in-game handoff.');
  await new Promise((accept, reject) => {
    const proxyOption = process.allowedNodeEnvironmentFlags.has('--use-env-proxy') ? ['--use-env-proxy'] : [];
    const child = spawn(process.execPath, [
      ...proxyOption, executable, '--bridge', match.bridge, '--seats', match.seats,
    ], { cwd: match.directory, stdio: 'inherit', shell: false, windowsHide: true, signal });
    const stop = () => child.kill();
    const clean = () => {
      process.removeListener('SIGINT', stop);
      process.removeListener('SIGTERM', stop);
    };
    process.on('SIGINT', stop);
    process.on('SIGTERM', stop);
    child.once('error', (error) => {
      clean();
      reject(error);
    });
    child.once('close', (code, signal) => {
      clean();
      if (code === 0) accept();
      else reject(new Error(`Model controller exited with ${signal || code}.`));
    });
  });
}

export {
  buildSeats, defaultMatches, defaultRunner, matchPaths, prepare, readPicks, requireAbsolute,
  requireMatch, start, withMatchLock, writeAtomic,
};

async function status(match) {
  const choices = await readPicks(match);
  const slots = choices?.done === true ? buildSeats(choices).map((seat) => seat.player) : undefined;
  const controller = await inspectController(match);
  console.log(JSON.stringify({
    bridge: match.bridge,
    modelSelection: slots === undefined ? 'waiting' : 'complete',
    gptSlots: slots,
    controllerPid: controller?.state === 'stale' ? undefined : controller?.pid || undefined,
    controllerState: controller?.state,
  }, null, 2));
}

async function main(arguments_) {
  if (arguments_.length === 0 || arguments_.includes('--help')) {
    console.log(usage);
    return;
  }
  const { values, positionals } = parseArgs({
    args: arguments_, allowPositionals: true, options: {
      'matches-root': { type: 'string' }, 'mod-dir': { type: 'string' },
      model: { type: 'string' }, runner: { type: 'string' },
    },
  });
  const [command, identifier] = positionals;
  const allowed = {
    prepare: [], activate: ['mod-dir'], bridge: [], sync: ['model'], status: [], start: ['model', 'runner'],
  };
  if (positionals.length !== 2 || !Object.hasOwn(allowed, command)) throw new Error(usage);
  for (const option of Object.keys(values)) {
    if (option !== 'matches-root' && !allowed[command].includes(option)) {
      throw new Error(`--${option} is unavailable for ${command}.`);
    }
  }
  const root = requireAbsolute(values['matches-root'] ?? defaultMatches, '--matches-root');
  const match = matchPaths(root, identifier);
  if (command === 'prepare') {
    await prepare(root, match);
    console.log(match.bridge);
    return;
  }
  await requireMatch(root, match);
  if (command === 'bridge') console.log(match.bridge);
  if (command === 'activate') await activate(match, values['mod-dir']);
  if (command === 'status') await status(match);
  if (command === 'sync') {
    await withMatchLock(match, () => synchronize(match, values.model));
    console.log(match.seats);
  }
  if (command === 'start') {
    await withMatchLock(match, () => start(match, values.runner ?? defaultRunner, values.model));
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

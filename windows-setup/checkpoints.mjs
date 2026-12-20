// Preserve native CIVAI autosaves outside the game's rolling cache. This
// observer never deletes or writes to the source tree or uploads any data.
import { execFile } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { constants } from 'node:fs';
import { lstat, mkdir, open, readdir, rename, unlink, writeFile } from 'node:fs/promises';
import { dirname, isAbsolute, join, relative, sep } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { promisify } from 'node:util';
import { constants as z, inflate } from 'node:zlib';

const decompress = promisify(inflate);
const limit = 64 * 1024 * 1024;
const signature = data => createHash('sha256').update(data).digest('hex');

async function windowsDocuments() {
  const system = process.env.SystemRoot || process.env.WINDIR;
  if (!system || process.platform !== 'win32') return;
  const ps = join(system,'System32','WindowsPowerShell','v1.0','powershell.exe');
  const {stdout} = await promisify(execFile)(ps,['-NoProfile','-NonInteractive','-Command',
    "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); [Console]::Write([Environment]::GetFolderPath('MyDocuments'))"],
    {timeout:4_000,windowsHide:true,shell:false,encoding:'utf8'});
  return stdout.trim();
}

// Beyond the Sword 3.19 writes length-prefixed DEFLATE chunks followed by
// a zero length and a footer. Native streams can end at a sync flush.
// A date in an autosave's filename is never used to infer a turn number.
export async function inspectAutosave(bytes) {
  const footer = bytes.length - 36;
  if (footer < 32 || bytes.readUInt32LE(0) !== 302 || bytes.readUInt32LE(4) !== 11 ||
      bytes.toString('latin1',8,19).toLowerCase() !== 'mods\\civai\\' ||
      bytes.readUInt32LE(footer) !== 32 || !/^[0-9a-f]{32}$/i.test(bytes.toString('latin1',footer+4))) return;
  for (let pos = 23; pos < Math.min(footer,1024*1024); pos++) {
    if (bytes[pos] !== 0x78 || ![1,94,156,218].includes(bytes[pos+1])) continue;
    const chunks = [];
    let cursor = pos-4;
    while (cursor+4 <= footer) {
      const size = bytes.readUInt32LE(cursor);
      if (!size || size > 65536 || cursor+4+size > footer) break;
      chunks.push(bytes.subarray(cursor+4,cursor+4+size));
      cursor += size+4;
      if (size < 65536) break;
    }
    if (!chunks.length || cursor+4 > footer || bytes.readUInt32LE(cursor) !== 0) continue;
    const compressed = Buffer.concat(chunks);
    if (compressed.length<4 || compressed.readUInt32BE(compressed.length-4) !== 0x0000ffff) continue;
    try {
      const data = await decompress(compressed,{finishFlush:z.Z_SYNC_FLUSH,maxOutputLength:128*1024*1024});
      if (data.length < 30000) continue;
      // CvGame::read: version zero has one obsolete field before elapsed.
      const version = data.readUInt32LE(0);
      if (version > 1) return {turn:null};
      const offset = version === 0 ? 8 : 4;
      const elapsed = data.readInt32LE(offset), start = data.readInt32LE(offset+4);
      return {turn:elapsed >= 0 && start >= 0 && elapsed + start <= 0x7fffffff ? elapsed + start : null};
    } catch { /* An unrelated header byte may also look like a zlib prefix. */ }
  }
}

const regular = stat => stat?.isFile() && !stat.isSymbolicLink() && stat.nlink === 1n;
const stamp = s => [s.dev,s.ino,s.size,s.mtimeNs,s.ctimeNs].join(':');
async function stat(file) {
  try { return await lstat(file,{bigint:true}); }
  catch (e) { if (e.code !== 'ENOENT') throw e; }
}
async function plain(path, create = false) {
  if (create) {
    try { await mkdir(path,{mode:0o700}); }
    catch (e) { if (e.code !== 'EEXIST') throw e; }
  }
  const info = await stat(path);
  if (!info) return false;
  if (!info.isDirectory() || info.isSymbolicLink()) throw Error('Unsafe checkpoint directory.');
  return true;
}
async function tree(path) {
  const parent = dirname(path);
  return (parent === path || await tree(parent)) && await plain(path);
}
async function readStable(file, expected) {
  const handle = await open(file,constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0));
  try {
    const before = await handle.stat({bigint:true});
    if (!regular(before) || stamp(before)!==expected || before.size>limit) return;
    const bytes = await handle.readFile();
    const after = await stat(file);
    if (regular(after) && stamp(after)===expected && bytes.length===Number(before.size)) return bytes;
  } finally { await handle.close(); }
}

async function snapshot(source) {
  const inventory = new Map();
  if (!await tree(source)) return inventory;
  for (const name of await readdir(source)) {
    if (!/^AutoSave.*\.CivBeyondSwordSave$/i.test(name)) continue;
    const entry = await stat(join(source,name));
    if (regular(entry)) inventory.set(name,stamp(entry));
  }
  return inventory;
}

function archive(match) {
  const research = join(match,'research'), folder = join(research,'checkpoints');
  const index = join(research,'checkpoints.jsonl');
  const indexed = new Set();
  let loaded = false;
  return async (bytes, info) => {
    if (!await tree(match) || !await plain(research,true) || !await plain(folder,true)) throw Error('Unavailable archive.');
    const sha256 = signature(bytes), name = sha256+'.CivBeyondSwordSave';
    const file = join(folder,name);
    const existing = await stat(file);
    if (existing) {
      if (!regular(existing) || signature(await readStable(file,stamp(existing)))!==sha256) throw Error('Checkpoint conflict.');
    } else {
      const temp = join(folder,randomUUID()+'.tmp');
      await writeFile(temp,bytes,{flag:'wx',mode:0o600,flush:true});
      try { await rename(temp,file); }
      catch (e) { await unlink(temp).catch(()=>{}); throw e; }
    }
    const current = await stat(index);
    if (current && !regular(current)) throw Error('Unsafe checkpoint index.');
    if (!loaded && current) {
      const previous = await readStable(index,stamp(current));
      if (!previous) throw Error('Checkpoint index changed.');
      for (const line of previous.toString('utf8').split('\n')) {
        if (!line) continue;
        const row = JSON.parse(line);
        indexed.add(row.sha256);
      }
    }
    loaded = true;
    if (indexed.has(sha256)) return;
    const record = {schema_version:1,timestamp:new Date().toISOString(),turn:info.turn,sha256,
      bytes:bytes.length,path:'checkpoints/'+name};
    const handle = await open(index,constants.O_WRONLY|constants.O_APPEND|constants.O_CREAT|(constants.O_NOFOLLOW ?? 0),0o600);
    try {
      if (!regular(await handle.stat({bigint:true}))) throw Error('Invalid index.');
      await handle.writeFile(JSON.stringify(record)+'\n','utf8');
      await handle.sync();
      indexed.add(sha256);
    } finally { await handle.close(); }
  };
}

export async function startCheckpoints(match, {documents, enabled = process.env.CIVAI_RESEARCH !== '0',
  intervalMs = 2000, warn = console.warn} = {}) {
  if (!enabled) return;
  let warned = false;
  function warning() {
    if (warned) return;
    warned = true;
    try { warn('CIVAI could not archive an autosave. Gameplay will continue.'); } catch {}
  }
  try {
    documents ??= await windowsDocuments();
    if (!documents || !isAbsolute(documents) || !isAbsolute(match)) return;
    const source = join(documents,'My Games','Beyond the Sword','Saves','single','auto');
    const rel = relative(source,match);
    if (!isAbsolute(rel) && rel !== '..' && !rel.startsWith('..'+sep)) throw Error('Overlapping paths.');
    const save = archive(match);
    // Inventory the old files by metadata only. A changed or new file must
    // survive two consecutive observations before any read is attempted.
    const seen = await snapshot(source);
    let pending = new Map(), running;
    async function poll() {
      const now = await snapshot(source);
      for (const name of seen.keys()) if (!now.has(name)) seen.delete(name);
      const next = new Map();
      for (const [name,version] of now) {
        if (seen.get(name) === version) continue;
        next.set(name,version);
        if (pending.get(name) !== version) continue;
        try {
          const bytes = await readStable(join(source,name),version);
          if (!bytes) continue;
          const info = await inspectAutosave(bytes);
          if (info) await save(bytes,info);
          seen.set(name,version);
          next.delete(name);
        } catch { warning(); }
      }
      pending = next;
    }
    function scan() {
      running ??= poll().catch(warning).finally(()=>{ running=undefined; });
      return running;
    }
    const timer = intervalMs > 0 ? setInterval(scan,intervalMs) : undefined;
    timer?.unref();
    return {scan, async close() {
      clearInterval(timer);
      await running;
      await scan();
      if (pending.size) {
        await sleep(350);
        await scan();
      }
    }};
  } catch { warning(); }
}

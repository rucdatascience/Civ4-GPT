import assert from 'node:assert/strict';
import { randomBytes, createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, readdir, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { constants as z, deflateSync } from 'node:zlib';
import { inspectAutosave, startCheckpoints } from './checkpoints.mjs';

function int(n) {
  const bytes = Buffer.alloc(4);
  bytes.writeUInt32LE(n);
  return bytes;
}

// Synthetic framing only. No game assets or user saves are loaded.
function fixture(turn, version = 1, tag = 'Mods\\CIVAI\\') {
  const body = Buffer.concat([int(version),version===0?int(99):Buffer.alloc(0),int(turn-10),int(10),randomBytes(84000)]);
  const stream = deflateSync(body,{finishFlush:z.Z_SYNC_FLUSH});
  const out = [int(302),int(tag.length),Buffer.from(tag),Buffer.alloc(150)];
  for (let pos=0;pos<stream.length;pos+=65536) {
    const chunk=stream.subarray(pos,pos+65536);
    out.push(int(chunk.length),chunk);
  }
  return Buffer.concat([...out,int(0),Buffer.alloc(45),int(32),Buffer.from('a'.repeat(32))]);
}

async function folders(t) {
  const base = await mkdtemp(join(tmpdir(),'civai-test-checkpoints-'));
  t.after(()=>rm(base,{recursive:true,force:true}));
  const documents=join(base,'Documents');
  const source=join(documents,'My Games','Beyond the Sword','Saves','single','auto');
  const match=join(base,'match A'), research=join(match,'research');
  await mkdir(match);
  const options = {documents,enabled:true,intervalMs:0};
  const filename = join(source,'AutoSave_AD-2050.CivBeyondSwordSave');
  const read = async()=> (await readFile(join(research,'checkpoints.jsonl'),'utf8')).trimEnd().split('\n').map(JSON.parse);
  return {source,match,research,filename,options,read};
}

test('native CIVAI framing, split stream, legacy turn offset, unknown version and invalid data',async()=>{
  assert.deepEqual(await inspectAutosave(fixture(123)),{turn:123});
  assert.deepEqual(await inspectAutosave(fixture(201,0)),{turn:201});
  assert.deepEqual(await inspectAutosave(fixture(202,99)),{turn:null});
  assert.equal(await inspectAutosave(fixture(123,1,'Mods\\OTHER\\')),undefined);
  assert.equal(await inspectAutosave(fixture(123).subarray(0,-1)),undefined);
  assert.equal(await inspectAutosave(Buffer.alloc(20)),undefined);
});

test('only stable new or changed CIVAI autosaves are archived, including overwrites and deduplication on resume',async t=>{
  const {source,match,research,filename,options,read}=await folders(t);
  await mkdir(source,{recursive:true});
  const old=fixture(99);
  await writeFile(filename,old);
  const watch=await startCheckpoints(match,options);
  await watch.scan();
  await watch.scan();
  assert.deepEqual(await readdir(match),[]);
  assert.deepEqual(await readFile(filename),old);
  const first=fixture(100), second=fixture(101);
  await writeFile(filename,first.subarray(0,400));
  await watch.scan();
  await watch.scan();
  await writeFile(filename,first);
  await watch.scan();
  assert.deepEqual(await readdir(match),[]);
  await Promise.all([watch.scan(),watch.scan()]);
  assert.deepEqual((await read()).map(r=>r.turn),[100]);
  await writeFile(filename,second);
  await writeFile(join(source,'AutoSave_bad.CivBeyondSwordSave'),fixture(123,1,'Mods\\OTHER\\'));
  await writeFile(join(source,'Manual.CivBeyondSwordSave'),fixture(102));
  await watch.scan();
  await watch.scan();
  await watch.close();
  const next=await startCheckpoints(match,options);
  await writeFile(join(source,'AutoSave_duplicate.CivBeyondSwordSave'),first);
  await next.scan();
  await next.close();
  const records=await read();
  assert.deepEqual(records.map(r=>r.turn),[100,101]);
  assert.equal((await readdir(join(research,'checkpoints'))).length,2);
  for(const [i,data] of [first,second].entries()) {
    const row=records[i];
    const hash=createHash('sha256').update(data).digest('hex');
    assert.equal(row.sha256,hash);
    assert.equal(row.bytes,data.length);
    assert.equal(row.path,'checkpoints/'+hash+'.CivBeyondSwordSave');
    assert.deepEqual(await readFile(join(research,row.path)),data);
    assert.equal(row.timestamp,new Date(row.timestamp).toISOString());
  }
  assert.deepEqual(await readFile(filename),second);
});

test('disabled, missing and linked directories never redirect writes into saves',async t=>{
  const {source,match,research,options,filename}=await folders(t);
  assert.equal(await startCheckpoints(match,{...options,enabled:false}),undefined);
  const watch=await startCheckpoints(match,options);
  assert.ok(watch);
  assert.deepEqual(await readdir(match),[]);
  await mkdir(source,{recursive:true});
  await writeFile(filename,fixture(250));
  await watch.scan();
  await watch.scan();
  await watch.close();
  assert.deepEqual(await readdir(source),['AutoSave_AD-2050.CivBeyondSwordSave']);
  assert.equal(await startCheckpoints(source, {...options,warn:()=>{}}),undefined);
  const linked=join(match,'linked');
  await symlink(source,linked,process.platform==='win32'?'junction':'dir');
  let warnings=0;
  const warn=()=>{warnings++; throw new Error('Ignored');};
  const unsafe=await startCheckpoints(linked,{...options,warn});
  await writeFile(filename,fixture(251));
  await unsafe.scan();
  await unsafe.scan();
  await unsafe.close();
  assert.equal(warnings,1);
  assert.deepEqual(await readdir(source),['AutoSave_AD-2050.CivBeyondSwordSave']);
  assert.equal((await readdir(join(research,'checkpoints'))).length,1);
});

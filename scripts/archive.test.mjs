import { test } from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,readFile,writeFile,appendFile,mkdir,rm,link} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {constants as z,deflateSync} from 'node:zlib';
import {exportMatch,scene,verify} from './archive.mjs';

async function sample(t) {
  const dir=await mkdtemp(join(tmpdir(),'civ4-study-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const match=join(dir,'test'),out=join(dir,'2026-12-25-lake');
  await mkdir(join(match,'bridge','research'),{recursive:true});
  await mkdir(join(match,'research'));
  const engine=[];
  function event(kind,data,turn=20) {
    engine.push({schema_version:1,actor:'engine',seq:engine.length+1,turn,world_revision:'a',kind,data});
  }
  event('roster',{seats:[{player:1,civilization:'Inca',actor:'human'},{player:2,actor:'gpt'},{player:3,actor:'native_ai'}]});
  event('catalog',{width:2,height:1});
  event('map_chunk',{scan:1,rows:[[0,7],[1,9]]});
  event('map_end',{scan:1,plots:2});
  event('snapshot',{units:[[2,7,1,0]]});
  event('map_chunk',{scan:2,rows:[[0,3]]},21);
  event('event',{event:'unitMove'},21);
  event('map_end',{scan:2,plots:2},22);
  engine.push({...engine[1],seq:1,turn:22,world_revision:'b'});
  await writeFile(join(match,'bridge/research/engine.jsonl'),engine.map(r=>JSON.stringify(r)).join('\n'));
  await writeFile(join(match,'research/gpt.jsonl'),JSON.stringify({schema_version:1,kind:'harness',run_id:'a',seq:1}));
  await writeFile(join(match,'auth.json'),'never include');
  return {match,out};
}
test('offline export respects branches, completed map passes and inclusion rules',async t=>{
  const {match,out}=await sample(t);
  const m=await exportMatch(match,out);
  assert.equal(m.branch_count,2);
  assert.equal(m.players[2].actor,'native_ai');
  await assert.rejects(readFile(join(out,'auth.json')), {code:'ENOENT'});
  await assert.rejects(exportMatch(match,out),{code:'EEXIST'});
  const a=await scene(out,21);
  assert.equal(a.events.length,1);
  assert.equal(a.snapshot.turn,20);
  assert.deepEqual(a.plots,[[0,7],[1,9]]);
  await assert.rejects(scene(out,22),/world_revision/);
  assert.deepEqual((await scene(out,22,'a')).plots,[[0,3],[1,9]]);
  assert.deepEqual((await scene(out,22,'b')).plots,[]);
  await verify(out);
  await appendFile(join(out,'README.md'),'edited');
  await assert.rejects(verify(out),/checksum/);
  await verify(out,true);
});
test('optional human notices and failed sends preserve duplicates and rewind boundaries in separate streams',async t=>{
  const {match,out}=await sample(t);
  const notice={turn:20,time:'',kind:5,text:'Combat won'};
  const logs={
    'human-notices-1':[notice,notice,{turn:21,rewind_to:21},{turn:21,time:'09:29:01',label:'Terms',text:'已达成和平'}],
    'failed-say':[{turn:21,time:'09:29:15',from:2,to:'1',text:'Private proposal',status:'failed'},
      {turn:21,from:'system',rewind_to:21}]
  };
  for (const [name,rows] of Object.entries(logs)) {
    await writeFile(join(match,'bridge',name+'.jsonl'),rows.map(r=>JSON.stringify(r)).join('\r\n'));
  }
  const ignored=['human-notices-2','human-notices-3','human-notices-01','human-notices-99','failed-say-backup'];
  for (const name of ignored) await writeFile(join(match,'bridge',name+'.jsonl'),'out of scope');
  const meta=await exportMatch(match,out);
  const seal=await readFile(join(out,'SHA256SUMS'),'utf8');
  for (const [name,rows] of Object.entries(logs)) {
    assert.equal(meta.totals[name],rows.length);
    const data=await readFile(join(out,name+'.ndjson'),'utf8');
    assert.deepEqual(data.trimEnd().split('\n').map(JSON.parse),rows);
    assert.ok(seal.includes('  '+name+'.ndjson\n'));
  }
  for (const name of ignored) await assert.rejects(readFile(join(out,name+'.ndjson')),{code:'ENOENT'});
  await verify(out);
  await appendFile(join(out,'failed-say.ndjson'),JSON.stringify(logs['failed-say'][0])+'\n');
  await assert.rejects(verify(out,true),/count mismatch for failed-say/);
  await writeFile(join(out,'human-notices-2.ndjson'),'{}\n');
  await assert.rejects(verify(out,true),/matching human seat/);
});
test('history sidecars obey ordinary-file and privacy checks before sealing a draft',async t=>{
  const {match,out}=await sample(t);
  for (const name of ['human-notices-1','failed-say']) {
    const input=join(match,'bridge',name+'.jsonl'),dest=out+'-'+name;
    await writeFile(input,JSON.stringify({turn:20,text:'Contact me at private@example.invalid'}));
    await assert.rejects(exportMatch(match,dest),/Possible credential/);
    await assert.rejects(readFile(join(dest,'SHA256SUMS')),{code:'ENOENT'});
    await rm(input);
  }
  await link(join(match,'auth.json'),join(match,'bridge','human-notices-1.jsonl'));
  await assert.rejects(exportMatch(match,out),/ordinary file/);
});
test('human credits and public contributor can differ and never transfer to AI seats',async t=>{
  const {match,out}=await sample(t);
  const credits={player_handle:'岛主',github_login:'island-player',submitted_by_github:'island-archivist'};
  const meta=await exportMatch(match,out,false,credits);
  assert.equal(meta.players[0].player_handle,'岛主');
  assert.equal(meta.players[0].github_login,'island-player');
  assert.equal(meta.submitted_by_github,'island-archivist');
  assert.equal(meta.players[1].player_handle,undefined);
  const report=await readFile(join(out,'README.md'),'utf8');
  for (const word of ['岛主','https://github.com/island-player','https://github.com/island-archivist']) assert.ok(report.includes(word));
  await verify(out);
  const change=()=>writeFile(join(out,'manifest.json'),JSON.stringify(meta));
  meta.players[1].player_handle='wrong seat';
  await change();
  await assert.rejects(verify(out,true),/human seat/);
  delete meta.players[1].player_handle;
  meta.players[0].handle_status='unknown';
  await change();
  await assert.rejects(verify(out,true),/handle_status/);
  delete meta.players[0].player_handle;
  await change();
  await verify(out,true);
  meta.submitted_by_github='private@example.invalid';
  await change();
  await assert.rejects(verify(out,true),/GitHub username/);
});
test('tile city markers pass review while real contact patterns are still rejected',async t=>{
  const {match,out}=await sample(t);
  const gpt=join(match,'research/gpt.jsonl');
  const row=JSON.parse(await readFile(gpt,'utf8'));
  const map='  18 g.@7P.u7g.:.P.@7p.x.pf*.Pf:0';
  await appendFile(gpt,'\n'+JSON.stringify({...row,seq:2,kind:'tool_result',result:{map:[map]}}));
  await exportMatch(match,out);
  await verify(out);
  await appendFile(gpt,'\n'+JSON.stringify({...row,seq:3,kind:'model_request',prompt:map+' a.b+game@example.invalid'}));
  await assert.rejects(exportMatch(match,out+'-private'),/Possible credential/);
});

test('obvious account data prevents a draft passing review',async t=>{
  const {match,out}=await sample(t);
  await appendFile(join(match,'research/gpt.jsonl'),'\n'+JSON.stringify({account_id:'private-test-id'}));
  await assert.rejects(exportMatch(match,out),/Possible credential/);
  await assert.rejects(readFile(join(out,'SHA256SUMS')),{code:'ENOENT'});
});

test('a nonempty English report is required for sealing and checking',async t=>{
  const {match,out}=await sample(t);
  await exportMatch(match,out);
  await writeFile(join(out,'README.zh-CN.md'),'[English](README.md)');
  await writeFile(join(out,'README.md'),' \t\n');
  await assert.rejects(verify(out,true),/Empty README.md/);
  await rm(join(out,'README.md'));
  await assert.rejects(verify(out),/Missing README.md/);
});

test('empty recordings and stale live totals cannot be resealed',async t=>{
  const {match,out}=await sample(t);
  await writeFile(join(match,'bridge/token-usage.jsonl'),'{}\n');
  const meta=await exportMatch(match,out);
  const seal=await readFile(join(out,'SHA256SUMS'),'utf8');
  for (const name of ['engine','gpt']) {
    const file=join(out,name+'.ndjson'), original=await readFile(file);
    await writeFile(file,'\n');
    await assert.rejects(verify(out,true),/Empty recording stream/);
    await writeFile(file,original);
  }
  for (const name of ['engine','gpt','usage','checkpoints']) {
    const totals={...meta.totals,[name]:meta.totals[name]+1};
    await writeFile(join(out,'manifest.json'),JSON.stringify({...meta,totals}));
    await assert.rejects(verify(out,true),new RegExp('count mismatch for '+name));
  }
  await writeFile(join(out,'manifest.json'),JSON.stringify(meta));
  await rm(join(out,'usage.ndjson'));
  await assert.rejects(verify(out),/count mismatch for usage/);
  assert.equal(await readFile(join(out,'SHA256SUMS'),'utf8'),seal);
});

test('preserve gaps and restarts, reject invalid or repeated sequence IDs within each stream',async t=>{
  const {match,out}=await sample(t);
  const gpt=join(match,'research/gpt.jsonl'), row=JSON.parse(await readFile(gpt,'utf8'));
  const records=[row,{...row,seq:5},{...row,run_id:'b'}];
  await writeFile(gpt,records.map(r=>JSON.stringify(r)).join('\n'));
  await exportMatch(match,out);
  for (const seq of [undefined,0,1,1.5,'2',Number.MAX_SAFE_INTEGER+1]) {
    const invalid=[row,{...row,seq},records[2]];
    await writeFile(join(out,'gpt.ndjson'),invalid.map(r=>JSON.stringify(r)).join('\n'));
    await assert.rejects(verify(out,true),/seq per run_id/);
  }
  const file=join(out,'engine.ndjson');
  const engine=(await readFile(file,'utf8')).trim().split('\n').map(JSON.parse);
  engine[3].seq=2;
  await writeFile(file,engine.map(r=>JSON.stringify(r)).join('\n'));
  await assert.rejects(verify(out),/seq per world_revision/);
  await writeFile(gpt,JSON.stringify({...row,seq:undefined}));
  await assert.rejects(exportMatch(match,out+'-bad'),/seq per run_id/);
});

test('valid native saves outside the trace trigger a warning and remain available for review',async t=>{
  const {match,out}=await sample(t);
  const warning=t.mock.method(console,'warn',()=>{});
  const int=n=>{ const b=Buffer.alloc(4); b.writeUInt32LE(n); return b; };
  await mkdir(join(match,'research/checkpoints'));
  for (const turn of [19,20,22,23]) {
    const body=Buffer.concat([int(1),int(turn),int(0),Buffer.alloc(30000)]);
    const payload=deflateSync(body,{finishFlush:z.Z_SYNC_FLUSH});
    const buf=Buffer.concat([int(302),int(11),Buffer.from('Mods\\CIVAI\\'),int(payload.length),
      payload,int(0),int(32),Buffer.from('a'.repeat(32))]);
    const sha256=createHash('sha256').update(buf).digest('hex');
    const path='checkpoints/'+sha256+'.CivBeyondSwordSave';
    await writeFile(join(match,'research',path),buf);
    await appendFile(join(match,'research/checkpoints.jsonl'),JSON.stringify({turn,sha256,path,bytes:buf.length})+'\n');
  }
  const meta=await exportMatch(match,out,true);
  assert.equal(meta.totals.checkpoints,4);
  assert.equal(warning.mock.callCount(),2);
  assert.match(warning.mock.calls[0].arguments[0],/turn 19 is outside recorded turns 20–22/);
  assert.match(warning.mock.calls[1].arguments[0],/turn 23 is outside recorded turns 20–22/);
  await verify(out);
  assert.equal(warning.mock.callCount(),4);
});

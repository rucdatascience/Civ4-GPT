import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { Script } from 'node:vm';
import { explore, nearestSave, readCampaign, renderCampaign, territory } from './explore.mjs';

const change = (turn,x,y,player) => ({kind:'plot_owner_change',turn,x,y,player});
const game = {
  manifest: {id:'fixture',title:'Fixture',first_turn:4,last_turn:8,width:2,height:2,
    players:[{player:0,civ:'Alpha',actor:'human'},{player:1,civ:'Beta',actor:'gpt'}]},
  replay:[change(4,0,0,0),change(6,0,0,1),change(4,1,1,18),change(5,1,1,-1),
    change(7,0,0,0),change(7,0,0,-1),change(6,2,1,0),{kind:'city_founded',turn:4,x:0,y:1,player:0}],
  checkpoints:[{turn:7,file:'B'},{turn:4,file:'A'}],
  scores:[], chat:[], observations:[]
};

test('ownership respects bottom-left coordinates, file order, neutral plots and rewind',()=>{
  const at = territory(game.manifest,game.replay);
  assert.deepEqual([...at(4)],[-1,18,0,-1]);
  assert.deepEqual([...at(6)],[-1,-1,1,-1]);
  assert.deepEqual([...at(7)],[-1,-1,-1,-1]);
  assert.deepEqual([...at(5)],[-1,-1,0,-1]);
  assert.deepEqual([...at(8)],[-1,-1,-1,-1]);
});

test('checkpoint lookup never selects a future save',()=>{
  assert.equal(nearestSave(game.checkpoints,3),null);
  assert.equal(nearestSave(game.checkpoints,6).file,'A');
  assert.equal(nearestSave(game.checkpoints,7).file,'B');
});

test('campaign text cannot terminate script or inject HTML into the viewer',()=>{
  const text = '</sCript><img src=x onerror=alert(1)>&\u2028\u2029';
  const sample = {...game,manifest:{...game.manifest,title:text},chat:[{turn:4,text}]};
  const page = renderCampaign(sample);
  assert.equal(page.toLowerCase().includes('<img'),false);
  const scripts = Array.from(page.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi),match=>match[1]);
  assert.equal(scripts.length,2);
  assert.deepEqual(JSON.parse(scripts[0]),sample);
  assert.doesNotThrow(()=>new Script(scripts[1]));
  const hash = createHash('sha256').update(scripts[1].replace(/\r\n?/g,'\n')).digest('base64');
  assert.ok(page.includes("script-src 'sha256-"+hash+"'"));
  assert.ok(page.includes("default-src 'none'"));
  assert.doesNotMatch(scripts[1],/innerHTML|document\.write|eval\(/);
});

test('the offline report reads NDJSON and refuses to overwrite existing files',async t=>{
  const dir=await mkdtemp(join(tmpdir(),'civ4-atlas-test-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  for(const [name,rows] of Object.entries(game)) {
    const lines = !['manifest','checkpoints'].includes(name);
    await writeFile(join(dir,name+(lines?'.ndjson':'.json')),
      lines ? rows.map(row=>JSON.stringify(row)).join('\r\n')+'\r\n' : JSON.stringify(rows));
  }
  assert.deepEqual(await readCampaign(dir),game);
  const report=join(dir,'turns.html');
  assert.equal(await explore(dir,report),report);
  assert.match(await readFile(report,'utf8'),/Campaign atlas/);
  await assert.rejects(explore(dir,report),{code:'EEXIST'});
  await assert.rejects(explore(dir,join(dir,'manifest.json')),/html/);
  await writeFile(join(dir,'scores.ndjson'),'\n{bad row}\n');
  await assert.rejects(readCampaign(dir),/scores.ndjson at line 2/);
});

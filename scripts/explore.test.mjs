import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { Script } from 'node:vm';
import { explore, nearestSave, privateMail, readCampaign, renderCampaign, territory } from './explore.mjs';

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

const seats = [
  {player:0,civ:'Rome',actor:'gpt',leader:'Augustus Caesar'},
  {player:1,civ:'China',actor:'human',name:'Human'},
  {player:2,civ:'Vikings',actor:'gpt',leader:'Ragnar'},
  {player:3,civ:'Japan',actor:'stock_ai'}
];
const sent={turn:4,time:'12:00:04',player:2,recipient:0,observer:2,seq:3,text:'Offer peace.'};
const received={...sent,observer:0,seq:8};

test('peer mail pairs both sides one-to-one without merging repeated messages or leaking public chat',async()=>{
  const {peers,issues}=await privateMail(seats,[
    received,{...received,seq:9},sent,{...sent,seq:4},
    {...sent,seq:5,text:'Only in outbox'}, {...sent,recipient:'all'},
    {...sent,recipient:1}, {...sent,recipient:3}, {...sent,player:1}, {...sent,observer:1}
  ]);
  assert.deepEqual(peers.map(r=>[r.sender_seq,r.inbox_seq,r.delivery]),[
    [3,8,'Inbox recorded'],[4,9,'Inbox recorded'],[5,undefined,'Sender copy only']
  ]);
  assert.deepEqual(issues,[]);
});

test('private say acknowledgments use the correct run and distinguish failed retries and sends to humans',async()=>{
  const common={turn:4,player:2,world_revision:'w',command:'say'};
  const request=(run_id,to='Augustus Caesar (Rome)')=>({...common,run_id,seq:5,kind:'tool_request',args:{to,text:sent.text}});
  const receipt=(run_id,ok,reason)=>({...common,run_id,seq:6,tool_id:5,kind:'tool_result',ok,reason,
    result:ok?{to:'Augustus Caesar (Rome)',shown:true}:undefined});
  const {peers,issues}=await privateMail(seats,[sent,received],[
    request('fail'),request('success','0'),receipt('success',true),receipt('fail',false,'failed'),
    request('to-human','Human (China)'),receipt('to-human',false,'timeout'),
    request('unknown','Unidentified'),request('public',null)
  ]);
  assert.equal(peers.length,2);
  assert.equal(peers.find(r=>r.run_id==='success').inbox_seq,8);
  assert.equal(peers.find(r=>r.run_id==='fail').inbox_seq,undefined);
  assert.deepEqual(issues.map(r=>[r.recipient,r.receipt]),[
    [0,'Call failed'],[1,'Timeout · unconfirmed'],['Unidentified','Unconfirmed']
  ]);
});

test('recipient validation failures stay unsent even when logging succeeds or times out',async()=>{
  const base={turn:4,player:2,run_id:'r',world_revision:'w',command:'undelivered'};
  const reject=(seq,to)=>({...base,seq,kind:'tool_request',args:{to,text:sent.text,extra:'omit this'}});
  const logged=(tool_id,ok)=>({...base,seq:tool_id+1,kind:'tool_result',tool_id,ok,
    reason:ok?undefined:'timeout',result:{shown:false,private:'omit this'}});
  const {peers,issues}=await privateMail(seats,[sent,received],[
    reject(1,'Augustus Caesar (Rome)'),logged(1,true),
    reject(3,'Leader'),logged(3,false),reject(5,''),
    {...reject(6,'0'),command:'say'},
    {...logged(6,true),command:'say',result:{recipient:0,shown:true}}
  ]);
  assert.deepEqual(issues.map(r=>[r.request_seq,r.result_seq,r.recipient]),[
    [1,2,'Augustus Caesar (Rome)'],[3,4,'Leader'],[5,undefined,'Unspecified']
  ]);
  assert.ok(issues.every(r=>r.receipt.startsWith('Unsent') && r.text===sent.text && r.inbox_seq==null));
  assert.equal(peers.length,1);
  assert.equal(peers[0].request_seq,6);
  assert.equal(peers[0].inbox_seq,8);
  assert.doesNotMatch(JSON.stringify(issues),/omit this/);
});

test('China report includes only compact send evidence and keeps failed human mail separate',async()=>{
  const china=await readCampaign(join(import.meta.dirname,'..','game-data','2026-12-25-china'));
  assert.equal(china.mail.peers.length,192);
  assert.ok(china.mail.peers.every(r=>r.inbox_seq && r.sender_seq && r.receipt==='Acknowledged'));
  assert.deepEqual(china.mail.issues.map(r=>[r.request_seq,r.result_seq,r.recipient]),
    [[17149,17150,0],[17653,17654,0],[23827,23828,0]]);
  const html=renderCampaign(china);
  assert.match(html,/GPT ↔ GPT/);
  assert.match(html,/Send issues/);
  assert.equal(/"kind":"(?:model_request|tool_request)"|"prompt":/.test(html),false);
  assert.ok(Buffer.byteLength(html)<3*1024*1024);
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

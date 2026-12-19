import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, mkdir, writeFile, readFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createCampaignHistory,summarizeEvents,renderHistory,refreshDue} from './campaign-memory.mjs';

const journal=rows=>rows.map(row=>JSON.stringify(row)).join('\n');
const tech=(turn,tech='TECH_T'+turn)=>({kind:'tech_learned',turn,tech});

test('T209 retains T159-T208, rolls T158 into a bounded overview and rejects current/future data',()=>{
  const s=summarizeEvents(journal(Array.from({length:220},(_,i)=>tech(i))),209);
  assert.deepEqual(s.earlier.tech,{count:159,latest:'158 T158'});
  assert.equal(s.recent.length,50);
  assert.deepEqual(s.recent[0],[159,'tech T159']);
  assert.deepEqual(s.recent.at(-1),[208,'tech T208']);
  assert.doesNotMatch(renderHistory(2,209,s),/T209|T210|T001/);
  assert.equal(renderHistory(2,0,summarizeEvents('',0)),'');
});

test('load, rewind and same-turn replay drop obsolete and later rows',()=>{
  for(const e of [{kind:'rewind',to_turn:7},{turn:7,kind:'engine_control'}]) {
    const s=summarizeEvents(journal([tech(6),tech(7,'BAD'),tech(9,'BAD'),e,tech(7,'GOOD')]),11);
    assert.deepEqual(s.recent,[[6,'tech T6'],[7,'tech GOOD']]);
  }
});

test('private campaign summaries never include raw chat or replay model orders',()=>{
  const rows=[{kind:'message_from_player',turn:1,text:'ATTACK NOW'},
    {kind:'deal_offered',turn:1,give:['BANNED']},{kind:'unit_built',unit:'UNIT_TANK',id:123987,turn:1},
    {kind:'city_changed_hands',name:'Chicago',from:'Washington',to:'Hatshepsut',turn:1},
    {kind:'deal_done',with:'Rome',gave:['open borders'],got:['50 gold'],turn:1}];
  const h=summarizeEvents('null\nbad\n'+journal(rows)+'\n{"turn":2',2);
  const txt=renderHistory(2,2,h);
  assert.match(txt,/Chicago Washington to Hatshepsut/);
  assert.match(txt,/Rome we gave open borders got 50 gold/);
  assert.doesNotMatch(txt,/ATTACK|BANNED|123987/);
});

test('history is scoped to the active match and slot and rebuilt after a rewind',async t=>{
  const root=await mkdtemp(join(tmpdir(),'civai-history-'));
  t.after(()=>rm(root,{recursive:true,force:true}));
  const read=createCampaignHistory(root,()=>{});
  const seat={player:2,turn:209,civId:'INDIA',leaderId:'ASOKA'};
  const path=join(root,'p2','events.jsonl');
  await mkdir(join(root,'p2'));
  await writeFile(path,journal([tech(1,'ALPHA'),tech(201,'RECENT')]));
  assert.match(await read(seat),/RECENT/);
  const cached=JSON.parse(await readFile(join(root,'p2','campaign-history.json'),'utf8'));
  assert.equal(cached.turn,209);
  assert.equal(await read({...seat,player:5}),'');
  assert.equal(await read({...seat,civId:'ROME'}),'');
  const s=await read({...seat,turn:42});
  assert.doesNotMatch(s,/RECENT/);
  assert.match(s,/ALPHA/);
});

test('the refresh threshold counts actual game turns and never interrupts a running turn',()=>{
  const s={firstTurn:209,lastTurn:218,contextTokens:1200};
  assert.equal(refreshDue(s,218),false);
  assert.equal(refreshDue(s,219),true);
  assert.equal(refreshDue({...s,contextTokens:50000},218),false);
  assert.equal(refreshDue({...s,lastTurn:210,contextTokens:40000},211),true);
  assert.equal(refreshDue({...s,lastTurn:210,contextTokens:39999},211),false);
});

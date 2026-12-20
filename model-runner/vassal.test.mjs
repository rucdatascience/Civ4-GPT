import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn, turnEffort, instructions } from './civai-runner.mjs';
import { decodeCodexActions } from './codex-provider.mjs';
import { summarizeEvents } from './campaign-memory.mjs';
import { parseGameCall } from './game-tools.mjs';

const locked = { deal:8199, other:0, kind:'surrender', can_leave:false, armed_revolt:true, turns_left:8 };
const revolt = { name:'revolt', args:{deal:8199,master:0} };
async function run(sovereignty, orders, options={}) {
  const calls = [], decisions = [];
  const state = { turn:202, me:2, world_revision:'rev1', players:[{id:2},{id:0,human:true}],
    campaign:{sovereignty}, briefing:{cities:[],units:[],proposals:{open:[]}} };
  await playTurn({player:2,model:'gpt-test'},202,async(cmd,args,player,turn,revision)=>{
    assert.deepEqual([player,turn,revision],[2,202,'rev1']);
    calls.push([cmd,args]);
    if (cmd==='brief') return state;
    if (cmd==='cancel' || cmd==='revolt') return {independent:true,war:cmd==='revolt'};
    return {};
  },async(model,input,opts)=>{
    assert.match(input[0].content,/sovereignty/);
    decisions.push(opts.reasoningEffort);
    const actions = decisions.length === 1 ? orders : [];
    return decodeCodexActions(JSON.stringify({actions:[...actions,{name:'ready',args:{}}]}));
  },()=>{},3,options.routes,'rev1');
  return {calls,decisions};
}

test('the same subject can wait or rebel even during the capitulation lock',async()=>{
  const wait=await run({subject:locked},[],{routes:new Map([[2,{}]])});
  assert.deepEqual(wait.calls.map(([name])=>name),['brief','ready']);
  assert.deepEqual(wait.decisions,['ultra']);
  const battle=await run({subject:locked},[revolt]);
  assert.deepEqual(battle.calls,[['brief',{}],['revolt',revolt.args],['ready',{}]]);
  assert.deepEqual(battle.decisions,['ultra']);
  assert.doesNotMatch(instructions,/keeping your own civilization independent/);
});
test('unlocked subjects do not leave automatically and may use peaceful cancel',async()=>{
  const status={subject:{...locked,can_leave:true,turns_left:0}};
  assert.equal((await run(status,[])).calls.length,2);
  const {calls}=await run(status,[{name:'cancel',args:{what:'8199'}}]);
  assert.deepEqual(calls.map(([name])=>name),['brief','cancel','ready']);
});
test('vassal orders require current exact identifiers and a legal war',async()=>{
  for (const subject of [null,{...locked,other:1},{...locked,deal:9000},{...locked,armed_revolt:false}]) {
    const {calls}=await run({subject},[revolt]);
    assert.equal(calls.some(([cmd])=>cmd==='revolt'),false);
  }
  const {calls}=await run({subject:locked},[revolt,revolt]);
  assert.equal(calls.filter(([cmd])=>cmd==='revolt').length,1);
  for (const bad of [{deal:3},{master:0},{deal:-1,master:0},{deal:2,master:'0'},{...revolt.args,force:true}])
    assert.throws(()=>parseGameCall('revolt',JSON.stringify(bad)));
});
test('a crisis increases deliberation without forcing the choice of protector',async()=>{
  assert.equal(turnEffort({campaign:{sovereignty:{options:[]}}}),'low');
  for (const term of ['surrender','vassal']) {
    const state={crisis:true,options:[{player:'0',give:term}]};
    const args={player:'0',give:[term],get:[]};
    const {calls,decisions}=await run(state,[{name:'offer',args}]);
    assert.deepEqual(decisions,['ultra']);
    assert.deepEqual(calls,[['brief',{}],['offer',args],['ready',{}]]);
    assert.equal((await run(state,[])).calls.length,2);
  }
});
test('seat history retains secession facts but removes rewound orders',()=>{
  const events=['submission','revolt','independence'].map((kind,i)=>({kind,turn:i+20,subject:2,master:0,treaty:'surrender'}));
  const history=()=>summarizeEvents(events.map(e=>JSON.stringify(e)).join('\n'),23).recent;
  assert.deepEqual(history().map(([,s])=>s.split(' ')[0]),['submission','revolt','independence']);
  events.push({kind:'rewind',to_turn:21});
  assert.deepEqual(history(),[[20,'submission subject 2 master 0 surrender']]);
});

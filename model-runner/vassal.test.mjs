import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn, turnEffort, instructions } from './civai-runner.mjs';
import { decodeCodexActions } from './codex-provider.mjs';
import { summarizeEvents } from './campaign-memory.mjs';
import { parseGameCall } from './game-tools.mjs';
import { reviewQuestions } from './stakes.mjs';

const locked = { deal:8199, other:0, kind:'surrender', can_leave:false, armed_revolt:true, turns_left:8 };
const revolt = { name:'revolt', args:{deal:8199,master:0} };
async function run(sovereignty, orders, options={}) {
  const calls = [], decisions = [], reviews = [];
  let previous = 0;
  const state = { turn:202, me:2, world_revision:'rev1', players:[{id:2},{id:0,human:true}],
    campaign:{sovereignty}, briefing:{cities:[],units:[],proposals:{open:options.proposals ?? []}} };
  await playTurn({player:2,model:'gpt-test'},202,async(cmd,args,player,turn,revision)=>{
    if (cmd==='ping') {
      calls.push([cmd]);
      return {turn:202,world_revision:'rev1',game_ready:true,engine_ready:true,selection_ready:true,
        pending_players:[2],seats:[{player:2,controlled:true,active:true,ready:false}]};
    }
    assert.deepEqual([player,turn,revision],[2,202,'rev1']);
    calls.push([cmd,args]);
    if (cmd==='brief') return state;
    if (cmd==='cancel' || cmd==='revolt') return {independent:true,war:cmd==='revolt'};
    return {};
  },async(model,input,opts)=>{
    assert.match(input[0].content,/sovereignty/);
    decisions.push(opts.reasoningEffort);
    // Only a fresh, explicit review can authorize reissuing a held plan.
    // A correction request after an invalid order must never replay it.
    const fresh = input.slice(previous);
    previous = input.length;
    const question = fresh.find(row => row.type === 'function_call_output' && row.output.includes(reviewQuestions));
    let actions = decisions.length === 1 ? orders : [];
    if (question) {
      assert.equal(opts.reasoningEffort,'ultra');
      const original = fresh.filter(row => row.type === 'function_call');
      const start = original.findIndex(row => row.call_id === question.call_id);
      assert.ok(start >= 0);
      reviews.push(calls.map(([name]) => name));
      if (options.timeout) throw Error('GPT decision timed out.');
      actions = options.reissue ?? orders.slice(start);
    }
    return decodeCodexActions(JSON.stringify({actions:[...actions,{name:'ready',args:{}}]}));
  },()=>{},options.maxRounds ?? 3,options.routes,'rev1',options.deadline);
  return {calls,decisions,reviews};
}

test('the same subject can wait or rebel even during the capitulation lock',async()=>{
  const wait=await run({subject:locked},[],{routes:new Map([[2,{}]])});
  assert.deepEqual(wait.calls.map(([name])=>name),['brief','ready']);
  assert.deepEqual(wait.decisions,['ultra']);
  const battle=await run({subject:locked},[revolt]);
  assert.deepEqual(battle.calls,[['brief',{}],['revolt',revolt.args],['ready',{}]]);
  assert.deepEqual(battle.decisions,['ultra','ultra']);
  assert.deepEqual(battle.reviews,[['brief']]);
  assert.doesNotMatch(instructions,/keeping your own civilization independent/);
});
test('unlocked subjects do not leave automatically and may use peaceful cancel',async()=>{
  const status={subject:{...locked,can_leave:true,turns_left:0}};
  assert.equal((await run(status,[])).calls.length,2);
  const {calls,reviews}=await run(status,[{name:'cancel',args:{what:'8199'}}]);
  assert.deepEqual(calls.map(([name])=>name),['brief','cancel','ready']);
  assert.deepEqual(reviews,[['brief']]);
});
test('a master can grant a requested or unsolicited release only once for a matching current treaty',async()=>{
  const args={deal:8199,subject:0};
  const action={name:'release_vassal',args};
  const treaty={...args,kind:'surrender'};
  const asked={releases:[{...treaty,requested:true}]};
  assert.deepEqual((await run(asked,[])).calls.map(([name])=>name),['brief','ready']);
  assert.deepEqual((await run(asked,[action])).decisions,['ultra','ultra']);
  assert.deepEqual((await run({releases:[treaty]},[action,action])).calls.filter(([k])=>k==='release_vassal'),[['release_vassal',args]]);
  for (const invalid of [{},{releases:[{...treaty,subject:1}]},{releases:[{...treaty,deal:2}]}])
    assert.equal((await run(invalid,[action])).calls.some(([k])=>k==='release_vassal'),false);
  for (const bad of [{deal:3},{subject:0},{deal:-1,subject:0},{deal:1,subject:'0'}])
    assert.throws(()=>parseGameCall('release_vassal',JSON.stringify(bad)));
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
    assert.deepEqual(decisions,['ultra','ultra']);
    assert.deepEqual(calls,[['brief',{}],['offer',args],['ready',{}]]);
    assert.equal((await run(state,[])).calls.length,2);
  }
});
test('a withdrawn revolt cancels the dependent attack and leaves prior orders alone',async()=>{
  const build={name:'build',args:{name:'Rome',item:'UNIT_INFANTRY'}};
  const attack={name:'move',args:{id:7,x:4,y:9,attack:true}};
  const status={subject:locked};
  const withdrawn=await run(status,[build,revolt,attack],{reissue:[]});
  assert.deepEqual(withdrawn.reviews,[['brief','build']]);
  assert.deepEqual(withdrawn.calls.map(([name])=>name),['brief','build','ready']);
  const approved=await run(status,[build,revolt,attack]);
  assert.deepEqual(approved.reviews,[['brief','build']]);
  assert.deepEqual(approved.calls.map(([name])=>name),['brief','build','revolt','move','ready']);
});
test('an unreviewed demand is dropped when time, rounds or the review call run out',async()=>{
  const offer={name:'offer',args:{player:'0',give:['surrender'],get:[]}};
  const follow={name:'say',args:{to:'0',text:'We have agreed.'}};
  for (const options of [{maxRounds:1},{deadline:Date.now()+4000}]) {
    const result=await run({},[offer,follow],options);
    assert.deepEqual(result.calls.map(([name])=>name),['brief','ready']);
    assert.deepEqual(result.decisions,['low']);
  }
  const timeout=await run({},[offer,follow],{timeout:true});
  assert.deepEqual(timeout.decisions,['low','ultra']);
  assert.deepEqual(timeout.reviews,[['brief']]);
  assert.deepEqual(timeout.calls.map(([name])=>name),['brief','ping','notice','ready']);
});
test('routine trades and previews require no extra model calls even during a crisis',async()=>{
  const orders=[
    {name:'war',args:{player:'0',check:true}},
    {name:'offer',args:{player:'0',give:['gold:10'],get:['map']}},
    {name:'cancel',args:{what:'123'}},
  ];
  const result=await run({crisis:true},orders);
  assert.deepEqual(result.decisions,['ultra']);
  assert.deepEqual(result.reviews,[]);
  assert.deepEqual(result.calls.map(([name])=>name),['brief','war','offer','cancel','ready']);
});
test('the same proposal may be declined immediately or accepted only after review',async()=>{
  const proposals=['#7 (turn 202): Augustus offers a deal: you get 100 gold; they get the city of Kyoto'];
  const yes={name:'answer',args:{id:7,answer:'yes'}};
  const no={name:'answer',args:{id:7,answer:'no'}};
  const accepted=await run({},[yes],{proposals});
  const declined=await run({},[no],{proposals});
  const revised=await run({},[yes],{proposals,reissue:[no]});
  assert.equal(accepted.reviews.length,1);
  assert.deepEqual(accepted.calls,[['brief',{}],['answer',yes.args],['ready',{}]]);
  assert.deepEqual(declined.reviews,[]);
  assert.deepEqual(revised.reviews,[['brief']]);
  assert.deepEqual(revised.calls,declined.calls);
});
test('seat history retains secession facts but removes rewound orders',()=>{
  const events=['submission','revolt','independence'].map((kind,i)=>({kind,turn:i+20,subject:2,master:0,treaty:'surrender'}));
  const history=()=>summarizeEvents(events.map(e=>JSON.stringify(e)).join('\n'),23).recent;
  assert.deepEqual(history().map(([,s])=>s.split(' ')[0]),['submission','revolt','independence']);
  events.push({kind:'rewind',to_turn:21});
  assert.deepEqual(history(),[[20,'submission subject 2 master 0 surrender']]);
});

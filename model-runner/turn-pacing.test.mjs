import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn } from './civai-runner.mjs';
import { createTurnPacer, inspection, turnBudget, turnOrder } from './turn-pacing.mjs';
import { parseGameCall } from './game-tools.mjs';

const seat = {player:2,model:'gpt-test'};
const state = {
  me:2, turn:320, world_revision:'branch-one', briefing:{},
  my_units:Array.from({length:75}, (_,id)=>({id})),
};
const active = {turn:320,world_revision:'branch-one',selection_ready:true,engine_ready:true,
  game_ready:true,pending_players:[2],seats:[{player:2,controlled:true,active:true,ready:false}]};
function response(...orders) {
  return {output:orders.map(([name,args={}],i)=>({type:'function_call',name,call_id:'item'+i,
    arguments:JSON.stringify(args)}))};
}
function setup({ping=active, data=state, clock, pacer}={}) {
  const sent=[], calls=[], results=[];
  const exchange=async(command,args,player,turn,revision)=>{
    sent.push(command);
    if (command==='ping') return ping;
    assert.deepEqual([player,turn,revision],[2,320,'branch-one']);
    if(command==='brief') return data;
    return {};
  };
  const run=fn=>playTurn(seat,320,exchange,async(model,input,opts)=>{
    calls.push(opts);
    return fn(calls.length,opts,input);
  },()=>{},8,new Map(),'branch-one',undefined,{outcome:(...args)=>results.push(args),disposition(){}},clock,pacer);
  return {run,sent,calls,results};
}
const produce = ['build',{name:'Harbor',item:'UNIT_INFANTRY'}];
const lookup = ['build',{name:'Harbor',item:null}];
const ready = ['ready'];
const timeout = ()=>{ throw Error('GPT game decision timed out.'); };

test('the three workload tiers and political emergencies are bounded',()=>{
  assert.deepEqual(turnBudget({},'low'),{total:60000,opening:40000,followUp:30000});
  assert.deepEqual(turnBudget({my_units:Array(20)},'medium'),{total:90000,opening:50000,followUp:38000});
  const large={total:120000,opening:60000,followUp:45000};
  assert.deepEqual(turnBudget(state,'low'),large);
  assert.deepEqual(turnBudget({my_units:Array(28)},'ultra'),large);
  assert.deepEqual(turnBudget({campaign:{sovereignty:{crisis:true}}},'medium'),large);
  assert.deepEqual(turnBudget({my_units:Array(42),my_empire:{cities:Array(3)}},'low'),large);
});

test('game tool queries cannot be mistaken for executed orders',()=>{
  for (const [name,args] of [lookup,['actions',{id:12}],['budget',{}],['war',{player:'3',check:true}],
    ['build',{...produce[1],check:true}],['civics',{}],['research',{}]])
    assert.equal(inspection(name,parseGameCall(name,JSON.stringify(args))),true,name);
  for (const [name,args] of [produce,['war',{player:'3'}],['move',{id:1,x:0,y:0}],['espionage',{leader:'A',weight:0}],
    ['revolt',{master:0,deal:1}],['research',{tech:'TECH_MINING'}],['budget',{set:['gold','20']}]])
    assert.equal(inspection(name,parseGameCall(name,JSON.stringify(args))),false,name);
  assert.equal(inspection('unknown',{}),false);
});

test('a large seat can take 50 seconds to plan and 34 to follow up, then act once',async t=>{
  t.mock.timers.enable({apis:['Date'],now:1000000});
  const g=setup();
  await g.run((n,opts)=>{
    assert.equal(opts.deadline-Date.now(),n===1?60000:45000);
    t.mock.timers.tick(n===1?50000:34000);
    return n===1?response(lookup):response(produce,ready);
  });
  assert.deepEqual(g.sent,['brief','build','build','ready']);
  assert.deepEqual(g.results,[[1,false,false]]);
});

test('a query-only response can be rescued, and the retry shares the remaining budget',async t=>{
  t.mock.timers.enable({apis:['Date'],now:100000});
  const clock={started:Date.now()}, g=setup({clock});
  await g.run((n,opts,input)=>{
    if(n===1){ t.mock.timers.tick(41000); return response(lookup); }
    if(n===2){ t.mock.timers.tick(45000); return timeout(); }
    assert.equal(n,3);
    assert.equal(opts.deadline-Date.now(),34000);
    assert.equal(opts.reasoningEffort,'low');
    assert.equal(input.at(-1).type,'function_call_output');
    return response(produce,ready);
  });
  assert.deepEqual(g.sent,['brief','build','build','ready']);
  assert.deepEqual(g.results,[[1,false,true]]);
  t.mock.timers.tick(35000);
  await g.run(()=>assert.fail('expired budget restarted'));
  assert.equal(clock.expires,220000);
  assert.deepEqual(g.sent.slice(-4),['brief','ping','notice','ready']);
});

test('no repeated write, no repeated retry and no early release of a defeated player',async()=>{
  const a=setup();
  await a.run(n=>n===1?response(produce,lookup):timeout());
  assert.deepEqual(a.results,[[1,true,false]]);
  assert.equal(a.calls.length,2);
  const b=setup();
  await b.run(n=>n===1?response(lookup):timeout());
  assert.deepEqual(b.results,[[0,true,true]]);
  assert.equal(b.calls.length,3);
  const c=setup({ping:{...active,human_eliminated:true}});
  await assert.rejects(c.run(timeout),/Stale turn/);
  assert.deepEqual(c.sent,['brief','ping']);
});

test('admission reacts to sustained delays and recovers without penalizing short remainders',()=>{
  const control=createTurnPacer(12);
  const sample=(n,ms,failed=false,allowance=45000)=>{
    for(let i=0;i<n;i++) control.observe(ms,failed,allowance);
  };
  assert.equal(control.limit,6);
  sample(10,3000,true,3000);
  assert.equal(control.limit,6);
  sample(2,45000,true);
  sample(6,8000);
  assert.equal(control.limit,5);
  sample(24,25000);
  assert.equal(control.limit,3);
  sample(56,9000);
  assert.equal(control.limit,9);
  assert.equal(createTurnPacer(2).limit,2);
  const seats=[1,2,3,4,5,6,7,8,9];
  assert.deepEqual(new Set(seats.map(turn=>turnOrder(seats,turn)[0])),new Set(seats));
  assert.equal(seats[0],1);
});

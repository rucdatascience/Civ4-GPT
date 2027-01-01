import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn, turnEffort } from './civai-runner.mjs';
import { decodeCodexActions } from './codex-provider.mjs';
import { parseGameCall } from './game-tools.mjs';
import { reviewQuestions } from './stakes.mjs';
import { turnPriorities } from './turn-priority.mjs';
import { summarizeEvents } from './campaign-memory.mjs';

const treaty = {deal:8200, subject:0, kind:'surrender'};
const items = [
  {kind:'city',id:12,name:'Harbor',pop:8,x:6,y:9},
  {kind:'resource',id:0,name:'Iron'}, {kind:'gold',id:80,name:'80 gold'}, {kind:'tech',id:5,name:'Mining'},
];
const master = {releases:[{...treaty, demand_items:items}]};
const subject = {kind:'surrender', deal:8200, other:0, can_leave:false, armed_revolt:true};
const demand = {master:0, subject:2, deal:8200, token:'t9042', turn:79, item:items[0]};
const pending = {subject, tribute_ultimatum:demand};
const ready = {name:'ready',args:{}};
const build = {name:'build',args:{name:'Capital',item:'UNIT_TANK'}};
const comply = {name:'answer_tribute',args:{token:demand.token,choice:'comply'}};
const rebel = {name:'answer_tribute',args:{token:demand.token,choice:'revolt'}};
const lastCity = {...items[0],capital:true,last_city:true};
const lastDemand = {subject,tribute_ultimatum:{...demand,item:lastCity}};
const capitulate = {...comply,args:{...comply.args,confirm_elimination:true}};
const request = ({kind,id})=>({name:'demand_tribute',args:{deal:8200,subject:0,kind,id}});
const cities = [items[0],{kind:'city',id:0,name:'Valley',pop:6,x:13,y:11}];
const multiMaster = {releases:[{...treaty,demand_items:[...items,cities[1]]}]};
const cityOrder = {name:'demand_tribute',args:{deal:8200,subject:0,kind:'city',ids:[12,0]}};
const cityDemand = {...demand,item:{kind:'city',cities,name:'Harbor, Valley',last_city:false}};
const multiSubject = {subject,tribute_ultimatum:cityDemand};

async function run(sovereignty, plans, {late, refresh, maxRounds=plans.length, routes}={}) {
  const calls=[], efforts=[], prompts=[];
  const exchange = async (cmd,args,player,turn,world)=>{
    assert.deepEqual([player,turn,world],[2,80,'r']);
    calls.push([cmd,args]);
    if (cmd === 'brief') return {me:2,turn:80,world_revision:'r',inbox_revision:prompts.length,
      briefing:{},campaign:{sovereignty:prompts.length ? refresh : sovereignty}};
    if (cmd === 'inbox') return {revision:args.since,events:[]};
    if (cmd === 'answer_tribute' && args.confirm_elimination===true)
      return {choice:'comply',war:false,eliminated:true};
    if (cmd === 'ready' && args._inbox_revision===0 && late)
      return {deferred:'New diplomacy',inbox:{revision:1,events:[late]}};
    return {};
  };
  await playTurn({player:2,model:'gpt-test'},80,exchange,async(model,input,opts)=>{
    const plan=plans[prompts.length];
    prompts.push(JSON.stringify(input));
    efforts.push(opts.reasoningEffort);
    assert.ok(plan,'Unexpected extra model call');
    return decodeCodexActions(JSON.stringify({actions:[...plan,ready]}));
  },()=>{},maxRounds,routes,'r');
  assert.equal(prompts.length,plans.length);
  return {calls,efforts,prompts,orders:calls.filter(([name])=>!['brief','ready','inbox'].includes(name))};
}

test('each listed item needs an explicit reviewed demand, with the nested item id intact',async()=>{
  assert.equal(turnEffort({campaign:{sovereignty:master}}),'low');
  assert.match(turnPriorities({campaign:{sovereignty:master}}),/demand_tribute/);
  assert.doesNotMatch(turnPriorities({briefing:{}}),/tribute/);
  for (const item of items) {
    const order=request(item);
    const {efforts,prompts,orders}=await run(master,[[order],[order,order]]);
    assert.deepEqual(efforts,['low','ultra']);
    assert.ok(prompts[1].includes(reviewQuestions));
    assert.deepEqual(orders,[['demand_tribute',{...order.args,_inbox_revision:0}]]);
  }
});

test('a city bundle goes through one review and one order, never a second demand',async()=>{
  const order = {...cityOrder,args:{...cityOrder.args,id:null}};
  assert.doesNotMatch(turnPriorities({campaign:{sovereignty:master}}),/multiple cities/);
  const {orders,prompts,efforts} = await run(multiMaster,[[order],[order,request(items[0]),order]]);
  assert.match(prompts[0],/multiple cities/);
  assert.ok(prompts[1].includes(reviewQuestions));
  assert.deepEqual(efforts,['low','ultra']);
  assert.deepEqual(orders,[['demand_tribute',{...cityOrder.args,_inbox_revision:0}]]);
  assert.deepEqual((await run(multiMaster,[[order]])).orders,[]);
  const single=request(cities[1]);
  assert.deepEqual(parseGameCall(single.name,JSON.stringify({...single.args,ids:null})),single.args);
});

test('city bundles reject ambiguous, duplicate, missing, unsafe or cross-treaty IDs',async()=>{
  for (const patch of [{id:12},{ids:null},{ids:[]},{ids:[12]},{ids:[12,12]},
    {ids:[12,'0']},{ids:[12,-1]},{ids:[12,2**31]},{kind:'resource'},{kind:'tech'},{kind:'gold'}])
    assert.throws(()=>parseGameCall(cityOrder.name,JSON.stringify({...cityOrder.args,...patch})));
  const split={releases:[...master.releases,{...treaty,subject:5,deal:9,demand_items:[cities[1]]}]};
  for (const politics of [master,split,
    ...[{last_city:true},{capital:true}].map(p=>({releases:[
      {...treaty,demand_items:[cities[0],{...cities[1],...p}]}
    ]}))])
    assert.deepEqual((await run(politics,[[cityOrder]])).orders,[]);
});

test('the subject considers every city and settles the whole ultimatum with one token',async()=>{
  for (const order of [comply,rebel]) {
    const {orders,prompts,efforts}=await run(multiSubject,[[order],[order,order]]);
    assert.match(prompts[0],/cedes all 2 cities together/);
    assert.match(prompts[0],/Harbor.*Valley/);
    assert.ok(prompts[1].includes(reviewQuestions));
    assert.deepEqual(efforts,['ultra','ultra']);
    assert.deepEqual(orders,[['answer_tribute',{...order.args,_inbox_revision:0}]]);
  }
  assert.deepEqual((await run(multiSubject,[[capitulate]])).orders,[]);
  const late={...cityDemand,kind:'tribute_demand',token:'old'};
  const refreshed=await run({subject},[[],[rebel],[rebel]],{late,refresh:multiSubject});
  assert.match(refreshed.prompts[1],/cedes all 2 cities together/);
  assert.deepEqual(refreshed.orders,[['answer_tribute',{...rebel.args,_inbox_revision:1}]]);
  const event={...cityDemand,kind:'tribute_complied'};
  assert.deepEqual(summarizeEvents(JSON.stringify(event),80).recent,
    [[79,'tribute_complied subject 2 master 0 2 cities Harbor,Valley']]);
});

test('a demand cannot mix treaty menus, target an ordinary vassal, or stack on a pending one',async()=>{
  const order=request(items[0]);
  for (const patch of [{kind:'vassal'},{deal:123},{subject:7},{demand_pending:demand},
    {demand_items:[{kind:'gold',id:12}]},{demand_items:[{kind:'city',id:13}]}]) {
    const status={releases:[{...master.releases[0],...patch}]};
    assert.deepEqual((await run(status,[[order]])).orders,[]);
  }
  for (const args of [{...order.args,id:'12'},{...order.args,kind:'player'},{...order.args,force:true}])
    assert.throws(()=>parseGameCall(order.name,JSON.stringify(args)));
  for (const args of [{token:'bad!',choice:'comply'}, {token:'t9042',choice:'ignore'}, {choice:'revolt'}])
    assert.throws(()=>parseGameCall('answer_tribute',JSON.stringify(args)));
});

test('tribute preempts routine orders and scouting even on a low-effort turn, both choices need review',async()=>{
  const saved=process.env.CIVAI_REASONING_EFFORT;
  try {
    process.env.CIVAI_REASONING_EFFORT='low';
    for (const order of [comply,rebel]) {
      const routes=new Map([[2,{}]]);
      const {orders,efforts,prompts}=await run(pending,[[build,comply],[order,build,order]],{routes});
      assert.equal(routes.size,0);
      assert.deepEqual(efforts,['ultra','ultra']);
      assert.match(prompts[0],/answer_tribute/);
      assert.ok(prompts[1].includes(reviewQuestions));
      assert.deepEqual(orders,[['answer_tribute',{...order.args,_inbox_revision:0}],['build',build.args]]);
    }
  } finally {
    if (saved===undefined) delete process.env.CIVAI_REASONING_EFFORT;
    else process.env.CIVAI_REASONING_EFFORT=saved;
  }
});

test('silence, exhausted review budget and a stale choice never become consent or war',async()=>{
  const ordinaryRevolt={name:'revolt',args:{deal:8200,master:0}};
  const wrongToken={name:'answer_tribute',args:{token:'other',choice:'revolt'}};
  for (const plans of [[[],[]], [[ordinaryRevolt]], [[comply,build]], [[wrongToken]], [[rebel],[build]]]) {
    const {orders,calls}=await run(pending,plans);
    assert.deepEqual(orders,[]);
    assert.equal(calls.at(-1)[0],'ready');
  }
  for (const patch of [{subject:1},{master:1},{deal:123}])
    assert.deepEqual((await run({subject,tribute_ultimatum:{...demand,...patch}},[[comply],[comply]])).orders,[]);
  const {orders}=await run({subject},[[comply]]);
  assert.deepEqual(orders,[]);
});

test('a late ultimatum refreshes the seat before deciding and uses the new inbox revision',async()=>{
  const late={...demand,kind:'tribute_demand',token:'obsolete'};
  const {calls,prompts,orders,efforts}=await run({subject},[[],[rebel],[rebel]],{late,refresh:pending});
  assert.equal(calls.filter(([name])=>name==='brief').length,2);
  assert.match(prompts[1],/answer_tribute/);
  assert.ok(prompts[1].includes(demand.token));
  assert.ok(prompts[2].includes(reviewQuestions));
  assert.deepEqual(efforts,['ultra','ultra','ultra']);
  assert.deepEqual(orders,[['answer_tribute',{...rebel.args,_inbox_revision:1}]]);
  const stale=await run({subject},[[],[rebel]],{late,refresh:{subject}});
  assert.deepEqual(stale.orders,[]);
});

test('seat history records tribute outcomes without retaining usable order tokens',()=>{
  const events=['tribute_demand','tribute_complied','tribute_revolt','tribute_void'].map((kind,i)=>({...demand,kind,turn:i+10}));
  const history=()=>summarizeEvents(events.map(e=>JSON.stringify(e)).join('\n'),15).recent;
  assert.deepEqual(history().map(([,text])=>text),events.map(e=>e.kind+' subject 2 master 0 city Harbor'));
  events.push({kind:'rewind',to_turn:11});
  assert.equal(history().length,1);
});

test('both sides understand last-city stakes, with no terminal prompt for ordinary tribute',()=>{
  const policy = sovereignty=>turnPriorities({campaign:{sovereignty}});
  assert.match(policy({releases:[{...treaty,demand_items:[lastCity]}]}),/eliminates that subject.*resistance/);
  assert.match(policy(lastDemand),/LAST CITY.*prefer revolt.*defenders.*terrain.*finances.*allies.*civilian lives.*confirm_elimination=true/);
  assert.doesNotMatch(policy(lastDemand),/retain protection/);
  assert.doesNotMatch(policy(pending)+policy(master),/last_city|LAST CITY|eliminat/);
});

test('last-city compliance needs twice-confirmed consent for one token, then stops all dispatch',async()=>{
  const {calls,orders,efforts,prompts}=await run(lastDemand,[[capitulate],[capitulate,build,rebel]],{maxRounds:8});
  assert.deepEqual(efforts,['ultra','ultra']);
  assert.ok(prompts[1].includes(reviewQuestions));
  assert.match(prompts[1],/permanent elimination/);
  assert.deepEqual(orders,[['answer_tribute',{...capitulate.args,_inbox_revision:0}]]);
  assert.deepEqual(calls.map(([cmd])=>cmd),['brief','inbox','answer_tribute']);
  const revised=await run(lastDemand,[[capitulate],[rebel,build]]);
  assert.deepEqual(revised.orders,[['answer_tribute',{...rebel.args,_inbox_revision:0}],['build',build.args]]);
  assert.equal(revised.calls.at(-1)[0],'ready');
});

test('silence, guesses, unrelated reviews and stale tokens cannot authorize extinction',async()=>{
  const stale={...capitulate,args:{...capitulate.args,token:'other'}};
  const no={...comply,args:{...comply.args,confirm_elimination:false}};
  for (const plans of [[[capitulate]], [[comply],[capitulate]], [[capitulate],[comply]], [[capitulate],[no]],
    [[rebel],[capitulate]], [[capitulate],[stale]], [[capitulate],[]]]) {
    const {orders,calls}=await run(lastDemand,plans);
    assert.deepEqual(orders,[]);
    assert.equal(calls.at(-1)[0],'ready');
  }
  assert.deepEqual((await run(pending,[[capitulate],[capitulate]])).orders,[]);
  assert.throws(()=>parseGameCall('answer_tribute',JSON.stringify({...comply.args,confirm_elimination:'true'})));
  for (const value of [null,false])
    assert.deepEqual(parseGameCall('answer_tribute',JSON.stringify({...comply.args,confirm_elimination:value})),comply.args);
});

test('a demand received during planning also explains last-city risk and requires ultra review',async()=>{
  const late={...demand,kind:'tribute_demand'};
  const result=await run({subject},[[],[capitulate],[capitulate,build]],{late,refresh:lastDemand});
  assert.match(result.prompts[1],/LAST CITY/);
  assert.deepEqual(result.efforts,['ultra','ultra','ultra']);
  assert.equal(result.calls.at(-1)[0],'answer_tribute');
});

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { playTurn } from './civai-runner.mjs';
import { actionSchema, decodeCodexActions } from './codex-provider.mjs';
import { gameTools, parseGameCall } from './game-tools.mjs';
import { inspection } from './turn-pacing.mjs';
import { turnPriorities } from './turn-priority.mjs';
import { actionRisk, negotiationRisk, reviewQuestions } from './stakes.mjs';
import { negotiate } from './diplomacy.mjs';

const panel = {
  tech:true, radius:3, costs:{satellite:180,asat:100}, satellites:1,asat:1,
  cities:['First','West','Capital'].map((name,id)=>({id,name,rate:8,active:null,satellite:0,asat:0})),
  own:[{owner:2,id:14,x:10,y:8},{owner:2,id:15,x:2,y:6}],
  targets:[{owner:0,id:7,x:10,y:10,war:true},{owner:1,id:12,x:15,y:1,war:false}],
};
const orbit = args => ({ name:'orbit',args });
const launch = orbit({op:'launch',x:0,y:2});
const strike = orbit({op:'strike',id:7});
const deorbit = orbit({op:'deorbit',id:14});
const produce = orbit({op:'build',kind:'satellite',city:0});
const say = {name:'say',args:{to:'0',text:'Satellite #14 removed.'}};
const ready = {name:'ready',args:{}};

async function simulate(plans, {pilot=false, view=panel, answer=()=>({ok:true}), rounds=plans.length}={}) {
  const prompts=[],calls=[],efforts=[];
  const status={turn:314,me:2,world_revision:'game',inbox_revision:8,briefing:{},orbit:view,
    players:[{id:0,met:true,name:'China'}],campaign:pilot?{commander:{orders:'Observe the port.'}}:{}};
  const before=structuredClone(status);
  const exchange=async (cmd,args,player,turn,world)=>{
    assert.deepEqual([player,turn,world],[2,314,'game']);
    if (cmd==='brief') return status;
    if (cmd==='inbox') return {revision:8,events:[]};
    if (cmd==='ready') return {};
    calls.push([cmd,args]);
    return answer(cmd,args);
  };
  const provider=async (model,input,options)=>{
    const orders=plans[prompts.length];
    assert.ok(orders,'No extra model calls');
    prompts.push(structuredClone(input));
    efforts.push(options.reasoningEffort);
    return decodeCodexActions(JSON.stringify({actions:orders}));
  };
  await playTurn({player:2,model:'gpt-test',delegated:pilot,control_revision:'game'},
    314,exchange,provider,()=>{},rounds,undefined,'game');
  assert.deepEqual(status,before);
  assert.equal(prompts.length,plans.length);
  return {prompts,calls,efforts};
}

test('both providers expose the same operation and reject mixed arguments',()=>{
  const schema=gameTools.find(t=>t.name==='orbit');
  assert.deepEqual(schema.parameters.required,Object.keys(schema.parameters.properties));
  assert.ok(actionSchema.properties.actions.items.anyOf.some(t=>t.properties.name.enum[0]==='orbit'));
  for (const {args} of [orbit({op:'status'}),produce,launch,strike,deorbit]) {
    const fields={city:null,x:null,y:null,id:null,kind:null,...args};
    assert.deepEqual(parseGameCall('orbit',JSON.stringify(fields)),args);
    assert.equal(inspection('orbit',args),args.op==='status');
    assert.equal(!!actionRisk('orbit',args),args.op==='deorbit');
  }
  for (const args of [{},{op:'unknown'},{op:'status',x:1},{op:'launch',x:0},{op:'launch',x:-1,y:4},
    {op:'strike',id:'7'},{op:'strike',id:4,force:true},{op:'build',kind:'missile',city:0},
    {op:'build',id:1,city:0},{op:'deorbit',id:14,owner:2}])
    assert.throws(()=>parseGameCall('orbit',JSON.stringify(args)));
});

test('opponents and pilot can spend stock and build in a single model batch',async()=>{
  for (const pilot of [false,true]) {
    const {calls,prompts}=await simulate([[produce,launch,strike,ready]],{pilot,rounds:5});
    assert.deepEqual(calls,[['orbit',produce.args],['orbit',launch.args],['orbit',{...strike.args,_inbox_revision:8}]]);
    const prompt=prompts[0][0].content;
    assert.equal(prompt.includes('Observe the port.'),pilot);
    assert.match(prompt,/orbit launch/);
    assert.match(prompt,/orbit strike/);
    assert.match(prompt,/demand removal/);
    const view=JSON.parse(prompt.split('\n').at(-1));
    assert.deepEqual(view.orbit.cities[0],[0,'First',8,null,0,0]);
    assert.deepEqual(view.orbit.city_columns,['id','name','rate','active','satellite','asat']);
  }
  assert.doesNotMatch(turnPriorities({briefing:{}}),/orbit/);
});

test('stale stock, neutral targets, off-seat satellites and invalid cities cannot be spent',async()=>{
  const unknown=orbit({op:'strike',id:12});
  const {calls}=await simulate([[unknown,orbit({op:'deorbit',id:7}),orbit({op:'build',kind:'asat',city:6}),
    launch,launch,strike,strike,ready]]);
  assert.deepEqual(calls,[['orbit',launch.args],['orbit',{...strike.args,_inbox_revision:8}]]);
  assert.deepEqual((await simulate([[produce,ready]],{view:{...panel,tech:false}})).calls,[]);
});

test('ordinary builds cannot replace orbital production or queued work',async()=>{
  const replace={name:'build',args:{name:'FIRST',item:'UNIT_TANK'}};
  const append={name:'build',args:{...replace.args,queue:true}};
  const {calls}=await simulate([[produce,produce,replace,append,ready]]);
  assert.deepEqual(calls,[['orbit',produce.args],['build',append.args]]);
});

test('an explicit status lookup refreshes the available IDs before spending an interceptor',async()=>{
  const status=orbit({op:'status'});
  const {calls}=await simulate([[status],[strike,ready]],{
    view:{...panel,targets:[]},answer:(_,args)=>args.op==='status' ? panel : {ok:true},
  });
  assert.deepEqual(calls,[['orbit',status.args],['orbit',{...strike.args,_inbox_revision:8}]]);
});

test('an inbox revision change holds the withdrawal and the entire diplomatic tail',async()=>{
  const {calls,efforts,prompts}=await simulate([[deorbit,say,ready],[deorbit,say,ready],[ready]],{
    answer:()=>({deferred:'Check diplomacy',inbox:{revision:9,events:[{kind:'chat',text:'Cancel the demand'}]}}),
  });
  assert.deepEqual(calls,[['orbit',{...deorbit.args,_inbox_revision:8}]]);
  assert.deepEqual(efforts.slice(1),['ultra','ultra']);
  assert.ok(JSON.stringify(prompts[2]).includes('Cancel the demand'));
});

test('deorbit requires reissuing the same owned ID under review before reporting success',async()=>{
  const {calls,efforts,prompts}=await simulate([[deorbit,say,ready],[deorbit,say,ready]]);
  assert.equal(efforts[1],'ultra');
  assert.ok(JSON.stringify(prompts[1]).includes(reviewQuestions));
  assert.deepEqual(calls,[['orbit',{...deorbit.args,_inbox_revision:8}],['say',say.args]]);
  assert.deepEqual((await simulate([[deorbit,say,ready]])).calls,[]);
  assert.deepEqual((await simulate([[deorbit,ready],[orbit({op:'deorbit',id:15}),say,ready]])).calls,[]);
  for (const answer of [()=>({ok:false}),()=>{throw Error('Satellite no longer exists.');}]) {
    const failed=await simulate([[say,deorbit,ready],[deorbit,say,ready]],{answer});
    assert.deepEqual(failed.calls,[['orbit',{...deorbit.args,_inbox_revision:8}]]);
  }
});

test('live diplomatic talks can negotiate but never execute a withdrawal',async()=>{
  assert.equal(negotiationRisk({message:'Do you have satellites?'}),'');
  for (const message of ['Remove satellite #14 or face sanctions.', '立即撤掉你在我首都的卫星！']) {
    let prompt,effort;
    const calls=[];
    const exchange=async cmd=>{
      calls.push(cmd);
      if (cmd==='live_read') return {me:2,turn:314,id:3,world_revision:'game',mode:'chat',message,
        orbit:{own:[{id:14,owner:2,x:6,y:18}],counterparty:[],radius:3}};
      return {delivered:true};
    };
    const provider=async(model,input,opts)=>{
      prompt=input[0].content;
      effort=opts.reasoningEffort;
      return {negotiation:{decision:'reply',text:'Let us discuss terms.',gpt_gives:[],human_gives:[]}};
    };
    await negotiate({player:2},3,{turn:314,world_revision:'game'},exchange,provider,()=>{});
    assert.deepEqual(calls,['live_read','live_reply']);
    assert.equal(effort,'ultra');
    assert.match(prompt,/chat cannot deorbit/);
    assert.ok(prompt.includes('"id":14,"owner":2,"x":6,"y":18'));
    assert.ok(prompt.includes(reviewQuestions));
  }
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn } from './civai-runner.mjs';
import { negotiate } from './diplomacy.mjs';
import { reviewQuestions } from './stakes.mjs';

const ready = ['ready'];
const war = ['war',{player:'Ragnar'}];
const attack = ['move',{id:3,x:16,y:15,attack:true}];
const protest = ['say',{to:'Yahuis (China)',text:'We agreed to fight Ragnar together.'}];
const truce = {revision:2,events:[
  {kind:'message_from_leader',from:'Ragnar (Vikings)',text:'I am evacuating Cumae.'},
  {kind:'message_from_leader',from:'Ragnar (Vikings)',text:'Take the city and sign peace.'},
]};

async function run(plan, onCommand, patch={}) {
  const calls=[], prompts=[], outcomes=[], efforts=[], dispatch=[];
  const seat={player:1,model:'test'};
  const data={me:1,turn:301,world_revision:'r',briefing:{},inbox_revision:0,
    players:[{id:0,human:true,met:true,name:'Yahuis',civ:'China'},{id:3,met:true,name:'Ragnar',civ:'Vikings'}],...patch};
  const exchange = async (name,args,player,turn,revision)=>{
    assert.deepEqual([player,turn,revision],[1,301,'r']);
    calls.push([name,args]);
    dispatch.push([name,prompts.length]);
    if (name==='brief') return data;
    return onCommand?.(name,args) ?? (name==='inbox'?{revision:args.since,events:[]}:{});
  };
  const decide = async (model,input,{reasoningEffort})=>{
    const index=prompts.length;
    efforts.push(reasoningEffort);
    prompts.push(JSON.stringify(input));
    return {output:plan[index].map(([name,args={}],i)=>({
      type:'function_call',call_id:'call-'+index+'-'+i,name,arguments:JSON.stringify(args)
    }))};
  };
  await playTurn(seat,301,exchange,decide,()=>{},8,undefined,'r',undefined,{
    disposition(){},outcome(...args){outcomes.push(args)}
  });
  assert.equal(prompts.length,plan.length);
  return {calls,prompts,outcomes,efforts,dispatch};
}

test('private name (civilization) and the human prompt alias resolve to slot zero exactly once',async()=>{
  for (const to of ['Yahuis (China)','  human  PLAYER (CHINA) ','China','0']) {
    const {calls}=await run([[['say',{...protest[1],to}],ready]]);
    assert.deepEqual(calls.map(c=>c[0]),['brief','say','ready']);
    assert.equal(calls[1][1].to,'0');
  }
});

test('ambiguous, partial, empty and mismatched contacts cannot become public chat',async()=>{
  for (const to of ['Yahuis','Yahuis (Rome)','Yah','']) {
    const {calls,prompts}=await run([[['say',{...protest[1],to}],ready],[ready]],undefined,
      {players:[{id:0,name:'Yahuis',civ:'China'},{id:2,name:'Yahuis',civ:'Greece'}]});
    assert.ok(!calls.some(c=>c[0]==='say'));
    assert.match(prompts[1],/Undelivered/);
  }
});

test('late peace proposal reaches a follow-up after an inspection, without another model call',async()=>{
  const {calls,prompts}=await run([[['tile',{x:16,y:15}]],[ready]],name=>name==='inbox'?truce:undefined);
  assert.match(prompts[1],/evacuating Cumae/);
  assert.match(prompts[1],/sign peace/);
  assert.deepEqual(calls.at(-1),['ready',{_inbox_revision:2}]);
});

test('a preview stays cheap, a real declaration waits for one focused review with fresh peace terms',async()=>{
  const preview=['war',{player:'Ragnar',check:true}];
  const quiet=await run([[preview,ready]]);
  assert.deepEqual(quiet.efforts,['low']);
  assert.deepEqual(quiet.dispatch,[['brief',0],['war',1],['ready',1]]);
  const {dispatch,efforts,calls,prompts,outcomes}=await run([[war,attack,ready],[war,ready]],
    name=>name==='inbox'?truce:undefined);
  assert.deepEqual(dispatch,[['brief',0],['inbox',1],['war',2],['ready',2]]);
  assert.deepEqual(efforts,['low','ultra']);
  assert.ok(!prompts[0].includes(reviewQuestions));
  assert.ok(prompts[1].includes(reviewQuestions));
  assert.match(prompts[1],/evacuating Cumae/);
  assert.equal(calls[2][1]._inbox_revision,2);
  assert.deepEqual(outcomes,[[1,false,false]]);
});

const alliance = {revision:1,events:[
  {kind:'proposal',id:200,text:'Ragnar asks you to join their war on China.'}
]};
const accept = ['answer',{id:200,answer:'yes'}];
const inspect = ['tile',{x:16,y:15}];

test('a war proposal learned only from a lookup delta cannot bypass review on acceptance',async()=>{
  const {calls,dispatch,prompts,efforts}=await run([[inspect],[accept,ready],[accept,ready]],
    (name,args)=>name==='inbox' && args.since===0 ? alliance : undefined);
  assert.match(prompts[1],/join their war on China/);
  assert.ok(prompts[2].includes(reviewQuestions));
  assert.deepEqual(efforts,['low','low','ultra']);
  assert.deepEqual(dispatch.filter(([name])=>name==='answer'),[['answer',3]]);
  assert.equal(calls.find(([name])=>name==='answer')[1]._inbox_revision,1);
});

test('a proposal in a deferred ready receipt replaces the old description for that exact ID',async()=>{
  const {dispatch,prompts,efforts}=await run([[ready],[accept,ready],[ready]],
    (name,args)=>name==='ready' && args._inbox_revision===0 ? {deferred:'late',inbox:alliance} : undefined,
    {briefing:{proposals:{open:['#200 (turn 301): You receive 10 gold.']}}});
  assert.deepEqual(efforts,['ultra','low','ultra']);
  assert.ok(prompts[2].includes(reviewQuestions));
  assert.ok(!dispatch.some(([name])=>name==='answer'));
});

test('unrelated inbox proposals and speculative chat cannot turn a routine offer into a war commitment',async()=>{
  const delta={revision:2,events:[...alliance.events,
    {kind:'message_from_leader',id:20,text:'Join my war on Rome.'}]};
  const {efforts,dispatch}=await run([[inspect],[['answer',{id:20,answer:'yes'}],ready]],
    name=>name==='inbox' ? delta : undefined,
    {briefing:{proposals:{open:['#20 (turn 301): You receive 10 gold.']}}});
  assert.deepEqual(efforts,['ultra','low']);
  assert.deepEqual(dispatch.filter(([name])=>name==='answer'),[['answer',2]]);
});

test('late guarantee pauses revolt and dependent orders, preserving prior confirmed work',async()=>{
  const revolt=['revolt',{deal:655364,master:7}];
  const guarantee={revision:1,events:[{kind:'message_from_leader',text:'I guarantee peace with an independent Rome.'}]};
  const {calls,prompts,outcomes,efforts,dispatch}=await run([
    [['build',{name:'Rome',item:'UNIT_TANK'}],revolt,attack,ready],[revolt,attack,ready],[revolt,ready]],
    (name,args)=>name==='revolt' && args._inbox_revision===0?{deferred:'late',inbox:guarantee}:undefined,
    {campaign:{sovereignty:{subject:{deal:655364,other:7,armed_revolt:true}}}});
  assert.deepEqual(dispatch,[['brief',0],['build',1],['inbox',1],['revolt',2],['revolt',3],['ready',3]]);
  assert.deepEqual(efforts,['ultra','ultra','ultra']);
  assert.ok(prompts[1].includes(reviewQuestions));
  assert.doesNotMatch(prompts[1],/guarantee peace/);
  assert.equal(calls[4][1]._inbox_revision,1);
  assert.match(prompts[2],/guarantee peace/);
  assert.equal(prompts[2].split(reviewQuestions).length-1,2);
  assert.deepEqual(outcomes,[[2,false,false]]);
});

test('a mail storm cannot force a stale attack or keep a seat open indefinitely',async()=>{
  const {calls,outcomes,efforts,dispatch}=await run([[war,attack,ready],[war,attack,ready],[attack,ready]],
    name=>['war','move'].includes(name)?{deferred:'late',inbox:name==='war'?truce:{...truce,revision:4}}:undefined);
  assert.deepEqual(dispatch,[['brief',0],['inbox',1],['war',2],['move',3],['ready',3]]);
  assert.deepEqual(efforts,['low','ultra','ultra']);
  assert.equal(calls[2][1]._inbox_revision,0);
  assert.equal(calls[3][1]._inbox_revision,2);
  assert.deepEqual(outcomes,[[0,false,false]]);
});

test('occupying an evacuated city checks for new terms without a strategic review',async()=>{
  const {calls,outcomes,efforts}=await run([[['move',{...attack[1],attack:false}],ready],[ready]],
    name=>name==='move'?{deferred:'late',inbox:truce}:undefined);
  assert.equal(calls[1][1]._inbox_revision,0);
  assert.deepEqual(efforts,['low','low']);
  assert.deepEqual(outcomes,[[0,false,false]]);
});

test('releasing a subject waits for review and the master can withdraw on a late receipt',async()=>{
  const release=['release_vassal',{deal:17,subject:3}];
  const {calls,outcomes,efforts,dispatch,prompts}=await run([[release,ready],[release,ready],[ready]],
    name=>name==='release_vassal'?{deferred:'late',inbox:truce}:undefined,
    {campaign:{sovereignty:{releases:[{deal:17,subject:3}]}}});
  assert.deepEqual(dispatch,[['brief',0],['inbox',1],['release_vassal',2],['ready',3]]);
  assert.deepEqual(efforts,['low','ultra','ultra']);
  assert.equal(calls[2][1]._inbox_revision,0);
  assert.match(prompts[2],/sign peace/);
  assert.deepEqual(outcomes,[[0,false,false]]);
});

test('a last-second private message defers ready once, without redoing previous work',async()=>{
  const {calls,prompts}=await run([[protest,ready],[ready]],
    (name,args)=>name==='ready' && args._inbox_revision===0?{deferred:'late',inbox:truce}:undefined);
  assert.deepEqual(calls.map(c=>c[0]),['brief','say','ready','ready']);
  assert.match(prompts[1],/evacuating Cumae/);
});

test('a binding live proposal is re-evaluated against fresh terms only after an unsent receipt',async()=>{
  const state={turn:301,world_revision:'r'};
  const calls=[], prompts=[];
  let revision=0;
  const exchange = async (name,args)=>{
    calls.push(name);
    assert.equal(args.id,82);
    if (name==='live_read') return {
      ...state,id:82,me:1,mode:'offer',inbox_revision:revision,
      catalog:{original_available:true,requested_gpt_gives:['gold:40'],offered_human_gives:['tech:3']},
      recent_diplomacy:revision ? truce.events : []
    };
    if (!revision) {
      assert.equal(args._inbox_revision,0);
      revision=2;
      return {deferred:'late',inbox:truce};
    }
    assert.equal(args._inbox_revision,2);
    return {delivered:true};
  };
  const provider = async (model,input)=>{
    prompts.push(input[0].content);
    return {negotiation:{decision:'accept',gpt_gives:[],human_gives:[],text:'I accept.'}};
  };
  await negotiate({player:1,model:'test'},82,state,exchange,provider,()=>{});
  assert.deepEqual(calls,['live_read','live_reply','live_read','live_reply']);
  assert.doesNotMatch(prompts[0],/Cumae/);
  assert.match(prompts[1],/evacuating Cumae/);
});

test('a first contact made after the opening brief can receive one private message on the same turn',async()=>{
  const players=[{id:0,met:false},{id:1,met:true,name:'Scout'}];
  const contacts=[{id:0,met:true,human:true,name:'Alice',civ:'China'}];
  for (const to of ['0','Human player (China)','Alice (China)']) {
    const result=await run([[['say',{to,text:'Trade?'}],ready]],
      name=>name==='chat_contacts'?{contacts}:undefined,{players});
    assert.deepEqual(result.calls.map(c=>c[0]),['brief','chat_contacts','say','ready']);
    assert.deepEqual(result.calls[2][1],{to:'0',text:'Trade?'});
  }
});

test('a stale address is never broadcast when a live check cannot identify one known seat',async()=>{
  for (const contacts of [[],[{id:3,met:true,name:'Ragnar'},{id:4,met:true,name:'Ragnar'}]]) {
    const {calls}=await run([[['say',{to:'Ragnar',text:'Private terms.'}],ready],[ready]],
      name=>name==='chat_contacts'?{contacts}:undefined,{players:[{id:3,met:false}]});
    assert.equal(calls.filter(c=>c[0]==='undelivered').length,1);
    assert.ok(!calls.some(c=>c[0]==='say'));
  }
});

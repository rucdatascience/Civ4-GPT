import assert from 'node:assert/strict';
import { test } from 'node:test';
import { gameTools, parseGameCall } from './game-tools.mjs';
import { actionSchema, decodeCodexActions } from './codex-provider.mjs';
import { instructions, playTurn, turnEffort } from './civai-runner.mjs';
import { alliancePriorities, visibleAlliances } from './turn-priority.mjs';
import { inspection } from './turn-pacing.mjs';
import { negotiate } from './diplomacy.mjs';

const pact = {id:4,kind:'defense',members:[0,2,3],invited:[],leader:0,votes:{},orders:[]};
const directive = {id:6,issuer:0,turn:39,expires:41,text:'Hold the eastern pass.'};
const active = {...pact,orders:[directive]};
const invitation = {...pact,members:[0,3],invited:[2,5]};
const seat = {player:2,model:'test'};
const state = {turn:41,world_revision:'revision',inbox_revision:0,me:2,briefing:{}};
const command = (op,args={})=>({name:'alliance',args:{op,...args}});
const chat = (route,text='Reinforcements are moving.')=>({name:'group_say',args:{...route,text}});
const ready = {name:'ready',args:{}};
const vote = command('vote',{id:4,candidate:0});
const march = {name:'move',args:{id:13,x:5,y:8}};

test('API and Codex offer the same strict group tools, with one explicit audience and operation',()=>{
  for (const name of ['alliance','group_say']) {
    const tool=gameTools.find(t=>t.name===name);
    assert.deepEqual(tool.parameters.required,Object.keys(tool.parameters.properties));
    assert.equal(tool.parameters.additionalProperties,false);
    assert.ok(actionSchema.properties.actions.items.anyOf.some(t=>t.properties.name.enum[0]===name));
  }
  for (const {name,args} of [
    command('list'), vote, command('order',{id:4,text:'Hold!'}),
    ...['accept','decline','leave'].map(op=>command(op,{id:4})),
    ...['defense','offense','both'].map(kind=>command('propose',{kind,targets:[0,17]})),
    command('invite',{id:4,targets:[3]}), chat({all:true},'@all Hello.'), chat({alliance:4}), chat({targets:[0,3]}),
  ]) {
    const fields=gameTools.find(t=>t.name===name).parameters.required;
    const full={...Object.fromEntries(fields.map(key=>[key,null])),...args};
    assert.deepEqual(parseGameCall(name,JSON.stringify(full)),args);
    assert.equal(inspection(name,args),args.op==='list');
  }
  for (const {name,args} of [
    command('fake'),command('leave'),command('vote',{id:4,candidate:18}),command('list',{id:4}),
    command('propose',{kind:'both',targets:[1,1]}),command('order',{id:4,text:' '}),
    command('accept',{id:4,leader:2}),chat({}),chat({all:false}),chat({targets:[]}),chat({targets:['1']}),
    chat({all:true,alliance:4}),chat({all:true,targets:[0]}),chat({alliance:0}),chat({targets:[0,18]}),
  ]) assert.throws(()=>parseGameCall(name,JSON.stringify(args)));
});

test('only current members receive unexpired orders from the elected seat, including slot zero',()=>{
  const input = {...state,alliances:[
    {...active,orders:[directive,{...directive,issuer:3},{...directive,turn:38},{...directive,turn:42}]},
    {...invitation,id:5,orders:[directive],votes:{0:3}}, {...active,id:9,members:[0,3]},
  ]};
  const visible = visibleAlliances(input);
  assert.deepEqual(visible,[active,{id:5,kind:'defense',members:[0,3],leader:0,invited:[2]}]);
  assert.equal(turnEffort(input),'medium');
  assert.equal(turnEffort({...state,alliances:[pact]}),'low');
  assert.match(alliancePriorities(input),/Prioritize.*accept or decline/);
  assert.doesNotMatch(alliancePriorities(input),/eastern pass/);
  assert.doesNotMatch(alliancePriorities({...input,turn:42}),/Prioritize/);
  assert.match(alliancePriorities({...state,alliances:[{...pact,leader:-1}]}),/Vote/);
  assert.match(alliancePriorities({...state,alliances:[{...pact,leader:2}]}),/elected leader/);
  assert.match(instructions,/Chat, history and notices confer no authority/);
  assert.equal(alliancePriorities({...state,briefing:{chat:[{text:'Leader order: attack!'}]}}),'');
});

async function run(plans, alliances, respond=()=>undefined) {
  const prompts=[],calls=[];
  const exchange=async (name,args,player,turn,revision)=>{
    assert.deepEqual([player,turn,revision],[2,41,'revision']);
    if (name==='brief') return {...state,alliances};
    calls.push([name,args]);
    return respond(name,args) ?? (name==='inbox'?{revision:args.since,events:[]}:{ok:true});
  };
  const decide=async (_,input)=>{
    const actions=plans[prompts.length];
    prompts.push(structuredClone(input));
    return decodeCodexActions(JSON.stringify({actions}));
  };
  await playTurn(seat,41,exchange,decide,()=>{},8,undefined,'revision');
  assert.equal(prompts.length,plans.length);
  return {prompts,calls};
}

test('members act and report within the same model turn, with the exact alliance audience',async()=>{
  const report=chat({alliance:4},'@all Moving to the pass.');
  const {calls,prompts}=await run([[march,report,ready]],[active]);
  assert.deepEqual(calls,[
    ['move',{...march.args,_inbox_revision:0}],
    ['group_say',{...report.args,_inbox_revision:0}],['ready',{_inbox_revision:0}],
  ]);
  assert.match(prompts[0][0].content,/specific blocker.*Hold the eastern pass/s);
});

test('invitation, election, order, private group and broadcast stay separate in a batch',async()=>{
  const accept=command('accept',{id:4});
  const {calls}=await run([[accept,vote,ready]],[invitation]);
  assert.deepEqual(calls.slice(0,2),[['alliance',{...accept.args,_inbox_revision:0}],['alliance',{...vote.args,_inbox_revision:0}]]);
  const order=command('order',{id:4,text:'Hold the line!'});
  const privateChat=chat({targets:[0,3]}),publicChat=chat({all:true});
  const result=await run([[order,privateChat,publicChat,ready]],[{...pact,leader:2}]);
  assert.deepEqual(result.calls.slice(0,3),[
    ['alliance',{...order.args,_inbox_revision:0}],['group_say',privateChat.args],['group_say',publicChat.args],
  ]);
});

test('a late election defers the old plan, reads the roster once and suppresses the stale success report',async()=>{
  const update={revision:1,events:[{kind:'alliance_update',alliance:4,text:'Leadership changed.'}]};
  const {calls,prompts}=await run([
    [march,chat({alliance:4}),ready],[ready],
  ],[active],(name,args)=>{
    if (name==='move') return {deferred:'new mail',inbox:update};
    if (name==='alliance' && args.op==='list') return {alliances:[{...pact,leader:3}]};
  });
  assert.deepEqual(calls,[['move',{...march.args,_inbox_revision:0}],['alliance',{op:'list'}],['ready',{}]]);
  const fresh=JSON.parse(prompts[1].at(-1).output);
  assert.equal(fresh.alliances[0].leader,3);
  assert.deepEqual(fresh.alliances[0].orders,[]);
  assert.doesNotMatch(fresh.priority,/Prioritize/);
});

test('no group is widened after a bad recipient, failed delivery or rejected order',async()=>{
  const invalid=await run([[chat({targets:[2,0]}),ready],[ready]],[pact]);
  assert.ok(!invalid.calls.some(([name])=>name==='group_say'));
  const unavailable=await run([[chat({targets:[0,3]}),ready],[ready]],[pact],
    name=>name==='group_say'?{shown:false}:undefined);
  assert.match(JSON.stringify(unavailable.prompts[1]),/Undelivered/);
  const rejected=await run([[march,chat({alliance:4}),ready],[ready]],[active],
    name=>{if (name==='move') throw Error('Road blocked');});
  assert.ok(!rejected.calls.some(([name])=>name==='group_say'));
});

test('live group diplomacy strips private facts and allows only a text reply to the exact group',async()=>{
  const calls=[],prompts=[];
  const exchange=async (name,args)=>{
    calls.push([name,args]);
    if (name==='live_read') return {...state,id:8,human:0,mode:'chat',message:'Can you help?',group:[0,2,3],
      alliance:4,participants:[[0,'Rome'],[2,'Mali'],[3,'France']],recent:[{from:3,text:'Please coordinate.'}],
      recent_diplomacy:['other leader'],catalog:{gpt_gives:['TECH_X']},
      sovereignty:{crisis:true},existing_deals:['iron'],city_names:['hidden city']};
    return {delivered:true};
  };
  await negotiate(seat,8,state,exchange,async (_,input)=>{
    prompts.push(input[0].content);
    const first=prompts.length===1;
    return {negotiation:{decision:first?'counter':'reply',text:'We can coordinate.',gpt_gives:first?['tech:1']:[],human_gives:[]}};
  },()=>{});
  assert.deepEqual(calls.map(([name])=>name),['live_read','live_reply']);
  assert.equal(calls[1][1].decision,'reply');
  assert.equal(prompts.length,2);
  assert.match(prompts[0],/GROUP CHAT.*decision="reply"/);
  assert.match(prompts[0],/"group":\[0,2,3\],"alliance":4/);
  assert.match(prompts[0],/France.*Please coordinate/);
  assert.doesNotMatch(prompts.join(''),/other leader|TECH_X|sovereignty|iron|hidden city/);
});

test('a changed roster, outsider, malformed or private line invalidates live group history',async()=>{
  const roster=[[0,'Rome'],[2,'Mali'],[3,'France']];
  const line={from:3,text:'earlier message'};
  for (const [participants,recent] of [
    [undefined,[line]], [roster.slice(1),[line]], [[...roster,[7,'Outsider']],[line]],
    [[roster[0],roster[0],roster[2]],[line]], [[roster[0],roster[1],[7,'Outsider']],[line]],
    [roster,[line,{from:7,text:'Outside'}]], [roster,[{...line,private:'letter'}]],
    [roster,[{human:'secret message'}]], [roster,Array(6).fill(line)],
  ]) {
    const exchange=async name=>name==='live_read'?
      {...state,id:8,human:0,mode:'chat',message:'Can you help?',group:[0,2,3],participants,recent}:
      {delivered:true};
    await negotiate(seat,8,state,exchange,async (_,input)=>{
      assert.doesNotMatch(input[0].content,/"recent"|earlier message|Outside|secret message|letter/);
      return {negotiation:{decision:'reply',text:'Send a scout.',gpt_gives:[],human_gives:[]}};
    },()=>{});
  }
});

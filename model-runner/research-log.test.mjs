import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { createResearchLog } from './research-log.mjs';
import { instructions, openProvider, playTurn } from './civai-runner.mjs';
import { actionSchema } from './codex-provider.mjs';
import { openCodexSessionProvider } from './codex-session.mjs';
import { negotiate } from './diplomacy.mjs';

const seat = {player:3,controlled:true,model:'gpt-test',civ_id:'CIVILIZATION_EGYPT',leader_id:'LEADER_RAMESSES'};
const world = {turn:30,year:-3000,world_revision:'branch-A',seats:[seat],game_ready:true,engine_ready:true,selection_ready:true};
const ready = {actions:[{name:'ready',args:{}}]};
const settings = {instructions,provider:'chatgpt',actionSchema,enabled:true};

async function directory(t) {
  const base = await mkdtemp(join(tmpdir(),'civai-archive-'));
  t.after(() => rm(base,{recursive:true,force:true}));
  const bridge = join(base,'bridge');
  await mkdir(bridge);
  const folder = join(base,'research');
  const read = async () => (await readFile(join(folder,'gpt.jsonl'),'utf8')).trimEnd().split('\n').map(JSON.parse);
  return {base,bridge,folder,read};
}

function sessions(responses) {
  let session = 0;
  const prompts = [];
  const host = {
    async request(method) {
      if (method === 'thread/unsubscribe') return {};
      if (method === 'model/list') return {data:[{model:'gpt-test',isDefault:true,supportedReasoningEfforts:[{reasoningEffort:'high'},{reasoningEffort:'low'}]}]};
      assert.equal(method,'thread/start');
      return {thread:{id:'private-thread-'+(++session),ephemeral:true,environments:[]},approvalPolicy:'never',
        model:'gpt-test',modelProvider:'openai',sandbox:{type:'readOnly'},serviceTier:'fast',
        instructionSources:[],isolatedDynamicTools:true};
    },
    async run(id,text) {
      prompts.push(text);
      return {text:JSON.stringify(responses.shift()),usage:{inputTokens:9,cachedInputTokens:4,outputTokens:3,totalTokens:12,secret:'omit'}};
    },
    async close() {},
  };
  return {prompts,provider:openCodexSessionProvider({instructions,connect:async()=>host,fast:true,log:()=>{},
    history:async ()=>'History summary.\n',fallback:async()=>assert.fail('unexpected fallback')})};
}

test('a corrected order, private negotiation and rotated session record the real harness and prompts',async t=>{
  const {bridge,read} = await directory(t);
  const research = createResearchLog(bridge,{...settings,fast:true});
  t.after(()=>research.close());
  research.world(world,'world_or_seats_changed');
  research.world(world);
  const trade = {decision:'counter',text:'Protect our ports.',gpt_gives:['vassal'],human_gives:[]};
  const {prompts,provider} = sessions([ready,{actions:[
    {name:'build',args:{name:'Memphis',item:'UNIT_WORKER'}},...ready.actions]},trade,ready]);
  const requests = [];
  async function exchange(command,args,player,turn,world_revision,onId) {
    const mailbox_id = 'runner-'+requests.length;
    onId(mailbox_id);
    requests.push({command,args,player,turn,world_revision,mailbox_id});
    if (command==='brief') return {turn,me:player,world_revision,briefing:{cities:turn===30?[{name:'Memphis'}]:[]},campaign:{sovereignty:{crisis:true}}};
    if (command==='live_read') return {turn,me:player,id:args.id,world_revision,mode:'chat',message:'Would you accept vassalage?',
      catalog:{at_war:false,gpt_gives:[{id:'vassal'}],human_gives:[]}};
    if (command==='live_reply') return {delivered:true};
    return {ok:true};
  }
  for (const [turn,ticket] of [[30,undefined],[30,11],[40,undefined]]) {
    const state={...world,turn};
    research.world(state);
    const job = research.job(state,seat,ticket);
    const decide = (model,input,opts)=>job.decide(provider,model,input,{...opts,turn});
    if (ticket) await negotiate(seat,ticket,state,job.mailbox(exchange),decide,()=>{});
    else await playTurn(seat,turn,job.mailbox(exchange),decide,()=>{},4,undefined,state.world_revision,undefined,job);
    job.finish();
  }
  await provider.close();
  research.close();
  const rows = await read();
  const find = kind=>rows.filter(r=>r.kind===kind);
  assert.deepEqual(rows.map(r=>r.seq),rows.map((_,i)=>i+1));
  assert.equal(new Set(rows.map(r=>r.run_id)).size,1);
  assert.equal(rows[0].instructions,instructions);
  assert.deepEqual(rows[0].schemas.codex_orders,actionSchema);
  assert.equal(rows.at(-1).kind,'session_end');
  assert.equal(find('world').length,2);
  assert.deepEqual(find('turn_budget').map(r=>[r.opening_ms,r.follow_up_ms,r.total_ms]),[[60000,45000,120000],[60000,45000,120000]]);
  assert.deepEqual(find('turn_outcome').map(r=>[r.confirmed_orders,r.limited,r.retried]),[[1,false,false],[0,false,false]]);
  const calls = find('model_request');
  assert.deepEqual(calls.map(r=>r.prompt),prompts);
  assert.deepEqual(calls.map(r=>[r.session,r.session_request,r.rotated]),[[1,1,false],[1,2,false],[1,3,false],[2,1,true]]);
  assert.equal(calls[0].model,'gpt-test');
  assert.equal(calls[0].effort,'high');
  assert.equal(calls[0].prompt.slice(0,calls[0].history_chars),'History summary.\n');
  assert.match(calls[0].policy,/slot 3/);
  assert.match(calls[1].prompt,/Idle production/);
  assert.doesNotMatch(calls[1].prompt,/Memphis/);
  assert.equal(calls[2].schema,'diplomacy');
  assert.match(calls[2].prompt,/Would you accept vassalage/);
  assert.match(calls[2].prompt,/gain by bluffing/);
  assert.equal(calls[2].effort,'high');
  assert.deepEqual(find('model_response')[2].negotiation,trade);
  assert.deepEqual(find('model_response')[2].usage,{input_tokens:9,cached_input_tokens:4,output_tokens:3,total_tokens:12});
  assert.deepEqual(find('tool_request').map(r=>r.mailbox_id),requests.map(r=>r.mailbox_id));
  for (const r of find('tool_result')) assert.equal(rows[r.tool_id-1].mailbox_id,r.mailbox_id);
  const build = find('tool_request').find(r=>r.command==='build');
  assert.equal(build.call_id,find('model_response')[1].output[0].call_id);
  assert.equal(build.world_revision,world.world_revision);
  assert.equal(find('order_result')[0].outcome,'deferred');
  assert.doesNotMatch(JSON.stringify(rows),/private-thread|omit"/);
});

test('Responses continuations keep visible results while excluding provider internals and keys', async t=>{
  const {bridge,read} = await directory(t);
  const research = createResearchLog(bridge,{...settings,provider:'openai-api'});
  t.after(()=>research.close());
  const job = research.job(world,seat);
  const hidden = {type:'reasoning',id:'INTERNAL',encrypted_content:'INTERNAL',summary:[{text:'INTERNAL'}]};
  const action = {type:'function_call',name:'ready',call_id:'order-1',arguments:'{}',id:'INTERNAL'};
  const output=[hidden,action];
  t.mock.method(globalThis,'fetch',async()=>({
    ok:true,json:async()=>({output,account_id:'INTERNAL',usage:{input_tokens:30,output_tokens:7,
      input_tokens_details:{cached_tokens:10,meta:'INTERNAL'},output_tokens_details:{reasoning_tokens:4}}}),
  }));
  const api = openProvider('INTERNAL');
  const input = [{role:'user',content:'Current map. sk-never-include-a-secret'},...output,
    {type:'function_call_output',call_id:'order-1',output:'deferred'},{type:'debug',content:'INTERNAL'}];
  const answer = await job.decide(api,'gpt-test',input,{player:3,reasoningEffort:'ultra'});
  assert.deepEqual(answer.output,output);
  job.finish();
  research.close();
  const rows = await read();
  const req = rows.find(r=>r.kind==='model_request');
  assert.equal(req.effort,'high');
  assert.equal(req.input.length,3);
  assert.equal(req.input.at(-1).output,'deferred');
  const res = rows.find(r=>r.kind==='model_response');
  assert.equal(res.output.length,1);
  assert.equal(res.output[0].call_id,'order-1');
  assert.deepEqual(res.usage,{input_tokens:30,cached_input_tokens:10,output_tokens:7,reasoning_output_tokens:4});
  assert.doesNotMatch(JSON.stringify(rows),/INTERNAL|encrypted_content|never-include-a-secret/);
});

test('rewinds, failures and later runs append without disclosing exception text',async t=>{
  const {bridge,read} = await directory(t);
  const research = createResearchLog(bridge,settings);
  t.after(()=>research.close());
  research.world(world,'first');
  const job = research.job(world,seat);
  const stale = new Error('Stale turn. PRIVATE DIAGNOSTIC');
  await assert.rejects(job.decide(async()=>{throw stale;},seat.model,[],{}),/Stale/);
  const send=job.mailbox(async (cmd,args,p,turn,rev,onId)=>{
    onId('mail-1');
    throw stale;
  });
  await assert.rejects(send('ready',{},3,world.turn,world.world_revision),/Stale/);
  job.finish(stale);
  research.world({...world,world_revision:'branch-B'},'reload');
  research.close();
  const restart = createResearchLog(bridge,settings);
  restart.close();
  const rows=await read();
  assert.equal(new Set(rows.map(r=>r.run_id)).size,2);
  assert.deepEqual(rows.filter(r=>r.kind==='session_reset').map(r=>r.world_revision),['branch-A','branch-B']);
  assert.equal(rows.find(r=>r.kind==='model_error').reason,'stale');
  assert.equal(rows.find(r=>r.kind==='tool_result').ok,false);
  assert.doesNotMatch(JSON.stringify(rows),/PRIVATE DIAGNOSTIC/);
});

test('disabled logging creates nothing and a blocked path cannot stop a game',async t=>{
  const {base,bridge,folder} = await directory(t);
  assert.equal(createResearchLog(bridge,{...settings,enabled:false}),undefined);
  assert.deepEqual(await readdir(base),['bridge']);
  await writeFile(folder,'blocked');
  let warnings=0;
  const warn=()=>{warnings++;throw new Error('Warning disabled');};
  assert.equal(createResearchLog(bridge,{...settings,warn}),undefined);
  assert.equal(warnings,1);
  assert.equal(await readFile(folder,'utf8'),'blocked');
});

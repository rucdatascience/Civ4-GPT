import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openCodexSessionProvider, validateSession } from './codex-session.mjs';

const model = 'gpt-test';
const opts = player => ({player,reasoningEffort:'low'});
const prompt = text => [{role:'user',content:text}];
const meta = id => ({
  thread:{id,ephemeral:true,environments:[],path:null}, model, serviceTier:'default',
  isolatedDynamicTools:true, instructionSources:[], approvalPolicy:'never',
  modelProvider:'openai',sandbox:{type:'readOnly'},
});
const ready = {text:'{"actions":[{"name":"ready","args":{}}]}'};
function server(options = {}) {
  const calls = [], hosts = [], fallbacks = [], requests = [];
  let count = 0;
  const connect = async () => {
    const host = {
      cwd:'empty',
      async request(method,args) {
        requests.push({method,args});
        if (method === 'model/list') return {data: options.catalog ?? [{
          model, isDefault:true, supportedReasoningEfforts:['low','medium','ultra'].map(reasoningEffort=>({reasoningEffort})),
        }]};
        if (method !== 'thread/start') return;
        assert.equal(args.isolatedDynamicTools,true);
        assert.deepEqual(args.environments,[]);
        assert.deepEqual(args.dynamicTools,[]);
        assert.equal(args.ephemeral,true);
        return {...meta(String(++count)), model:args.model ?? model, serviceTier:args.serviceTier, ...options.meta};
      },
      async run(id,text,effort) {
        calls.push({id,text,effort});
        return options.run ? options.run(calls.length) : ready;
      },
      async close(){host.stopped=true;},
    };
    hosts.push(host);
    return host;
  };
  const p=openCodexSessionProvider({instructions:'Play only the assigned seat.',connect,log:()=>{},fast:options.fast,
    history:options.history,onUsage:options.onUsage,
    fallback:async (...args)=>{fallbacks.push(args);return {output:[]};}});
  return {p,calls,hosts,fallbacks,requests};
}

test('only accepts confirmed isolation, ephemeral storage, empty tools environment and requested model',()=>{
  for (const change of [{isolatedDynamicTools:undefined},{thread:{...meta('x').thread,ephemeral:false}},
    {instructionSources:['custom']},{approvalPolicy:'ask'},{model:'gpt-other'},{serviceTier:'fast'},
    {thread:{...meta('x').thread,environments:[1]}},{sandbox:{type:'workspaceWrite'}}]) {
    assert.throws(()=>validateSession({...meta('x'),...change},model));
  }
});
test('default seats use the signed-in catalog, with an available effort and opt-in Fast', async()=>{
  const {p,calls,requests}=server({fast:true,catalog:[{ model:'gpt-default', isDefault:true,
    supportedReasoningEfforts:[{reasoningEffort:'low'},{reasoningEffort:'high'}] }]});
  await p(undefined,prompt('default'),{player:2,reasoningEffort:'ultra'});
  assert.deepEqual(requests.map(({method})=>method),['model/list','thread/start']);
  assert.equal(requests[1].args.model,'gpt-default');
  assert.equal(requests[1].args.serviceTier,'fast');
  assert.equal(calls[0].effort,'high');
  await p.close();
});
test('an unavailable explicit model never starts a thread or retries on another backend', async()=>{
  const {p,calls,requests,fallbacks}=server();
  await assert.rejects(p('gpt-unavailable',prompt('private'),opts(2)), /gpt-unavailable is unavailable/);
  assert.deepEqual(requests.map(({method})=>method),['model/list']);
  assert.deepEqual(calls,[]);
  assert.deepEqual(fallbacks,[]);
  await p.close();
});
test('one process serves concurrent, separate threads, continuing across effort changes and resetting on reload',async()=>{
  const {p,hosts,calls}=server();
  await Promise.all([p(model,prompt('slot1'),opts(1)),p(model,prompt('slot4'),opts(4))]);
  await p(model,prompt('war'),{player:1,reasoningEffort:'ultra'});
  assert.equal(hosts.length,1);
  assert.notEqual(calls[0].id,calls[1].id);
  assert.equal(calls[0].id,calls[2].id);
  assert.equal(calls[2].effort,'ultra');
  await p.reset();
  assert.ok(hosts[0].stopped);
  await p(model,prompt('new world'),opts(1));
  assert.notEqual(calls[0].id,calls.at(-1).id);
  await p.close();
});
test('follow-ups provide new order results without resending the snapshot',async()=>{
  const {p,calls}=server();
  const input=prompt('large previous snapshot');
  const {output}=await p(model,input,opts(2));
  input.push(...output,{type:'function_call_output',call_id:output[0].call_id,output:'rejected'});
  await p(model,input,opts(2));
  assert.match(calls[1].text,/rejected/);
  assert.doesNotMatch(calls[1].text,/large previous snapshot/);
  assert.equal(calls[0].id,calls[1].id);
  await p.close();
});
test('unconfirmed host gets no game input, only the isolated one-shot provider is used',async()=>{
  const {p,calls,fallbacks}=server({meta:{isolatedDynamicTools:false}});
  await p(model,prompt('private'),opts(3));
  assert.equal(calls.length,0);
  assert.equal(fallbacks.length,1);
  await p.close();
});
test('invalid orders are never sent to the game or retried on a second backend',async()=>{
  const {p,calls,fallbacks}=server({run:n=>n===1?{text:'invalid'}:ready});
  await assert.rejects(p(model,prompt('a'),opts(3)),/malformed/);
  await p(model,prompt('b'),opts(3));
  assert.equal(fallbacks.length,0);
  assert.notEqual(calls[0].id,calls[1].id);
  await p.close();
});
test('same-slot overlapping model requests rejected',async()=>{
  const {p}=server();
  const one=p(model,prompt('a'),opts(5));
  await assert.rejects(p(model,prompt('b'),opts(5)),/Concurrent/);
  await one;
  await p.close();
});

test('restore only on fresh threads, with 10-turn refresh, load reset and no extra GPT call',async()=>{
  const restores=[];
  const {p,calls}=server({history:async ({player,turn})=>{
    restores.push([player,turn]);
    return 'past slot '+player+' before '+turn+'\n';
  }});
  const play=(player,turn)=>p(model,prompt('current'),{...opts(player),turn});
  await play(2,209);
  await play(3,209);
  await play(2,218);
  await play(2,219);
  await p.reset();
  await play(2,159);
  assert.deepEqual(restores,[[2,209],[3,209],[2,219],[2,159]]);
  assert.equal(calls.length,5);
  assert.equal(calls[0].id,calls[2].id);
  assert.notEqual(calls[0].id,calls[3].id);
  assert.equal(calls[2].text,'current');
  assert.equal(calls[3].text,'past slot 2 before 219\ncurrent');
  assert.doesNotMatch(calls[1].text,/slot 2/);
  await p.close();
});

test('token pressure waits until a different game turn, then a diplomatic call can rotate',async()=>{
  const usage={totalTokens:40321,inputTokens:40121,outputTokens:200,cachedInputTokens:37000};
  const seen=[];
  const {p,calls}=server({onUsage:r=>seen.push(r),history:async ({turn})=>'before '+turn+' ',
    run:n=>n===3?{text:JSON.stringify({decision:'reply',text:'Hello',human_gives:[],gpt_gives:[]}),usage}:{...ready,usage}});
  const input=prompt('brief');
  const first=await p(model,input,{...opts(2),turn:210});
  input.push(...first.output,{type:'function_call_output',call_id:first.output[0].call_id,output:'deferred'});
  await p(model,input,{...opts(2),turn:210});
  await p(model,prompt('trade'),{...opts(2),turn:211,diplomacy:true});
  assert.equal(calls[0].id,calls[1].id);
  assert.doesNotMatch(calls[1].text,/before 210|brief/);
  assert.notEqual(calls[0].id,calls[2].id);
  assert.equal(calls[2].text,'before 211 trade');
  assert.deepEqual(seen.map(r=>[r.player,r.turn,r.rotated,r.diplomacy]),[
    [2,210,false,false],[2,210,false,false],[2,211,true,true]]);
  await p.close();
});

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import { openCodexSessionProvider, openGameTransport } from './codex-session.mjs';

const model = 'gpt-test';
const prompt = text => [{role:'user',content:text}];
const seat = {player:1,turn:33,worldRevision:'world-A',civId:'ROME',leaderId:'CAESAR'};

// A fake stdio peer covers the production router. No Codex executable,
// account, network request or game installation is used.
function fixture(t, interrupt = 'ok') {
  const turns = [], recoveries = [], requests = [];
  let serial = 0, timeoutNext = false, cancelled;
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stdin = new EventEmitter();
  child.stdin.end = () => {};
  child.exitCode = null;
  child.kill = () => {child.stdout.end();child.emit('close');};
  const emit = msg => child.stdout.write(JSON.stringify(msg)+'\n');
  const terminal = (p,status) => emit({method:'turn/completed',
    params:{threadId:p.threadId,turn:{id:p.turnId,status}}});
  const order = (p,name) => emit({method:'item/completed',params:{...p,item:{
    type:'agentMessage',text:JSON.stringify({actions:[{name,args:{}}]})}}});
  child.stdin.write = data => {
    const {method,id,params:p}=JSON.parse(data);
    const reply = result => emit({id,result});
    if (method==='initialize' || method==='thread/unsubscribe') reply({});
    if (method==='model/list') reply({data:[{model,isDefault:true}]});
    if (method==='thread/start') {
      reply({thread:{id:'slot-'+ ++serial,ephemeral:true,environments:[]},model,serviceTier:'priority',
        isolatedDynamicTools:true,instructionSources:[],approvalPolicy:'never',modelProvider:'openai',sandbox:{type:'readOnly'}});
    }
    if (method==='turn/start') {
      const turn={threadId:p.threadId,turnId:interrupt==='duplicate' ? 'reused' : 'turn-'+(turns.length+1)};
      turns.push({...turn,text:p.input[0].text});
      // Arrive before the new turn/start reply. These buffered events must
      // never match the ID assigned to the new request.
      if (cancelled?.threadId===p.threadId) {
        order(cancelled,'chat');
        terminal(cancelled,'completed');
      }
      reply({turn:{id:turn.turnId}});
      if (!timeoutNext) {
        order(turn,'ready');
        terminal(turn,'completed');
      }
      timeoutNext = false;
    }
    if (method==='turn/interrupt') {
      cancelled=p;
      if (interrupt==='fail') emit({id,error:{message:'unsupported'}});
      else {
        if (interrupt==='ok' || interrupt==='duplicate') terminal(p,'interrupted');
        if (interrupt==='late') terminal(p,'completed');
        reply({});
      }
    }
    return true;
  };
  const provider=openCodexSessionProvider({
    instructions:'Play a single game seat.',timeoutMs:60,fast:true,log:()=>{},
    connect:()=>openGameTransport(child,'empty'),
    fallback:async()=>assert.fail('Unexpected fallback')
  });
  t.after(()=>provider.close());
  const ask=(input,extra={})=>provider(model,input,{...seat,
    trace:{request:r=>requests.push(r),recovery:r=>recoveries.push(r),usage:()=>{}}, ...extra});
  async function timeout(input,extra) {
    timeoutNext=true;
    await assert.rejects(ask(input,extra),/timed out/);
  }
  return {ask,timeout,turns,recoveries,requests,provider,pauseNext:()=>{timeoutNext=true;},terminal: (status='interrupted',override={})=>
    terminal({...cancelled,...override},status)};
}

test('revoking pilot authority interrupts only its thread and leaves opponents warm',async t=>{
  const {ask,turns,provider,pauseNext}=fixture(t);
  await ask(prompt('opponent'),{player:2});
  const controller = new AbortController();
  pauseNext();
  const planning = ask(prompt('old pilot'),{worldRevision:'pilot-1', signal:controller.signal});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(turns.length,2);
  controller.abort(Error('Stale world revision.'));
  provider.forgetSeat(1);
  await assert.rejects(planning,/Stale world/);
  await ask(prompt('same opponent'),{player:2});
  await ask(prompt('new pilot'),{worldRevision:'pilot-2'});
  assert.equal(turns[0].threadId,turns[2].threadId);
  assert.notEqual(turns[1].threadId,turns[3].threadId);
  assert.equal(turns[3].text,'new pilot');
});

test('confirmed cancellation keeps the thread and resends just the outstanding result delta',async t=>{
  const {ask,timeout,turns,recoveries,requests}=fixture(t);
  const input=prompt('old full snapshot');
  const {output}=await ask(input);
  input.push(...output,{type:'function_call_output',call_id:output[0].call_id,output:'move acknowledged'});
  await timeout(input);
  const reply=await ask(input);
  assert.equal(reply.output[0].name,'ready');
  assert.deepEqual(recoveries,['retained']);
  assert.equal(new Set(turns.map(r=>r.threadId)).size,1);
  assert.deepEqual(requests.map(r=>r.session_request),[1,2,3]);
  assert.match(turns[2].text,/Previous request cancelled/);
  assert.match(turns[2].text,/move acknowledged/);
  assert.match(turns[2].text,/do not repeat accepted orders/);
  assert.doesNotMatch(turns[2].text,/old full snapshot/);
  await ask(prompt('new snapshot'),{turn:34});
  assert.equal(turns[3].text,'new snapshot');
});

test('an acknowledgement alone cannot unblock the same seat, other seats can play',async t=>{
  const {ask,timeout,turns,recoveries,terminal}=fixture(t,'hold');
  await timeout(prompt('interrupted'));
  const next=ask(prompt('retry'));
  terminal('interrupted',{turnId:'wrong'});
  terminal('interrupted',{threadId:'wrong'});
  await assert.rejects(ask(prompt('duplicate')),/Concurrent/);
  await ask(prompt('unrelated'),{player:2});
  assert.equal(turns.length,2);
  assert.notEqual(turns[0].threadId,turns[1].threadId);
  terminal();
  const result=await next;
  assert.equal(result.output[0].name,'ready');
  assert.equal(turns[0].threadId,turns[2].threadId);
  assert.deepEqual(recoveries,['retained']);
});

for (const mode of ['fail','late','hold']) {
  test('unconfirmed cancellation opens a fresh thread: '+mode,async t=>{
    const {ask,timeout,turns,recoveries}=fixture(t,mode);
    await timeout(prompt('expired turn'));
    await ask(prompt('current'),{turn:34});
    assert.notEqual(turns[0].threadId,turns[1].threadId);
    assert.equal(turns[1].text,'current');
    assert.deepEqual(recoveries,['discarded']);
  });
}

test('reject a host that reassigns an expired turn ID instead of accepting stale output',async t=>{
  const {ask,timeout}=fixture(t,'duplicate');
  await timeout(prompt('expired'));
  await assert.rejects(ask(prompt('retry')),/Reused expired/);
});

test('a reload or changed identity cannot inherit interrupted context',async t=>{
  const {ask,timeout,turns}=fixture(t);
  for (const extra of [{worldRevision:'world-B'},{civId:'GREECE'},{leaderId:'OTHER'},{turn:32}]) {
    await timeout(prompt('expired'));
    await ask(prompt('fresh'),extra);
    assert.notEqual(turns.at(-2).threadId,turns.at(-1).threadId);
    assert.equal(turns.at(-1).text,'fresh');
  }
});

test('reset while waiting for cancellation prevents any stale continuation',async t=>{
  const {ask,timeout,provider,turns}=fixture(t,'hold');
  await timeout(prompt('expired'));
  const retry=assert.rejects(ask(prompt('old world')),/Stale/);
  await provider.reset();
  await retry;
  assert.equal(turns.length,1);
});

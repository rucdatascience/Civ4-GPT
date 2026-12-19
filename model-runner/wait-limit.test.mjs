import {test} from 'node:test';
import assert from 'node:assert/strict';
import {playTurn,turnEffort} from './civai-runner.mjs';

const role={player:3,model:'gpt-test'};
const rev='current';
const brief={me:3,turn:219,world_revision:rev,briefing:{proposals:{open:['#1']},cities:[]}};
const live={turn:219,game_ready:true,selection_ready:true,engine_ready:true,world_revision:rev,
  pending_players:[3],seats:[{player:3,controlled:true,active:true,ready:false}]};
const response=(...keys)=>({output:keys.map((name,i)=>({name,type:'function_call',call_id:String(i),
  arguments:name==='build'?'{"name":"Beijing","item":"UNIT_INFANTRY"}':'{}'}))});
function game(ping=live,data=brief) {
  const sent=[];
  const dispatch=async (name,args,p,t,id)=>{
    sent.push(name);
    if(name==='ping')return ping;
    assert.deepEqual([p,t,id],[3,219,rev]);
    if(name==='brief')return data;
    return {};
  };
  return { sent, play:(provider,until)=>playTurn(role,219,dispatch,provider,()=>{},8,undefined,rev,until) };
}

test('retry a slow first decision once, using fast reasoning on the same turn',async()=>{
  const g=game(),efforts=[];
  await g.play(async(_,input,o)=>{
    efforts.push(o.reasoningEffort);
    assert.ok(o.deadline<=Date.now()+40000);
    if (efforts.length===1) throw Error('GPT game decision timed out.');
    return response('build','ready');
  });
  assert.deepEqual(efforts,['ultra','low']);
  assert.deepEqual(g.sent,['brief','build','ready']);
});
test('do not replay accepted commands after a connection failure',async()=>{
  const g=game(); let n=0;
  await g.play(async()=>{
    if (++n===1) return response('build');
    throw Error('Connection failed');
  });
  assert.equal(n,2);
  assert.deepEqual(g.sent,['brief','build','ping','notice','ready']);
});
test('a dropped stream cannot hold the game indefinitely or apply an order after release', async()=>{
  const g=game(),late=Promise.withResolvers();
  await g.play(()=>late.promise,Date.now()+25);
  late.resolve(response('build','ready'));
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(g.sent,['brief','ping','notice','ready']);
});
test('a timed-out role cannot release a human, an inactive role, a different world or a later turn',async()=>{
  for(const change of [{turn:220},{world_revision:'reloaded'},{pending_players:[]},{seats:[]},
    ...['controlled','active','ready'].map(k=>({seats:[{...live.seats[0],[k]:k==='ready'}]}))]){
    const g=game({...live,...change});
    await assert.rejects(g.play(async()=>{throw Error('GPT game decision timed out.')}),/Stale turn/);
    assert.deepEqual(g.sent,['brief','ping']);
  }
});
test('an expired overall budget cannot restart a failed decision indefinitely',async()=>{
  const g=game();
  await g.play(()=>assert.fail('restarted after deadline'),Date.now()-10);
  assert.deepEqual(g.sent,['brief','ping','notice','ready']);
});
test('only old informational events with empty choices are omitted from pending decisions',async()=>{
  const event='#35 (turn 182): event: Volcano.; options: ';
  const sample=row=>({...brief,briefing:{proposals:{open:[row]}}});
  assert.equal(turnEffort(sample(event)),'low');
  assert.equal(turnEffort(sample(event+'1: Rebuild')),'ultra');
  assert.equal(turnEffort(sample(event.replace('182','219'))),'ultra');
  assert.equal(turnEffort(sample('#35 (turn 182): offer: Gold')),'ultra');
  await game(live,sample(event)).play(async(_,input)=>{
    assert.doesNotMatch(input[0].content,/Volcano/);
    return response('ready');
  });
});

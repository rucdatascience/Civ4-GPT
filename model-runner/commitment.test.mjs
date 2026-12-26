import test from 'node:test';
import assert from 'node:assert/strict';
import { negotiate } from './diplomacy.mjs';
import { reviewQuestions } from './stakes.mjs';

const reply = {decision:'reply', text:'Let us discuss terms.', gpt_gives:[], human_gives:[]};
const surrender = {...reply, decision:'counter', text:'I offer capitulation.', gpt_gives:['surrender']};

function talks(message, answers) {
  const seat = {player:1, model:'gpt-test'};
  const state = {world_revision:'test-world',turn:299};
  const ticket = 9;
  const view = {...state, mode:'chat', id:ticket, me:seat.player, message, inbox_revision:42,
    city_names:['Kyoto','Rome'], catalog:{at_war:true, original_available:false,
      gpt_gives:[{id:'surrender'}], human_gives:[], offered_human_gives:[], requested_gpt_gives:[]}};
  const events = [], prompts = [], delivered = [];
  const exchange = async (name,args,player,turn,revision) => {
    assert.deepEqual([args.id,player,turn,revision],[ticket,seat.player,state.turn,state.world_revision]);
    events.push(name);
    if (name === 'live_read') return view;
    if (name === 'live_error') return {closed:true};
    assert.equal(name,'live_reply');
    delivered.push(args);
    return {delivered:true};
  };
  const provider = async (model,input,options) => {
    assert.equal(model,seat.model);
    assert.equal(options.diplomacy,true);
    assert.equal(options.player,seat.player);
    events.push(options.reasoningEffort);
    assert.equal(input.length,1);
    const prompt = input[0].content;
    assert.doesNotMatch(prompt,/"city_names"/);
    const negotiation = answers[prompts.length];
    prompts.push(prompt);
    assert.ok(negotiation,'Unexpected additional model call');
    return {negotiation};
  };
  return {events,prompts,delivered,run:()=>negotiate(seat,ticket,state,exchange,provider,()=>{})};
}

test('ordinary chat needs one low-effort response even with capitulation on the menu',async()=>{
  const t = talks('How much for oil?',[reply]);
  await t.run();
  assert.deepEqual(t.events,['live_read','low','live_reply']);
  assert.ok(!t.prompts[0].includes(reviewQuestions));
  assert.equal(t.delivered.length,1);
});

test('a major human request includes all three checks in the first and only response',async()=>{
  for (const message of ['attack in turn 312','Be my versal','give us kyoto','请在三回合后起义']) {
    const t = talks(message,[reply]);
    await t.run();
    assert.deepEqual(t.events,['live_read','ultra','live_reply'],message);
    assert.ok(t.prompts[0].includes(reviewQuestions));
    assert.equal(t.delivered[0].text,reply.text);
  }
});

test('a spontaneous surrender is held until the same ticket gets an ultra review, then delivered once',async()=>{
  const revised = {...surrender,text:'I will capitulate in return for protection.'};
  const t = talks('Can we talk?',[surrender,revised]);
  await t.run();
  assert.deepEqual(t.events,['live_read','low','ultra','live_reply']);
  assert.ok(!t.prompts[0].includes(reviewQuestions));
  assert.ok(t.prompts[1].includes(reviewQuestions));
  assert.match(t.prompts[1],/"gpt_gives":\["surrender"\]/);
  assert.deepEqual(t.delivered,[{...revised,id:9,_inbox_revision:42}]);
});

test('a surprise city concession can be withdrawn before it reaches even the game validator',async()=>{
  const proposal = {...reply,decision:'counter',gpt_gives:['city:5']};
  const t = talks('Your price?',[proposal,reply]);
  await t.run();
  assert.deepEqual(t.events,['live_read','low','ultra','live_reply']);
  assert.ok(t.prompts[1].includes(reviewQuestions));
  assert.match(t.prompts[1],/city:5/);
  assert.deepEqual(t.delivered,[{...reply,id:9}]);
});

test('a new major counter after the correction slot is spent is never dispatched',async()=>{
  // A chat cannot be accepted as a formal offer, so the first response
  // consumes the correction slot before the model introduces surrender.
  const t = talks('Can we talk?',[{...reply,decision:'accept'},surrender]);
  await assert.rejects(t.run(),/No valid negotiation terms/);
  assert.deepEqual(t.events,['live_read','low','low','live_error']);
  assert.deepEqual(t.delivered,[]);
});

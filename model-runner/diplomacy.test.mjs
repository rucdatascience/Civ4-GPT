import assert from 'node:assert/strict';
import { test } from 'node:test';
import { decodeNegotiation, negotiate, pendingDiplomacy } from './diplomacy.mjs';

const seat = { player: 2, model: 'gpt-test' };
const uncontrolled = { player: 4, model: 'gpt-test' };
const ticket = 14;
const revision = '5a1c2e8e-4f78-42db-902e-647ad874a27c';
const state = {
  game_ready: true, engine_ready: true, selection_ready: true, world_revision: revision, turn: 41,
  pending_players: [],
  seats: [
    { player: seat.player, controlled: true, active: false, ready: true },
    { player: uncontrolled.player, controlled: false, active: true, ready: false },
    { player: 5, controlled: true, active: true, ready: false },
  ],
  diplomacy: [{ player: seat.player, id: ticket }, { player: uncontrolled.player, id: 15 }, { player: 5, id: 16 }],
};

const reply = (decision, fields = {}) => ({
  decision, text: 'I can agree on those terms.', gpt_gives: [], human_gives: [], ...fields,
});
const output = (decision, fields = {}) => ({ negotiation: reply(decision, fields), output: [] });
const liveView = {
  id: ticket, me: seat.player, turn: state.turn, world_revision: revision, mode: 'offer',
  text: 'A proposed exchange.',
  catalog: {
    original_available: true, at_war: false,
    gpt_gives: [{ id: 'tech:3', label: 'Writing' }],
    human_gives: [{ id: 'gold:amount', label: 'Gold', min: 1, max: 90 }],
    requested_gpt_gives: ['tech:3'], offered_human_gives: ['gold:40'],
  },
};

function fixture({ read = () => liveView, submit = () => ({ delivered: true }), report = () => ({}) } = {}) {
  const calls = [];
  const logs = [];
  const optionsSeen = [];
  const prompts = [];
  const exchange = async (name, args, player, turn, worldRevision) => {
    calls.push({ name, args, player, turn, worldRevision });
    if (name === 'live_read') return read();
    if (name === 'live_reply') return submit(args);
    if (name === 'live_error') return report();
    throw new Error(`Unexpected game command ${name}.`);
  };
  return {
    calls, logs, optionsSeen, prompts,
    run: (provider) => negotiate(seat, ticket, state, exchange, async (model, input, options) => {
      assert.equal(model, seat.model);
      assert.equal(input.length, 1);
      assert.equal(input[0].role, 'user');
      prompts.push(input[0].content);
      optionsSeen.push(options);
      return provider(prompts.length);
    }, (line) => logs.push(line)),
    assertCalls: (names) => {
      assert.deepEqual(calls.map(({ name }) => name), names);
      for (const { args, player, turn, worldRevision } of calls) {
        assert.equal(args.id, ticket);
        assert.equal(player, seat.player);
        assert.equal(turn, state.turn);
        assert.equal(worldRevision, revision);
      }
    },
  };
}

test('diplomacy schedules a controlled inactive seat independently of normal turns', () => {
  const configured = [uncontrolled, seat];
  assert.deepEqual(pendingDiplomacy(configured, state), [{ seat, id: ticket }]);
  for (const field of ['game_ready', 'engine_ready', 'selection_ready', 'world_revision']) {
    assert.deepEqual(pendingDiplomacy(configured, { ...state, [field]: undefined }), [], field);
  }
  for (const badId of [0, -1, 1.5, `${ticket}`]) {
    assert.deepEqual(pendingDiplomacy(configured, { ...state, diplomacy: [{ player: seat.player, id: badId }] }), []);
  }
});

test('the diplomatic decoder accepts only the negotiation schema and sanitizes display text', () => {
  assert.throws(() => decodeNegotiation('{ bad json'), /Malformed diplomatic reply/);
  for (const invalid of [
    null, [], { ...reply('reply'), actions: [{ name: 'ready' }] }, reply('ready'),
    reply('reply', { text: '   ' }), reply('reply', { text: '<>\n' }),
    reply('counter'), reply('accept', { gpt_gives: ['tech:3'] }),
    reply('counter', { human_gives: ['gold:\n5'] }), reply('counter', { human_gives: Array(17).fill('gold:1') }),
  ]) {
    assert.throws(() => decodeNegotiation(JSON.stringify(invalid)), /negotiation terms|diplomatic message|counteroffer/i);
  }
  assert.deepEqual(decodeNegotiation(JSON.stringify(reply('reply', { text: '<Greetings>\n' }))), {
    negotiation: reply('reply', { text: 'Greetings' }), output: [],
  });
});

test('a malformed reply is corrected once and cannot issue normal game commands', async () => {
  const game = fixture();
  await game.run((attempt) => attempt === 1 ? decodeNegotiation('broken json') : {
    negotiation: reply('accept'),
    output: [{ type: 'function_call', name: 'ready', arguments: '{}' }, { type: 'function_call', name: 'move' }],
  });
  game.assertCalls(['live_read', 'live_reply']);
  assert.deepEqual(game.calls[1].args, { ...reply('accept'), id: ticket });
  assert.equal(game.logs.length, 1);
  assert.deepEqual(game.optionsSeen, Array(2).fill({ player: seat.player, reasoningEffort: 'low', diplomacy: true }));
  assert.match(game.prompts[0], /LIVE DIPLOMACY/);
  assert(!game.prompts[0].includes(revision));
  assert.match(game.prompts[1], /Invalid reply.*Malformed diplomatic reply/);
});

test('a quote cannot accept terms and instead produces a corrected counteroffer', async () => {
  const game = fixture({ read: () => ({ ...liveView, mode: 'quote' }) });
  const terms = { gpt_gives: ['tech:3'], human_gives: ['gold:65'] };
  await game.run((attempt) => attempt === 1 ? output('accept') : output('counter', terms));
  game.assertCalls(['live_read', 'live_reply']);
  assert.match(game.prompts[1], /Only a complete submitted offer can be accepted/);
  assert.deepEqual(game.calls[1].args, { ...reply('counter', terms), id: ticket });
});

test('private talks can propose legal voluntary submission or capitulation without executing a deal', async () => {
  for (const [id, message] of [['vassal', 'Would you be my vassal?'], ['surrender', '考虑投降吗？']]) {
    const game = fixture({ read: () => ({
      ...liveView, mode:'chat', message, sovereignty:{ crisis:false, options:[{player:0,give:[id]}] },
      catalog:{ original_available:false, at_war:id==='surrender', gpt_gives:[{id}], human_gives:[] },
    }) });
    await game.run(() => output('counter', {gpt_gives:[id]}));
    game.assertCalls(['live_read','live_reply']);
    assert.equal(game.optionsSeen[0].reasoningEffort,'ultra');
    assert.deepEqual(game.calls[1].args.gpt_gives,[id]);
    assert.deepEqual(game.calls[1].args.human_gives,[]);
    assert.match(game.prompts[0],/peaceful independence.*armed uprising/);
    assert.match(game.prompts[0],/human confirms/);
    assert.match(game.prompts[0],/"sovereignty"/);
  }
});

test('a submitted request for capitulation can be accepted exactly or independently declined', async () => {
  for (const decision of ['accept','decline']) {
    const game = fixture({ read: () => ({
      ...liveView, catalog:{original_available:true,at_war:true,gpt_gives:[{id:'surrender'}],
        requested_gpt_gives:['surrender'],offered_human_gives:[]},
    }) });
    await game.run(() => output(decision));
    assert.equal(game.optionsSeen[0].reasoningEffort,'ultra');
    game.assertCalls(['live_read','live_reply']);
    assert.deepEqual(game.calls[1].args,{...reply(decision),id:ticket});
  }
});

test('availability, old conversations and routine exchanges alone do not raise diplomacy effort', async () => {
  for (const [crisis,message,effort] of [
    [false,'How much for iron?','low'], [true,'How much for iron?','ultra'],
    [false,'What are your terms for peace?','medium'], [false,'停止战争吧','medium'],
  ]) {
    const game=fixture({read:()=>({
      ...liveView, mode:'chat',message, recent:[{human:'surrender'}],
      sovereignty:{crisis,options:[{player:0,give:['vassal']}]},
      catalog:{gpt_gives:[{id:'vassal'}],original_available:false,at_war:false},
    })});
    await game.run(()=>output('reply'));
    assert.equal(game.optionsSeen[0].reasoningEffort,effort);
  }
});

test('a human may offer submission or receive a proposal, with the final decision left to the human', async () => {
  for (const id of ['surrender','vassal']) {
    for (const decision of ['accept','counter']) {
      const game = fixture({read:() => ({
        ...liveView, catalog:{original_available:true,at_war:id==='surrender',
          human_gives:[{id}],gpt_gives:[],offered_human_gives:[id],requested_gpt_gives:[]},
      })});
      const proposed = decision==='counter' ? [id] : [];
      await game.run(()=>output(decision,{human_gives:proposed}));
      game.assertCalls(['live_read','live_reply']);
      assert.equal(game.calls[1].args.decision,decision);
      assert.deepEqual(game.calls[1].args.human_gives,proposed);
      assert.match(game.prompts[0],/human confirms/);
    }
  }
});

test('no mixed treaties, stale acceptance or invented capitulation reaches the bridge', async () => {
  for (const terms of [
    {human_gives:['vassal'],gpt_gives:['vassal']}, {human_gives:['surrender','peace']},
    {gpt_gives:['vassal','vassal']}, {gpt_gives:['vassal','surrender']},
    {gpt_gives:['surrender','peace'],human_gives:['peace']},
    {gpt_gives:['vassal','open_borders'],human_gives:['open_borders']},
    {gpt_gives:['vassal','permanent_alliance'],human_gives:['permanent_alliance']},
  ]) {
    assert.throws(()=>decodeNegotiation(JSON.stringify(reply('counter',terms))),/Invalid negotiation terms/);
  }
  for (const [catalog, rejected] of [
    [{original_available:false},output('accept')],
    [{offered_human_gives:['vassal']},output('accept')],
    [{},output('counter',{gpt_gives:['vassal']})],
    [{gpt_gives:[{id:'surrender'}],at_war:false},output('counter',{gpt_gives:['surrender']})],
    [{gpt_gives:[{id:'surrender'}],at_war:true},output('counter',{human_gives:['surrender']})],
    [{},output('counter',{human_gives:['vassal']})],
  ]) {
    const game=fixture({read:()=>({...liveView,catalog:{...liveView.catalog,...catalog}})});
    await game.run(attempt=>attempt===1 ? rejected : output('decline'));
    game.assertCalls(['live_read','live_reply']);
    assert.match(game.prompts[1],/Invalid negotiation terms/);
    assert.equal(game.calls[1].args.decision,'decline');
  }
});

test('engine-invalid terms reach the next prompt and a corrected offer is sent with the same revision', async () => {
  const game = fixture({ submit: (offer) => offer.human_gives.includes('gold:100')
    ? { retry: 'The amount exceeds the current trade limit.' }
    : { delivered: true } });
  await game.run((attempt) => output('counter', { gpt_gives: ['tech:3'], human_gives: [attempt === 1 ? 'gold:100' : 'gold:60'] }));
  game.assertCalls(['live_read', 'live_reply', 'live_reply']);
  assert.match(game.prompts[1], /The amount exceeds the current trade limit/);
  assert.deepEqual(game.calls.map(({ args }) => args.human_gives), [undefined, ['gold:100'], ['gold:60']]);
});

test('a model or bridge failure reports live_error without issuing game commands', async () => {
  const network = fixture({ report: () => { throw new Error('The mailbox closed.'); } });
  await assert.rejects(network.run(() => { throw new Error('Provider unavailable.'); }), /Provider unavailable/);
  network.assertCalls(['live_read', 'live_error']);
  assert.equal(network.prompts.length, 1);

  const read = fixture({ read: () => { throw new Error('The live request could not be read.'); } });
  await assert.rejects(read.run(() => assert.fail('Model received a failed request.')), /could not be read/);
  read.assertCalls(['live_read', 'live_error']);
  assert.equal(read.prompts.length, 0);

  const undelivered = fixture({ submit: () => ({ delivered: false }) });
  await assert.rejects(undelivered.run(() => output('decline')), /could not display/);
  undelivered.assertCalls(['live_read', 'live_reply', 'live_error']);
});

test('a second invalid counteroffer fails the request instead of retrying indefinitely', async () => {
  const game = fixture({ submit: () => ({ retry: 'Trade item unavailable.' }) });
  await assert.rejects(game.run(() => output('counter', { human_gives: ['gold:100'] })), /No valid negotiation terms/);
  game.assertCalls(['live_read', 'live_reply', 'live_reply', 'live_error']);
  assert.equal(game.prompts.length, 2);
});

test('an out-of-date reply is stopped before presenting it to a model or the game', async () => {
  for (const change of [{ world_revision: 'new-world' }, { turn: state.turn + 1 }, { id: ticket + 1 }, { me: 5 }]) {
    const game = fixture({ read: () => ({ ...liveView, ...change }) });
    await assert.rejects(game.run(() => assert.fail('Model received somebody else’s diplomatic request.')), /Stale diplomatic request/);
    game.assertCalls(['live_read', 'live_error']);
    assert.equal(game.prompts.length, 0);
  }
});

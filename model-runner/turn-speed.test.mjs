import { test } from 'node:test';
import assert from 'node:assert/strict';
import { playTurn, turnEffort } from './civai-runner.mjs';
import { decodeCodexActions } from './codex-provider.mjs';

const seat = { player: 2, model: 'gpt-test' };
const state = { turn: 7, me: 2, players: [{ id: 2, era: 'ERA_ANCIENT' }, { id: 3, human: true, name: 'HiddenName' }],
  briefing: { proposals: { open: [] }, units: [], cities: [] },
  my_units: [{ id: 5, type: 'UNIT_SETTLER', x: 11, y: 8 }], my_empire: { cities: [] } };
const response = (...commands) => decodeCodexActions(JSON.stringify({
  actions: commands.map(([name, args = {}]) => ({name, args})),
}));
const found = ['do', { id: 5, action: 'FOUND' }];
const build = ['build', { name: '@new', item: 'UNIT_WORKER' }];
const ready = ['ready'];
const log = () => {};

test('the winner and challengers both reconsider idle production in extended play', async () => {
  for (const winner of ['our team', 'Washington']) {
    const sent = [];
    const extended = { ...state, turn:210, my_units:[], my_empire:{cities:[{name:'Boston'}]},
      briefing:{cities:[{name:'Boston',units:['UNIT_MODERN_ARMOR']}]},
      campaign:{official_result:winner+' won by Space Race. Keep pursuing conquest.'} };
    await playTurn(seat,210,async (cmd,args) => {
      sent.push(cmd);
      if (cmd==='brief') return extended;
      if (cmd==='build') assert.deepEqual(args,{name:'Boston',item:'UNIT_MODERN_ARMOR'});
      return {};
    },async (_model,input) => {
      assert.match(input[0].content,/world hegemony through conquest/i);
      assert.ok(input[0].content.includes(extended.campaign.official_result));
      if (input.length===1) return response(ready);
      assert.match(input.at(-1).output,/Idle production/);
      return response(['build',{name:'Boston',item:'UNIT_MODERN_ARMOR'}],ready);
    },log);
    assert.deepEqual(sent,['brief','build','ready']);
  }
});

test('opening submits a complete plan with one call and the correct new city', async () => {
  const sent = [];
  let calls = 0;
  const exchange = async (cmd, args, player, turn) => {
    assert.equal(player, seat.player);
    assert.equal(turn, 7);
    sent.push([cmd,args]);
    if (cmd === 'brief') return state;
    if (cmd === 'do') return {done:'FOUND',unit:'gone (used up by the order)'};
    return {};
  };
  await playTurn(seat,7,exchange,async (model,input,options) => {
    calls++;
    assert.equal(model, seat.model);
    assert.equal(input[0].content.includes('HiddenName'),false);
    assert.deepEqual(options,{player:2,reasoningEffort:'low',deadline:options.deadline});
    assert.ok(options.deadline>Date.now() && options.deadline<=Date.now()+40_000);
    return response(found,build,['research',{tech:'TECH_MINING'}],ready);
  },log);
  assert.equal(calls,1);
  assert.deepEqual(sent.map(([cmd])=>cmd),['brief','do','build','research','ready']);
  assert.deepEqual(sent[2][1],{x:11,y:8,item:'UNIT_WORKER'});
});

test('routine turns, combat, war declarations, diplomacy and late research switch effort independently', () => {
  const at = (briefing) => turnEffort({...state, briefing});
  assert.equal(turnEffort(state),'low');
  assert.equal(at({ events:[{kind:'combat'}] }),'medium');
  assert.equal(at({ events:[{kind:'war_declared'}] }),'ultra');
  assert.equal(at({ proposals:{open:['#1']} }),'ultra');
  const briefing = { research:{can_research:[1,2,3]} };
  assert.equal(at(briefing),'low');
  assert.equal(turnEffort({...state,players:[{id:2,era:'ERA_MODERN'}],briefing}),'ultra');
});

test('correct rejected orders once, with no replay of an accepted settlement', async () => {
  const sent = [];
  let n=0;
  await playTurn(seat,7,async (cmd,args) => {
    sent.push(cmd);
    if (cmd === 'brief') return state;
    if (cmd === 'do') return {done:'FOUND'};
    if (cmd === 'build' && args.item === 'UNIT_WORKER') throw new Error('Unavailable item');
    return {};
  },async () => ++n === 1 ? response(found,build,ready) :
    response(['build',{name:'@new',item:'UNIT_WARRIOR'}],ready),log);
  assert.equal(n,2);
  assert.deepEqual(sent,['brief','do','build','build','ready']);
});

test('a queued settlement cannot retarget production to an existing city', async () => {
  const sent=[];
  await playTurn(seat,7,async (cmd) => {
    sent.push(cmd);
    return cmd === 'brief' ? state : {will_do:'FOUND'};
  },async () => response(found,build,ready),log,1);
  assert.deepEqual(sent,['brief','do','ready']);
});

test('stale or foreign brief cannot call the model or end the turn', async () => {
  for (const wrong of [{me:3},{turn:6}]) {
    const sent=[];
    await assert.rejects(playTurn(seat,7,async (cmd) => {
      sent.push(cmd);
      return {...state,...wrong};
    },async () => assert.fail(),log),/Unexpected civilization or turn/);
    assert.deepEqual(sent,['brief']);
  }
});

test('large empires preserve each unit and the last briefing entry', async () => {
  const my_units=Array.from({length:900},(_,i)=>({...state.my_units[0],id:i+1}));
  let inspected=false;
  await playTurn(seat,7,async () => ({...state,my_units}),async (_,input) => {
    const snap=JSON.parse(input[0].content.split('\n').at(-1));
    assert.equal(snap.my_units.at(-1)[snap.my_unit_columns.indexOf('id')],900);
    assert.deepEqual(snap.briefing,state.briefing);
    inspected=true;
    return response(ready);
  },log);
  assert.ok(inspected);
});

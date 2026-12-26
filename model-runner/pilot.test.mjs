import assert from 'node:assert/strict';
import { test } from 'node:test';
import { currentSeats, instructions, pilotSeat, playTurn, runnerRoster, sessionResetNeeded } from './civai-runner.mjs';
import { parseGameCall } from './game-tools.mjs';

const seats = [{player:1,model:'gpt-first'}, {player:2,model:'gpt-second'}];
const state = {game_ready:true,engine_ready:true,selection_ready:true,turn:17,world_revision:'match',
  pending_players:[1], seats:[{player:1,controlled:true,active:true}]};
const role = {player:2,controlled:true,delegated:true,control_revision:'private-1',active:true,ready:false};
const withPilot = (change={}) => ({...state,pending_players:[1,2],seats:[...state.seats,{...role,...change}]});
const pilot = pilotSeat(seats,withPilot());

test('empty candidate lists work only with the validated pilot-only launcher profile',()=>{
  const profile = {provider:'openai'};
  const seat = {...profile,player:1};
  assert.deepEqual(runnerRoster({seats:[],pilot:profile},'gpt-first',true),
    {seats:[],pilotProfile:{model:'gpt-first'}});
  assert.throws(()=>runnerRoster({seats:[],pilot:profile},undefined,true),/OPENAI_MODEL/);
  for (const input of [null,{}, {seats:[]},{seats:[],pilot:null},{seats:[seat],pilot:profile},
    {seats:[seat,seat]}, {seats:[],pilot:seat}, {seats:[],pilot:{provider:'other'}},
    {seats:[],pilot:{...profile,model:'bad model'}}]) assert.throws(()=>runnerRoster(input));
});

test('a pilot adds one temporary role without changing the configured seats or opponent sessions',()=>{
  assert.equal(pilotSeat(seats,state),undefined);
  assert.deepEqual(pilot,{player:2,delegated:true,model:'gpt-first',control_revision:'private-1'});
  assert.equal(seats[1].model,'gpt-second');
  const current = patch => currentSeats([pilot,...seats],withPilot(patch),new Map());
  assert.deepEqual(current({}),[pilot,seats[0]]);
  for (const patch of [{active:false},{ready:true},{control_revision:'private-2'}])
    assert.deepEqual(current(patch),[seats[0]]);
  for (const patch of [{delegated:false},{controlled:false},{control_revision:'match'},{control_revision:''},{player:1}])
    assert.equal(pilotSeat(seats,withPilot(patch)),undefined);
  assert.equal(sessionResetNeeded(state,withPilot()),false);
  assert.equal(sessionResetNeeded(withPilot(),withPilot({control_revision:'private-2'})),false);
  assert.equal(sessionResetNeeded(withPilot(),state),false);
  assert.equal(sessionResetNeeded(withPilot(),{...withPilot(),world_revision:'new-match'}),true);
});

const orders = '保护首都。\n不要向北方邻国宣战。';
const campaign = {commander:{orders},objective:'Conquest'};
const action = (name,args={}) => ({type:'function_call',name,arguments:JSON.stringify(args),call_id:name});
function exercise(seat=pilot,policy=campaign) {
  const sent=[], prompts=[];
  const rev = seat.control_revision ?? state.world_revision;
  const exchange=async (command,args,player,turn,revision)=>{
    assert.deepEqual([player,turn,revision],[seat.player,state.turn,rev]);
    sent.push(command);
    if (command==='brief') return {turn,me:player,world_revision:rev,campaign:policy};
    return {};
  };
  const play=(deadline)=>playTurn(seat,state.turn,exchange,async (model,input)=>{
    prompts.push(input[0].content);
    return {output:[action('build',{name:'Capital',item:'UNIT_ARCHER'}),action('ready')]};
  },()=>{},8,undefined,rev,deadline);
  return {sent,prompts,play};
}
test('strategic orders persist in the pilot briefing and stay out of diplomacy and opponent prompts',async()=>{
  assert.match(instructions,/overriding conquest/);
  for (const text of [orders,'']) {
    const run=exercise(pilot,{...campaign,commander:{orders:text}});
    await run.play();
    assert.deepEqual(run.sent,['brief','build','ready']);
    const prompt=run.prompts[0];
    assert.match(prompt,/PLAYER PILOT.*campaign.commander.orders/);
    assert.doesNotMatch(prompt,/Conquest|hegemony/);
    assert.ok(prompt.includes(JSON.stringify({orders:text})));
  }
  const opponent=exercise(seats[0]);
  await opponent.play();
  assert.doesNotMatch(opponent.prompts[0],/PLAYER PILOT|保护首都|commander/);
  assert.match(opponent.prompts[0],/hegemony/);
  assert.throws(()=>parseGameCall('pilot_return','{}'),/unavailable/);
});

test('expired budgets, missing authority and a final-city decision never auto-end the human turn',async()=>{
  for (const [policy,deadline,expected] of [
    [campaign,Date.now()-1,/timed out/], [{},undefined,/authorization/],
    [{...campaign,sovereignty:{tribute_ultimatum:{item:{kind:'city',last_city:true}}}},undefined,/Last-city/],
  ]) {
    const run=exercise(pilot,policy);
    await assert.rejects(run.play(deadline),expected);
    assert.deepEqual(run.sent,['brief']);
    assert.deepEqual(run.prompts,[]);
  }
});

test('a bridge-side revocation between polls stops the whole batch and never sends ready',async()=>{
  const sent=[];
  const exchange=async name=>{
    sent.push(name);
    if(name==='brief') return {me:pilot.player,turn:state.turn,world_revision:pilot.control_revision,campaign};
    throw Error('stale delegation or missing turn');
  };
  const decide=async()=>({output:[action('build',{name:'Capital',item:'UNIT_ARCHER'}),
    action('research',{tech:'TECH_BRONZE_WORKING'}),action('ready')]});
  await assert.rejects(playTurn(pilot,state.turn,exchange,decide,()=>{},8,undefined,pilot.control_revision),/stale delegation/);
  assert.deepEqual(sent,['brief','build']);
});

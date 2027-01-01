import assert from 'node:assert/strict';
import { test } from 'node:test';
import { playTurn } from './civai-runner.mjs';
import { rememberTrail, followTrails } from './scout-trail.mjs';

const seat = { player: 2, model: 'gpt-test' };
const scoutId = 41;
const openingTurn = 18;
const tileColumns = ['x', 'y', 'terrain', 'feature', 'resource', 'owner', 'flags', 'yields_fpc'];

for (const contact of [true,false]) {
  test('two explorers check the map between their moves, new contact = '+contact, async () => {
    const s = {
      turn: 11, me: 3, players:[{id:3,met:true}], foreign_seen:[],
      my_empire:{research:'TECH_MINING',cities:[{name:'Test',building:'Worker'}]},
      my_units:[1,2].map((id)=>({id,type:'UNIT_SCOUT',moves:120,damage:0,claimed:true,missions_queued:0,x:id,y:id})),
      briefing:{unavailable:[],events:[],chat:[],proposals:{open:[]},cities:[],research:null,
        tile_columns:tileColumns, tiles:[1,2].map((id)=>[id+1,id,'grass',null,null,-1,[],[]]),
        units:[1,2].map((id)=>({id,at:[id,id],moves:[[id+1,id]]}))},
    };
    const routes=new Map();
    const trails=[1,2].map((id)=>({id,at:[id,id],steps:[['E'],['E']]}));
    await rememberTrail(routes,trails,s,async()=>structuredClone(s));
    s.turn++;
    const moved=[];
    const result=await followTrails(routes.get(3),structuredClone(s),async (cmd,args)=>{
      if (cmd === 'brief') return structuredClone(s);
      assert.equal(cmd,'move');
      const {id,x,y}=args;
      moved.push(id);
      s.my_units[id-1].x=x;
      if (contact) s.briefing.events.push({kind:'first_contact'});
      return {id,now_at:[x,y],missions_queued:0};
    });
    assert.deepEqual(moved,contact?[1]:[1,2]);
    assert.equal(!!result.complete,!contact);
    assert.equal(!!result.next,!contact);
  });
}

function gameResponse(...orders) {
  return {
    output: orders.map(([name, args = {}], index) => ({
      type: 'function_call', call_id: `order-${index}`, name, arguments: JSON.stringify(args),
    })),
  };
}

function scoutGame() {
  const routes = new Map();
  const requests = [];
  const modelTurns = [];
  let position = [8, 10];

  async function run(turn, change = () => {}) {
    let movesLeft = 60;
    const snapshot = () => {
      const [x, y] = position;
      const tiles = [];
      const nearby = [];
      if (movesLeft) {
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            tiles.push([x + dx, y + dy, 'TERRAIN_GRASS', null, null, -1, [], [2, 0, 0]]);
            if (dx || dy) nearby.push([x + dx, y + dy]);
          }
        }
      }
      const state = {
        me: seat.player, turn, year: -4000 + turn * 40,
        players: [
          { id: seat.player, met: true, civ: 'China', era: 'ERA_ANCIENT', team: 2, barbarian: false },
          { id: 3, met: true, civ: 'Egypt', era: 'ERA_ANCIENT', team: 3, barbarian: false, at_war_with_me: false },
        ],
        my_empire: {
          research: 'TECH_BRONZE_WORKING', research_turns: 12 - (turn - openingTurn), gold: 5, gold_per_turn: 0,
          cities: [{
            name: 'Beijing', x: 4, y: 10, pop: 2, capital: true, building: 'Worker',
            build_turns: 10 - (turn - openingTurn), production_delegated: false,
            food_turns: 4, happy: 5, unhappy: 2, health: 5, unhealth: 2,
          }],
        },
        my_units: [{
          id: scoutId, type: 'UNIT_WARRIOR', x, y, land: -1, moves: movesLeft, max_moves: 60,
          damage: 0, level: 1, xp: 0, group: scoutId, automated: false, fortified: false,
          waiting: false, missions_queued: 0, job: '', claimed: true, target: null,
        }],
        foreign_seen: [],
        briefing: {
          research: null, cities: [], first_city_units: [],
          units: movesLeft ? [{ id: scoutId, at: [x, y], moves: nearby, actions: ['FORTIFY'] }] : [],
          tiles, tile_columns: tileColumns, proposals: { open: [] }, chat: [], events: [], unavailable: [],
        },
      };
      change(state);
      return state;
    };
    const exchange = async (command, args, player, gameTurn) => {
      assert.equal(player, seat.player);
      assert.equal(gameTurn, turn);
      requests.push({ turn, command, args: structuredClone(args) });
      if (command === 'brief') return snapshot();
      if (command === 'move') {
        const { id, x, y } = args;
        assert.equal(id, scoutId);
        assert.equal(movesLeft, 60);
        const legal = snapshot().briefing?.units?.[0]?.moves ?? [];
        assert(legal.some(([legalX, legalY]) => legalX === x && legalY === y));
        const from = position;
        position = [x, y];
        movesLeft = 0;
        return { id, from, now_at: position, target: position, moves_left: 0, missions_queued: 0 };
      }
      if (command === 'ready') return { ready: true };
      throw new Error(`Unexpected command ${command}.`);
    };
    const provider = async (model) => {
      assert.equal(model, seat.model);
      modelTurns.push(turn);
      if (modelTurns.length === 1) {
        return gameResponse(['move', {
          id: scoutId, x: 9, y: 10,
          trail: ['E,NE,SE', 'E,NE,SE', 'E,NE,SE'],
        }], ['ready']);
      }
      return gameResponse(['ready']);
    };
    await playTurn(seat, turn, exchange, provider, () => {}, 8, routes);
    assert.equal(requests.find((request) => request.turn === turn).command, 'brief');
    assert.equal(requests.filter((request) => request.turn === turn && request.command === 'ready').length, 1);
    assert.equal(requests.at(-1).command, 'ready');
  }

  return {
    run, modelTurns,
    moves: () => requests.filter(({ command }) => command === 'move').map(({ turn, args }) => {
      assert.equal(Object.hasOwn(args, 'trail'), false, 'trail stays in the model runner');
      return [turn, args.x, args.y];
    }),
  };
}

test('a scout follows the model’s ordered directions across consecutive quiet turns', async () => {
  const game = scoutGame();
  await game.run(openingTurn);
  await game.run(openingTurn + 1);
  await game.run(openingTurn + 2, (state) => {
    for (const scout of state.briefing.units) {
      const [x, y] = scout.at;
      scout.moves = scout.moves.filter(([tx, ty]) => tx !== x + 1 || ty !== y);
    }
  });
  assert.deepEqual(game.modelTurns, [openingTurn]);
  assert.deepEqual(game.moves(), [
    [openingTurn, 9, 10], [openingTurn + 1, 10, 10], [openingTurn + 2, 11, 11],
  ]);
});

const interruptions = [
  ['a visible foreign unit', (state) => {
    state.foreign_seen.push({ owner: 3, who: 'Hatshepsut', x: 10, y: 11, where: 'elsewhere', land: -1,
      units: ['Warrior'], war: false });
  }],
  ['war', (state) => { state.players[1].at_war_with_me = true; }],
  ['changed research', (state) => { state.my_empire.research = 'TECH_THE_WHEEL'; }],
  ['changed production', (state) => { state.my_empire.cities[0].building = 'Barracks'; }],
  ['missing briefing tiles', (state) => { delete state.briefing.tiles; }],
  ['a new diplomatic proposal', (state) => {
    state.briefing.proposals.open.push(`#3 (turn ${state.turn}): Hatshepsut asks for help: gold`);
  }],
  ['a new alliance invitation', (state) => {
    state.alliances=[{id:1,kind:'defense',members:[3],invited:[2],leader:-1}];
  }],
  ['an alliance order without a chat reminder', (state) => {
    state.alliances=[{id:1,kind:'both',members:[2,3],leader:3,
      orders:[{id:4,turn:state.turn,issuer:3,text:'Guard the pass.'}]}];
  }],
  ['a new chat message', (state) => {
    state.briefing.chat.push({ from: 'Hatshepsut of Egypt', to: 'Qin Shi Huang of China',
      turn: state.turn, time: '15:10:00', text: 'Greetings.' });
  }],
  ['a damaged scout', (state) => { state.my_units[0].damage = 14; }],
  ['no legal destination in the route', (state) => {
    for (const scout of state.briefing.units) scout.moves = scout.moves.filter(([x]) => x <= scout.at[0]);
  }],
];

for (const [reason, change] of interruptions) {
  test(`a scout asks the model again after ${reason}`, async () => {
    const game = scoutGame();
    await game.run(openingTurn);
    await game.run(openingTurn + 1, change);
    assert.deepEqual(game.modelTurns, [openingTurn, openingTurn + 1]);
    assert.deepEqual(game.moves(), [[openingTurn, 9, 10]]);
  });
}

test('a scout asks the model again after a gap in game turns', async () => {
  const game = scoutGame();
  await game.run(openingTurn);
  await game.run(openingTurn + 2);
  assert.deepEqual(game.modelTurns, [openingTurn, openingTurn + 2]);
  assert.deepEqual(game.moves(), [[openingTurn, 9, 10]]);
});

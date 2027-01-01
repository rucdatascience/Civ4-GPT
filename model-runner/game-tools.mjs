const text = { type: 'string' };
const number = { type: 'integer' };
const flag = { type: 'boolean' };
const words = { type: 'array', items: text };
const seats = { type: 'array', items: number, minItems:1, maxItems:17 };
const optional = (schema) => ({ anyOf: [schema, { type: 'null' }] });
const point = { x: number, y: number };
const unit = { id: number };
const town = { name: text };
const leader = { player: text };
const orbitFields = {
  status: [], build: ['city','kind'], launch: ['x','y'], strike: ['id'], deorbit: ['id'],
};
const allianceFields = {
  list: [], propose: ['kind','targets'], invite: ['id','targets'], accept: ['id'],
  decline: ['id'], leave: ['id'], vote: ['id','candidate'], order: ['id','text'],
};

const actions = {
  status: ['Review our empire and visible opponents.'],
  area: ['Read the revealed tiles and settlement sites around X, Y. North increases Y.', { ...point, r: optional(number) }],
  tile: ['Inspect one revealed tile.', point],
  city: ['Inspect a known city by its exact name.', town],
  player: ['Inspect a leader by name, civilization, or player number as text.', { name: text }],
  unit: ['Inspect one of our units.', unit],
  actions: ['List legal named orders for one of our units. Supply both target coordinates to check actions such as recon, ranged bombardment or airlift for that plot.', { ...unit, x: optional(number), y: optional(number) }],
  odds: ['Estimate an attack on the tile, optionally for a specific unit.', { ...point, id: optional(number) }],
  move: ['Move to x,y now. An attack requires attack=true. For each peacefully exploring scout or warrior, give up to three FUTURE turn steps in trail, each an ordered list of compass headings, e.g. ["NE,N,E","E,NE,SE","SE,E,S"]. Use null for other moves.', { ...unit, ...point, stack: optional(flag), attack: optional(flag), trail: optional(words) }],
  do: ['Issue a named order returned by actions, such as FOUND, FORTIFY or BUILD_FARM. Use x and y for a tile and unit for a friendly unit target.', { ...unit, action: text, x: optional(number), y: optional(number), unit: optional(number), target: optional(text), queue: optional(flag), stack: optional(flag) }],
  research: ['List currently legal technologies if tech is null. Otherwise choose or queue that technology.', { tech: optional(text), queue: optional(flag) }],
  build: ['Set item in a city by name or use "@new" for the city just founded in place. A null item lists production options. Set queue or check only if needed.', { ...town, item: optional(text), queue: optional(flag), first: optional(flag), check: optional(flag) }],
  orbit: ['Orbital operations. status reads the panel. build(city ID, kind) pauses current production until complete. launch(x,y) spends one satellite for continuous vision. strike(id) spends one ASAT on a wartime target. deorbit(id) permanently destroys your own satellite without refund. Null all unused fields.', {
    op: {type:'string',enum:Object.keys(orbitFields)}, city:optional(number),
    kind:optional({type:'string',enum:['satellite','asat']}), x:optional(number), y:optional(number), id:optional(number),
  }],
  hurry: ['Inspect hurry options, or use buy or whip with how.', { ...town, how: optional(text) }],
  work: ['Manage citizens. Enter the city name words followed by X Y, specialist and count (+1), or auto. City name alone shows assignments.', { words }],
  budget: ['With null show budget, or set slider pairs e.g. ["research","70","gold","30"].', { set: optional(words) }],
  civics: ['Inspect civics if names is null, or adopt the listed civics.', { names: optional(words) }],
  religion: ['Inspect state religion if name is null, or adopt this religion. Use "none" to drop it.', { name: optional(text) }],
  rules: ['Read the Civilopedia for an item, optionally show the tech path.', { name: text, path: optional(flag) }],
  chat: ['Read the latest messages delivered to our leader.', { count: optional(number) }],
  say: ['Send in-game diplomatic text. For a private message use the known player slot as text in to (e.g. "0"). Use null only for public chat.', { text, to: optional(text) }],
  group_say: ['Group chat. Choose exactly one audience: targets (other seat IDs), alliance (current members only) or all=true (@all, all met chat leaders). Null unused fields. A mention cannot widen the audience.', {
    text, targets:optional(seats), alliance:optional(number), all:optional(flag),
  }],
  alliance: ['List your pacts, propose(kind,targets), invite(id,targets), accept/decline/leave(id), vote(id,candidate) or issue a leader order(id,text). Targets are other seat IDs. Null unused fields.', {
    op:{type:'string',enum:Object.keys(allianceFields)}, id:optional(number),
    kind:optional({type:'string',enum:['defense','offense','both']}), targets:optional(seats),
    candidate:optional(number), text:optional(text),
  }],
  relations: ['Read known diplomatic relations.'],
  proposals: ['Read incoming deals, requests, elections, events and free technology choices.'],
  answer: ['Answer a proposal ID. Use yes/no, the displayed option, or its number as text.', { id: number, answer: text }],
  tradeable: ['Review the legal items for a trade with the known player.', leader],
  offer: ['Offer a deal based on tradeable. Use gold:<amount>, gold_per_turn:<amount>, tech:<name>, resource:<name>, city:<name>, war:<player>, peace_with:<player>, or a bare treaty name such as open_borders, vassal, surrender or peace. Omit explanations shown in parentheses.', { ...leader, give: words, get: words }],
  offers: ['Review unanswered outbound deals.'],
  deals: ['Read ongoing deals.'],
  cancel: ['Cancel a deal. For peaceful independence use the exact subject.deal number as text when can_leave is true.', { what: text }],
  release_vassal: ['As master, grant peaceful independence now, even under capitulation. Copy deal and subject from the same sovereignty.releases entry.', { deal: number, subject: number }],
  demand_tribute: ['Demand from one sovereignty.releases entry. Copy id for one demand_items row or ids for multiple distinct city rows. Set the unused field to null. The subject chooses full compliance or war.', {
    deal: number, subject: number, kind: { type:'string', enum:['city','resource','gold','tech'] },
    id: optional(number), ids: optional({type:'array',items:number}),
  }],
  answer_tribute: ['Answer sovereignty.tribute_ultimatum by token. Comply transfers all requested assets. Revolt means independence and war. Only set confirm_elimination=true to surrender your last city and end your civilization. Otherwise use null.', { token:text, choice:{ type:'string', enum:['comply','revolt'] }, confirm_elimination:optional(flag) }],
  revolt: ['As a subject, break your vassal treaty and declare WAR on your master. Use subject.deal and master slot subject.other only when armed_revolt is true. No peaceful-release requirement.', { deal: number, master: number }],
  war: ['Declare war against a known leader. Set check=true to preview only.', { ...leader, check: optional(flag) }],
  raze: ['Raze one of our recently captured cities, if allowed.', town],
  espionage: ['Review espionage with both fields null, or provide both a known leader and its spending weight.', { leader: optional(text), weight: optional(number) }],
  victory: ['Read victory conditions and progress.'],
  spaceship: ['Review the space race screen, or launch if launch=true and we can launch.', { launch: optional(flag) }],
  votes: ['Review current voting bodies. Use proposals and answer to respond to a vote.'],
  ready: ['End our civilization’s turn after issuing the necessary game orders.'],
};

export const gameTools = Object.entries(actions).map(([name, [description, properties = {}]]) => ({
  type: 'function',
  name,
  description,
  strict: true,
  parameters: { type: 'object', properties, required: Object.keys(properties), additionalProperties: false },
}));

function matches(value, schema) {
  if (schema.anyOf) return schema.anyOf.some((option) => matches(value, option));
  if (schema.enum && !schema.enum.includes(value)) return false;
  switch (schema.type) {
    case 'null': return value === null;
    case 'integer': return Number.isSafeInteger(value) && value >= 0 && value <= 2_147_483_647;
    case 'boolean': return typeof value === 'boolean';
    case 'string': return typeof value === 'string' && value.length <= 480 && !/[\u0000-\u001f\u007f]/.test(value);
    case 'array': return Array.isArray(value) && value.length >= (schema.minItems ?? 0) &&
      value.length <= (schema.maxItems ?? 20) && value.every((item) => matches(item, schema.items));
    default: return false;
  }
}

export function parseGameCall(name, input) {
  if (!Object.hasOwn(actions, name)) throw new Error('That game command is unavailable.');
  const args = JSON.parse(input);
  if (!args || Array.isArray(args) || typeof args !== 'object') throw new Error('Arguments must be an object.');
  const [, properties = {}] = actions[name];
  for (const field of Object.keys(args)) {
    if (!Object.hasOwn(properties, field) || !matches(args[field], properties[field])) throw new Error(`Invalid argument: ${field}.`);
  }
  for (const [field, schema] of Object.entries(properties)) {
    if (!schema.anyOf && !Object.hasOwn(args, field)) throw new Error(`Missing argument: ${field}.`);
  }
  const result = Object.fromEntries(Object.entries(args).filter(([, value]) => value !== null));
  if (name === 'orbit') {
    const fields = orbitFields[result.op];
    if (Object.keys(result).length !== 1 + fields.length || !fields.every(key => Object.hasOwn(result,key)))
      throw new Error('Use only the fields for this orbital operation: '+['op', ...fields].join(', ')+'.');
  }
  if (name === 'alliance' || name === 'group_say') {
    if (name === 'alliance') {
      const fields = allianceFields[result.op];
      if (Object.keys(result).length !== 1 + fields.length || !fields.every(key => Object.hasOwn(result,key)))
        throw new Error('Use only these alliance fields: '+['op', ...fields].join(', ')+'.');
    } else if (Object.keys(result).length !== 2 || result.all === false) {
      throw new Error('Specify exactly one group audience: targets, alliance or all=true.');
    }
    if (result.targets && (result.targets.some(id=>id>17) || new Set(result.targets).size !== result.targets.length))
      throw new Error('Use distinct known seat IDs from 0 to 17.');
    if (result.id === 0 || result.alliance === 0 || result.candidate > 17)
      throw new Error('Use the current alliance ID and a valid candidate seat.');
    if (result.text !== undefined && !result.text.trim()) throw new Error('Empty group message or order.');
  }
  if (name === 'build' && result.item === undefined) result.item = '';
  if (name === 'demand_tribute') {
    const {id,ids,kind} = result;
    if (ids === undefined ? id === undefined :
      id !== undefined || kind !== 'city' || ids.length < 2 || new Set(ids).size !== ids.length)
      throw new Error('Use one id or a list of at least two distinct city ids from the same treaty.');
  }
  if (name === 'answer_tribute' && !/^[A-Za-z0-9]+$/.test(result.token)) throw new Error('Use the exact current ultimatum token.');
  if (name === 'answer_tribute' && result.confirm_elimination === false) delete result.confirm_elimination;
  if (name === 'chat' && result.count !== undefined && (result.count < 1 || result.count > 40)) throw new Error('Use a chat count from 1 to 40.');
  if (name === 'area' && result.r !== undefined && (result.r < 1 || result.r > 12)) throw new Error('Use a map radius from 1 to 12.');
  if (name === 'espionage' && (Boolean(result.leader) !== (result.weight !== undefined))) throw new Error('Provide both the leader and weight or neither.');
  if (name === 'espionage' && result.weight > 100_000) throw new Error('Use an espionage weight from 0 to 100,000.');
  if (['actions', 'do'].includes(name) && (result.x === undefined) !== (result.y === undefined)) throw new Error('Supply both coordinates.');
  if (name === 'do' && !/^[A-Za-z0-9_]{1,70}$/.test(result.action)) throw new Error('Use an action name from the unit’s action list.');
  return result;
}

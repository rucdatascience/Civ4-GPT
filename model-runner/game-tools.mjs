const text = { type: 'string' };
const number = { type: 'integer' };
const flag = { type: 'boolean' };
const words = { type: 'array', items: text };
const optional = (schema) => ({ anyOf: [schema, { type: 'null' }] });
const point = { x: number, y: number };
const unit = { id: number };
const town = { name: text };
const leader = { player: text };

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
  hurry: ['Inspect hurry options, or use buy or whip with how.', { ...town, how: optional(text) }],
  work: ['Manage citizens. Enter the city name words followed by X Y, specialist and count (+1), or auto. City name alone shows assignments.', { words }],
  budget: ['With null show budget, or set slider pairs e.g. ["research","70","gold","30"].', { set: optional(words) }],
  civics: ['Inspect civics if names is null, or adopt the listed civics.', { names: optional(words) }],
  religion: ['Inspect state religion if name is null, or adopt this religion. Use "none" to drop it.', { name: optional(text) }],
  rules: ['Read the Civilopedia for an item, optionally show the tech path.', { name: text, path: optional(flag) }],
  chat: ['Read the latest messages delivered to our leader.', { count: optional(number) }],
  say: ['Send in-game diplomatic text. For a private message use the known player slot as text in to (e.g. "0"). Use null only for public chat.', { text, to: optional(text) }],
  relations: ['Read known diplomatic relations.'],
  proposals: ['Read incoming deals, requests, elections, events and free technology choices.'],
  answer: ['Answer a proposal ID. Use yes/no, the displayed option, or its number as text.', { id: number, answer: text }],
  tradeable: ['Review the legal items for a trade with the known player.', leader],
  offer: ['Offer a deal based on tradeable. Use gold:<amount>, gold_per_turn:<amount>, tech:<name>, resource:<name>, city:<name>, war:<player>, peace_with:<player>, or a bare treaty name such as open_borders, vassal, surrender or peace. Omit explanations shown in parentheses.', { ...leader, give: words, get: words }],
  offers: ['Review unanswered outbound deals.'],
  deals: ['Read ongoing deals.'],
  cancel: ['Cancel a deal. For peaceful independence use the exact subject.deal number as text when can_leave is true.', { what: text }],
  release_vassal: ['As master, grant peaceful independence now, even under capitulation. Copy deal and subject from the same sovereignty.releases entry.', { deal: number, subject: number }],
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
  switch (schema.type) {
    case 'null': return value === null;
    case 'integer': return Number.isSafeInteger(value) && value >= 0 && value <= 2_147_483_647;
    case 'boolean': return typeof value === 'boolean';
    case 'string': return typeof value === 'string' && value.length <= 480 && !/[\u0000-\u001f\u007f]/.test(value);
    case 'array': return Array.isArray(value) && value.length <= 20 && value.every((item) => matches(item, schema.items));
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
  if (name === 'build' && result.item === undefined) result.item = '';
  if (name === 'chat' && result.count !== undefined && (result.count < 1 || result.count > 40)) throw new Error('Use a chat count from 1 to 40.');
  if (name === 'area' && result.r !== undefined && (result.r < 1 || result.r > 12)) throw new Error('Use a map radius from 1 to 12.');
  if (name === 'espionage' && (Boolean(result.leader) !== (result.weight !== undefined))) throw new Error('Provide both the leader and weight or neither.');
  if (name === 'espionage' && result.weight > 100_000) throw new Error('Use an espionage weight from 0 to 100,000.');
  if (['actions', 'do'].includes(name) && (result.x === undefined) !== (result.y === undefined)) throw new Error('Supply both coordinates.');
  if (name === 'do' && !/^[A-Za-z0-9_]{1,70}$/.test(result.action)) throw new Error('Use an action name from the unit’s action list.');
  return result;
}

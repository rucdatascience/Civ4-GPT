import { allianceDecisionDue, visibleAlliances } from './turn-priority.mjs';

// These orders belong only to the running match. A new game, reload, skipped
// turn, stale briefing, or a changed tactical situation discards them.
const bearing = /^([NS][EW]?|[EW])$/;
const same = (a, b) => a?.length === 2 && a[0] === b[0] && a[1] === b[1];

export function trailCandidate(args, trail, result) {
  if (args.attack || args.stack || !Array.isArray(trail) || !trail.length || trail.length > 3 ||
      result?.id !== args.id || !same(result.now_at, [args.x,args.y]) ||
      result.missions_queued !== 0 || result.when) return;
  const steps = trail.map((entry) => entry.toUpperCase().split(',').map((word) => word.trim()));
  if (steps.some((step) => step.length > 3 || !step.every((d) => bearing.test(d)))) return;
  return { id: args.id, at: [args.x,args.y], steps };
}

function quietPosition(state, trails) {
  const { briefing: b, my_units: units, my_empire: empire, players, foreign_seen: seen } = state;
  if (!units?.length || !players?.length || seen?.length !== 0 || allianceDecisionDue(state) ||
      players.some((p) => p.at_war_with_me) || b?.unavailable?.length !== 0 ||
      b.events?.length !== 0 || b.chat?.length !== 0 || b.proposals?.open?.length !== 0 ||
      b.cities?.length !== 0 || b.research != null || !empire?.research ||
      empire.research === 'NONE' || !empire.cities?.length ||
      empire.cities.some((c) => !c.building || c.production_delegated) ||
      (empire.gold_per_turn < 0 && empire.gold + empire.gold_per_turn < 0)) return;
  const roster = [];
  let matched = 0;
  for (const u of units) {
    if (u.damage !== 0 || u.automated || !u.claimed) return;
    const route = trails.find((t) => t.id === u.id);
    if (route) {
      if (!['UNIT_WARRIOR','UNIT_SCOUT'].includes(u.type) ||
          !same(route.at,[u.x,u.y]) || u.fortified || u.waiting || u.job ||
          u.missions_queued !== 0 || (u.target && !same(u.target,route.at))) return;
      matched++;
      roster.push([u.id,u.type,u.level,u.xp]);
    } else {
      // Only pre-existing, still active fortifications and worker jobs may continue.
      if (!(u.fortified && u.waiting) && !(u.type === 'UNIT_WORKER' && u.job && u.missions_queued > 0)) return;
      roster.push([u.id,u.type,u.x,u.y,u.level,u.xp,u.fortified,String(u.job).split(':')[0]]);
    }
  }
  if (matched !== trails.length) return;
  return JSON.stringify([
    state.me, roster, empire.research,
    empire.cities.map((c) => [c.name,c.x,c.y,c.pop,c.building,c.happy,c.unhappy,c.health,c.unhealth]),
    players.filter((p) => p.met).map((p) => [p.id,p.team,p.leader,p.era,p.state_religion]),
    visibleAlliances(state).map(p=>[p.id,p.kind,p.members,p.leader,p.votes]),
  ]);
}

export async function rememberTrail(routes, trails, state, execute) {
  if (!routes || !trails?.length || trails.length > 6 || state.foreign_seen?.length || state.players?.some((p) => p.at_war_with_me)) return;
  // Founding the capital changes the initial unit list and starts production.
  // Save the confirmed post-order situation, never infer it from intended orders.
  const after = await execute('brief');
  if (after?.me !== state.me || after.turn !== state.turn) return;
  const signature = quietPosition(after, trails);
  if (signature) routes.set(state.me, { trails, signature, turn: state.turn+1 });
}

function nextStep(route, state) {
  const b = state.briefing;
  const u = state.my_units.find((unit) => unit.id === route.id);
  if (!u || u.moves <= 0 || !Array.isArray(b.tiles)) return;
  const card = b.units?.find((unit) => unit.id === u.id);
  if (!card || !same(card.at,route.at) || !Array.isArray(card.moves)) return;
  if (b.tile_columns?.slice(0,7).join(',') !== 'x,y,terrain,feature,resource,owner,flags') return;
  // Use only listed compass priorities. Do not extrapolate into fog or across
  // a map seam, choose a replacement path, start combat, or move a group.
  for (const heading of route.steps[0]) {
    const x = u.x + Number(heading.includes('E')) - Number(heading.includes('W'));
    const y = u.y + Number(heading.includes('N')) - Number(heading.includes('S'));
    if (!card.moves.some((xy) => same(xy,[x,y]))) continue;
    const tile = b.tiles.find((t) => t[0] === x && t[1] === y);
    if (!tile || ![-1,state.me].includes(tile[5]) || !Array.isArray(tile[6]) ||
        tile[6].some((flag) => ['fog','city','peak'].includes(flag))) continue;
    return { id:u.id, x, y };
  }
}

export async function followTrails(plan, state, execute) {
  const moved = [];
  const stop = () => ({ state, moved });
  if (!plan || state.turn !== plan.turn || !plan.signature ||
      plan.signature !== quietPosition(state,plan.trails) ||
      !plan.trails.every((route) => nextStep(route,state))) return stop();
  const refresh = async () => {
    const latest = await execute('brief');
    if (latest.turn !== state.turn || latest.me !== state.me) throw new Error('Stale exploration turn.');
    state = latest;
  };
  const trails = [...plan.trails];
  for (let i=0; i<trails.length; i++) {
    // A previous move may reveal a rival, a village or a new unit.
    if (i) {
      await refresh();
      if (plan.signature !== quietPosition(state,trails)) return stop();
    }
    const route = trails[i];
    const step = nextStep(route,state);
    if (!step) return stop();
    let result;
    try {
      result = await execute('move', step);
    } catch (error) {
      if (!/can't go to|would attack|no such tile/i.test(error.message)) throw error;
      await refresh();
      return stop();
    }
    moved.push(step.id);
    if (result?.id !== step.id || !same(result.now_at,[step.x,step.y]) || result.missions_queued !== 0 || result.when) {
      await refresh();
      return stop();
    }
    trails[i] = { ...route, at:result.now_at, steps:route.steps.slice(1) };
  }
  const next = trails.every((t) => t.steps.length) ? { trails, signature:plan.signature, turn:state.turn+1 } : undefined;
  return { state, moved, complete:true, next };
}

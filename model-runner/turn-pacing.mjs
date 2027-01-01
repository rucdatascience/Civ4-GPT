// Model budgets apply to a seat after admission. A retry shares the original
// deadline. A model timer must never race an outstanding engine command.
export function turnBudget(state, effort) {
  const brief = state.briefing ?? {};
  const units = Math.max(state.my_units?.length ?? 0, brief.units?.length ?? 0);
  const cities = Math.max(state.my_empire?.cities?.length ?? 0, brief.cities?.length ?? 0);
  const load = units + 2 * cities;
  const politics = state.campaign?.sovereignty;
  const crisis = politics?.crisis || politics?.subject || politics?.tribute_ultimatum;
  if (load >= 48 || (load >= 28 && effort === 'ultra') || crisis)
    return { total:120_000, opening:60_000, followUp:45_000 };
  if (load >= 20 || (load >= 10 && effort !== 'low'))
    return { total:90_000, opening:50_000, followUp:38_000 };
  return { total:60_000, opening:40_000, followUp:30_000 };
}

// Only allow a retry after confirmed read-only calls. Unknown commands,
// including ambiguous citizen assignments, are treated as writes.
export function inspection(command, args) {
  switch (command) {
    case 'status': case 'player': case 'area': case 'tile': case 'unit': case 'city':
    case 'actions': case 'odds': case 'rules': case 'chat': case 'relations':
    case 'proposals': case 'tradeable': case 'offers': case 'deals':
    case 'victory': case 'votes': return true;
    case 'build': return args.check === true || !args.item;
    case 'orbit': return args.op === 'status';
    case 'alliance': return args.op === 'list';
    case 'research': return args.tech == null;
    case 'budget': return args.set == null;
    case 'civics': return args.names == null;
    case 'religion': return args.name == null;
    case 'hurry': return args.how == null;
    case 'espionage': return args.leader == null && args.weight == null;
    case 'war': return args.check === true;
    case 'spaceship': return !args.launch;
    default: return false;
  }
}

// Adjust only admission to a new ordinary turn. Already running seats
// finish their work. Live diplomatic requests do not wait behind the queue.
export function createTurnPacer(seats) {
  const max = Math.max(1, Math.min(9, seats));
  const min = Math.min(3, max);
  let limit = Math.min(6, max);
  let samples = 0, slow = 0, fast = 0, timeouts = 0;
  return {
    get limit() { return limit; },
    observe(elapsed, timedOut, allowance) {
      // Do not interpret a small remainder of the seat budget as overload.
      if (allowance < 10_000) return;
      samples++;
      if (timedOut) timeouts++;
      if (elapsed >= 23_000) slow++;
      if (!timedOut && elapsed <= 14_000) fast++;
      if (samples < 8) return;
      if (timeouts >= 2 || slow >= 4) limit = Math.max(min, limit - 1);
      else if (timeouts === 0 && fast >= 6 && slow === 0) limit = Math.min(max, limit + 1);
      samples = slow = fast = timeouts = 0;
    },
  };
}

// Rotate which leaders get first access without changing seat identities.
export function turnOrder(seats, turn) {
  if (seats.length < 2 || !Number.isSafeInteger(turn)) return seats;
  const start = turn % seats.length;
  return seats.slice(start).concat(seats.slice(0, start));
}

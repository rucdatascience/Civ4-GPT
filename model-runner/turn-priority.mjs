// This is guidance for the leader, never a source of automatic game orders.
export const priorityInstructions = [
  'Normal turns only: your first reply may be your only one. Issue useful, time-critical orders first, including urgent diplomacy.',
  'Prefer one batch in execution order ending with ready. Use listed choices directly. Never spend the whole reply on lookups when you can act safely.',
  'If a decision requires missing facts, issue independent orders now, then append only essential queries (aim for 1–3) without ready. Use their results to finish the remaining orders.',
].join(' ');

// Reuse the seat's visible menus. Only counts and numeric unit IDs go into
// the reminder. Names, chat and proposals stay in the untrusted game data.
const list = value => Array.isArray(value) ? value : [];
const hasOptions = value => list(value).length > 0;

// Only the current seat's roster can authenticate an order. Replayed chat,
// historical notices and partially visible invitations cannot do this.
export function visibleAlliances({alliances,me,turn}) {
  if (!Number.isSafeInteger(me) || me < 0) return [];
  const visible = [];
  for (const pact of list(alliances)) {
    if (!Number.isSafeInteger(pact?.id) || pact.id <= 0) continue;
    const members = list(pact.members), invited = list(pact.invited);
    const {id,kind,leader} = pact;
    if (!members.includes(me)) {
      if (invited.includes(me)) visible.push({id,kind,members,invited:[me],leader});
      continue;
    }
    const orders = list(pact.orders).filter(order =>
      members.includes(leader) && order?.issuer === leader && Number.isSafeInteger(order.turn) &&
      order.turn <= turn && turn <= Math.min(order.turn+2, order.expires ?? order.turn+2));
    visible.push({...pact,orders});
  }
  return visible;
}

export function alliancePriorities(state) {
  const pacts = visibleAlliances(state);
  if (!pacts.length) return '';
  const member = pacts.filter(p=>p.members.includes(state.me));
  const hints = [];
  if (member.some(p=>p.leader !== state.me && p.orders.length))
    hints.push('Prioritize current alliances[].orders for your role. Act this turn within the charter, game rules and any higher PLAYER PILOT guidance. Report verifiable progress or the specific blocker via group_say to that alliance only. Never claim an unconfirmed result or repeat a completed order.');
  if (member.length < pacts.length)
    hints.push('Resolve each current invitation with alliance accept or decline. Check rival incentives, the cost of failed aid and verifiable contributions first.');
  if (member.some(p=>p.members.length > 1 && p.leader === -1 && p.votes?.[state.me] == null))
    hints.push('Vote for a credible member to lead. A strict majority elects or replaces the leader.');
  if (member.some(p=>p.members.length > 1 && p.leader === state.me))
    hints.push('As elected leader, issue concrete, coordinated alliance orders when useful. Assign roles by seat and avoid duplicate orders.');
  return hints.join(' ');
}

export function allianceDecisionDue(state) {
  return visibleAlliances(state).some(p =>
    !p.members.includes(state.me) || p.orders.length ||
    (p.members.length > 1 && p.leader === -1 && p.votes?.[state.me] == null));
}

const lastCity = item=>item?.kind==='city' && item.last_city===true;

export function tributePriority(demand) {
  const start = 'First resolve campaign.sovereignty.tribute_ultimatum using answer_tribute and its exact token. ';
  if (lastCity(demand.item)) return start +
    'This is your LAST CITY. Compliance permanently eliminates your civilization. Strongly prefer revolt and war if there is any credible path to survival. Assess nearby defenders, terrain, reserves, production, finances and whether allies can actually arrive in time. If survival is realistically hopeless and resistance would needlessly cost civilian lives, you may choose comply with confirm_elimination=true in both the initial order and its review. Decide independently.';
  const count = list(demand.item?.cities).length;
  if (count > 1) return start + 'Comply cedes all '+count+' cities together and retains protection. Revolt keeps them and starts a war for independence. Compare the combined loss of production, resources and defensive positions with your odds of survival in war.';
  return start + 'Choose comply to transfer the item and retain protection, or revolt for independence and immediate war. Weigh the cost to your recovery against military odds, retaliation and reliable allies. Only this formal order settles the demand.';
}

export function turnPriorities(state) {
  const brief = state?.briefing ?? {};
  const missing = new Set(list(brief.unavailable));
  const units = missing.has('units') ? [] : list(brief.units).filter(u =>
    Number.isSafeInteger(u?.id) && u.id >= 0 && (hasOptions(u.actions) || hasOptions(u.moves)));
  const cities = missing.has('cities') ? [] : list(brief.cities).filter(city =>
    city?.name && [city.units, city.buildings, city.projects, city.processes].some(hasOptions));
  const research = missing.has('research') ? null : brief.research;
  const hints = [];
  const politics = state?.campaign?.sovereignty;
  if (politics?.tribute_ultimatum) hints.push(tributePriority(politics.tribute_ultimatum));
  else if (politics?.crisis || politics?.subject)
    hints.push('Review sovereignty and immediate threats before committing forces.');
  const obligations = alliancePriorities(state ?? {});
  if (obligations) hints.push(obligations);
  const options = list(politics?.releases).filter(r=>hasOptions(r.demand_items) && !r.demand_pending);
  if (options.length)
    hints.push('Consider demand_tribute only when the gain justifies risking a revolt and weakening your subject. For one item, copy kind and id from demand_items. Gold is a lump sum, resources a supply deal. Wait for their decision.');
  if (options.some(r=>r.demand_items.filter(i=>i.kind==='city' && !i.last_city && !i.capital).length>1))
    hints.push('For multiple cities from one subject, use kind=city and ids from that same menu in a single ultimatum. Weigh the greater risk of revolt.');
  if (options.some(r=>r.demand_items.some(lastCity)))
    hints.push('Demanding a last_city eliminates that subject if they comply. Expect desperate resistance. Weigh the value of an intact ally, alternative tribute and the human cost of war before risking it.');
  if (units.some(u => list(u.actions).includes('FOUND')))
    hints.push('If founding here, do FOUND before build with name="@new".');
  if (cities.length)
    hints.push('For each idle city in briefing.cities ('+cities.length+'), build using its name and an item from its own menu.');
  const orbit = state?.orbit;
  if (orbit?.tech && hasOptions(orbit.cities))
    hints.push('Consider orbit build in one suitable city instead of a normal build. Preserve active projects.');
  if (orbit?.satellites > 0)
    hints.push('Consider orbit launch over a strategic blind spot. Avoid overlapping existing coverage.');
  if (orbit?.asat > 0 && list(orbit.targets).some(t=>t.war))
    hints.push('Consider orbit strike on enemy surveillance exposing your plans. Use the wartime satellite ID.');
  if (hasOptions(orbit?.own) || hasOptions(orbit?.targets))
    hints.push('You may demand removal via private say with ID and coordinates. Judge demands independently. Only confirm removal after successful deorbit, then say.');
  if (hasOptions(orbit?.own))
    hints.push('Check briefing.chat for withdrawal requests and your reply. Chat alone changes nothing. Decide whether to honor it this turn. Verify the owner, ID and location before using orbit deorbit.');
  if (hasOptions(research?.can_research))
    hints.push('Choose research.tech from briefing.research.can_research'+(research.after_founding ? ' after founding' : '')+'.');
  if (units.length)
    hints.push('For IDs '+units.slice(0,6).map(u=>u.id).join(',')+' in briefing.units, consider do from actions or a non-attack move from moves.');
  return hints.join(' ');
}

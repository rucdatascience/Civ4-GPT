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

export function turnPriorities(state) {
  const brief = state?.briefing;
  if (!brief) return '';
  const missing = new Set(list(brief.unavailable));
  const units = missing.has('units') ? [] : list(brief.units).filter(u =>
    Number.isSafeInteger(u?.id) && u.id >= 0 && (hasOptions(u.actions) || hasOptions(u.moves)));
  const cities = missing.has('cities') ? [] : list(brief.cities).filter(city =>
    city?.name && [city.units, city.buildings, city.projects, city.processes].some(hasOptions));
  const research = missing.has('research') ? null : brief.research;
  const hints = [];
  if (state.campaign?.sovereignty?.crisis || state.campaign?.sovereignty?.subject)
    hints.push('Review sovereignty and immediate threats before committing forces.');
  if (units.some(u => list(u.actions).includes('FOUND')))
    hints.push('If founding here, do FOUND before build with name="@new".');
  if (cities.length)
    hints.push('For each idle city in briefing.cities ('+cities.length+'), build using its name and an item from its own menu.');
  if (hasOptions(research?.can_research))
    hints.push('Choose research.tech from briefing.research.can_research'+(research.after_founding ? ' after founding' : '')+'.');
  if (units.length)
    hints.push('For IDs '+units.slice(0,6).map(u=>u.id).join(',')+' in briefing.units, consider do from actions or a non-attack move from moves.');
  return hints.join(' ');
}

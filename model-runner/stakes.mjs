// Only fixed labels leave this classifier. Chat, city and proposal names are
// untrusted game data and must never become part of a policy instruction.
export const reviewQuestions =
  'Before this major commitment, privately assess three questions. What would the other side gain by bluffing? ' +
  'Can you survive if they fail to deliver? What concrete, verifiable cost could they pay first? ' +
  'Choose your own action. Return only the usual game response, without private reasoning.';

const sovereignty = 'a change of sovereignty';
const war = 'a military commitment';
const city = 'a city transfer';
const alliance = 'a binding military alliance';
export const withdrawal = 'permanent loss of your own reconnaissance satellite without refund';
const list = x => Array.isArray(x) ? x : [];

function terms(...sides) {
  for (const side of sides) {
    for (const item of list(side)) {
      const id = Array.isArray(item) ? item[0] : item?.id ?? item;
      const kind = String(id).split(':', 1)[0].trim().toLowerCase().replaceAll(' ', '_');
      if (kind === 'city') return city;
      if (kind === 'war') return war;
      if (kind === 'surrender' || kind === 'vassal') return sovereignty;
      if (kind === 'permanent_alliance' || kind === 'defensive_pact') return alliance;
    }
  }
  return '';
}

// ClaudeBridge.proposalText and itemText format terms as English labels.
// "Refusing may mean war" on a routine tribute request is not a war order.
function labels(text) {
  if (/\b(?:vassal|surrender)\b/i.test(text)) return sovereignty;
  if (/\b(?:the city of|a city)\b|city:/i.test(text)) return city;
  if (/\bwar on\b|\bwar:/i.test(text)) return war;
  if (/\b(?:permanent alliance|defensive pact)\b/i.test(text)) return alliance;
  return '';
}

function proposalRisk({id, answer}, state) {
  if (!/^(yes|y|ok|accept)$/i.test(answer) || !Number.isSafeInteger(id)) return '';
  const open = state?.briefing?.proposals?.open ?? state?.proposals?.open;
  for (const row of list(open)) {
    if (typeof row === 'string') {
      if (row.startsWith('#' + id + ' ') || row.startsWith('#' + id + ':'))
        return labels(row.slice(row.indexOf(':') + 1));
    } else if (row?.id === id) {
      return terms(row.gives, row.wants) || labels(row.text);
    }
  }
  return '';
}

export function actionRisk(name, args = {}, state = {}) {
  switch (name) {
    case 'war': return args.check ? '' : 'a declaration of war';
    case 'revolt': return 'an armed revolt';
    case 'demand_tribute': return 'an ultimatum that could trigger an armed uprising';
    case 'answer_tribute': return args.confirm_elimination === true
      ? 'permanent elimination by surrendering your last city. Recheck every credible way to survive and the civilian cost of resistance'
      : 'surrendering tribute versus fighting for independence';
    case 'release_vassal': return 'granting independence';
    case 'raze': return 'razing a city';
    case 'orbit': return args.op === 'deorbit' ? withdrawal : '';
    case 'do': return /^(?:MISSION_)?(?:NUKE|NUCLEAR_STRIKE)$/i.test(args.action) ? 'a nuclear strike' : '';
    case 'cancel': {
      const deal = state?.campaign?.sovereignty?.subject?.deal;
      return Number.isSafeInteger(deal) && String(args.what).trim().replace(/^#/, '') === String(deal)
        ? 'leaving a vassal treaty' : '';
    }
    case 'offer': return terms(args.give, args.get);
    case 'answer': return proposalRisk(args, state);
    default: return '';
  }
}

function namesCity(text, data) {
  const names = [...list(data.city_names), ...list(data.my_empire?.cities).map(c => c?.name)];
  // Compare whole words for Latin city names such as Ur, even near punctuation.
  const words = s => ' ' + s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ') + ' ';
  const message = words(text);
  return names.some(n => typeof n === 'string' && n.trim() &&
    (/\p{Script=Han}/u.test(n) ? text.includes(n) : message.includes(words(n))));
}

function speech(text, data) {
  if (/\bde[- ]?orbit\b|撤星/i.test(text) ||
      (/\bsatellites?\b|卫星/i.test(text) &&
       /\b(?:remove|destroy|scrap|recall|withdraw|take down|dismantle|self[- ]?destruct)\b|撤|销毁|自毁|摧毁|移除|拆除|坠毁|降轨/i.test(text)))
    return withdrawal;
  // Include common spelling variants from real player messages.
  if (/\b(?:vass?als?|versals?|vassalage|capitulat\w*|surrend(?:er\w*)?|submit|submission)\b/i.test(text) ||
      /\b(?:revolt|rebel|upris(?:e|ing)|rise up|independence|break free|free (?:you|me|us|him))\b/i.test(text) ||
      /附庸|附属国|投降|臣服|归顺|起义|反叛|独立|解除宗主/.test(text)) return sovereignty;
  if (/\b(?:defensive pact|permanent alliance)\b|共同防御|防御条约|永久同盟/i.test(text)) return alliance;
  if (/\b(?:declare|declear|join|start|go to|ready for|help us in) (?:the |our |their )?war\b/i.test(text) ||
      /\b(?:war (?:on|now)|second front|invade|strike .{0,35}(?:first|turn \d+))\b/i.test(text) ||
      /(?:^|\b(?:we|you|let us|let's|will|please|to) )attack\b(?! (?:bonus|odds|strength)\b)/i.test(text) ||
      /宣战|开战|参战|夹击|联手进攻|共同进攻|第二战线|(?:回合|一起|同时|明天|立即|马上)(?:发起)?(?:进攻|攻击|出兵)/.test(text)) return war;
  // Avoid guessing that a request for a map, gold or oil is a city demand.
  const transfer = /\b(?:cede|hand over|give (?:me|us|you)|return|transfer|trade away)\b|割让|交出|归还|让出|送给|给我|给你/.test(text.toLowerCase());
  if (transfer && (/\b(?:city|cities|capital)\b|城|首都/i.test(text) || namesCity(text, data))) return city;
  return '';
}

export function negotiationRisk(data = {}, decision = null) {
  // Only actual terms count. The catalog's two menus, existing deals and a
  // crisis flag alone cannot turn an everyday trade into a major decision.
  const catalog = data.catalog;
  const offer = terms(catalog?.offered_human_gives, catalog?.requested_gpt_gives);
  const counter = decision?.decision === 'counter' ? terms(decision.gpt_gives, decision.human_gives) : '';
  const risk = counter || offer || labels(data.human_offers) || labels(data.human_requests);
  if (risk) return risk;
  const message = String(data.message ?? '').trim().replace(/\s+/g, ' ');
  if (/^(?:ok(?:ay)?|yes|agreed|deal|(?:in )?turn \d+|好[的啊]?|可以|同意|第?\d+回合)[.!。！]?$/i.test(message)) {
    const last = list(data.recent).at(-1);
    if (last && Number.isSafeInteger(data.turn) && data.turn === last.turn && last.status !== 'deal completed')
      return speech(String(last.response ?? ''), data);
  }
  return speech(message, data);
}

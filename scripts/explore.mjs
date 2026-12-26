// Offline research viewer. No model calls, game process, server or network access.
import { createHash, randomUUID } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { extname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { readRows } from './archive.mjs';

export async function readCampaign(directory) {
  const load = async name => {
    const text = (await readFile(join(directory, name), 'utf8')).replace(/^\uFEFF/, '');
    const parse = (line, index) => {
      try { return JSON.parse(line); }
      catch { throw Error('Invalid JSON in ' + name + ' at line ' + (index + 1)); }
    };
    return name.endsWith('.ndjson') ? text.split(/\r?\n/).flatMap((s, i) => s.trim() ? [parse(s, i)] : []) : parse(text, 0);
  };
  const manifest = await load('manifest.json');
  const { width, height, first_turn: first, last_turn: last, players } = manifest;
  if (![width, height, first, last].every(Number.isSafeInteger) ||
      width < 1 || height < 1 || width * height > 2_000_000 || first < 0 || last < first ||
      last - first > 100_000 || !Array.isArray(players)) throw Error('Invalid map, turn range or player list.');
  const game = { manifest, checkpoints: await load('checkpoints.json') };
  if (!Array.isArray(game.checkpoints)) throw Error('Expected an array in checkpoints.json.');
  for (const key of ['replay', 'scores', 'chat', 'observations']) game[key] = await load(key + '.ndjson');
  if (manifest.source === 'live' || game.chat.length) {
    const trace = manifest.source === 'live' ? readRows(join(directory,'gpt.ndjson')) : [];
    game.mail = await privateMail(players,game.chat,trace);
  }
  return game;
}

// Keep the original Chat tab intact. Pair exact copies one-to-one, including
// repeated identical lines. The recipient log shows delivery to an inbox,
// not whether the model included, read or acted on the message.
export async function privateMail(players, chat, trace=[]) {
  const seats = new Map(players.map(p=>[p.player,p]));
  const gpt = id => seats.get(id)?.actor==='gpt';
  const name = id => seats.get(id)?.civ ?? String(id);
  const key = r=>JSON.stringify([r.turn,r.player,r.recipient,r.text]);
  const copies = new Map(), peers = [], issues = [];
  for (const r of chat) {
    if (!gpt(r.player) || !gpt(r.recipient) || r.player===r.recipient ||
        ![r.player,r.recipient].includes(r.observer)) continue;
    const id = JSON.stringify([key(r),r.time]);
    if (!copies.has(id)) copies.set(id,{sent:[],received:[]});
    const group=copies.get(id);
    group[r.observer===r.player?'sent':'received'].push(r);
  }
  const observed = new Map();
  for (const {sent,received} of copies.values()) {
    for (let i=0;i<Math.max(sent.length,received.length);i++) {
      const {player,recipient,turn,time,text}=received[i] ?? sent[i];
      const row={player,recipient,turn,time,text,from:name(player),to:name(recipient),
        sender_seq:sent[i]?.seq,inbox_seq:received[i]?.seq,
        delivery:received[i]?'Inbox recorded':'Sender copy only'};
      peers.push(row);
      const id=key(row);
      if (!observed.has(id)) observed.set(id,[]);
      observed.get(id).push(row);
    }
  }

  // Stream only private sends and the runner's rejected-recipient records.
  // Never embed prompts, other actions or unrelated tool responses.
  const normalize = s=>String(s).trim().toLowerCase().replace(/\s+/g,' ');
  function resolveTarget(raw) {
    const target=normalize(raw);
    if (/^\d+$/.test(target)) return seats.has(+target) ? +target : raw;
    const matches=players.filter(p=>[p.civ,p.leader,p.name,p.player_handle].some(n=>
      n && [normalize(n),normalize(n+' ('+p.civ+')')].includes(target)));
    return matches.length===1 ? matches[0].player : raw;
  }
  const requests = new Map();
  for await (const r of trace) {
    if (!['say','undelivered'].includes(r.command) || !gpt(r.player)) continue;
    const id=seq=>JSON.stringify([r.run_id,r.world_revision,r.player,r.command,seq]);
    if (r.kind==='tool_request' && r.args?.to!=null && typeof r.args.text==='string') {
      const unsent=r.command==='undelivered';
      // No recipient was established. Keep the proposed name, even when the
      // full research roster happens to contain a plausible match.
      const recipient=unsent ? String(r.args.to).trim() || 'Unspecified' : resolveTarget(r.args.to);
      requests.set(id(r.seq),{turn:r.turn,player:r.player,recipient,command:r.command,
        text:r.args.text,target:r.args.to,run_id:r.run_id,world_revision:r.world_revision,
        request_seq:r.seq,timestamp:r.timestamp,receipt:unsent?'Unsent · recipient not verified':'Unconfirmed'});
    } else if (r.kind==='tool_result') {
      const row=requests.get(id(r.tool_id));
      if (!row) continue;
      const result=r.result;
      row.result_seq=r.seq;
      // A receipt here acknowledges logging the rejection, never delivery.
      if (r.command==='undelivered') continue;
      if (!r.ok) row.receipt=r.reason==='timeout'?'Timeout · unconfirmed':'Call failed';
      else if (result?.deferred) row.receipt='Deferred';
      else {
        if (result?.recipient!=null || result?.to!=null)
          row.recipient=resolveTarget(result.recipient ?? result.to);
        if (result?.shown===false || result?.read_by?.includes('nobody')) row.receipt='No reader';
        else if (result?.shown===true) row.receipt='Acknowledged';
      }
    }
  }
  for (const row of requests.values()) {
    row.from=name(row.player);
    row.to=name(row.recipient);
    const peer=gpt(row.recipient) && row.recipient!==row.player;
    if (row.receipt!=='Acknowledged') issues.push(row);
    if (!peer || row.command==='undelivered') continue;
    // A failed attempt cannot consume the inbox copy of a successful retry.
    const match=row.receipt==='Acknowledged' && observed.get(key(row))?.shift();
    if (match) Object.assign(match,row);
    else peers.push(row);
  }
  peers.sort((a,b)=>a.turn-b.turn || (a.run_id && a.run_id===b.run_id ?
    a.request_seq-b.request_seq : String(a.time??'').localeCompare(String(b.time??''))));
  return {peers,issues};
}

// Retain replay order within each turn. Civ uses bottom-left coordinates.
// -1 = neutral or not yet observed. Nothing here infers terrain or unit locations.
export function territory({ width, height }, replay) {
  const plots = replay.filter(r => r.kind === 'plot_owner_change' && Number.isInteger(r.turn) &&
    Number.isInteger(r.player) && Number.isInteger(r.x) && Number.isInteger(r.y) &&
    r.x >= 0 && r.x < width && r.y >= 0 && r.y < height).sort((a,b) => a.turn - b.turn);
  const cells = new Int32Array(width * height).fill(-1);
  let cursor = 0;
  return turn => {
    if (cursor && plots[cursor - 1].turn > turn) {
      cells.fill(-1);
      cursor = 0;
    }
    while (cursor < plots.length && plots[cursor].turn <= turn) {
      const {x, y, player} = plots[cursor++];
      cells[(height - 1 - y) * width + x] = player;
    }
    return cells;
  };
}

export function nearestSave(checkpoints, turn) {
  return checkpoints.reduce((best, row) =>
    Number.isInteger(row.turn) && row.turn <= turn && (!best || row.turn >= best.turn) ? row : best, null);
}

// Embedded into each standalone report. Untrusted records only become text nodes.
function view(game, territory, nearestSave) {
  const m = game.manifest, { width, height, first_turn: first, last_turn: last } = m;
  const victory = m.native_victory ?? m.victory;
  const byId = id => document.getElementById(id);
  const el = (tag, text, cls) => {
    const item = document.createElement(tag);
    if (text != null) item.textContent = text;
    if (cls) item.className = cls;
    return item;
  };
  const format = new Intl.NumberFormat('en-US');
  const num = n => Number.isFinite(n) ? format.format(n) : '—';
  const label = value => String(value ?? '').replace(/^(LEADER_|CIVILIZATION_|VICTORY_)/,'')
    .toLowerCase().replaceAll('_',' ').replace(/\b\w/g, c => c.toUpperCase());
  const tones = ['#f4bb56','#60c4e2','#c997f6','#55d6a7','#ed7a74','#7c9ef6','#da9a6a',
                 '#e38cc4','#cdde75','#92d3c9','#91a5b2','#f4debd'];
  const players = new Map(m.players.map((p,i) => [p.player, {
    ...p, name: p.civ || label(p.leader) || 'Seat ' + p.player,
    tint: p.player === 18 ? '#919895' : tones[i % tones.length]
  }]));
  const leader = id => players.get(id)?.name ?? (id === 18 ? 'Barbarians' : id === -1 ?
    'Neutral / unknown' : Number.isInteger(id) ? 'Seat ' + id : '');
  const color = id => players.get(id)?.tint || '#909ca4';
  const role = a => {
    const key = String(a ?? '').toLowerCase();
    if (key.includes('human')) return 'Human';
    if (key.includes('gpt')) return 'GPT';
    if (key.includes('builtin') || key.includes('stock') || key.includes('native') || key.includes('built')) return 'Game AI';
    return label(a);
  };
  const groups = rows => {
    const index = new Map();
    for (const row of rows) {
      if (!index.has(row.turn)) index.set(row.turn, []);
      index.get(row.turn).push(row);
    }
    return index;
  };
  const snapshots = territory(m, game.replay);
  const saves = [...game.checkpoints].sort((a,b) => a.turn - b.turn);
  const dates = new Map();
  for (const row of game.observations) {
    if (row.kind !== 'player_turn_begins' && Number.isInteger(row.year)) dates.set(row.turn, row.year);
  }
  const scores = groups(game.scores);
  const allScores = new Map();
  for (const p of players.values()) {
    allScores.set(p.player, game.scores.filter(row => row.player === p.player).sort((a,b) => a.turn - b.turn));
  }
  const canvas = byId('map'), ctx = canvas.getContext('2d');
  const scale = Math.max(1, Math.min(42, Math.floor(1920 / Math.max(width, height))));
  canvas.width = width * scale;
  canvas.height = height * scale;
  const tabs = [
    ['Chronicle', game.replay.filter(r => r.kind !== 'plot_owner_change'), 'Global replay events in file order.'],
    ['Diplomacy', game.observations.filter(r =>
      /deal|trade|tribute|peace|war_declared|proposal|submission|vassal|revolt|independence|first_contact|live_reply/.test(r.kind)),
      'Reports seen by GPT seats. Several leaders may observe the same agreement.'],
    ['Conflict', game.observations.filter(r => /combat|war_declared|peace|city_changed|city_razed|revolt/.test(r.kind)),
      'Seat reports may overlap. Battles outside all recorded perspectives can be missing.'],
    ['Chat', game.chat, 'Messages as logged by each seat. A broadcast can appear in multiple inboxes.'],
    ['GPT ↔ GPT',game.mail?.peers ?? [],
      'Private messages between GPT seats. Matching copies are paired. Inbox entries and bridge receipts cannot establish what a leader considered. Search by civilization or message.'],
    ...(game.mail?.issues?.length ? [['Send issues',game.mail.issues,
      'Unsent means recipient validation stopped dispatch. A timeout during a send leaves delivery uncertain. Includes attempts to contact humans.']] : []),
    ['Plots', game.replay.filter(r => r.kind === 'plot_owner_change'), 'Global replay changes in order, including transfers to neutral control.'],
    ['Reports', game.observations, 'Seat-level observations. Expand a record for original fields and turn labels.']
  ].map(([name, rows, hint]) => ({name, rows, hint, index:groups(rows)}));
  let turn = Number.isInteger(victory?.turn) ? victory.turn : last;
  let tab = 0, page = 0, selected = null, clock, cells;
  const pageSize = 16;
  const slider = byId('scrub'), metric = byId('metric');
  document.title = m.title + ' · Civ4-GPT';
  byId('title').textContent = m.title || m.id;
  byId('sub').textContent = [m.id, width + ' × ' + height, num(last - first + 1) + ' turns',
    ...m.players.filter(p=>p.actor==='human' && p.player_handle).map(p=>'Player · '+p.player_handle),
    m.submitted_by_github && 'Contributor · @'+m.submitted_by_github].filter(Boolean).join('   /   ');
  byId('start').textContent = 'T' + first;
  byId('end').textContent = 'T' + last;
  slider.min = first;
  slider.max = last;
  const jump = byId('jump');
  jump.min = first;
  jump.max = last;
  if (Number.isInteger(victory?.turn)) {
    byId('win').textContent = '◆  ' + label(victory.type) + '  ·  ' + leader(victory.player) + '  ·  T' + victory.turn;
    byId('win').onclick = () => go(victory.turn);
    byId('marker').style.left = (100 * (victory.turn-first) / Math.max(1, last-first)) + '%';
  } else {
    byId('win').hidden = byId('marker').hidden = true;
  }
  for (const row of saves) {
    const option = el('option', 'T' + row.turn + '  ·  ' + (row.file || row.kind));
    option.value = row.turn;
    byId('saves').append(option);
  }
  byId('saves').disabled = !saves.length;
  byId('saves').onchange = e => {
    if (e.target.value !== '') go(+e.target.value);
    e.target.value = '';
  };
  const hover = byId('hover');
  canvas.onpointermove = e => {
    const rect = canvas.getBoundingClientRect();
    const x = Math.floor((e.clientX - rect.left) * width / rect.width);
    const y = Math.floor((e.clientY - rect.top) * height / rect.height);
    const own = cells[y * width + x];
    hover.textContent = '(' + x + ', ' + (height - 1 - y) + ')  ·  ' + leader(own);
    hover.style.color = color(own);
  };
  canvas.onpointerleave = () => {
    hover.textContent = width + ' × ' + height + '  /  N ↑';
    hover.style.color = '';
  };
  function paint() {
    const totals = new Map();
    cells = snapshots(turn);
    ctx.fillStyle = '#0b1925';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const gap = scale >= 10 ? 1 : 0;
    for (let i=0; i<cells.length; i++) {
      const id = cells[i], x = i % width, y = Math.floor(i/width);
      if (id >= 0) totals.set(id, (totals.get(id) || 0) + 1);
      ctx.fillStyle = id < 0 ? '#172b39' : color(id);
      ctx.globalAlpha = selected === null || id === selected || id < 0 ? 1 : .22;
      ctx.fillRect(x*scale+gap,y*scale+gap,scale-gap,scale-gap);
      if (id < 0 && scale > 12 && x%4 === 0 && (height-1-y)%4 === 0) {
        ctx.fillStyle = '#314853';
        ctx.fillRect((x+.5)*scale-1.5,(y+.5)*scale-1.5,3,3);
      }
    }
    ctx.globalAlpha=1;
    const active = Array.from(totals.values()).reduce((a,b)=>a+b,0);
    byId('owned').textContent = active + ' claimed plots';
    canvas.setAttribute('aria-label', 'Ownership at turn ' + turn + '. ' +
      [...totals].map(([id,n])=>leader(id)+' '+n).join(', '));
    canvas.onpointerleave();
    displayStats(totals);
  }
  function displayStats(totals) {
    const stat=metric.value, rows=scores.get(turn)||[], body=byId('stats'), details=byId('detail');
    body.replaceChildren();
    details.replaceChildren();
    const val = r => Number.isFinite(r?.[stat]) && !r.defaulted?.includes(stat) ? r[stat] : null;
    let peak=1;
    for (const r of game.scores) peak=Math.max(peak,val(r)||0);
    for (const [id,p] of players) {
      const current=rows.find(row=>row.player===id);
      const line=el('button',null,'country');
      line.style.setProperty('--team',p.tint);
      line.setAttribute('aria-pressed',String(selected===id));
      line.title='Highlight '+p.name+' and show all indicators';
      const person=el('span',p.name,'name');
      person.append(el('small',[p.player_handle,p.leader,role(p.actor)].filter(Boolean).join(' · ')));
      const graph=el('canvas');
      graph.width=220; graph.height=60;
      const pen=graph.getContext('2d');
      pen.strokeStyle=p.tint;
      pen.lineWidth=3;
      pen.beginPath();
      let live=false;
      for (const sample of allScores.get(id)) {
        if (sample.turn>turn) break;
        const n=val(sample);
        if (n===null) {live=false; continue;}
        const x=217*(sample.turn-first)/Math.max(1,last-first), y=57-54*n/peak;
        if (live) pen.lineTo(x,y);
        else pen.moveTo(x,y);
        live=true;
      }
      pen.stroke();
      line.append(person,graph,el('b',num(val(current))),el('span',num(totals.get(id)||0)));
      line.onclick=()=>{
        selected=selected===id ? null : id;
        paint();
        body.children[[...players.keys()].indexOf(id)].focus({preventScroll:true});
      };
      body.append(line);
      if (selected===id) {
        details.append(el('b',[p.name,role(p.actor),p.player_handle,p.github_login && '@'+p.github_login].filter(Boolean).join(' · ')));
        for (const key of ['score','economy','industry','agriculture','power','culture','espionage']) {
          details.append(el('span',label(key)+'  '+(current?.defaulted?.includes(key) ? '—' : num(current?.[key]))));
        }
      }
    }
    if (selected===null) details.textContent='Select a civilization to isolate its territory. Dashes indicate unavailable values.';
  }

  function short(row) {
    if (row.text) return row.text;
    if (row.kind==='plot_owner_change') return '('+row.x+', '+row.y+') → '+leader(row.player);
    const d=row.data || {};
    if (d.winner && d.loser) return [d.winner,label(d.winner_unit),'defeated',d.loser,label(d.loser_unit)].join(' ');
    if (d.team && d.against) return d.team+' / '+d.against;
    if (d.name && d.from && d.to) return d.name+' · '+d.from+' → '+d.to;
    if (Number.isInteger(d.subject) && Number.isInteger(d.master)) return leader(d.subject)+' / '+leader(d.master);
    if (d.text || d.what) return String(d.text || d.what);
    const line=Object.entries(d).slice(0,5).map(([k,v]) =>
      label(k)+' '+(typeof v==='object' ? JSON.stringify(v) : String(v))).join(' · ');
    return line || label(row.kind);
  }
  function renderLog(reset=false) {
    if (reset) page=0;
    const current=tabs[tab], all=byId('scope').checked;
    const q=byId('filter').value.trim().toLowerCase();
    const base=all ? current.rows : current.index.get(turn)||[];
    const records=q ? base.filter(r=>JSON.stringify(r).toLowerCase().includes(q)) : base;
    const count=records.length, pages=Math.max(1,Math.ceil(count/pageSize));
    page=Math.min(page,pages-1);
    const target=byId('records');
    target.replaceChildren();
    byId('hint').textContent=current.hint;
    byId('prev-page').disabled=page<=0;
    byId('next-page').disabled=page+1>=pages;
    byId('index').textContent=num(count)+' records  ·  '+(page+1)+' / '+pages;
    if (count===0) target.append(el('p','No matching records. Try a different turn or search all turns.','empty'));
    for (const r of records.slice(page*pageSize,(page+1)*pageSize)) {
      const card=el('article'), row=el('details'), heading=el('summary'), tags=el('span',null,'tags');
      const control=role(r.actor ?? r.controller ?? players.get(r.player)?.actor);
      const actor=[control,control==='Human' && players.get(r.player)?.player_handle].filter(Boolean).join(' · ');
      if (r.kind) tags.append(el('b',label(r.kind)));
      if (r.player>=0 && Number.isInteger(r.player)) {
        const person=el('span',leader(r.player)+(actor?' · '+actor:''));
        person.style.color=color(r.player);
        tags.append(person);
      } else if (actor) tags.append(el('span',actor));
      if (r.recipient!=null) tags.append(el('span','→ '+(Number.isInteger(r.recipient)?leader(r.recipient):String(r.recipient))));
      if (r.delivery) tags.append(el('b',r.delivery));
      if (r.receipt) tags.append(el('b',r.receipt,r.receipt==='Acknowledged'?'':'issue'));
      if (r.request_seq!=null) tags.append(el('span','G'+r.request_seq+(r.result_seq?' → G'+r.result_seq:'')));
      if (Number.isInteger(r.observer)) tags.append(el('span','Seen by '+leader(r.observer)));
      if (r.time) tags.append(el('span',r.time));
      else if (r.timestamp) tags.append(el('span',r.timestamp));
      if (r.seq!=null) tags.append(el('span','#'+r.seq));
      heading.append(tags,el('span',short(r),'summary'));
      row.append(heading);
      row.ontoggle=()=>{
        if (row.open && row.children.length<2) row.append(el('pre',JSON.stringify(r,null,2)));
      };
      const when=el('button','T'+r.turn,'turnlink');
      when.onclick=()=>go(r.turn);
      card.append(when,row);
      target.append(card);
    }
    tabs.forEach((t,i)=>{
      t.button.setAttribute('aria-pressed',String(i===tab));
      t.button.textContent=t.name+'  '+num(all?t.rows.length:(t.index.get(turn)?.length??0));
    });
  }
  tabs.forEach((t,i)=>{
    t.button=el('button',t.name);
    t.button.onclick=()=>{tab=i;renderLog(true);};
    byId('tabs').append(t.button);
  });
  byId('prev-page').onclick=()=>{page--;renderLog();};
  byId('next-page').onclick=()=>{page++;renderLog();};
  byId('scope').onchange=byId('filter').oninput=()=>renderLog(true);
  metric.onchange=paint;
  function stop() {
    clearInterval(clock);
    clock=null;
    byId('play').textContent='▶ Play';
  }
  function go(value,fromPlay=false) {
    if (!Number.isFinite(value)) return;
    turn=Math.max(first,Math.min(last,Math.round(value)));
    if (!fromPlay||turn===last) stop();
    jump.value=slider.value=turn;
    const year=dates.get(turn);
    byId('year').textContent=year===undefined?'T'+turn:Math.abs(year)+(year<0?' BC':' AD');
    byId('phase').textContent=!victory?'Campaign':turn===victory.turn?'Official result':turn>victory.turn?'Extended play':'Campaign';
    byId('back').disabled=turn===first;
    byId('forward').disabled=turn===last;
    const point=nearestSave(saves,turn), box=byId('nearest');
    box.replaceChildren();
    if (!point) box.textContent='No earlier checkpoint in this archive.';
    else {
      const link=el('button','T'+point.turn,'turnlink');
      link.onclick=()=>go(point.turn);
      const delta=turn-point.turn;
      const text=el('span',delta?delta+' turn'+(delta===1?'':'s')+' earlier':'Same turn');
      text.append(el('small',point.file || point.kind));
      box.append(link,text);
    }
    paint();
    if (!byId('scope').checked || !byId('records').children.length) renderLog(true);
  }
  byId('play').onclick=()=>{
    if (clock) return stop();
    if (turn===last) go(first);
    byId('play').textContent='Ⅱ Pause';
    clock=setInterval(()=>go(turn+1,true),540);
  };
  byId('back').onclick=()=>go(turn-1);
  byId('forward').onclick=()=>go(turn+1);
  slider.oninput=()=>go(+slider.value);
  jump.onchange=()=>go(+jump.value);
  jump.onkeydown=e=>{if (e.key==='Enter') jump.blur();};
  document.addEventListener('keydown',e=>{
    if (e.ctrlKey || e.metaKey || e.altKey || ['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)) return;
    const keys={ArrowLeft:turn-1,ArrowRight:turn+1,Home:first,End:last};
    if (Object.hasOwn(keys,e.key)) {e.preventDefault();go(keys[e.key]);}
  });
  go(turn);
}

const style = `
:root{color-scheme:dark;--ink:#f0f2ef;--muted:#abc0cd;--gold:#f3c27b;--teal:#86ddd2;--line:#2b424f;--panel:#10212e;--bg:#091823}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 20% 0,#153241,transparent 42rem),var(--bg);color:var(--ink);font:15px/1.45 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1400px,95%);margin:auto;padding:22px 0 38px}header,footer,.bar,.row,.tags,#detail,#nearest{display:flex;gap:12px;flex-wrap:wrap;align-items:center}header,.bar,footer{justify-content:space-between}
header{border-bottom:1px solid var(--line);padding-bottom:14px}.logo,small,.cap{display:block;color:var(--muted);font-size:12px}.logo,.cap{text-transform:uppercase;letter-spacing:1.5px;font-weight:650}.logo{color:var(--gold);display:flex;align-items:center;gap:10px}
h1,h2,p{margin:0}h1,h2,#year{font-family:Georgia,serif;font-weight:400}h1{font-size:clamp(25px,2.8vw,42px);line-height:1.2;letter-spacing:-.7px}h2{font-size:23px;letter-spacing:-.25px}
button,input,select{border:1px solid #395462;border-radius:6px;padding:8px 11px;background:#192f3d;color:var(--ink);font:inherit;font-size:14px;max-width:100%}button,select,summary,input[type=range]{cursor:pointer}
button:disabled{opacity:.42;cursor:default}button:enabled:hover,button[aria-pressed=true]{color:var(--gold);background:#223b47;border-color:#918063}
:focus-visible{outline:2px solid var(--teal);outline-offset:2px}
#win,.turnlink{color:var(--gold);border-color:#785e40;background:#342d25}#win{font-weight:600}
section,.deck{margin-top:16px}section{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:17px 20px;min-width:0}
.deck{display:grid;grid-template-columns:1.34fr 1fr;gap:16px}.deck section{margin:0}.deck section:first-child{display:flex;flex-direction:column}
#time{display:grid;grid-template-columns:auto 1fr auto;gap:22px;align-items:center;padding:14px 20px}#year{font-size:27px;line-height:1.15;min-width:110px}#phase{color:var(--teal);font-size:12px}
#jump{width:74px}#range{position:relative}#marker{position:absolute;top:0;width:2px;height:24px;background:var(--gold);pointer-events:none}#scrub{display:block;margin:0;border:0;width:100%;height:24px;padding:0}input{accent-color:var(--teal)}#play{width:82px;background:var(--teal);color:#0c2533;font-weight:700}
#map{display:block;width:100%;margin:12px auto;border-radius:5px;cursor:crosshair}#hover,.muted,#hint,footer,#detail,.empty{font-size:13px;color:var(--muted)}
#owned{color:var(--teal)}.legend{margin-top:auto}#stats{margin-top:5px}
.country,.cols{display:grid;grid-template-columns:minmax(118px,1.65fr) 1fr .75fr .48fr;text-align:right;gap:8px;align-items:center;width:100%}
.country{background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;padding:7px 4px;position:relative}
.country canvas{display:block;width:100%;height:28px}.name{line-height:1.3;border-left:3px solid var(--team);padding-left:10px;font-weight:600}.name, .cols span:first-child{text-align:left}
.name small{font-weight:400;margin-top:2px;font-size:11px}.cols{margin-top:15px;font-size:11px;text-transform:uppercase;color:var(--muted);letter-spacing:.6px;padding:0 4px}
#detail{border-top:1px solid var(--line);gap:5px 13px;padding-top:11px}#detail b{width:100%;color:var(--ink)}
#restore{display:grid;grid-template-columns:auto 1fr 32%;gap:18px;align-items:center}#nearest{font-size:14px;flex-wrap:nowrap;overflow-wrap:anywhere}#saves{width:100%}
#tabs{margin:14px 0 8px;gap:6px}#tabs button{font-size:13px}#filter{width:220px}
#records{margin-top:14px}article{border-top:1px solid var(--line);padding:13px 0;display:grid;grid-template-columns:64px 1fr;gap:14px;align-items:start}
details{min-width:0;overflow-wrap:anywhere}summary{list-style:none}summary::-webkit-details-marker{display:none}
summary:after{content:"＋";float:right;color:var(--teal);margin-top:-20px}details[open] summary:after{content:"−"}
.tags{gap:6px 14px;color:var(--muted);font-size:12px}.tags b{color:var(--teal)}.summary{display:block;margin:4px 25px 0 0;white-space:pre-wrap}
.tags .issue{color:var(--gold)}
pre{font:13px/1.5 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#0a1720;color:#bce0e5;padding:12px;border-radius:6px;overflow:auto;max-height:320px}
#pages{justify-content:center;margin:10px auto 0}.empty{text-align:center;padding:24px}footer{padding:15px 0}label{font-size:13px}
@media(max-width:960px){.deck{grid-template-columns:1fr}#time{grid-template-columns:auto 1fr;gap:12px}#time .row{grid-column:1/-1}#restore{grid-template-columns:1fr}section{padding:14px}}
@media(max-width:520px){main{width:94%}#time{padding:12px}.row{gap:7px}#time button{padding:8px}#year{min-width:90px;font-size:22px}#range .bar small:nth-child(2){display:none}.country,.cols{grid-template-columns:minmax(108px,1.5fr) 1fr .8fr .52fr;gap:4px}.country{font-size:13px}.cols{font-size:10px}.name{padding-left:6px}article{grid-template-columns:50px 1fr;gap:8px}.turnlink{padding:7px 3px}#filter{width:175px}}
`;

export function renderCampaign(game) {
  const safe = JSON.stringify(game).replace(/[<>&\u2028\u2029]/g,
    c => '\\u' + c.charCodeAt(0).toString(16).padStart(4,'0'));
  const script = '(' + view.toString() + ')(JSON.parse(document.getElementById("data").textContent),' +
    territory.toString() + ',' + nearestSave.toString() + ');';
  const hash = createHash('sha256').update(script.replace(/\r\n?/g,'\n')).digest('base64');
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Civ4-GPT · Campaign atlas</title><style>${style}</style></head>
<body><main>
<header><div class="logo"><svg width="27" height="27" viewBox="0 0 26 26" fill="none" stroke="currentColor" aria-hidden="true"><circle cx="13" cy="13" r="11"/><ellipse cx="13" cy="13" rx="5.6" ry="11"/><path d="M2 13h22M4 6q9 6 18 0M4 20q9-6 18 0"/></svg>Civ4-GPT &nbsp; / &nbsp; Campaign atlas</div><small id="sub"></small></header>
<div class="bar" style="margin:22px 0 18px"><h1 id="title"></h1><button id="win" title="Jump to the official result"></button></div>
<section id="time" aria-label="Turn navigation"><div><div id="year"></div><div id="phase"></div></div>
<div id="range"><input id="scrub" type="range" aria-label="Campaign turn"><i id="marker"></i>
<div class="bar"><small id="start"></small><small>← → Step through turns</small><small id="end"></small></div></div>
<div class="row"><button id="play">▶ Play</button><button id="back" aria-label="Previous turn">←</button>
<label>Turn <input id="jump" type="number"></label><button id="forward" aria-label="Next turn">→</button></div></section>
<div class="deck"><section><div class="bar"><h2>Territorial control</h2><span id="hover"></span></div>
<canvas id="map" role="img"></canvas>
<div class="legend muted"><span id="owned"></span> · Rebuilt from recorded ownership changes through this turn. Dark cells are neutral or unrecorded. Terrain and unit positions are unavailable here.</div></section>
<section><div class="bar"><h2>Civilizations</h2><select id="metric" aria-label="Indicator">
<option value="score">Score</option><option value="power">Power</option><option value="economy">Economy</option><option value="industry">Industry</option><option value="agriculture">Agriculture</option><option value="culture">Culture</option><option value="espionage">Espionage</option></select></div>
<div class="cols"><span>Leader / Control</span><span>History</span><span>Value</span><span>Plots</span></div>
<div id="stats"></div><div id="detail"></div></section></div>
<section id="restore"><div><h2>Nearest save</h2><small>At or before this turn</small></div><div id="nearest"></div>
<div><select id="saves" aria-label="Jump to checkpoint"><option value="">Browse checkpoints…</option></select><small>The index lists separate save files. Use the game to load one.</small></div></section>
<section><div class="bar"><h2>Event ledger</h2><div class="row"><label><input type="checkbox" id="scope"> All turns</label>
<input type="search" id="filter" aria-label="Search records" placeholder="Search this category"></div></div>
<div class="row" id="tabs"></div><div id="hint"></div><div id="records"></div>
<div id="pages" class="row"><button id="prev-page">Previous</button><span id="index"></span><button id="next-page">Next</button></div>
</section><footer><span>Civ4-GPT · Offline research copy</span><span>Expand a record to inspect its fields. A turn number moves the atlas.</span></footer>
<noscript>Enable JavaScript to browse this local archive.</noscript></main>
<script type="application/json" id="data">${safe}</script><script>${script}</script></body></html>`;
}

export async function explore(directory, output = join(tmpdir(), 'civ4-atlas-' + randomUUID() + '.html')) {
  if (extname(output).toLowerCase() !== '.html') throw Error('Choose an .html output path.');
  const game = await readCampaign(directory);
  await writeFile(output, renderCampaign(game), {flag:'wx', mode:0o600});
  return resolve(output);
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  if (process.argv.length < 3 || process.argv.length > 4) {
    console.error('Usage: node scripts/explore.mjs game-data/<id> [output.html]');
    process.exitCode = 1;
  } else {
    try { console.log(await explore(...process.argv.slice(2))); }
    catch (error) { console.error(error.message); process.exitCode = 1; }
  }
}

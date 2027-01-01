// Offline research packaging. Never uploads files or reads provider profiles.
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
import {lstat, mkdir, open, readFile, readdir, writeFile} from 'node:fs/promises';
import {basename, dirname, join, resolve} from 'node:path';
import {createInterface} from 'node:readline';
import {pathToFileURL} from 'node:url';
import {inspectAutosave} from '../windows-setup/checkpoints.mjs';

const savePattern=/^checkpoints\/[a-z0-9_-]+\.CivBeyondSwordSave$/i;
const names=/^(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]+\.(?:json|ndjson|md|CivBeyondSwordReplay|CivBeyondSwordWBSave|CivBeyondSwordSave)$/;
// On a tile grid, ".@" is the feature and city marker. A dot cannot end an unquoted email local part.
const risky=/(?:\bsk-[a-z\d_-]{16,}|gh[pousr]_[a-z\d_]{16,}|github_pat_|\bBearer\s+[a-z\d_.-]{8,}|(?:api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|account_id|password|encrypted_content)["'\\\s]*[:=]|[a-z]:[\\/]+(?:users|documents and settings)[\\/]+|\/(?:home|Users)\/[a-z\d_-]+\/|[a-z0-9._%+-]+(?<!\.)@[a-z0-9.-]+\.[a-z]{2,}|\b7656119\d{10}\b)/i;
function inspect(text, label) {
  if (risky.test(text)) throw Error('Possible credential, personal path or contact in '+label+'. Review locally.');
}
const json=(file,data)=>writeFile(file,JSON.stringify(data,null,2)+'\n',{flag:'wx'});
const hash=b=>createHash('sha256').update(b).digest('hex');
async function fileHash(file) {
  const h=createHash('sha256');
  for await (const buf of createReadStream(file)) h.update(buf);
  return h.digest('hex');
}
async function plain(file,dir=false) {
  const stat=await lstat(file);
  if (stat.isSymbolicLink() || !(dir?stat.isDirectory():stat.isFile()&&stat.nlink===1))
    throw Error('Expected an ordinary '+(dir?'directory':'file')+' at '+file);
  return stat;
}
async function source(root,relative) {
  const parts=relative.split('/');
  if (parts.some(part=>!part || !/^[a-z0-9_.-]+$/i.test(part) || part==='.' || part==='..')) throw Error('Invalid source path');
  let p=root;
  for (let i=0;i<parts.length;i++) {
    p=join(p,parts[i]);
    try { await plain(p,i<parts.length-1); } catch (e) {
      if (e.code==='ENOENT') return;
      throw e;
    }
  }
  return p;
}
export async function* readRows(file) {
  const stream=createReadStream(file,{encoding:'utf8'});
  let line=0;
  try {
    for await (const s of createInterface({input:stream,crlfDelay:Infinity})) {
      line++;
      if (!s.trim()) continue;
      try {
        const row=JSON.parse(s);
        if (!row || typeof row!=='object' || Array.isArray(row)) throw Error();
        yield row;
      } catch { throw Error('Invalid record in '+basename(file)+' line '+line); }
    }
  } finally {stream.destroy();}
}
async function inventory(root,relative='') {
  const files=[];
  for (const name of (await readdir(join(root,relative))).sort()) {
    const path=relative+name;
    if (path==='SHA256SUMS') continue;
    const f=join(root,path);
    if ((await lstat(f)).isDirectory()) {
      await plain(f,true);
      files.push(...await inventory(root,path+'/'));
    } else {
      await plain(f);
      if (!names.test(path) && path!=='README.zh-CN.md') throw Error('Unexpected file type: '+path);
      files.push(path);
    }
  }
  return files.sort();
}
// A redaction can leave a gap. Never renumber records, and keep each branch
// or controller run independent when checking the order of evidence IDs.
function checkRecord(row,field,previous,label) {
  const id=row[field];
  if (row.schema_version!==1 || typeof row.kind!=='string' || !row.kind.trim() ||
      typeof id!=='string' || !id.trim()) throw Error('Invalid schema, kind or '+field+' in '+label);
  if (!Number.isSafeInteger(row.seq) || row.seq<=(previous.get(id)??0))
    throw Error('Expected a positive, increasing seq per '+field+' in '+label);
  previous.set(id,row.seq);
}
function validateAttribution(meta) {
  const github=name=>typeof name==='string' && /^[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){0,38}$/i.test(name);
  if (meta.submitted_by_github!==undefined && !github(meta.submitted_by_github))
    throw Error('Expected a public GitHub username for the contributor.');
  if (!Array.isArray(meta.players) || !meta.players.length) throw Error('Missing player roster.');
  for (const p of meta.players) {
    if (p.player_handle===undefined && p.github_login===undefined && p.handle_status===undefined) continue;
    if (p.actor!=='human') throw Error('Player attribution is only valid on a human seat.');
    if (p.handle_status!==undefined && (p.player_handle!==undefined || !['withheld','unknown'].includes(p.handle_status)))
      throw Error('Use handle_status only when the nickname is withheld or unknown.');
    if (p.github_login!==undefined && !github(p.github_login)) throw Error('Invalid player GitHub username.');
    if (p.player_handle!==undefined && (typeof p.player_handle!=='string' ||
        !/^[\p{L}\p{M}\p{N}_. -]{1,64}$/u.test(p.player_handle) || !p.player_handle.trim()))
      throw Error('Expected a public in-game nickname of up to 64 characters.');
  }
}
// These are local sidecars, separate from GPT mailboxes. Only look for the
// exact notice paths belonging to human seats confirmed by the roster.
function historyNames(players) {
  const names=new Set(['failed-say','group-chat']);
  for (const {player,actor} of players) {
    if (actor==='human' && Number.isSafeInteger(player) && player>=0) names.add('human-notices-'+player);
  }
  return names;
}
export async function verify(root,seal=false) {
  await plain(root,true);
  const files=await inventory(root), entries=[];
  if (!files.includes('README.md')) throw Error('Missing README.md');
  const meta=JSON.parse(await readFile(join(root,'manifest.json'),'utf8'));
  if (meta.schema_version!==1 || meta.id!==basename(root)) throw Error('Wrong schema or folder ID.');
  validateAttribution(meta);
  if (meta.source==='historical') {
    for(const item of ['observations.ndjson','scores.ndjson','chat.ndjson','usage.ndjson','replay.ndjson','settings.json','official.CivBeyondSwordReplay','harness/prompts.json'])
      if (!files.includes(item)) throw Error('Missing '+item);
  } else if (meta.source!=='live' || !files.includes('engine.ndjson') || !files.includes('gpt.ndjson')) {
    throw Error('Expected a recorded game and GPT trace.');
  }
  const live=meta.source==='live', totals=new Map(), history=historyNames(meta.players);
  for (const path of files) {
    const f=join(root,path);
    if (path.endsWith('.ndjson')) {
      const name=path.slice(0,-7), previous=new Map();
      if (live && name.startsWith('human-notices-') && !history.has(name))
        throw Error('No matching human seat for '+path);
      const field=live && (name==='engine'?'world_revision':name==='gpt'?'run_id':null);
      let n=0, first=Infinity, last=-Infinity;
      for await(const row of readRows(f)) {
        const label=path+' record '+(++n);
        inspect(JSON.stringify(row),label);
        if (field) checkRecord(row,field,previous,label);
        if (field==='world_revision') {
          if (!Number.isSafeInteger(row.turn) || row.turn<0) throw Error('Invalid turn in '+label);
          first=Math.min(first,row.turn);
          last=Math.max(last,row.turn);
        }
      }
      if (field && !n) throw Error('Empty recording stream: '+path);
      if (field==='world_revision' &&
          (first!==meta.first_turn || last!==meta.last_turn || previous.size!==meta.branch_count))
        throw Error('Manifest turn range or branch count differs from engine.ndjson.');
      if (live && (field || history.has(name) || /^(usage|p\d+-(chat|events))$/.test(name))) totals.set(name,n);
    } else if (/\.(json|md|CivBeyondSwordWBSave)$/.test(path)) {
      const s=await readFile(f,'utf8');
      if (path==='README.md' && !s.trim()) throw Error('Empty README.md');
      inspect(s,path);
      if(path.endsWith('.json')) JSON.parse(s);
    }
    entries.push(await fileHash(f)+'  '+path+'\n');
  }
  const index=JSON.parse(await readFile(join(root,'checkpoints.json'),'utf8'));
  if (live) {
    totals.set('checkpoints',index.length);
    for (const name of new Set([...totals.keys(),...Object.keys(meta.totals??{})])) {
      if (meta.totals?.[name]!==totals.get(name))
        throw Error('Manifest count mismatch for '+name+'. Recount records after editing.');
    }
  }
  for (const e of index) {
    if (!savePattern.test(e.file) || !entries.includes(e.sha256+'  '+e.file+'\n')) throw Error('Checkpoint checksum mismatch.');
    const buf=await readFile(join(root,e.file));
    const info=await inspectAutosave(buf);
    if(!info || info.turn!==e.turn || buf.length!==e.bytes) throw Error('Invalid checkpoint or turn: '+e.file);
    if (Number.isSafeInteger(e.turn) && (e.turn<meta.first_turn || e.turn>meta.last_turn))
      console.warn('Warning: '+e.file+' turn '+e.turn+' is outside recorded turns '+meta.first_turn+'–'+meta.last_turn+'. Confirm it belongs to this match.');
  }
  if (files.filter(p=>p.endsWith('.CivBeyondSwordSave')).length!==index.length ||
     new Set(index.map(e=>e.file)).size!==index.length) throw Error('Checkpoint index is incomplete.');
  const check=join(root,'SHA256SUMS'), text=entries.join('');
  try { await plain(check); } catch(e) { if(e.code!=='ENOENT') throw e; }
  if (seal) await writeFile(check,text);
  else if ((await readFile(check,'utf8')).replaceAll('\r\n','\n')!==text) throw Error('Archive checksum list changed.');
  return files.length;
}

export async function exportMatch(match,out,includeSaves=false,{player_handle,github_login,submitted_by_github}={}) {
  await plain(match,true);
  const id=basename(out);
  if (!/^\d{4}-\d\d-\d\d-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id)) throw Error('Use a date and public label, e.g. 2026-12-20-islands.');
  const engine=await source(match,'bridge/research/engine.jsonl');
  const gpt=await source(match,'research/gpt.jsonl');
  if (!engine || !gpt) throw Error('Both recording streams are required. Inspect missing or historical records separately.');
  await mkdir(dirname(out),{recursive:true});
  await mkdir(out);
  const totals={}, roles=new Map(), branches=new Set();
  let first=Infinity,last=-Infinity,settings,victory;
  async function stream(file,name,observe=()=>{}) {
    const dest=await open(join(out,name+'.ndjson'),'wx');
    let count=0;
    try {
      for await(const row of readRows(file)) {
        const text=JSON.stringify(row);
        inspect(text,name+' line '+(++count));
        observe(row);
        await dest.writeFile(text+'\n');
      }
    } finally {await dest.close();}
    totals[name]=count;
  }
  await stream(engine,'engine',r=>{
    if(r.schema_version!==1 || !r.world_revision || !Number.isInteger(r.turn)) throw Error('Unexpected engine schema.');
    first=Math.min(first,r.turn); last=Math.max(last,r.turn);
    branches.add(r.world_revision);
    if (r.kind==='catalog') settings=r.data;
    if (r.kind==='roster') for(const s of r.data.seats) {
      if (!roles.has(s.player) || s.actor!=='unknown') roles.set(s.player,s);
    }
    if (r.kind==='event' && r.data.event==='victory') victory={turn:r.turn,world_revision:r.world_revision,seq:r.seq,...r.data};
  });
  await stream(gpt,'gpt',r=>{
    if (r.schema_version!==1 || !r.run_id || !r.kind) throw Error('Unexpected model schema.');
  });
  if (!totals.gpt || !totals.engine || !roles.size) throw Error('No usable game roster or model trace.');
  const usage=await source(match,'bridge/token-usage.jsonl');
  if (usage) await stream(usage,'usage');
  for (const name of historyNames(roles.values())) {
    const f=await source(match,'bridge/'+name+'.jsonl');
    if (f) await stream(f,name);
  }
  for (const seat of (await readdir(join(match,'bridge'))).filter(s=>/^p\d+$/.test(s))) {
    for (const kind of ['events','chat']) {
      const f=await source(match,'bridge/'+seat+'/'+kind+'.jsonl');
      if (f) await stream(f,seat+'-'+kind);
    }
  }
  const cp=[];
  const index=includeSaves && await source(match,'research/checkpoints.jsonl');
  if (index) {
    await mkdir(join(out,'checkpoints'));
    for await (const r of readRows(index)) {
      if (!/^[a-f0-9]{64}$/.test(r.sha256) || r.path!=='checkpoints/'+r.sha256+'.CivBeyondSwordSave') throw Error('Invalid checkpoint index.');
      const f=await source(match,'research/'+r.path);
      if(!f) throw Error('Missing indexed save.');
      const buf=await readFile(f);
      const info=await inspectAutosave(buf);
      if(!info || hash(buf)!==r.sha256 || info.turn!==r.turn || buf.length!==r.bytes) throw Error('Invalid save.');
      await writeFile(join(out,r.path),buf,{flag:'wx'});
      cp.push({turn:r.turn,kind:'auto',file:r.path,sha256:r.sha256,bytes:r.bytes,timestamp:r.timestamp});
    }
  }
  await json(join(out,'checkpoints.json'),cp);
  totals.checkpoints=cp.length;
  const players=[...roles.values()].map(s=>({player:s.player,actor:s.actor,team:s.team,leader:s.leader,civ:s.civilization}));
  if (player_handle!==undefined || github_login!==undefined) {
    const humans=players.filter(p=>p.actor==='human');
    if (humans.length!==1) throw Error('Credit each human manually when there is no single human seat.');
    Object.assign(humans[0],{player_handle,github_login});
  }
  const meta={schema_version:1,id,source:'live',title:id,submitted_by_github,first_turn:first,last_turn:last,
    width:settings?.width,height:settings?.height,players,branch_count:branches.size,totals,
    victory:victory??null,prompt_evidence:'recorded',sharing:'Local draft. Review all traces, names, chat and binary saves before release.'};
  validateAttribution(meta);
  const profile=name=>'[@'+name+'](https://github.com/'+name+')';
  await json(join(out,'manifest.json'),meta);
  await writeFile(join(out,'README.md'),[
    '# '+id,'','Recorded turn range '+first+'–'+last+' across '+branches.size+' load branch(es).',
    '', '## Participants','',...players.map(s=>'- '+['Seat '+s.player,s.civ,s.actor,s.player_handle,
      s.github_login && profile(s.github_login)].filter(Boolean).join(' · ')),
    ...(submitted_by_github ? ['', 'Contributed by '+profile(submitted_by_github)] : []),
    '', '## Match report','', 'Draft for review. Cite decisive events by world_revision and seq, and model orders by run_id and seq.',
    '', '## Evidence limits','', 'Confirm victory, branch boundaries, missing records, redactions and sharing permissions before publication.',''
  ].join('\n'),{flag:'wx'});
  await verify(out,true);
  return meta;
}

// Each branch has independent scans. Ignore unfinished passes, retain the actual
// snapshot's timestamp and explicitly return subsequent events without inventing positions.
export async function scene(root,turn,revision) {
  if(!Number.isSafeInteger(turn)||turn<0) throw Error('Specify a turn number.');
  const engine=await source(root,'engine.ndjson');
  if(!engine) throw Error('For historical games use scripts/explore.mjs.');
  const found=new Set(), plots=new Map(), events=[];
  let snapshot,scan,pending=[],catalog,roster;
  for await(const r of readRows(engine)) {
    if (revision && r.world_revision!==revision) continue;
    if (r.turn===turn) found.add(r.world_revision);
    if (r.turn>turn) continue;
    if (!revision) continue;
    if(r.kind==='catalog') catalog=r.data;
    if(r.kind==='roster') roster=r.data;
    if(r.kind==='snapshot') snapshot=r;
    if(r.kind==='map_chunk') pending.push(r.data);
    if(r.kind==='map_end') {
      for(const chunk of pending) if(chunk.scan===r.data.scan)
        for (const tile of chunk.rows) plots.set(tile[0],tile);
      pending=[]; scan=r;
    }
    if (r.turn===turn && ['event','deal','pilot','revolt','independence','tribute_demand','tribute_complied','tribute_revolt','tribute_void'].includes(r.kind)) events.push(r);
  }
  if (!found.size) throw Error('No records at this turn on this branch.');
  if (found.size!==1) throw Error('Choose one world_revision: '+[...found].join(', '));
  if (!revision) return scene(root,turn,[...found][0]);
  return {turn,world_revision:revision,roster,catalog,snapshot,completed_scan:scan,
    map_complete:!!scan && plots.size===scan.data.plots,plots:[...plots.values()].sort((a,b)=>a[0]-b[0]),events};
}
async function main([action,folder,arg,...options]) {
  if (folder && action==='export' && arg) {
    const fields=new Map([['--player-handle','player_handle'],['--player-github','github_login'],['--submitted-by','submitted_by_github']]);
    const credits={};
    let saves=false;
    while (options.length) {
      const flag=options.shift();
      if (flag==='--include-saves') { saves=true; continue; }
      const key=fields.get(flag), value=options.shift();
      if (!key || !value || value.startsWith('--') || key in credits) throw Error('Invalid, incomplete or repeated credit option.');
      credits[key]=value;
    }
    const m=await exportMatch(resolve(folder),resolve(arg),saves,credits);
    console.log(m.id,'local review draft only. Review dialogue, names, saves and model prompts before sharing.');
  } else if(folder && action==='scene') {
    console.log(JSON.stringify(await scene(resolve(folder),Number(arg),options[0])));
  } else if (folder && ['seal','check'].includes(action)) {
    console.log(await verify(resolve(folder),action==='seal'),'files checked. A manual privacy review is still needed.');
  } else throw Error('Usage: archive.mjs export MATCH NEW_FOLDER [--include-saves] [--player-handle NAME] [--player-github LOGIN] [--submitted-by LOGIN] | seal FOLDER | check FOLDER | scene FOLDER TURN [REVISION]');
}
if(process.argv[1] && pathToFileURL(resolve(process.argv[1])).href===import.meta.url)
  main(process.argv.slice(2)).catch(e=>{ console.error(e.message); process.exitCode=1; });

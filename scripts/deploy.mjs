import { orbitXml } from './orbit.mjs';
import { copyFileSync, cpSync, existsSync, lstatSync, mkdirSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs';
import { join, dirname, basename, relative, resolve, sep } from 'node:path';
import { randomUUID } from 'node:crypto';
import { project, digest } from './assemble.mjs';

const marker='civ4-gpt-manifest.json';
const files = dir => readdirSync(dir,{recursive:true,withFileTypes:true}).filter(x=>x.isFile())
  .map(x=>relative(dir,join(x.parentPath,x.name))).sort();
const hashes = dir => Object.fromEntries(files(dir).map(n=>[n,digest(readFileSync(join(dir,n)))]));
const readJson = p=>JSON.parse(readFileSync(p,'utf8'));
export const target = exe=>join(dirname(exe),'Mods','CIVAI');
const plain = path => {
  const info=lstatSync(path);
  if (!info.isDirectory() || info.isSymbolicLink()) throw Error('Expected a regular folder: '+path);
};

export function checkGame(exe) {
  if (basename(exe).toLowerCase()!=='civ4beyondsword.exe' || !lstatSync(exe).isFile()) {
    throw Error('Select the installed Civ4BeyondSword.exe');
  }
  for (const file of ['python24.dll','Assets/CvGameCoreDLL.dll']) {
    if (!lstatSync(join(dirname(exe),file)).isFile()) throw Error('Missing '+file);
  }
  plain(join(dirname(exe),'Mods'));
}
export function preflight(exe,root) {
  checkGame(exe);
  for (const folder of [target(exe),join(root,'app')]) {
    if (existsSync(folder)) throw Error('Existing folder preserved: '+folder+'. See the upgrade instructions in README.md.');
  }
}

export function verify(root, full=true) {
  const app=join(root,'app');
  plain(app);
  const cfg=readJson(join(app,'install.json'));
  if (!/^[0-9a-f-]{36}$/.test(cfg.id)||!cfg.mod||!cfg.runtime) throw Error('Unrecognized install manifest.');
  checkGame(cfg.exe);
  const mod=target(cfg.exe);
  plain(mod);
  if (readJson(join(mod,marker)).id!==cfg.id) throw Error('Mod and launcher belong to different installations.');
  if (full) {
    for (const [base,info] of [[app,cfg.runtime],[mod,cfg.mod]]) for (const [name,hash] of Object.entries(info)) {
      // BtS rewrites its own INI after the first launch.
      const file=resolve(base,name);
      if (!file.startsWith(base+sep)||!lstatSync(file).isFile()) throw Error('Missing or invalid file: '+name);
      if (name!=='CIVAI.ini'&&digest(readFileSync(file))!==hash) throw Error('File changed: '+file);
    }
  }
  return cfg;
}

export function deploy(exe,root,built) {
  preflight(exe,root);
  const id=randomUUID(), mod=target(exe), app=join(root,'app');
  const temp=join(root,'app-'+id), staged=join(dirname(mod),'CIVAI-'+id);
  mkdirSync(temp,{recursive:true});
  for (const dir of ['model-runner','windows-setup','scripts']) mkdirSync(join(temp,dir));
  for (const name of ['campaign-memory','civai-runner','codex-provider','codex-session','diplomacy','game-tools','scout-trail','usage-log','research-log','turn-pacing','turn-priority','stakes']) {
    const n='model-runner/'+name+'.mjs';
    copyFileSync(join(project,n),join(temp,n));
  }
  for (const file of ['windows-setup/civai-play.mjs','windows-setup/checkpoints.mjs','windows-setup/civai-windows.mjs','scripts/play.mjs','Play.cmd']) {
    copyFileSync(join(project,file),join(temp,file));
  }
  if (existsSync(join(built,'Assets/Python/CivaiOrbit.py'))) orbitXml(exe,built);
  const cfg={id,exe,mod:hashes(built),runtime:hashes(temp)};
  writeFileSync(join(temp,'install.json'),JSON.stringify(cfg,null,2));
  cpSync(built,staged,{recursive:true,errorOnExist:true,force:false});
  writeFileSync(join(staged,marker),JSON.stringify({id}),{flag:'wx'});
  preflight(exe,root);
  renameSync(staged,mod);
  let moved=false;
  try {
    renameSync(temp,app);
    moved=true;
    return verify(root);
  } catch (e) {
    if (moved) renameSync(app,temp);
    renameSync(mod,staged);
    throw e;
  }
}

// Deactivate this installation, never delete a mod, match, save or user configuration.
export function archive(root) {
  const {exe,id}=verify(root,false);
  const mod=target(exe), app=join(root,'app');
  const backup=join(dirname(exe),'Civ4-GPT-backup-'+id);
  const oldApp=join(root,'app-backup-'+id);
  if (existsSync(backup)||existsSync(oldApp)) throw Error('Backup path occupied.');
  renameSync(mod,backup);
  try { renameSync(app,oldApp); } catch(e) { renameSync(backup,mod); throw e; }
  return {backup,oldApp};
}

import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readFileSync, rmSync, realpathSync, accessSync, constants } from 'node:fs';
import { join, dirname, resolve, basename } from 'node:path';
import { parseArgs } from 'node:util';
import { build } from './build.mjs';
import { archive, deploy, preflight, target, verify } from './deploy.mjs';
import { codexExecutable } from '../model-runner/codex-provider.mjs';

const root=join(process.env.LOCALAPPDATA||'.','Civ4-GPT');
const system=join(process.env.SystemRoot||'.','System32');
const ps=join(system,'WindowsPowerShell','v1.0','powershell.exe');
function shell(script,env={}) {
  return execFileSync(ps,['-NoProfile','-NonInteractive','-STA','-Command',
    "$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; "+script],
    {windowsHide:true,env:{...process.env,...env},encoding:'utf8'}).trim();
}
function findGame(pick,interactive) {
  if (pick) return realpathSync(resolve(pick));
  const paths=[];
  try {
    const steam=shell('(Get-ItemProperty -LiteralPath HKCU:\\Software\\Valve\\Steam).SteamPath');
    if (steam) paths.push(steam);
  } catch {}
  if (process.env['ProgramFiles(x86)']) paths.push(join(process.env['ProgramFiles(x86)'],'Steam'));
  for (const dir of [...paths]) {
    const folders=join(dir,'steamapps','libraryfolders.vdf');
    if (!existsSync(folders)) continue;
    for (const m of readFileSync(folders,'utf8').matchAll(/"path"\s*"([^"]+)"/gi)) paths.push(m[1].replaceAll('\\\\','\\'));
  }
  const found=[...new Set(paths.map(dir=>resolve(dir,'steamapps','common',
    "Sid Meier's Civilization IV Beyond the Sword",'Beyond the Sword','Civ4BeyondSword.exe')).filter(existsSync).map(p=>realpathSync(p).toLowerCase()))];
  if (found.length===1) return realpathSync(found[0]);
  if (!interactive) throw Error('Provide --game-exe PATH to identify a single installation.');
  const selected=shell("Add-Type -AssemblyName System.Windows.Forms; $d=New-Object Windows.Forms.OpenFileDialog; "+
    "$d.Title='Locate Beyond the Sword'; $d.Filter='Beyond the Sword|Civ4BeyondSword.exe'; "+
    "if($d.ShowDialog() -eq 'OK'){$d.FileName}");
  if (!selected) throw Error('Select Civ4BeyondSword.exe or use --game-exe PATH.');
  return realpathSync(selected);
}

function shortcut(exe,remove=false) {
  try {
    shell([
      "$path=Join-Path ([Environment]::GetFolderPath('Programs')) 'Civ4-GPT.lnk'",
      "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($path)",
      "if ((Test-Path -LiteralPath $path) -and ($s.TargetPath -ne $env:C4_PLAY)) {throw 'Existing shortcut preserved'}",
      remove ? "if(Test-Path -LiteralPath $path){Remove-Item -LiteralPath $path}" :
      "$s.TargetPath=$env:C4_PLAY; $s.WorkingDirectory=(Split-Path -Parent $env:C4_PLAY); $s.IconLocation=$env:C4_ICON+',0'; $s.Save()",
    ].join('; '),{C4_PLAY:join(root,'app','Play.cmd'),C4_ICON:exe});
    if (!remove) console.log('Start menu shortcut: Civ4-GPT');
  } catch { console.warn('Start menu shortcut unchanged. You can use Play.cmd.'); }
}
function ensureClosed() {
  const rows=execFileSync(join(system,'tasklist.exe'),['/FI','IMAGENAME eq Civ4BeyondSword.exe','/FO','CSV','/NH'],
    {encoding:'utf8',windowsHide:true});
  if (/^"Civ4BeyondSword\.exe"/im.test(rows)) throw Error('Save your game and close Beyond the Sword first.');
}

async function codexCheck() {
  const exe=await codexExecutable();
  const p=spawnSync(exe,['login','status'],{encoding:'utf8',timeout:15000,windowsHide:true});
  if (p.status!==0 || !/chatgpt/i.test(p.stdout+p.stderr)) throw Error('Run codex login and choose ChatGPT first.');
  console.log('Codex CLI and ChatGPT sign-in detected. No model request was made.');
}

async function main(){
  if (process.platform!=='win32' || !process.env.LOCALAPPDATA || parseInt(process.versions.node)<24) {
    throw Error('Windows and Node.js 24 or newer are required.');
  }
  const {values:v,positionals}=parseArgs({allowPositionals:true,options:{
    'game-exe':{type:'string'},verify:{type:'boolean'},uninstall:{type:'boolean'},check:{type:'boolean'},
  }});
  if ([v.verify,v.uninstall,v.check].filter(Boolean).length>1 || positionals.length>1 ||
    (positionals.length && v['game-exe'])) throw Error('Use a single mode and at most one executable path.');
  if (v.verify) {
    console.log('Verified files for:',verify(root).exe);
    await codexCheck();
    return;
  }
  ensureClosed();
  if (v.uninstall) {
    const {exe}=verify(root,false);
    const result=archive(root);
    shortcut(exe,true);
    console.log('Deactivated. Saves and matches preserved. Backups:',result);
    return;
  }
  const exe=findGame(v['game-exe']??positionals[0]??process.env.CIVAI_BTS_EXE,!v.check);
  console.log('Game:',exe);
  console.log('Destination:',target(exe));
  preflight(exe,root);
  accessSync(dirname(target(exe)),constants.W_OK);
  await codexCheck();
  if (v.check) return;
  const built=await build(root);
  ensureClosed();
  deploy(exe,root,built);
  shortcut(exe);
  console.log('Installed and verified. Open Play.cmd to play.');
  // Delete only the disposable build directory that this invocation created.
  const work=dirname(dirname(built));
  if (dirname(work)===root && /^build-[a-z0-9]{6}$/i.test(basename(work))) {
    try { rmSync(work,{recursive:true,maxRetries:3}); }
    catch { console.warn('Temporary build files retained at',work); }
  }
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});

import { readFileSync } from 'node:fs';
import { join,resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { codexExecutable } from '../model-runner/codex-provider.mjs';

const app=resolve(import.meta.dirname,'..');
const {exe}=JSON.parse(readFileSync(join(app,'install.json')));
const mode=process.argv[2];
if (!['new','resume'].includes(mode)) throw Error('Use new or resume.');
const cli=await codexExecutable();
const login=spawnSync(cli,['login','status'],{encoding:'utf8',timeout:15000,windowsHide:true});
if (login.status!==0 || !/chatgpt/i.test(login.stdout+login.stderr)) {
  throw Error('Sign in to Codex with ChatGPT first. Run codex login.');
}
const args=[join(app,'windows-setup','civai-play.mjs'),mode];
if (mode==='resume' && process.argv[3]) args.push(process.argv[3]);
args.push('--game-exe',exe,'--matches-root',resolve(app,'..','matches'));
const result=spawnSync(process.execPath,args,{
  stdio:'inherit',env:{...process.env,CIVAI_GPT_PROVIDER:'chatgpt',CIVAI_CODEX_EXE:cli},
});
if (result.error) throw result.error;
process.exitCode=result.status??1;

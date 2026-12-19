// Local accounting only. Never read chat, prompts, game orders or authentication files.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
const {values}=parseArgs({options:{file:{type:'string'},from:{type:'string'},to:{type:'string'}}});
const first=Number(values.from??0), last=Number(values.to??Number.MAX_SAFE_INTEGER);
if (![first,last].every(Number.isSafeInteger)||first<0||first>last) throw Error('Use --from N --to M, 0 <= N <= M.');
function latest(){
  const root=join(process.env.LOCALAPPDATA,'Civ4-GPT','matches');
  const id=readFileSync(join(root,'active-match.txt'),'utf8').trim();
  if (!/^[A-Za-z0-9_-]+$/.test(id)) throw Error('Unexpected match identifier.');
  return join(root,id,'bridge','token-usage.jsonl');
}
const lines=readFileSync(values.file??latest(),'utf8').trim().split(/\r?\n/);
const summary={requests:0,skipped:0,input:0,cachedInput:0,output:0};
let start=Infinity,end=-Infinity;
for (const line of lines){
  if (!line.trim()) continue;
  let row;
  try { row=JSON.parse(line); } catch { summary.skipped++; continue; }
  if (row?.turn<first || row?.turn>last) continue;
  const {turn,timestamp,inputTokens:i,cachedInputTokens:c,outputTokens:o}=row??{};
  const t=Date.parse(timestamp);
  if (![turn,i,c,o].every(n=>Number.isSafeInteger(n)&&n>=0)||c>i||!Number.isFinite(t)) {
    summary.skipped++;continue;
  }
  start=Math.min(start,t);
  end=Math.max(end,t);
  summary.requests++;
  summary.input+=i;
  summary.cachedInput+=c;
  summary.output+=o;
}
const total=summary.input+summary.output;
console.log(JSON.stringify({...summary,uncachedInput:summary.input-summary.cachedInput,total,
  cachedInputPercent:summary.input?+(100*summary.cachedInput/summary.input).toFixed(1):null,
  elapsedSeconds:summary.requests?Math.round((end-start)/1000):null,
  estimatedTokensPerHour:end>start?Math.round(total*3600000/(end-start)):null,
},null,2));

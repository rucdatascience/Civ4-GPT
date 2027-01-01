import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { execFileSync } from 'node:child_process';

export const project = resolve(import.meta.dirname, '..');
export const digest = data => createHash('sha256').update(data).digest('hex');
const read = file => readFileSync(file,'latin1').replaceAll('\r\n','\n');
const hashText = str => digest(Buffer.from(str,'latin1'));
const check = (value, expected, name) => {
  if (value !== expected) throw Error('Unexpected contents of '+name+'. Verify the checkout and pinned dependencies.');
};
const system = name => join(process.env.SystemRoot,'System32',name+'.exe');

export function unpack(work, cache) {
  const sources = JSON.parse(readFileSync(join(project,'scripts','sources.json')));
  mkdirSync(cache,{recursive:true});
  for (const [name,{repo,commit,sha256}] of Object.entries(sources)) {
    const archive = join(cache,name+'-'+commit+'.zip');
    if (!existsSync(archive)) {
      console.log('Downloading '+repo+' @ '+commit.slice(0,10));
      const temp = join(work,name+'.part');
      execFileSync(system('curl'), ['-q','--proto','=https','--proto-redir','=https','-fsSL',
        '--retry','2','--max-time','420','--output',temp,'https://codeload.github.com/'+repo+'/zip/'+commit],
      {stdio:'inherit'});
      check(digest(readFileSync(temp)),sha256,repo);
      renameSync(temp,archive);
    }
    check(digest(readFileSync(archive)),sha256,archive);
    console.log('Verified '+repo);
    mkdirSync(join(work,name));
    execFileSync(system('tar'), ['-xf',archive,'-C',join(work,name),'--strip-components','1'],{stdio:'inherit'});
  }
}

// This reader accepts only the pinned CIVAI patch. Preserve the SDK's 8-bit characters.
export function patchEngine(work) {
  const sections=read(join(work,'civai','engine','civai-engine.patch')).split(/^diff --git /m).slice(1);
  check(sections.length,31,'engine patch file count');
  for (const section of sections) {
    const [,name]=section.match(/^a\/([a-zA-Z0-9_]+\.(?:h|cpp)) b\/\1\n/)??[];
    if (!name) throw Error('Unexpected engine path');
    const file=join(work,'sdk',name);
    const src=read(file).split('\n'), out=[];
    let pos=0;
    for (const chunk of section.split(/^@@ /m).slice(1)) {
      const [head,...body]=chunk.split('\n');
      const [,oldLine,removed='1',newLine,added='1']=head.match(/^-(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/);
      const start=+oldLine-(+removed?1:0);
      if (start<pos) throw Error('Overlapping hunks in '+name);
      out.push(...src.slice(pos,start));
      pos=start;
      const dest=out.length;
      check(dest,+newLine-(+added?1:0),name);
      for (const line of body) {
        if (!line) continue;
        if (!' +-'.includes(line[0])) throw Error('Invalid patch line in '+name);
        if (line[0]!=='+') {
          check(src[pos]?.trimEnd(),line.slice(1).trimEnd(),name+' line '+(pos+1));
          if (line[0]===' ') out.push(src[pos]);
          pos++;
        } else out.push(line.slice(1));
      }
      check(pos-start,+removed,name);
      check(out.length-dest,+added,name);
    }
    writeFileSync(file,out.concat(src.slice(pos)).join('\n'),'latin1');
  }
}

// Each header describes an offset in the original file, a deletion count and an insertion count.
export function applyChanges(base,{delta,from,to,finalLF}) {
  check(hashText(base),from,delta+' input');
  const src=base.split('\n'), script=read(join(project,'changes',delta)).split('\n');
  if (src.at(-1)==='') src.pop();
  if (script.at(-1)==='') script.pop();
  const result=[];
  let pos=0;
  for (let i=0;i<script.length;) {
    const [,offset,drop,add]=script[i++].match(/^@@ (\d+) (\d+) (\d+) @@$/);
    if (+offset<pos || +offset + +drop>src.length || i + +add>script.length) throw Error('Bad overlay '+delta);
    result.push(...src.slice(pos,+offset),...script.slice(i,i + +add));
    i += +add;
    pos=+offset + +drop;
  }
  const text=result.concat(src.slice(pos)).join('\n')+(finalLF?'\n':'');
  check(hashText(text),to,delta+' result');
  return text;
}

export function assemble(work) {
  patchEngine(work);
  // The archive already occupies "civai" on case-insensitive file systems.
  const mod=join(work,'dist','CIVAI');
  for (const file of ['CIVAI.ini','Assets/Python/ClaudeBridge.py','Assets/Python/ClaudeEventManager.py',
    'Assets/Python/EntryPoints/CvEventInterface.py','Assets/XML/PythonCallbackDefines.xml','Assets/XML/Text/CIVAI_GameText.xml']) {
    mkdirSync(resolve(mod,file,'..'),{recursive:true});
    copyFileSync(join(work,'civai','mod','CIVAI',file),join(mod,file));
  }
  const changes=JSON.parse(readFileSync(join(project,'changes','index.json')));
  for (const [name,info] of Object.entries(changes)) {
    const file=name.startsWith('CIVAI/') ? join(work,'dist',name) : join(work,name);
    writeFileSync(file,applyChanges(read(file),info),'latin1');
  }
  for (const n of ['Alliance','AllianceUI','Group','Orbit','OrbitUI','Campaign','DiploUi','Negotiation','TradeTerms','Sovereignty','Politics','Ultimatum','Delegation','Research','Chat','Council','Notices','Journal']) {
    const file=join('Assets','Python','Civai'+n+'.py');
    copyFileSync(join(project,'game-plugin','CIVAI',file),join(mod,file));
  }
  return mod;
}

import { mkdirSync, mkdtempSync, copyFileSync, readFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { assemble, unpack, digest } from './assemble.mjs';
import { compile } from './compile.mjs';

export async function build(root) {
  mkdirSync(root,{recursive:true});
  const work = mkdtempSync(join(root,'build-'));
  console.log('Working directory:',work);
  unpack(work,join(root,'cache'));
  const mod = assemble(work);
  const dll = await compile(work);
  const bytes = readFileSync(dll);
  if (bytes.length<1000000 || bytes.toString('ascii',0,2)!=='MZ' ||
      bytes.readUInt16LE(bytes.readUInt32LE(60)+4)!==0x14c) throw Error('Invalid x86 mod DLL');
  console.log('Mod DLL SHA-256',digest(bytes));
  copyFileSync(dll,join(mod,'Assets','CvGameCoreDLL.dll'));
  return mod;
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  if (process.argv.length!==3) throw Error('Usage: node scripts/build.mjs BUILD_DIRECTORY');
  console.log('Built mod:',await build(resolve(process.argv[2])));
}

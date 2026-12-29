import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync} from 'node:fs';
import {join, dirname} from 'node:path';
import {tmpdir} from 'node:os';
import {orbitXml} from './orbit.mjs';

test('append two processes to the installed BtS or Warlords table, preserving IDs and rates', t => {
  const root = mkdtempSync(join(tmpdir(), 'civai-xml-'));
  t.after(() => rmSync(root, {recursive:true, force:true}));
  const exe = join(root,'Beyond the Sword','Civ4BeyondSword.exe');
  const dest = join(root,'mod');
  const rel = 'Assets/XML/GameInfo/CIV4ProcessInfo.xml';
  const base = join(root,'Warlords',rel);
  const bts = join(dirname(exe),rel);
  const xml = '<ProcessInfos><ProcessInfo><Type>PROCESS_WEALTH</Type><Rate>100</Rate></ProcessInfo></ProcessInfos>';
  assert.throws(() => orbitXml(exe,dest), /missing/);
  for (const [file, source] of [[base,xml],[bts,xml.replace('100','80')]]) {
    mkdirSync(dirname(file),{recursive:true});
    writeFileSync(file,source);
    orbitXml(exe,dest);
    orbitXml(exe,dest);
    const result = readFileSync(join(dest,rel),'latin1');
    assert.equal(readFileSync(file,'latin1'),source);
    assert.ok(result.startsWith(source.replace('</ProcessInfos>','')));
    assert.equal(result.match(/<ProcessInfo>/g).length,3);
    assert.equal(result.match(/TECH_SATELLITES/g).length,2);
    assert.ok(result.includes('PROCESS_CIVAI_SATELLITE'));
    assert.ok(result.includes('PROCESS_CIVAI_ASAT'));
    const labels = readFileSync(join(dest,'Assets/XML/Text/CIVAI_Orbit.xml'),'latin1');
    for (const name of ['Recon Satellite','ASAT Missile']) assert.ok(labels.includes(name));
  }
  writeFileSync(bts,xml.replace('PROCESS_WEALTH','PROCESS_CIVAI_ASAT'));
  assert.throws(() => orbitXml(exe,dest),/Unexpected/);
});

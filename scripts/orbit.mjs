import {existsSync, readFileSync, mkdirSync, writeFileSync} from 'node:fs';
import {join,dirname} from 'node:path';

// Extend the local game's process table at install time. Keep the player's
// existing commerce rates and all save-file process numbers unchanged.
const definitions=[
  ['SATELLITE','Recon Satellite','One satellite. Open Orbit to deploy it over a map tile for continuing observation within three tiles. Check progress in Orbit.',
   ',Art/Interface/Buttons/TechTree/Satellites.dds,Art/Interface/Buttons/TechTree_Atlas.dds,7,7'],
  ['ASAT','ASAT Missile','One anti-satellite missile. Open Orbit to intercept one satellite belonging to a civilization already at war with you.',
   ',Art/Interface/Buttons/Units/ICBM.dds,Art/Interface/Buttons/Beyond_the_Sword_Atlas.dds,6,12'],
];
const msg=(tag,s)=>'<TEXT><Tag>'+tag+'</Tag>'+['English','French','German','Italian','Spanish'].map(l=>'<'+l+'>'+s+'</'+l+'>').join('')+'</TEXT>';
export function orbitXml(exe,mod) {
  const dir=dirname(exe);
  const rel='Assets/XML/GameInfo/CIV4ProcessInfo.xml';
  const source=[dir,join(dir,'..','Warlords'),join(dir,'..')].map(base=>join(base,rel)).find(existsSync);
  if (!source) throw Error('The BtS installation is missing its city processes (CIV4ProcessInfo.xml).');
  const xml=readFileSync(source,'latin1');
  if (!xml.includes('</ProcessInfos>') || !xml.includes('PROCESS_WEALTH') || xml.includes('PROCESS_CIVAI_'))
    throw Error('Unexpected process table: '+source);
  let rows='', text='<?xml version="1.0" encoding="ISO-8859-1"?>\n<Civ4GameText xmlns="http://www.firaxis.com">\n';
  for (const [id,name,help,icon] of definitions) {
    const tag='TXT_KEY_PROCESS_CIVAI_'+id;
    rows+='\n<ProcessInfo><Type>PROCESS_CIVAI_'+id+'</Type><Description>'+tag+'</Description>'+
      '<Strategy>'+tag+'_STRATEGY</Strategy><TechPrereq>TECH_SATELLITES</TechPrereq>'+
      '<ProductionToCommerceModifiers>'+'<iProductionToCommerceModifier>0</iProductionToCommerceModifier>'.repeat(4)+
      '</ProductionToCommerceModifiers><Button>'+icon+'</Button></ProcessInfo>\n';
    text+=msg(tag,name)+'\n'+msg(tag+'_STRATEGY',help)+'\n';
  }
  for (const [path,value] of [[rel,xml.replace('</ProcessInfos>',rows+'</ProcessInfos>')],
    ['Assets/XML/Text/CIVAI_Orbit.xml',text+'</Civ4GameText>\n']]) {
    const dest=join(mod,path);
    mkdirSync(dirname(dest),{recursive:true});
    writeFileSync(dest,value,'latin1');
  }
}

import {test} from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
const html=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8');
const js=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const fixture=JSON.parse(fs.readFileSync(new URL('../artifacts/live-finney-audit.json',import.meta.url),'utf8'));
const elements=new Map();
function makeElement() {
  return {value:'',textContent:'',disabled:true,children:[],classList:{add(){},remove(){}},
    addEventListener(){},appendChild(el){this.children.push(el);},click(){}};
}
function get(id) {if(!elements.has(id))elements.set(id,makeElement());return elements.get(id);}
for(const [id,value] of Object.entries({inKappa:'0.5',inCartel:'0.45',inWeights:'1,0.5',inN:'60',inN10:'14',inN01:'2'}))get(id).value=value;
const context=vm.createContext({
  document:{getElementById:get,querySelectorAll:()=>[],createElement:()=>makeElement()},
  fetch:async path=>{
    if(path.endsWith('live-finney-audit.json'))return {ok:true,json:async()=>fixture};
    if(path.endsWith('subverify-audit.sarif'))return {ok:false,json:async()=>null};
    // Fake public RPC only; never make network calls.
    assert.equal(path,'https://entrypoint-finney.opentensor.ai:443');
    return {ok:true,json:async()=>({result:{number:'0x123',parentHash:'test'}})};
  }, console,
});
vm.runInContext(js,context);
const result=()=>JSON.parse(get('u16Out').textContent);
test('valid and invalid browser stats gate, including 2000 discordances',()=>{
  context.runGate();
  assert.equal(result().decision,'SHIP');
  assert.equal(result().exact_sign_pvalue,0.004181);
  assert.equal(result().ci_method,'paired_wilson_bonferroni_approximate');
  get('inN').value='10';
  context.runGate();
  assert.ok(result().error);
  get('inN').value='2000';get('inN10').value='1000';get('inN01').value='1000';
  context.runGate();
  assert.equal(result().exact_sign_pvalue,1);
  assert.equal(result().decision,'INCONCLUSIVE');
  get('inN').value='44';get('inN10').value='44';get('inN01').value='0';
  context.runGate();
  assert.ok(result().ci_95[0]<result().ci_95[1]);
  assert.equal(result().ci_95[1],1);
});
test('weight parser rejects missing, nonfinite and negative weights',()=>{
 for(const bad of ['1,,2','1,Infinity','-1,2','0,0','1,nan']) {
   get('inWeights').value=bad;
   context.runQuant();
   assert.ok(result().error);
 }
 get('inWeights').value='1,0.5';context.runQuant();
 assert.equal(result().finding,'PASS: Clean u16 quantization');
});
test('head ping leaves recorded snapshot and missing SARIF remains disabled',async()=>{
 await new Promise(resolve=>setImmediate(resolve));
 const block=get('kpiBlock').textContent;
 assert.match(get('finneyBadge').textContent,/Recorded snapshot: 2026-12-27/);
 assert.equal(get('btnExportSarif').disabled,true);
 await context.pingFinney();
 assert.equal(get('kpiBlock').textContent,block);
 assert.match(get('finneyBadge').textContent,/table unchanged/);
 assert.match(get('finneyLog').textContent,/LIVE HEAD PING ONLY/);
});

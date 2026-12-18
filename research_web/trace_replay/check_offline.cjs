"use strict";
// Real JS runtime + deterministic DOM harness; not a substitute for visual layout.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
class Element {
  constructor(){this.children=[];this.textContent="";this.value="";this.checked=false;this.handlers={};}
  append(...nodes){this.children.push(...nodes);if(this.value===""&&nodes[0]&&nodes[0].value)this.value=nodes[0].value;}
  replaceChildren(...nodes){this.children=nodes;this.textContent="";}
  addEventListener(event,fn){this.handlers[event]=fn;}
  setAttribute(k,v){this[k]=v;}
  focus(){this.focused=true;}
  fire(event){this.handlers[event]?.();}
}
const html=fs.readFileSync(path.join(__dirname,"index.html"),"utf8");
const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
for(const n of ["logsrc","sersrc","dagsrc"]) elements[n].checked=true;
elements.cursor.value="20";
global.window={};
global.document={getElementById:id=>elements[id],createElement:()=>new Element(),createElementNS:()=>new Element(),
createTextNode:text=>({textContent:text})};
require("./data.js");
const {recommend}=require("./replay.js");
assert.equal(elements.case.children.length,4);
assert.equal(elements.measure.children.length,7);
assert.equal(elements.clock.textContent,"20 ms");
elements.case.value="3";elements.case.fire("change");
elements.cursor.value="0";elements.cursor.fire("input");
assert.equal(elements.clock.textContent,"0 ms");
assert.match(elements.decision.children[0].textContent,/Chưa đủ/);
elements.cursor.value="20";elements.cursor.fire("input");
for(const n of ["logsrc","sersrc","dagsrc"]){elements[n].checked=false;elements[n].fire("change");}
assert.match(elements.decision.children[0].textContent,/Chưa đủ/);
assert.match(elements.dag.children[0].textContent,/ablation/);
assert.match(elements.truth.textContent,/Từ chối/);
assert.match(html,/connect-src 'none'/);
assert.doesNotMatch(html,/(src|href)="https?:\/\//i);
const app=fs.readFileSync(path.join(__dirname,"replay.js"),"utf8");
assert.doesNotMatch(app,/\b(fetch\(|XMLHttpRequest|WebSocket|sendBeacon)\b/);
if(process.argv[2]){
 const parity=JSON.parse(fs.readFileSync(process.argv[2]));
 for(const [i,m,p,t,d] of parity)assert.deepEqual(recommend(window.REPLAY_DATA.cases[i],t,p,m),d);
 console.log(parity.length,"Python/JS decision cases match");
}
console.log("DOM harness: selection, timeline, evidence masking, truth, offline policy");

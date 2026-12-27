// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Матч в браузере: 4 потока против 1, парные случайные дебюты. Нужен playwright и собранный web/site.
//   node tools/web_match.js ПАРТИЙ МС_НА_ХОД
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),W=path.join(__dirname,'../web/site'),N=+process.argv[2],MS=+process.argv[3]
const T={html:'text/html',js:'text/javascript',wasm:'application/wasm'}
const s=require('http').createServer((q,r)=>{const u=q.url.split('?')[0];r.setHeader('Cross-Origin-Embedder-Policy','require-corp');r.setHeader('Cross-Origin-Opener-Policy','same-origin')
if(u==='/x'){r.setHeader('content-type','text/html');return r.end('<html>')}const p=W+u;if(!fs.existsSync(p)){r.statusCode=404;return r.end()}r.setHeader('content-type',T[path.extname(p).slice(1)]||'text/plain');r.end(fs.readFileSync(p))}).listen(8820)
const mt='/mt/'+fs.readdirSync(W+'/mt')[0]+'/run.js?n='
;(async()=>{const b=await chromium.launch(),p=await b.newPage();p.on('console',m=>console.log(m.text()));p.on('pageerror',e=>console.log('ERR',e.message));await p.goto('http://localhost:8820/x')
await p.evaluate(async([mt,N,MS])=>{
let seed=1403;const rnd=()=>{seed=(seed+0x6D2B79F5)|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/2**32}
const mk=n=>new Promise(ok=>{const w=new Worker(mt+n);let id=0;const wait={};const e={n,d:0,k:0,ask:q=>new Promise(f=>{wait[++id]=f;w.postMessage({...q,id})})};w.onmessage=m=>{m=m.data;if(m.ready)return ok(e);if(m.info){const x=m.info.match(/depth (\d+)/);if(x)e.l=+x[1];return}if(wait[m.id]){wait[m.id](m);delete wait[m.id]}};w.onerror=x=>console.log('ERR',x.message)})
const A=await mk(4),B=await mk(1);const P=s=>{const q=s.split('\n');return{l:q[1].trim().split(/\s+/).filter(Boolean),r:q[3],w:q[0].split(' ')[1]==='w'}}
async function opening(){for(;;){let m=[];for(let i=0;i<8;i++){const x=P((await B.ask({moves:m.join(' ')})).state);if(x.r||!x.l.length)break;m.push(x.l[Math.floor(rnd()*x.l.length)])}const x=P((await B.ask({moves:m.join(' ')})).state);if(m.length===8&&!x.r)return m}}
async function game(o,wh,bl){const m=o.slice();for(;;){const e=m.length%2?bl:wh,x=await e.ask({moves:m.join(' '),go:'best',ms:MS}),y=P(x.state);if(y.r)return y.r==='mate'?(y.w?0:1):.5;if(m.length>=400)return .5;e.d+=e.l;e.k++;m.push(x.move)}}
let W=0,D=0,L=0,pr=[];const t0=Date.now()
for(let i=0;i<N/2;i++){const o=await opening(),x=await game(o,A,B),y=1-await game(o,B,A);for(const z of[x,y])z===1?W++:z===0?L++:D++;pr.push((x+y)/2)
if(i%10===9||i===N/2-1){const n=pr.length,s=pr.reduce((a,v)=>a+v)/n,sd=Math.sqrt(pr.reduce((a,v)=>a+(v-s)**2,0)/(n-1)/n),E=v=>Math.round(400*Math.log10(v/(1-v)));console.log(`${2*n} партий +${W} =${D} -${L} ${s.toFixed(4)} Эло ${E(s)} [${E(Math.max(.001,s-1.96*sd))}, ${E(Math.min(.999,s+1.96*sd))}] глубина ${(A.d/A.k).toFixed(2)} / ${(B.d/B.k).toFixed(2)} ${Math.round((Date.now()-t0)/1000)} с`)}}
},[mt,N,MS]);await b.close();s.close();s.closeAllConnections()})().catch(e=>{console.log(e);process.exit(1)})

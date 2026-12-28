// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Проверка страницы в браузере: node web/test/ui.js ПАПКА_ДЛЯ_СНИМКОВ ПОРТ (сначала web/test/serve.py web/site ПОРТ)
const {chromium,devices}=require('playwright');const [,,S,P]=process.argv;const U=`http://localhost:${P}/`;
const strip=(d,s)=>{const {defaultBrowserType,...o}=devices[d];return {...o,deviceScaleFactor:s||1}};let bad=0
const ok=(n,c,x='')=>{if(!c)bad++;console.log(c?'ok  ':'FAIL',n,x)};
const GAME='1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5 Qg5 5. Nxf7 Qxg2';
(async()=>{const b=await chromium.launch();
const make=async(dev,init)=>{const c=await b.newContext({...strip(dev),serviceWorkers:'block',permissions:['clipboard-read','clipboard-write']});await c.addInitScript(()=>{const W=Worker;window.ws=[];window.Worker=class extends W{constructor(...a){super(...a);ws.push(this)}}});const p=await c.newPage();p.er=[];p.on('pageerror',e=>p.er.push(e.message));p.on('console',m=>m.type()=='error'&&p.er.push(m.text()));await p.goto(U);await st(p,/Ваш ход/);return p};
const st=(p,re,t=30000)=>p.waitForFunction(r=>new RegExp(r).test(document.getElementById('status').textContent),re.source,{timeout:t});
const vis=(p,s)=>p.locator(s).isVisible();const mv=async(p,a,z)=>{await p.click(`[data-s=${a}]`);await p.click(`[data-s=${z}]`)};
const run=async(n,dev)=>{const p=await make(dev),t=s=>`${n}: ${s}`,phone=n=='iphone';
 await p.click('#review');await p.waitForFunction(()=>document.querySelector('main').classList.contains('empty'),null,{timeout:3000});ok(t('пустой разбор: форма видна'),await vis(p,'#pgn')&&!await vis(p,'#graph')&&!await vis(p,'#tools')&&!await vis(p,'#pick'));ok(t('доска в пустом разборе'),await vis(p,'#board')===!phone);
 const box=await p.locator('#imp .main').boundingBox();ok(t('кнопка «Разобрать» на экране без прокрутки'),box.y+box.height<p.viewportSize().height,Math.round(box.y));await p.screenshot({path:`${S}/new-${n}-review.png`});
 await p.reload();await p.waitForTimeout(1500);ok(t('после перезагрузки форма осталась'),await vis(p,'#pgn'));
 await p.fill('#pgn','1. e4 Кх9');await p.click('#imp .main');await p.waitForFunction(()=>document.getElementById('bad').textContent);ok(t('плохая запись объяснена'),true,await p.textContent('#bad'));
 await p.fill('#pgn',GAME);await p.click('#imp .main');await p.waitForFunction(()=>document.querySelectorAll('#moves .chip').length===10,null,{timeout:40000});ok(t('разбор 10 ходов'),await vis(p,'#graph')&&await vis(p,'#board')&&await vis(p,'#tools'));
 await p.click('[data-t=play]');await st(p,/Ваш ход/);
 for(const x of['set','help','games']){await p.click(`[data-t=${x}]`);ok(t(x+': кнопок ходов нет'),!await vis(p,'#tools')&&(!phone||!await vis(p,'#status')));if(x!='help')await p.screenshot({path:`${S}/new-${n}-${x}.png`})}
 await p.click('[data-t=set]');await p.check('#show');await p.click('[data-t=play]');await mv(p,'e2','e4');await st(p,/Движок/);await st(p,/Ваш ход/);
 const bar=()=>p.evaluate(()=>{const f=document.querySelector('#bar').getBoundingClientRect(),i=document.querySelector('#bar div').getBoundingClientRect(),d=document.querySelector('#board').getBoundingClientRect();return{left:f.right<=d.left-5&&f.left>=0,tall:Math.abs(f.height-d.height-12)<1,bottom:Math.abs(i.bottom-f.bottom)<2,top:Math.abs(i.top-f.top)<2,sq:Math.abs(d.width-d.height)<1}});
 let q=await bar();ok(t('полоса слева, вровень с доской, белые снизу'),q.left&&q.tall&&q.bottom&&!q.top&&q.sq,JSON.stringify(q));await p.click('#flip');q=await bar();ok(t('после поворота белые сверху'),q.top&&!q.bottom);await p.screenshot({path:`${S}/new-${n}-flip.png`});await p.click('#flip');
 await p.click('#eng summary');await p.waitForFunction(()=>/Глубина/.test(document.querySelector('#eng dl').textContent));const e=await p.innerText('#eng dl');ok(t('данные движка'),!/NaN|undefined|–$/.test(e),e.replace(/\n/g,' '));
 await p.click('#fen');ok(t('FEN'),/ w .* 2$/.test(await p.evaluate(()=>navigator.clipboard.readText())),await p.evaluate(()=>navigator.clipboard.readText()));
 await p.locator('#eng').scrollIntoViewIfNeeded();await p.waitForTimeout(1700);await p.screenshot({path:`${S}/new-${n}-play.png`});
 await p.click('#review');await p.waitForTimeout(800);await p.click('[data-t=play]');await st(p,/Ваш ход/);await p.click('#undo');await p.waitForFunction(()=>!document.querySelectorAll('#moves button').length);await mv(p,'d2','d4');await st(p,/Движок/);await st(p,/Ваш ход/);
 await p.click('#new');await p.waitForTimeout(900);await st(p,/Ваш ход/);await p.click('#review');await p.waitForTimeout(500);ok(t('есть партии: кнопка выбора видна'),await vis(p,'#pick'));await p.click('#pick');ok(t('она открывает список'),await vis(p,'#glist .open'));await p.click('[data-t=play]');await p.waitForTimeout(500);await st(p,/Ваш ход/);
 await mv(p,'e2','e4');await st(p,/Движок/);await st(p,/Ваш ход/);await p.click('#quit');await p.click('#quit');await p.waitForTimeout(500);ok(t('после сдачи белых полоса чёрная'),await p.evaluate(()=>document.querySelector('#bar div').getBoundingClientRect().height)<1);await p.click('#review');await p.waitForFunction(()=>document.querySelectorAll('#moves .chip').length===2,null,{timeout:20000});await p.click('#first');await p.waitForTimeout(500);ok(t('в разборе полоса показывает оценку хода'),await p.evaluate(()=>{const x=document.querySelector('#bar div').getBoundingClientRect().height/document.querySelector('#bar').getBoundingClientRect().height;return x>.4&&x<.7}));await p.click('#new');await p.waitForTimeout(900);await st(p,/Ваш ход/);
 const crash=()=>p.evaluate(()=>ws.at(-1).dispatchEvent(new ErrorEvent('error',{message:'проба',cancelable:true})));
 await crash();await st(p,/Ваш ход/);await mv(p,'e2','e4');await st(p,/Движок/);await st(p,/Ваш ход/);ok(t('после сбоя движок перезапустился и ответил'),await p.locator('#moves button').count()===2,'воркеров '+await p.evaluate(()=>ws.length));
 ok(t('ошибок страницы нет'),!p.er.length,p.er.join('|'));ok(t('ширина'),await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 for(let i=0;i<3;i++){await crash();await p.waitForTimeout(i<2?60:0);if(i<2)await p.waitForFunction(k=>ws.length>k,await p.evaluate(()=>ws.length)-1);await p.waitForFunction(()=>!/Перезапускаю/.test(document.getElementById('status').textContent),null,{timeout:20000})}
 console.log('   ',n,'статус после трёх сбоев подряд:',await p.textContent('#status'));await p.context().close()};
await Promise.all([run('ipad','iPad Pro 11 landscape'),run('iphone','iPhone 13')]);await b.close();console.log(bad?bad+' FAILED':'ALL OK')})().catch(e=>{console.log('CRASH',e.message);process.exit(1)})

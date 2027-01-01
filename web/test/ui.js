// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Проверка страницы в браузере: node web/test/ui.js ПАПКА_ДЛЯ_СНИМКОВ ПОРТ (сначала web/test/serve.py web/site ПОРТ)
const {chromium,devices}=require('playwright');const [,,S,P]=process.argv;const U=`http://localhost:${P}/`;
const strip=(d,s)=>{const {defaultBrowserType,...o}=devices[d];return {...o,deviceScaleFactor:s||1}};let bad=0
const ok=(n,c,x='')=>{if(!c)bad++;console.log(c?'ok  ':'FAIL',n,x)};
const GAME='1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5 Qg5 5. Nxf7 Qxg2';
(async()=>{const b=await chromium.launch();
const make=async(dev,init)=>{const c=await b.newContext({...strip(dev),serviceWorkers:'block',permissions:['clipboard-read','clipboard-write']});await c.addInitScript(()=>{const W=Worker;window.ws=[];window.held=[];window.skew=0;const now=performance.now.bind(performance);performance.now=()=>now()+window.skew;window.Worker=class extends W{constructor(...a){super(...a);ws.push(this)}
 postMessage(q){if(window.hold&&q.seed!==undefined)return held.push({w:this,q});super.postMessage(q)}} /* hold: ход Lemma задаёт проверка */});const p=await c.newPage();p.er=[];p.on('pageerror',e=>p.er.push(e.message));p.on('console',m=>m.type()=='error'&&p.er.push(m.text()));await p.goto(U);await st(p,/Ваш ход/);return p};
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

// ---- премувы ----
// Ответ Lemma задаётся проверкой (release), а разрешённые ходы, шах и итог считает настоящий движок.
const premoves=async(n,dev)=>{const p=await make(dev),t=s=>`${n}: ${s}`,cdp=await p.context().newCDPSession(p);p.setDefaultTimeout(15000);
 const sq=s=>p.tap(`[data-s=${s}]`),two=async(a,z)=>{await sq(a);await sq(z)};
 const count=()=>p.locator('#moves [data-n]').count(),pre=()=>p.locator('#board .pre').count(),last=()=>p.locator('#moves [data-n]').last().textContent();
 const moves=k=>p.waitForFunction(k=>document.querySelectorAll('#moves [data-n]').length===k,k),think=()=>p.waitForFunction(()=>held.length===1&&/Движок/.test(document.getElementById('status').textContent));
 const late=m=>p.evaluate(m=>{const {w,q}=held.shift();w.onmessage({data:{id:q.id,move:m}})},m),release=async m=>{await think();await late(m)}; // late: ответ, который странице уже не нужен
 const turnOf=async()=>{await st(p,/Ваш ход|Вам шах/);await p.waitForTimeout(100)};
 const fresh=async()=>{await p.click('#new');await moves(0);await p.evaluate(()=>{held.length=0;scrollTo(0,0)});await p.waitForTimeout(250)};
 const first=async(a='e2',z='e4')=>{await fresh();await two(a,z);await think()};
 const mid=async s=>{const b=await p.locator(`[data-s=${s}]`).boundingBox();return{x:b.x+b.width/2,y:b.y+b.height/2}};
 const touch=(type,q)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:q?[q]:[]});
 const slide=async(a,z)=>{for(let i=1;i<=4;i++)await touch('touchMove',{x:a.x+(z.x-a.x)*i/4,y:a.y+(z.y-a.y)*i/4})};
 const drag=async(f,to)=>{await p.evaluate(()=>scrollTo(0,0));const a=await mid(f),z=await mid(to);await touch('touchStart',a);await slide(a,z);await touch('touchEnd');await p.waitForTimeout(80)}; // 80 мс: быстрее человек не коснётся
 // настоящий ответ движка, без подмены
 await two('e2','e4');await st(p,/Движок/);await two('g1','f3');await moves(3).catch(()=>{});await p.waitForTimeout(300);ok(t('премув сыгран после настоящего ответа движка'),await count()>=3&&(await p.locator('#moves [data-n="3"]').textContent())==='Nf3');
 await p.evaluate(()=>window.hold=true);
 await first();await two('g1','f3');const look=await p.evaluate(()=>{const c=getComputedStyle(document.querySelector('[data-s=f3]'));return c.outlineStyle+' '+c.outlineWidth});
 ok(t('поля премува: цвет и пунктирная рамка, без точек ходов'),await pre()===2&&look==='dashed 4px'&&await p.locator('#board .to').count()===0&&/премув/.test(await p.getAttribute('[data-s=f3]','aria-label')),look);
 await p.screenshot({path:`${S}/pre-${n}.png`});await release('e7e5');await moves(3);await think();ok(t('премув касанием сыгран'),await last()==='Nf3'&&await pre()===0);
 await first();await drag('g1','f3');ok(t('премув перетаскиванием пальцем выбран'),await pre()===2);await release('e7e5');await moves(3);ok(t('и сыгран'),await last()==='Nf3');
 await first();await two('a1','a3');await release('e7e5');await turnOf();ok(t('невозможный премув убран'),await count()===2&&await pre()===0);await two('d2','d4');await think();ok(t('после этого игрок ходит сам'),await count()===3);
 await first();await two('g1','f3');await sq('a5');ok(t('касание пустого поля отменяет премув'),await pre()===0);
 await two('g1','f3');await drag('b1','c3');ok(t('перетаскивание добавляет второй премув'),await pre()===4);await sq('e5');ok(t('касание пустого поля отменяет всю очередь'),await pre()===0&&/белые: конь/.test(await p.getAttribute('[data-s=g1]','aria-label')));await release('e7e5');await turnOf();ok(t('отменённый премув не играется'),await count()===2);
 await first();await two('g1','f3');await p.click('#new');await p.waitForTimeout(300);const n0=await pre();await late('e7e5');await p.waitForTimeout(600);ok(t('новая партия сбрасывает премув'),n0===0&&await count()===0);
 await first();await release('e7e5');await turnOf();await two('g1','f3');await think();await two('f1','c4');const had=await pre();await p.click('#prev');const n1=await pre();await p.click('#end');await release('b8c6');await turnOf();ok(t('просмотр старых ходов сбрасывает премув'),had===2&&n1===0&&await count()===4);
 for(const [name,act] of [['отмена хода',()=>p.click('#undo')],['уход в настройки',async()=>{await p.click('[data-t=set]');await p.click('[data-t=play]')}],['вход в разбор',async()=>{await p.click('#review');await p.waitForTimeout(500);await p.click('[data-t=play]')}]]){
  await first();await two('g1','f3');const h=await pre();await act();await p.waitForTimeout(300);ok(t(name+' сбрасывает премув'),h===2&&await pre()===0)}
 await first();await release('e7e5');await turnOf();await two('g1','f3');await think();await two('f1','c4');await p.click('#quit');await p.click('#quit');ok(t('сдача сбрасывает премув'),await pre()===0);await late('b8c6');await p.waitForTimeout(600);ok(t('после сдачи ничего не играется'),await count()===3);
 await first();await two('g1','f3');await p.evaluate(()=>{held.length=0;ws.at(-1).dispatchEvent(new ErrorEvent('error',{message:'проба',cancelable:true}))});const n2=await pre();await think();await release('e7e5');await turnOf();ok(t('перезапуск движка сбрасывает премув'),n2===0&&await count()===2);
 await first();await sq('g1');await release('e7e5');await turnOf();await sq('f3');await think();ok(t('начатый выбор переживает ход Lemma'),await count()===3&&await last()==='Nf3');
 await first();{await p.evaluate(()=>scrollTo(0,0));const a=await mid('g1'),z=await mid('f3');await touch('touchStart',a);await touch('touchMove',{x:a.x+12,y:a.y-12});await release('e7e5');await moves(2);await p.waitForTimeout(200);await slide(a,z);await touch('touchEnd');await think();ok(t('Lemma ответила во время перетаскивания: ход сделан'),await count()===3&&await last()==='Nf3')}
 await first('b1','c3');await release('d7d5');await turnOf();await two('e2','e4');await think();await sq('c3');await sq('d1');ok(t('касание другой своей фигуры переносит выбор'),await pre()===0&&await p.getAttribute('[data-s=d1]','class').then(c=>/sel/.test(c)));await sq('d1');
 await drag('c3','e4');const own=await pre();await release('d5e4');await moves(5);ok(t('премув на поле своей фигуры: взятие в ответ'),own===2&&await last()==='Nxe4');
 // очередь
 const Q=[['g1','f3'],['f3','g5'],['f1','c4'],['d2','d3'],['b1','c3'],['a2','a3']],label=s=>p.getAttribute(`[data-s=${s}]`,'aria-label');
 await first();for(const m of Q)await two(...m);
 ok(t('шесть премувов: фигуры стоят по очереди, есть номера'),/конь, премув 2/.test(await label('g5'))&&!/конь/.test(await label('f3'))&&await p.getAttribute('[data-s=c4]','data-n')==='3',await label('g5'));
 await p.screenshot({path:`${S}/queue-${n}.png`});await two('h2','h3');ok(t('седьмой не принимается'),await p.locator('#board [data-n]').count()===6&&!/премув/.test(await label('h3')));
 for(const [i,r] of ['e7e5','a7a6','b7b6','c7c6','d7d6','g7g6'].entries()){await release(r);await moves(3+2*i)}
 await think();const all=(await p.locator('#moves [data-n]').allTextContents()).filter((x,i)=>i%2===0).join(' ');ok(t('все шесть сыграны по порядку'),all==='e4 Nf3 Ng5 Bc4 d3 Nc3 a3'&&await pre()===0,all);
 await first();await two('g1','f3');await two('a1','a3');await two('d2','d4');await release('e7e5');await moves(3);ok(t('невозможный дальше в очереди пока ждёт'),await pre()===4);await release('b8c6');await turnOf();ok(t('невозможный убирает всю оставшуюся очередь'),await count()===4&&await pre()===0&&/белые: пешка/.test(await label('d2')));
 await first();await two('a2','a3');await two('e4','e5');await release('d7d5');await moves(3);await release('d5e4');await turnOf();ok(t('фигуру съели: её премув убран'),await count()===4&&await pre()===0&&/чёрные: пешка/.test(await label('e4')));
 await first();await two('g1','f3');await two('f3','g5');await p.click('#new');await p.waitForTimeout(300);ok(t('новая партия сбрасывает очередь'),await pre()===0&&/белые: конь/.test(await label('g1'))&&!/конь/.test(await label('g5')));await late('e7e5');
 await first();await two('g1','f3');await two('d2','d3');await two('g2','g3');await sq('b1');await release('e7e5');await moves(3);await think();await sq('c3');
 {const n3=await p.evaluate(()=>['d3','g3','c3'].map(s=>document.querySelector(`[data-s=${s}]`).dataset.n||'-').join(' '));ok(t('выбор до ответа Lemma не стирает очередь: два прежних и новый c3'),n3==='1 2 3',n3)}
 await first('h2','h4');await release('g7g5');await turnOf();for(const [a,z,reply] of [['h4','g5','h7h6'],['g5','h6','g8f6']]){await two(a,z);await release(reply);await turnOf()}
 await two('h6','h7');await think();await two('h7','h8');await release('h8g8');await moves(9);await think();ok(t('превращение в премуве: ферзь без окна выбора'),/h8=Q/.test(await last())&&/белые: ферзь/.test(await p.getAttribute('[data-s=h8]','aria-label'))&&!await vis(p,'#promo'),await last());
 await first('f2','f3');await release('e7e5');await turnOf();await two('g2','g4');await think();await two('a2','a3');await release('d8h4');await st(p,/проиграли: мат/);await p.waitForTimeout(500);ok(t('Lemma дала мат: премув не играется'),await count()===4&&await pre()===0);
 // пат даёт Lemma, играющая белыми (партия С. Лойда)
 await p.click('[data-t=set]');await p.evaluate(()=>held.length=0);await p.selectOption('#side','b');await p.click('[data-t=play]');
 const loyd='e2e3 a7a5 d1h5 a8a6 h5a5 h7h5 h2h4 a6h6 a5c7 f7f6 c7d7 e8f7 d7b7 d8d3 b7b8 d3h7 b8c8 f7g6 c8e6'.split(' ');
 for(let i=0;i<loyd.length;i+=2){await release(loyd[i]);await moves(i+1);if(i+1<loyd.length){await turnOf();await two(loyd[i+1].slice(0,2),loyd[i+1].slice(2));await think();if(i+2===loyd.length-1){await two('g7','g5');ok(t('перед патом премув выбран'),await pre()===2)}}}
 await st(p,/пат/);await p.waitForTimeout(500);ok(t('Lemma дала пат: премув не играется'),await count()===19&&await pre()===0);
 await p.click('[data-t=set]');await p.selectOption('#side','w');await p.click('[data-t=set]');await p.selectOption('#tc','3+2');await p.click('[data-t=play]');
 const clock=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('mathchess-1')).clk);
 await first();await two('g1','f3');await p.waitForTimeout(1500);await release('e7e5');await moves(3);await think();const c=await clock();ok(t('часы: премув тратит только прошедшее время и получает добавку'),c.w>181500&&c.w<=182000,Math.round(c.w));
 await two('f1','c4');const h=await pre();await p.evaluate(()=>window.skew=600000);await st(p,/у Lemma вышло время/);ok(t('падение флага сбрасывает премув'),h===2&&await pre()===0);await late('b8c6');await p.waitForTimeout(600);ok(t('после флага премув не играется'),await count()===3);
 await p.click('[data-t=set]');await p.selectOption('#tc','');ok(t('выключатель включён по умолчанию'),await p.isChecked('#premoves'));await p.uncheck('#premoves');await p.click('[data-t=play]');
 await first();await two('g1','f3');ok(t('выключено: премув не выбирается'),await pre()===0);await release('e7e5');await turnOf();ok(t('выключено: ход остаётся за игроком'),await count()===2);
 await p.reload();await turnOf();await p.click('[data-t=set]');ok(t('выключатель запоминается'),!await p.isChecked('#premoves'));await p.check('#premoves');await p.click('[data-t=play]');await p.evaluate(()=>window.hold=true);
 await first();await two('g1','f3');ok(t('включено снова: премув выбирается'),await pre()===2);
 ok(t('премувы: ошибок страницы нет'),!p.er.length,p.er.join('|'));await p.context().close()};
const D=[['ipad','iPad Pro 11 landscape'],['iphone','iPhone 13']];await Promise.all(D.map(d=>run(...d)));await Promise.all(D.map(d=>premoves(...d)));await b.close();console.log(bad?bad+' FAILED':'ALL OK')})().catch(e=>{console.log('CRASH',e.stack);process.exit(1)})

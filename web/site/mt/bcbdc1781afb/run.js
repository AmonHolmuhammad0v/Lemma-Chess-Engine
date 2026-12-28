// Запуск многопоточного движка; число потоков в адресе: run.js?n=4
self.lemmaThreads = +new URL(location.href).searchParams.get('n');
self.lemmaPool = Math.max(1, self.lemmaThreads - 1);  // с пустым запасом модуль не запускается
self.lemmaOptions = {mainScriptUrlOrBlob: new URL('engine.js', location.href).href};
importScripts('engine.js');

;let api,id;let last='';Lemma({print:t=>{last=t;postMessage({id,info:t})},...self.lemmaOptions}).then(m=>{const s='string',n='number';
api={init:m.cwrap('mc_init',null,[n]),game:m.cwrap('mc_game',s,[s]),best:m.cwrap('mc_best',s,[n,n]),book:m.cwrap('mc_book',s,[n,n]),line:m.cwrap('mc_line',s,[s]),explain:m.cwrap('mc_explain',s,[]),second:m.cwrap('mc_second',s,[s,n]),traits:m.cwrap('mc_traits',s,[s]),load:m.cwrap('mc_import',s,[s]),weak:m.cwrap('mc_weak',s,[n,n,n,n])};
const T=self.lemmaThreads||1;api.init(T);if(T>1){api.game('');api.best(30,0)} // проба: если потоки не заработают, страница возьмёт запасной движок
postMessage({ready:T})}).catch(e=>postMessage({fail:String(e)}));
onmessage=e=>{const q=e.data;id=q.id;last='';const s=api.game(q.moves);let r,x;
if(q.style>=0&&(r=api.book(q.style,q.seed)));else if(q.go==='best')r=api.best(q.ms,q.solo?1:0);else if(q.go==='weak')r=api.weak(q.d,q.t,q.seed,q.ms);
if(q.go==='best'&&q.full)x={line:api.line(last.split(' pv ')[1]||'')};
if(q.go==='review'){r=api.best(q.ms,0);x={info:last,line:api.line(last.split(' pv ')[1]||''),parts:api.explain(),traits:api.traits(q.played)};
if(r===q.played&&q.played){last='';if(s.split('\n')[1].trim().includes(' ')){api.second(r,200);x.second=last}}}
if(q.go==='load')x=api.load(q.text);
postMessage({id:q.id,state:s,move:r,x})}

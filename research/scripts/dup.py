import csv,sys,numpy as np
from collections import defaultdict
D='/home/user/chess-engine/data/selfplay'
g=[];key=[];res=[];file=[];shift=0
for i,f in enumerate(['','2','3','4','5']):
    last=0
    for l in open(f'{D}{f}.csv').readlines()[1:]:
        a,r,e,fen=l.rstrip('\n').split(',',3)
        a=int(a)+shift; last=max(last,a); g.append(a); res.append(float(r)); key.append(' '.join(fen.split()[:4])); file.append(i)
    shift=last+1
g=np.array(g);res=np.array(res);file=np.array(file)
print('позиций',len(g),'партий',len(np.unique(g)),'max id',g.max())
_,k,cnt=np.unique(np.array(key),return_inverse=True,return_counts=True)
gm=defaultdict(set)
for a,b in zip(k,g): gm[a].add(b)
multi=np.array([len(gm[i])>1 for i in range(len(cnt))])
print('уникальных позиций',len(cnt),'; строк, чья позиция есть в другой партии',multi[k].sum(),f'{multi[k].mean():.4%}')
# пересечение train/test для разбиения tune.py на всех пяти файлах
p=np.random.default_rng(1).random(g.max()+1)[g]
tr,va,te=p<.6,(p>=.6)&(p<.8),p>=.8
ts=np.zeros(len(cnt),bool);ts[k[tr|va]]=1
print('в тесте',te.sum(),'строк',len(np.unique(g[te])),'партий; из них позиция есть в train/val',ts[k[te]].sum())
# материальный почти-дубль: ничего; эффект зависимости: дизайн-эффект
q=res-res.mean(); _,ix=np.unique(g,return_inverse=True); s=np.bincount(ix,q)
print('дизайн-эффект для результата', (s**2).sum()/(q**2).sum(), ' средн. позиций на партию',len(g)/len(np.unique(g)))
# сменил ли тест состав: какая доля партий теста нынешнего разбиения участвовала в прежних подборах
p4=np.random.default_rng(1).random(int(g[file<=3].max())+1)
print('первые 4 файла: разбиение то же при добавлении 5-го?',np.allclose(p4,np.random.default_rng(1).random(g.max()+1)[:len(p4)]))
u=np.unique(g[te]); print('партий теста из файлов 1-4 (уже в подборе 480 и 20 весов):',(u<=g[file<=3].max()).mean().round(3))
for i in range(5): 
    m=file==i; ug,ii=np.unique(g[m],return_index=True); r=res[m][ii]; print('файл',i+1,'партий',len(ug),'белые',r.mean().round(4),'ничьих',(r==.5).mean().round(3))

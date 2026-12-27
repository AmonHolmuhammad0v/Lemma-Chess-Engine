import json,sys,subprocess,re,random,math,numpy as np,chess
from multiprocessing import Pool
sys.dont_write_bytecode=True
D='/home/user/chess-engine/data/'; random.seed(3)
def ev(fens):
    s=''.join(f'position fen {f}\neval\n' for f in fens)+'quit\n'
    o=subprocess.run(['copy/engine'],input=s,capture_output=True,text=True).stdout
    return [int(x) for x in re.findall(r"view\): (-?\d+)",o)]
def game(l):
    l,f=l; g=json.loads(l)
    if 'moves' not in g: return []
    b=chess.Board(); P=[]
    for i,u in enumerate(g['moves'].split()):
        m=chess.Move.from_uci(u)
        if i>=10 and not b.is_check() and not b.is_capture(m) and not m.promotion: P.append(b.fen())
        b.push(m)
    random.seed(l[:200]); P=random.sample(P,min(20,len(P)))
    return [(f,g['opponent'],g['opening'],g['white'],g['score'],x) for x in P]
if __name__=='__main__':
    L=[(l,f) for f in('gauntlet3','gauntlet4','gauntlet5_v11','gauntlet5_v12') for l in open(D+f+'.jsonl')]
    with Pool(4) as p:
        R=[r for x in p.map(game,L,20) for r in x]
        ch=[R[i::4] for i in range(4)]; E=p.map(ev,[[r[5] for r in c] for c in ch])
    R=[r for c in ch for r in c]; E=np.array([e for x in E for e in x],float); assert len(E)==len(R)
    k=.006281; s=np.array([1 if r[3] else -1 for r in R]); y=np.array([r[4] for r in R]); 
    rw=np.where(s>0,y,1-y); el=s*E
    cl={}; g=np.array([cl.setdefault((r[1],r[2]),len(cl)) for r in R])  # кластер: соперник+дебют
    print('позиций',len(R),'партий',len(L),'кластеров',len(cl))
    def fit(X,y,g):
        w=np.zeros(X.shape[1])
        for _ in range(30):
            p=1/(1+np.exp(-X@w)); H=X.T@(X*(p*(1-p))[:,None]); w-=np.linalg.solve(H,X.T@(p-y))
        U=np.zeros((g.max()+1,X.shape[1])); np.add.at(U,g,X*(p-y)[:,None]); V=np.linalg.inv(H); V=V@(U.T@U)@V
        return w,np.sqrt(np.diag(V))
    w,se=fit(np.column_stack([np.ones(len(E)),k*E]),rw,g); print('глазами белых: сдвиг %.3f±%.3f наклон %.3f±%.3f'%(w[0],1.96*se[0],w[1],1.96*se[1]))
    ops=sorted({r[1] for r in R}); X=np.column_stack([[r[1]==o for r in R] for o in ops]+[k*el]).astype(float)
    w,se=fit(X,y,g); print('глазами Lemma, свой сдвиг на соперника:',{o:(round(a,2),round(1.96*b,2)) for o,a,b in zip(ops,w,se)},'наклон %.3f±%.3f'%(w[-1],1.96*se[-1]))
    p=1/(1+np.exp(-k*E)); print('log loss',np.mean(np.logaddexp(0,k*E)-rw*k*E).round(4),'Brier',np.mean((p-rw)**2).round(4))
    for a,b in((-9999,-300),(-300,-150),(-150,-50),(-50,50),(50,150),(150,300),(300,9999)):
        m=(E>=a)&(E<b); d=(rw-p)*m; c=np.bincount(g,d); print(a,b,m.sum(),'факт %.3f модель %.3f разн %+.3f±%.3f'%(rw[m].mean(),p[m].mean(),d.sum()/m.sum(),1.96*np.sqrt((c**2).sum())/m.sum()))
    # с точки зрения Lemma
    q=1/(1+np.exp(-k*el))
    for o in ops:
        m=np.array([r[1]==o for r in R]); print(o,'позиций',m.sum(),'предсказано %.3f факт %.3f'%(q[m].mean(),y[m].mean()))
    # округление: непрерывная оценка против целочисленной
    sys.path.insert(0,'copy/tools'); import tune as T
    from pathlib import Path
    T.EVAL=Path('copy/src/eval.cpp'); w0,n0=T.read_weights(); I=range(0,len(R),max(1,len(R)//3000))
    F=[R[i][5] for i in I]
    with Pool(4) as p: X=np.array(p.map(T.features,[(f,n0) for f in F],100))
    d=X@w0-E[list(I)]; print('округление в движке: среднее |d| %.2f макс %.2f сп'%(np.abs(d).mean(),np.abs(d).max()),len(F))
    Z=X!=0; print('всего весов',X.shape[1])

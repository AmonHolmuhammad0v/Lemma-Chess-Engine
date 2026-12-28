"""Спектр признаков на 693 625 позициях подбора (М, 35.5). Около минуты на 4 ядрах."""
import sys,csv,time; from pathlib import Path; R=str(Path(__file__).resolve().parents[2]); sys.path.insert(0,R+'/tools'); sys.dont_write_bytecode=True
import tune as T, numpy as np
from multiprocessing import Pool
W,nrm=T.read_weights(); act=np.r_[0:T.N_KING,T.N_PAWNS:T.N_DANGER]; w=W[act]; K=0.006364
def f(fens):
    X=np.array([T.features((q,nrm))[act] for q in fens],dtype=np.float64); p=1/(1+np.exp(-K*(X@w)))
    return X.T@X,(X*(p*(1-p))[:,None]).T@X,len(X)
if __name__=='__main__':
    t=time.time(); F=[q['fen'] for i in ('',2,3,4,5) for q in csv.DictReader(open(f'{R}/data/selfplay{i}.csv'))]
    G=np.zeros((510,510)); H=G.copy(); n=0
    with Pool() as p:
        for g,h,m in p.imap_unordered(f,[F[i:i+2000] for i in range(0,len(F),2000)]): G+=g;H+=h;n+=m
    d=np.sqrt(np.diag(G)); d[d==0]=1; s=np.linalg.eigvalsh(G/np.outer(d,d))[::-1]
    print('позиций',n,'нулевых столбцов',int((np.diag(G)==0).sum())); print('собств. числа 483-488 (нормир.)',s[482:488])
    S=T.SCALE[act]; h=np.linalg.eigvalsh(K*K*H*np.outer(S,S))[::-1]   # данные против штрафа: сравнивать с lambda
    print('H в единицах штрафа: 485-е',h[484],'486-е',h[485])
    for lam in (1,3,10,30): print('lambda',lam,'направлений, где данные сильнее штрафа:',int((h>lam).sum()),'эфф. число параметров',round(float((h/(h+lam)).clip(0).sum()),1))
    print(round(time.time()-t),'с')

# Идентифицируемость: какие признаки всегда нулевые или линейно зависимы (без новых данных, по 25 000 позициям selfplay5)
import sys,csv,numpy as np
from multiprocessing import Pool
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,'copy/tools'); import tune as T
T.EVAL=Path('copy/src/eval.cpp')
if __name__=='__main__':
    w0,n0=T.read_weights(); L=open('/home/user/chess-engine/data/selfplay5.csv').readlines()[1::10]
    F=[l.rstrip().split(',',3)[3] for l in L]
    with Pool(4) as p: X=np.array(p.map(T.features,[(f,n0) for f in F],200)); 
    X=X[:,[i for i in range(X.shape[1]) if not (T.N_KING<=i<T.N_PAWNS) and i<T.N_DANGER]]
    print(X.shape,'нулевых столбцов',(np.abs(X).sum(0)==0).sum())
    s=np.linalg.svd(X.T@X,compute_uv=False,hermitian=True); print('ранг',(s>s[0]*1e-10).sum(),'из',X.shape[1])
    nz=(X!=0).sum(0); print('признаков, ненулевых менее чем в 0.1% позиций:',((nz<len(F)*.001)).sum(),'; менее 1%:',(nz<len(F)*.01).sum())

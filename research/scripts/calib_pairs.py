"""Наклон калибровки по соперникам: контроль B и партии calib.py (М, 32.4). Разведка."""
import sys,csv,json,random,chess; from pathlib import Path; R=str(Path(__file__).resolve().parents[2]); sys.path.insert(0,R+'/tools'); sys.dont_write_bytecode=True
import tune as T, numpy as np
from multiprocessing import Pool
W,nrm=T.read_weights()
def f(q): return float(T.features((q,nrm))@W)
def fit(e,r,g):
    X=np.c_[np.ones(len(e)),e]; b=np.zeros(2)
    for _ in range(40):
        p=1/(1+np.exp(-X@b)); H=X.T@(X*(p*(1-p))[:,None]); b-=np.linalg.solve(H,X.T@(p-r))
    _,g=np.unique(g,return_inverse=True); U=np.zeros((g.max()+1,2)); np.add.at(U,g,X*(p-r)[:,None]); V=np.linalg.inv(H); V=V@(U.T@U)@V
    return b[1],1.96*V[1,1]**.5
def game(l):
    g=json.loads(l)
    if 'moves' not in g: return []
    b=chess.Board(); P=[]
    for i,u in enumerate(g['moves'].split()):
        m=chess.Move.from_uci(u)
        if i>=10 and not b.is_check() and not b.is_capture(m) and not m.promotion: P.append(b.fen())
        b.push(m)
    random.seed(l[:200]); P=random.sample(P,min(20,len(P)))   # та же выборка, что в research/scripts/calib.py
    return [(g['opponent'],str(g['opening']),g['score'] if g['white'] else 1-g['score'],f(x)) for x in P]
if __name__=='__main__':
    print('Контроль B')
    q=list(csv.DictReader(open(R+'/data/p1/control_b.csv')))
    with Pool(4) as p: E=np.array(p.map(f,[x['fen'] for x in q],200))*.006364
    r=np.array([float(x['result']) for x in q]); g=np.array([int(x['game']) for x in q]); pr=np.array(['-'.join(sorted((x['white'],x['black']))) for x in q])
    print('все %d  %.2f±%.2f'%(len(q),*fit(E,r,g)))
    L=np.array(['Lemma' in a for a in pr])
    for n,m in (('с Lemma',L),('без Lemma',~L),*((a,pr==a) for a in np.unique(pr))): print(n,m.sum(),'%.2f±%.2f'%fit(E[m],r[m],g[m]),'ничьих %.2f'%(r[m]==.5).mean(),'ср |E| %.0f'%(np.abs(E[m]).mean()/.006364))
    print('Выборка calib.py')
    L=[l for n in ('gauntlet3','gauntlet4','gauntlet5_v11','gauntlet5_v12') for l in open(f'{R}/data/{n}.jsonl')]
    with Pool(3) as p: Q=[r for x in p.map(game,L,20) for r in x]
    o=np.array([q[0] for q in Q]); g=np.array([q[0]+q[1] for q in Q]); r=np.array([q[2] for q in Q],float); E=np.array([q[3] for q in Q])*.006281
    sf=np.array(['tockfish' in x for x in o]); print('все',len(Q),'%.2f±%.2f'%fit(E,r,g))
    for n,m in (('Stockfish',sf),('остальные',~sf),*((a,o==a) for a in np.unique(o))): print(n,m.sum(),'%.2f±%.2f'%fit(E[m],r[m],g[m]))

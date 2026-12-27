# Только позиции, без результатов партий: насколько формы вообще различимы
import csv,chess,numpy as np,collections
P=chess; C={t:collections.Counter() for t in (2,3,4,5)}
rows=[r['fen'] for i,r in enumerate(csv.DictReader(open('/home/user/chess-engine/data/selfplay5.csv'))) if i%12==0]
F={'n':lambda n:n,'sqrt':np.sqrt,'ln1p':np.log1p,'exp.1':lambda n:1-np.exp(-.1*n),'exp.4':lambda n:1-np.exp(-.4*n)}
D={(t,f):[] for t in C for f in F}
for fen in rows:
    b=chess.Board(fen); s={k:0. for k in D}
    for c in (True,False):
        pa=0
        for q in b.pieces(1,not c): pa|=int(b.attacks(q))
        av=~int(b.occupied_co[c])&~pa&(2**64-1)
        for t in C:
            for q in b.pieces(t,c):
                n=bin(int(b.attacks(q))&av).count('1'); C[t][n]+=1
                for f in F: s[t,f]+=(1 if c else -1)*F[f](n)
    for k in D: D[k].append(s[k])
for t in C:
    tot=sum(C[t].values()); cs=np.cumsum([C[t][n] for n in range(28)])/tot
    print(t,'pieces',tot,'q05,50,95',[int(np.searchsorted(cs,x)) for x in(.05,.5,.95)],'max',max(C[t]),'n=0: %.3f'%(C[t][0]/tot),{f:round(float(np.corrcoef(D[t,'sqrt'],D[t,f])[0,1]),4) for f in F})

import json,numpy as np
c=400/np.log(10); D='/home/user/chess-engine/data/'
el=lambda p:c*np.log(p/(1-p))
def load(f):
    o={}
    for l in open(D+f):
        g=json.loads(l); o.setdefault(g['opponent'],{}).setdefault(g['opening'],{})[g['white']]=g['score']
    return {k:{i:sum(v.values())/2 for i,v in d.items() if len(v)==2} for k,d in o.items()}
def comp(a,b):
    A,B=load(a),load(b); ops=[k for k in A if k in B]; I=sorted(set.intersection(*[set(A[k])&set(B[k]) for k in ops])); n=len(I)
    X=np.array([[A[k][i] for k in ops] for i in I]);Y=np.array([[B[k][i] for k in ops] for i in I])
    am,bm=X.mean(0),Y.mean(0); d=el(bm)-el(am); z=c*(Y-bm)/(bm*(1-bm))-c*(X-am)/(am*(1-am)); se=np.sqrt((z**2).sum(0)/n/(n-1))
    print(a,b,'дебютов',n); [print('  ',k,round(x,1),'±',round(1.96*s,1)) for k,x,s in zip(ops,d,se)]
    for nm,w in(('1/SE²',1/se**2),('равные',np.ones(len(ops)))):
        w=w/w.sum(); est=(w*d).sum(); ind=np.sqrt((w*w*se**2).sum()); zz=z@w; cl=np.sqrt((zz**2).sum()/n/(n-1))
        print('  ',nm,'объединение',round(est,1),'независимо ±',round(1.96*ind,1),' с группировкой по дебюту ±',round(1.96*cl,1))
    Q=(((d-(d/se**2).sum()/(1/se**2).sum())/se)**2).sum(); print('  Кокрен Q',round(Q,2),'df',len(ops)-1)
comp('gauntlet.jsonl','gauntlet2.jsonl'); comp('gauntlet3.jsonl','gauntlet4.jsonl'); comp('gauntlet5_v11.jsonl','gauntlet5_v12.jsonl')

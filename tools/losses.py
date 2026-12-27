#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Главная ошибка в каждом проигрыше турнира: ./tools/losses.py итог.json (читает data/gauntlet3.jsonl)."""
import json,chess,chess.engine,math,sys
from concurrent.futures import ThreadPoolExecutor
p=lambda c:1/(1+math.exp(-.006281*max(-3000,min(3000,c))))
G=[json.loads(l) for l in open('data/gauntlet3.jsonl')];L=[g for g in G if g['score']==0]
V={1:1,2:3,3:3,4:5,5:9,6:0}
def run(j):
    out=[];sf=chess.engine.SimpleEngine.popen_uci('/usr/games/stockfish');le=chess.engine.SimpleEngine.popen_uci('./engine')
    for g in L[j::4]:
        b=chess.Board();mv=[chess.Move.from_uci(u) for u in g['moves'].split()];E=[];B=[]
        for m in mv:
            i=sf.analyse(b,chess.engine.Limit(nodes=70000));E.append(i['score'].pov(g['white']).score(mate_score=10000));B.append((b.copy(stack=False),i['pv'][0]));b.push(m)
            if len(E)>12 and max(E[-8:])<-600:break
        ls=[k for k in range(len(E)) if E[k]>-150];t=ls[-1] # последняя позиция, где ещё не хуже -1.5
        while t>0 and B[t][0].turn!=g['white']:t-=1
        t=max(t,0)
        D=[(p(E[k])-p(E[k+1]),k) for k in range(10,len(E)-1) if B[k][0].turn==g['white']]
        d,k=max(D);bb,best=B[k]
        r=le.analyse(bb,chess.engine.Limit(time=3));s=sf.analyse(bb,chess.engine.Limit(nodes=1500000));after=bb.copy();after.push(mv[k]);sa=sf.analyse(after,chess.engine.Limit(nodes=1500000))
        ph=lambda b:sum(V[x.piece_type] for x in b.piece_map().values() if x.piece_type!=1)
        me=g['white'];mat=sum((1 if x.color==me else -1)*V[x.piece_type] for x in after.piece_map().values())
        S0=s['score'].pov(me).score(mate_score=10000);S1=sa['score'].pov(me).score(mate_score=10000)
        out.append(dict(opp=g['opponent'],op=g['opening'],w=me,start=E[10],turn=B[t][0].fullmove_number,phase=ph(B[t][0]),mv=bb.fullmove_number,san=bb.san(mv[k]),best=bb.san(s['pv'][0]),fen=bb.fen(),bigphase=ph(bb),d=p(S0)-p(S1),s0=S0,s1=S1,l3=bb.san(r['pv'][0]),l3e=r['score'].pov(me).score(mate_score=10000),same=r['pv'][0]==mv[k],mat=mat,big=sum(x[0]>=.15 for x in D),plies=g['plies']))
    sf.quit();le.quit();return out
with ThreadPoolExecutor(4) as ex:R=[r for o in ex.map(run,range(4)) for r in o]
json.dump(R,open(sys.argv[1],'w'))

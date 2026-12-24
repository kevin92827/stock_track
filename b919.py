import sys,os; sys.path.insert(0,os.getcwd())
import pandas as pd, numpy as np, event_00929 as e
pd.set_option("display.width",250)
A=pd.read_pickle(os.environ["TEMP"]+"/A00919.pkl"); R,EV,P,DONE=A["R"],A["EV"],A["P"],A["DONE"]
adj,vol=e.prices(); cal=list(adj.index)
out=[]
for t in DONE:
    v=EV[t]; i1=v["i1"]; N=v["N"]
    for ent,ex in ((0,0),(-1,0),(0,-1)):
        days=[cal[i1-1+k] for k in range(ent,N+ex+1)]
        def grp(m):
            cs=R[m&(R.期別==t)].代號.tolist()
            return adj.loc[days,cs].div(adj.loc[days[0],cs]).mean(axis=1)-1 if cs else None
        L=grp((R.類別=="納入")&(R.k>=4)); S4=grp((R.類別=="剔除")&(R.k>=4)); SA=grp(R.類別=="剔除")
        M=adj.loc[days,"0050"]/adj.loc[days[0],"0050"]-1
        cs=R[(R.類別=="納入")&(R.k>=4)&(R.期別==t)].代號.tolist(); pre=cal[i1-1+ent-60:i1+ent]
        rp=adj.loc[pre,cs].pct_change().mean(axis=1).dropna(); rm=adj.loc[pre,"0050"].pct_change().dropna(); beta=np.cov(rp,rm)[0,1]/rm.var()
        S={"A":L,"B":0.5*L-0.5*S4,"C":0.5*L-0.5*SA,"D":L-beta*M}
        r=dict(期別=t,進=ent,出=ex,beta=beta,m0050=M.iloc[-1]*100)
        for k,s in S.items(): s=s*100; r[k]=s.iloc[-1]; r[k+"_dd"]=(s-s.cummax()).min()
        out.append(r)
H=pd.DataFrame(out); print(H.round(2).to_string(index=False))
# live
t="2026-12"; L=R[R.期別==t].copy(); i1=EV[t]["i1"]; b=cal[i1-1]; last=cal[-1]
L["至今%"]=(adj.loc[last,L.代號].values/adj.loc[b,L.代號].values-1)*100
print(L[L.類別.isin(["納入","剔除"])][["代號","名稱","類別","調整張數","均量張數","k","至今%"]].sort_values(["類別","k"],ascending=[True,False]).round(2).to_string(index=False), last.date(), "第",len([d for d in cal if d>=EV[t]['d1']]),"天")
qt=e.holdings("00919")
for tt,v in EV.items():
    cs=R[(R.期別==tt)&(R.類別=="納入")].代號.tolist(); q=qt.reindex([cal[v["i1"]-1+k] for k in range(0,11) if v["i1"]-1+k<len(cal)])[cs].sum(axis=1)
    print(tt,(q/q.max()*100).round(0).astype(int).tolist())
pd.to_pickle(dict(H=H,L=L),os.environ["TEMP"]+"/B00919.pkl")

import sys,os; sys.path.insert(0,os.getcwd())
import pandas as pd, numpy as np, event_00929 as e
pd.set_option("display.width",250)
ETF=sys.argv[1] if len(sys.argv)>1 else "00919"
e.PRE=0; R=e.build(ETF); adj,vol=e.prices(); cal=list(adj.index); qt=e.holdings(ETF)
R["k"]=R["調整量/均量%"]/100
EV={}
for t,(d1,de) in e.events(qt).items():
    i1=cal.index(d1); N=cal.index(de)-i1+1 if de is not None else None
    EV[t]=dict(d1=d1,end=de,N=N,i1=i1,live=de is None)
G={"納入≥4倍":lambda r:(r.類別=="納入")&(r.k>=4),"納入<4倍":lambda r:(r.類別=="納入")&(r.k<4),
   "剔除≥4倍":lambda r:(r.類別=="剔除")&(r.k>=4),"剔除<4倍":lambda r:(r.類別=="剔除")&(r.k<4)}
REL=range(-10,16); paths={}
for t,v in EV.items():
    i1=v["i1"]; idx=[i1-1+k for k in REL]; ok=[k for k,i in zip(REL,idx) if i<len(cal)]
    dates=[cal[i1-1+k] for k in ok]; base=cal[i1-1]
    for g,f in G.items():
        cs=R[f(R)&(R.期別==t)].代號.tolist()
        if cs: s=adj.loc[dates,cs].div(adj.loc[base,cs]).mean(axis=1)-1; s.index=ok; paths[(t,g)]=s*100
    s=adj.loc[dates,"0050"]/adj.loc[base,"0050"]-1; s.index=ok; paths[(t,"0050")]=s*100
P=pd.DataFrame(paths).T
DONE=[t for t,v in EV.items() if not v["live"]]
def seg(t,g,a,b,endrel=True):
    """a: 相對第1天(0=第0天收盤)；b: 相對結束日的偏移（endrel）"""
    if (t,g) not in P.index: return np.nan
    bb=EV[t]["N"]+b if endrel else b; s=P.loc[(t,g)]
    if bb not in s.index or pd.isna(s.get(bb)): return np.nan
    return ((1+s[bb]/100)/(1+s[a]/100)-1)*100
rows=[]
for g,sgn in (("納入≥4倍",1),("剔除≥4倍",-1)):
    for a in range(-5,2):
        for b in range(-4,6):
            r=[sgn*seg(t,g,a,b) for t in DONE]; rr=[x for x in r if not np.isnan(x)]
            rows.append(dict(組=g,進=a,出相對結束=b,**{t:x for t,x in zip(DONE,r)},平均=np.mean(rr) if rr else np.nan,最差=min(rr) if rr else np.nan))
GR=pd.DataFrame(rows)
if __name__=="__main__":
    print({t:(str(v["d1"].date()),str(v["end"].date()) if v["end"] is not None else None,v["N"]) for t,v in EV.items()})
    print(P.round(1).to_string())
    avg=P.loc[DONE].groupby(level=1).mean(); print(avg.round(1).to_string())
    for g in ("納入≥4倍","剔除≥4倍"):
        x=GR[GR.組==g]; print("\n",g); print(x.sort_values("最差",ascending=False).head(10).round(2).to_string(index=False))
        print(x.sort_values("平均",ascending=False).head(6).round(2).to_string(index=False))
    pd.to_pickle(dict(R=R,EV=EV,P=P,GR=GR,DONE=DONE),os.environ["TEMP"]+f"/A{ETF}.pkl")

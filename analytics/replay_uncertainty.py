from analytics.replay_report import *
def compare():
    m=pd.read_parquet(CACHE/"candidates.parquet")
    q=m["v3.2"]
    arms={"v3.2":q.groupby(m.date).rank(method="first",ascending=False)<=20,
          "EMA":m.reclaim,
          "EMA ranked":q.where(m.reclaim).groupby(m.date).rank(method="first",ascending=False)<=20,
          "50/50":m.blended.groupby(m.date).rank(method="first",ascending=False)<=20}
    rng=np.random.default_rng(20261218)
    output=[]
    for n in [15,20]:
        for threshold in [5,7]:
            series={}
            for key,mask in arms.items():
                a=m.loc[mask,["date",f"peak{n}"]].dropna()
                series[key]=a[f"peak{n}"].ge(threshold-1e-9).groupby(a.date).mean()*100
            for first,second in [("50/50","v3.2"),("EMA ranked","EMA"),("EMA ranked","v3.2")]:
                for start in [START,TEST,"2026-08-24"]:
                    diff=(series[first]-series[second]).dropna().loc[start:].to_numpy()
                    size=len(diff)
                    # Paired circular resampling of whole trading dates in 20-session blocks.
                    offsets=rng.integers(0,size,size=(5000,(size+19)//20,1))
                    samples=(offsets+np.arange(20)).reshape(5000,-1)[:,:size]%size
                    lo,hi=np.percentile(diff[samples].mean(axis=1),[2.5,97.5])
                    output.append([first,second,n,threshold,start,size,diff.mean(),lo,hi])
    result=pd.DataFrame(output,columns=["candidate","baseline","sessions","target","start","paired_days","delta_pp","lower_pp","upper_pp"])
    result.round(3).to_csv(CACHE/"paired.csv",index=False)
    print(result[(result.sessions==20)&(result.target==7)].round(2).to_string(index=False))
if __name__=="__main__": compare()

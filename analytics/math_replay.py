"""Rolling-origin research only. No changes to the frozen production scorer."""
import numpy as np
import pandas as pd
from analytics.math_panel import CACHE, FEATURES, DELIVERY

TARGETS = [(15,5),(15,7),(20,5),(20,7)]
NAMES = [f"h{h}_{k}" for h,k in TARGETS]
FOLDS = ["2026-01-01","2026-04-01","2026-07-01","2026-10-01"]
BASE = ["v32","technical","blend","sigma"]
MODELS = BASE+["ridge","logit_basic","logit_no_delivery","logit","similarity"]


def standardize(train,test):
    med = np.nan_to_num(np.nanmedian(train,axis=0))
    train,test = (np.where(np.isfinite(x),x,med) for x in (train,test))
    low,high = np.percentile(train,[1,99],axis=0)
    train = train.clip(low,high)
    mu,sd = train.mean(0),train.std(0).clip(min=1e-6)
    return [(x.clip(low,high)-mu)/sd for x in (train,test)]


def fit(x,y,z,logistic=True):
    # Solve penalized normal equations or Newton updates. Never regularize intercept.
    x,z = [np.column_stack([np.ones(len(a)),a]) for a in (x,z)]
    reg = np.eye(x.shape[1])*len(x)*.002
    reg[0,0] = 0
    if not logistic:
        return (z@np.linalg.solve(x.T@x+reg,x.T@y)).clip(0,1)
    sigmoid = lambda a: 1/(1+np.exp(-a.clip(-30,30)))
    coef = np.zeros((x.shape[1],y.shape[1]))
    for j,w in enumerate(coef.T):
        for _ in range(9):
            p = sigmoid(x@w)
            delta = np.linalg.solve((x.T*(p*(1-p)))@x+reg,x.T@(y[:,j]-p)-reg@w)
            w += delta
            if np.max(abs(delta))<1e-6:
                break
    return sigmoid(z@coef)


def predict(train,test):
    x,z = standardize(*(a[FEATURES].to_numpy(float) for a in (train,test)))
    y = train[NAMES].to_numpy(float)
    result = {"ridge":fit(x,y,z,False)}
    for model,fields in [("logit_basic",FEATURES[:8]),("logit_no_delivery",[f for f in FEATURES if f not in DELIVERY]),("logit",FEATURES)]:
        cols = [FEATURES.index(k) for k in fields]
        result[model] = fit(x[:,cols],y,z[:,cols])
    # Gaussian similarity to fixed historical landmark observations.
    centers = x[np.random.default_rng(32).choice(len(x),32,replace=False)]
    def kernel(a):
        dist = (a*a).sum(1)[:,None]+(centers*centers).sum(1)-2*a@centers.T
        return np.exp(-dist/(2*a.shape[1]))
    if "trough" in train:
        downside=fit(x,train.trough.le(-7).to_numpy(float)[:,None],z)
        result["balanced"]=result["logit"]-.25*downside
    if "spillover" in train:
        a,b=standardize(train[["spillover"]].to_numpy(),test[["spillover"]].to_numpy())
        result["peer_ridge"]=fit(np.column_stack([x,a]),y,np.column_stack([z,b]),False)
    result["similarity"] = fit(kernel(x),y,kernel(z),False)
    return result


def replay(kind):
    data = pd.read_parquet(CACHE/f"math_{kind}.parquet").sort_values(["date","symbol"]).reset_index(drop=True)
    data["blend"] = (data.v32+data.technical)/2
    for name,(h,k) in zip(NAMES,TARGETS):
        peak = data[f"peak{h}"]
        data[name] = peak.ge(k-1e-9).astype(float).where(peak.notna())
    parts=[]
    for start,end in zip(FOLDS,FOLDS[1:]+["2027-01-01"]):
        test=data[(data.date>=start)&(data.date<end)].copy()
        train=data[(data.pos+20<test.pos.min())&data.peak20.notna()]
        print(kind,start,len(train),len(test),flush=True)
        predictions=predict(train,test)
        for m,p in predictions.items():
            test[m]=p.mean(1)
            for j,name in enumerate(NAMES):
                test[m+"_"+name]=p[:,j]
        parts.append(test)
    df=pd.concat(parts)
    df.to_parquet(CACHE/f"predictions_{kind}.parquet",index=False)
    return df


def interval(diff):
    a=diff.dropna().to_numpy()
    n=len(a)
    starts=np.random.default_rng(32).integers(n,size=(2000,(n+19)//20))
    idx=((starts[:,:,None]+np.arange(20))%n).reshape(2000,-1)[:,:n]
    return np.percentile(a[idx].mean(1),[2.5,97.5])


def compare(df,kind,n):
    results=[]
    for period,mask in [("validation",df.pos+20<df.loc[df.date>="2026-07-01","pos"].min()),("holdout",df.date>="2026-07-01")]:
        sub=df[mask & (df.pos<=df.attrs["last"]-20)].copy()
        daily={}
        for m in MODELS+(["peer_ridge"] if "peer_ridge" in sub else ["balanced"]):
            top=sub[sub.groupby("date")[m].rank(method="first",ascending=False)<=n]
            d=top.groupby("date")[NAMES].mean()*100
            daily[m]=d.mean(axis=1)
            result=dict(universe=kind,period=period,model=m,days=len(d),picks=len(top),
                        coverage=100*top.peak20.notna().mean(),**d.mean().to_dict(),
                        mean=daily[m].mean(),median_peak=top.peak20.median())
            bottom=top["trough" if "trough" in top else "sector_low"].dropna()
            result["close_down7"]=100*bottom.le(-7).mean()
            result["close_down5"]=100*bottom.le(-5).mean()
            diff=daily[m]-daily["v32"]
            result["lift"]=diff.mean()
            result["lo"],result["hi"]=interval(diff)
            if m not in BASE and m!="balanced":
                result["brier"]=np.nanmean([(sub[m+"_"+k]-sub[k]).pow(2).mean() for k in NAMES])
            results.append(result)
    return pd.DataFrame(results)


def main():
    reports=[]
    for kind,n in [("sector",5),("stock",20)]:
        df=replay(kind)
        df.attrs["last"]=len(pd.read_parquet(CACHE/"benchmark.parquet").dropna().sort_index().loc[:"2026-12-18"])-1
        reports.append(compare(df,kind,n))
        if kind=="stock":
            reports.append(compare(df[df.reclaim],"reclaim",20))
            reports.append(compare(df[df.Quality.fillna("").ne("")],"patterns",20))
        else:
            reports.append(compare(df[df.sector5<=2],"early_sector",5))
    report=pd.concat(reports,ignore_index=True)
    report.round(3).to_csv(CACHE/"math_results.csv",index=False)
    print(report[report.period=="holdout"].round(2).to_string(index=False))


if __name__=="__main__":
    main()

"""CustomerValue-XAI: chronological retail value forecasts and campaign scenarios."""
import argparse, hashlib, io, json, zipfile, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import mean_absolute_error, mean_squared_error, roc_auc_score, average_precision_score, brier_score_loss
import sklearn, xgboost as xgb

URL='https://archive.ics.uci.edu/static/public/352/online+retail.zip'
DATES={'train':'2011-06-01','validation':'2011-08-01','test':'2011-10-01'}
LOOKBACK=90; HORIZON=60; SEED=42
FEATURES=['recency','orders','gross','net','returns','return_ratio','units','products','avg_order','recent_gross','active_days','uk_share']
COLORS=['#53769d','#087f79','#d97732','#8267ae']

def read_data(path):
    if not path.exists():
        if path.suffix.lower() != ".xlsx": raise FileNotFoundError(f"Missing {path}; auto-download requires an .xlsx path.")
        path.parent.mkdir(parents=True,exist_ok=True)
        try:
            with urllib.request.urlopen(URL,timeout=60) as response: z=zipfile.ZipFile(io.BytesIO(response.read()))
            member=next(n for n in z.namelist() if n.lower().endswith('.xlsx'))
            path.write_bytes(z.read(member))
        except Exception as e:
            raise RuntimeError('Download the workbook from https://archive.ics.uci.edu/dataset/352/online+retail and save it at '+str(path)) from e
    return pd.read_csv(path) if path.suffix.lower()=='.csv' else pd.read_excel(path,engine='openpyxl')

def clean(raw):
    cols=['InvoiceNo','StockCode','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']
    missing=set(cols)-set(raw.columns)
    if missing: raise ValueError(f'Missing columns: {missing}')
    d=raw[cols].copy()
    d['InvoiceDate']=pd.to_datetime(d.InvoiceDate,errors='coerce')
    for c in ['Quantity','UnitPrice']: d[c]=pd.to_numeric(d[c],errors='coerce')
    valid=d.CustomerID.notna()&d.InvoiceDate.notna()&d.InvoiceNo.notna()&d.StockCode.notna()&np.isfinite(d.Quantity)&np.isfinite(d.UnitPrice)&(d.UnitPrice>0)&(d.Quantity!=0)
    audit={'raw_rows':len(d),'missing_customer_rows':int(d.CustomerID.isna().sum()),'excluded_rows':int((~valid).sum()),'exact_duplicate_rows_retained':int(d.duplicated().sum())}
    d=d[valid].copy(); d['CustomerID']=d.CustomerID.astype(str); d['InvoiceNo']=d.InvoiceNo.astype(str); d['StockCode']=d.StockCode.astype(str)
    cancellation=d.InvoiceNo.str.upper().str.startswith('C')|(d.Quantity<0)
    d['gross']=np.where(cancellation,0,d.Quantity*d.UnitPrice)
    d['returns']=np.where(cancellation,abs(d.Quantity*d.UnitPrice),0)
    d['net']=d.gross-d.returns
    audit.update(retained_rows=len(d),purchase_rows=int((d.gross>0).sum()),return_or_cancellation_rows=int(cancellation.sum()),customers=int(d.CustomerID.nunique()))
    return d.sort_values('InvoiceDate'),audit

def snapshot(d,cutoff):
    t=pd.Timestamp(cutoff); start=t-pd.Timedelta(days=LOOKBACK); end=t+pd.Timedelta(days=HORIZON)
    h=d[(d.InvoiceDate>=start)&(d.InvoiceDate<t)]; p=h[h.gross>0].copy()
    if p.empty: raise ValueError(f'No eligible customers at {t}')
    g=p.groupby('CustomerID'); f=pd.DataFrame(index=g.size().index)
    f['recency']=(t-g.InvoiceDate.max()).dt.total_seconds()/86400
    f['orders']=g.InvoiceNo.nunique(); f['gross']=g.gross.sum(); f['units']=g.Quantity.sum(); f['products']=g.StockCode.nunique()
    f['net']=h.groupby('CustomerID').net.sum(); f['returns']=h.groupby('CustomerID').returns.sum(); f['return_ratio']=f.returns/f.gross
    f['avg_order']=f.gross/f.orders
    f['recent_gross']=p[p.InvoiceDate>=t-pd.Timedelta(days=30)].groupby('CustomerID').gross.sum().reindex(f.index,fill_value=0)
    f['active_days']=p.assign(day=p.InvoiceDate.dt.normalize()).groupby('CustomerID').day.nunique()
    f['uk_share']=p.assign(uk=p.Country.eq('United Kingdom').astype(float)).groupby('CustomerID').uk.mean()
    future=d[(d.InvoiceDate>=t)&(d.InvoiceDate<end)].groupby('CustomerID')[['gross','net']].sum().reindex(f.index,fill_value=0)
    f['future_gross']=future.gross; f['future_net']=future.net; f['returned']=(f.future_gross>0).astype(int)
    return f

def segment(f,thresholds):
    r,m,q=thresholds
    return np.select([(f.recency<=r)&(f.gross>=m)&(f.orders>=q),(f.recency>r)&(f.gross>=m),(f.recency>r)],['Champions','At-risk high value','Dormant / low value'],default='Active / developing')

def revenue_metrics(y,p):
    y=np.asarray(y);p=np.asarray(p)
    k=max(1,int(np.ceil(.2*len(y))));idx=np.argsort(-p,kind='stable')[:k]
    return dict(mae=mean_absolute_error(y,p),rmse=np.sqrt(mean_squared_error(y,p)),actual_total=y.sum(),predicted_total=p.sum(),top20_revenue_capture=y[idx].sum()/max(y.sum(),1e-12))

def campaign(f,pred,return_prob,margin, uplift,contact_cost,budget):
    """Scenario only: assumed proportional gross revenue lift, no causal treatment data."""
    if not 0<margin<=1 or uplift<0 or contact_cost<=0 or budget<0: raise ValueError('Invalid scenario')
    y=f.future_gross.to_numpy(); k=min(len(f),int(budget//contact_cost)); rows=[]
    def row(name,idx):
        spend=len(idx)*contact_cost; revenue=y[idx].sum(); contribution=margin*uplift*revenue-spend
        return dict(policy=name,contacts=len(idx),spend=spend,observed_baseline_revenue=revenue,scenario_incremental_contribution=contribution,scenario_roi=contribution/spend if spend else np.nan)
    # Select only positive predicted incremental contribution for value policy.
    scores=margin*uplift*pred-contact_cost
    chosen=np.argsort(-scores,kind='stable')[:k]; chosen=chosen[scores[chosen]>0]
    rows.append(row('Predicted value',chosen)); n=len(chosen)
    for name,s in [('Historical spend',f.gross.to_numpy()),('Return probability',return_prob)]: rows.append(row(name,np.argsort(-s,kind='stable')[:n]))
    spend=n*contact_cost; rev=n*y.mean(); net=margin*uplift*rev-spend
    rows.append(dict(policy='Random (expectation)',contacts=n,spend=spend,observed_baseline_revenue=rev,scenario_incremental_contribution=net,scenario_roi=net/spend if spend else np.nan))
    rows.append(row('No campaign',np.array([],dtype=int)))
    return rows

def model_reg(): return xgb.XGBRegressor(n_estimators=180,max_depth=3,learning_rate=.05,subsample=.85,colsample_bytree=.85,reg_lambda=5,random_state=SEED,n_jobs=2,tree_method='hist',objective='reg:squarederror')
def model_cls(): return xgb.XGBClassifier(n_estimators=180,max_depth=3,learning_rate=.05,subsample=.85,colsample_bytree=.85,reg_lambda=5,random_state=SEED,n_jobs=2,tree_method='hist',eval_metric='logloss')
def save(out,name): plt.tight_layout();plt.savefig(out/name,dpi=160,bbox_inches='tight');plt.close()
def bar(df,x,y,out,name,title,ylabel):
    ax=df.plot.bar(x=x,y=y,legend=False,color=COLORS[1],figsize=(8,4.5),rot=15);ax.set(title=title,ylabel=ylabel,xlabel='');save(out,name)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--data',type=Path,default=Path('data/online_retail.xlsx'));ap.add_argument('--out',type=Path,default=Path('results'));args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    raw=read_data(args.data);d,audit=clean(raw)
    if d.InvoiceDate.min()>pd.Timestamp(DATES['train'])-pd.Timedelta(days=LOOKBACK) or d.InvoiceDate.max()<pd.Timestamp(DATES['test'])+pd.Timedelta(days=HORIZON-1): raise ValueError('Dataset does not cover all fixed observation and outcome windows.')
    (out/'data_audit.json').write_text(json.dumps(audit,indent=2))
    snaps={k:snapshot(d,t) for k,t in DATES.items()};train=snaps['train'];val=snaps['validation'];test=snaps['test'];print('Snapshot customers:',{k:len(v) for k,v in snaps.items()},flush=True)
    splits=pd.DataFrame([dict(split=k,cutoff=DATES[k],customers=len(v),return_rate=v.returned.mean(),future_gross=v.future_gross.sum(),future_net=v.future_net.sum()) for k,v in snaps.items()]);splits.to_csv(out/'snapshots.csv',index=False)
    reg=model_reg().fit(train[FEATURES],train.future_gross);clf=model_cls().fit(train[FEATURES],train.returned)
    # Fixed models; validation is a separate monitoring period, not used for tuning.
    thresholds=(train.recency.median(),train.gross.median(),train.orders.median()); rows=[];ret=[];predictions={}
    for name in ['validation','test']:
        f=snaps[name];x=f[FEATURES];y=f.future_gross.to_numpy();p=np.maximum(reg.predict(x),0);q=clf.predict_proba(x)[:,1];predictions[name]=(p,q)
        for model,est in [('Training mean',np.full(len(f),train.future_gross.mean())),('Historical spend',f.gross.to_numpy()*HORIZON/LOOKBACK),('XGBoost',p)]:rows.append(dict(split=name,model=model,**revenue_metrics(y,est)))
        for model,score in [('Training prevalence',np.full(len(f),train.returned.mean())),('Recency heuristic',np.exp(-f.recency.to_numpy()/30)),('XGBoost',q)]:
            ret.append(dict(split=name,model=model,auroc=roc_auc_score(f.returned,score),average_precision=average_precision_score(f.returned,score),brier=brier_score_loss(f.returned,score)))
    m=pd.DataFrame(rows);m.to_csv(out/'value_metrics.csv',index=False);rm=pd.DataFrame(ret);rm.to_csv(out/'retention_metrics.csv',index=False)
    p,q=predictions['test'];test=test.assign(segment=segment(test,thresholds),predicted_gross=p)
    seg=test.groupby('segment').agg(customers=('gross','size'),mean_historical_gross=('gross','mean'),mean_recency=('recency','mean'),return_rate=('returned','mean'),future_gross=('future_gross','sum'),future_net=('future_net','sum'),predicted_gross=('predicted_gross','sum')).reset_index();seg.to_csv(out/'segments.csv',index=False)
    scenarios=[]
    for margin in [.2,.3,.4]:
        for uplift in [.02,.05,.10,.20]:
            for budget in [250,500,1000]:
                for row in campaign(test,p,q,margin,uplift,2,budget):scenarios.append(dict(margin=margin,uplift=uplift,budget=budget,contact_cost=2,**row))
    sc=pd.DataFrame(scenarios);sc.to_csv(out/'campaign_scenarios.csv',index=False)
    # TreeSHAP explains raw regression output before nonnegative clipping.
    dm=xgb.DMatrix(test[FEATURES]);c=reg.get_booster().predict(dm,pred_contribs=True);rawp=reg.get_booster().predict(dm,output_margin=True)
    np.testing.assert_allclose(c.sum(axis=1),rawp,rtol=2e-4,atol=.05)
    imp=pd.DataFrame({'feature':FEATURES,'mean_abs_contribution_gbp':abs(c[:,:-1]).mean(axis=0)}).sort_values('mean_abs_contribution_gbp',ascending=False);imp.to_csv(out/'attributions.csv',index=False)
    # No individual customer identifiers or feature records exported.
    bar(m[m.split=='test'],'model','mae',out,'forecast_error.png','Future revenue forecast error','MAE (£)')
    bar(m[m.split=='test'],'model','top20_revenue_capture',out,'revenue_capture.png','Revenue captured by top 20% ranked customers','Share of actual future gross revenue')
    bar(rm[rm.split=='test'],'model','auroc',out,'retention.png','Return prediction: held-out October cohort','AUROC')
    bar(seg,'segment','future_gross',out,'segment_value.png','Customer segments: realized future purchase value','Gross purchase revenue (£)')
    bar(seg,'segment','return_rate',out,'segment_retention.png','Customer segments: observed repeat-purchase rates','Return rate')
    imp.sort_values('mean_abs_contribution_gbp').plot.barh(x='feature',y='mean_abs_contribution_gbp',legend=False,color=COLORS[0],figsize=(8,5));plt.xlabel('Mean absolute TreeSHAP contribution (£)');plt.title('What drives customer value predictions?');save(out,'explainability.png')
    central=sc[(sc.margin==.3)&(sc.uplift==.10)&(sc.budget==500)];bar(central,'policy','scenario_incremental_contribution',out,'campaign_policy.png','Campaign scenario: 30% margin, 10% uplift, £500 budget','Scenario incremental contribution (£)')
    fig,ax=plt.subplots(figsize=(8,4.5));sub=sc[(sc.margin==.3)&(sc.budget==500)];
    for i,(name,g) in enumerate(sub.groupby('policy')):ax.plot(g.uplift*100,g.scenario_incremental_contribution,marker='o',label=name,color=COLORS[i%len(COLORS)])
    ax.axhline(0,color='gray',ls='--');ax.set(xlabel='Assumed incremental gross revenue uplift (%)',ylabel='Scenario contribution (£)',title='Marketing outcome sensitivity (not causal evidence)');ax.legend(fontsize=8);save(out,'campaign_sensitivity.png')
    manifest=dict(seed=SEED,sha256=hashlib.sha256(args.data.read_bytes()).hexdigest(),dates=DATES,lookback_days=LOOKBACK,horizon_days=HORIZON,features=FEATURES,segment_thresholds=list(map(float,thresholds)),versions={'pandas':pd.__version__,'numpy':np.__version__,'sklearn':sklearn.__version__,'xgboost':xgb.__version__})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    def table(df): return '| '+' | '.join(df.columns)+' |\n| '+' | '.join(['---']*len(df.columns))+' |\n'+'\n'.join('| '+' | '.join(str(round(v,4)) if isinstance(v,(float,np.floating)) else str(v) for v in row)+' |' for row in df.itertuples(index=False,name=None))
    summary='# Observed experiment results\n\n## Forecast metrics\n\n'+table(m[['split','model','mae','rmse','top20_revenue_capture']])+'\n\n## Return prediction\n\n'+table(rm)+'\n\n## Campaign scenario (assumptions, not measured outcomes)\n\n'+table(central[['policy','contacts','spend','scenario_incremental_contribution']])+'\n\n## Figures\n\n'+ '\n\n'.join(f'![{n.stem}]({n.name})' for n in sorted(out.glob('*.png')))+'\n'
    (out/'SUMMARY.md').write_text(summary,encoding='utf-8');print(m.to_string(index=False));print(rm.to_string(index=False));print(central.to_string(index=False));print('Saved:',out.resolve())
if __name__=='__main__':main()

import numpy as np
import pandas as pd
from run import clean,snapshot,campaign,segment,FEATURES

def fixture():
    return pd.DataFrame({'InvoiceNo':['1','2','C3','4','5','6'], 'StockCode':['A']*6,'Quantity':[2,3,-1,10,2,5],'InvoiceDate':['2011-05-01','2011-05-31','2011-05-31','2011-06-01','2011-07-31','2011-06-05'],'UnitPrice':[5]*6,'CustomerID':[1,1,1,1,1,2],'Country':['United Kingdom']*6})

def test_temporal_boundary_and_return_accounting():
    d,_=clean(fixture());f=snapshot(d,'2011-06-01')
    assert len(f)==1
    assert f.iloc[0].gross==25 and f.iloc[0].net==20
    assert f.iloc[0].future_gross==50 # July 31 outside 60-day horizon
    assert not {'future_gross','future_net','returned'}.intersection(FEATURES)

def test_future_change_cannot_change_features():
    raw=fixture();d,_=clean(raw);a=snapshot(d,'2011-06-01');raw.loc[3,'Quantity']=999;d,_=clean(raw);b=snapshot(d,'2011-06-01')
    pd.testing.assert_frame_equal(a[FEATURES],b[FEATURES]);assert a.future_gross.iloc[0]!=b.future_gross.iloc[0]

def test_campaign_budget_and_no_campaign():
    f=pd.DataFrame({'gross':[10,100,500],'future_gross':[0,100,1000]})
    r=campaign(f,np.array([10,100,500]),np.array([.1,.2,.9]),.3,.1,2,4)
    assert all(x['spend']<=4 for x in r);assert r[0]['contacts']==2;assert r[-1]['scenario_incremental_contribution']==0
    assert campaign(f,np.zeros(3),np.ones(3),.3,.1,2,4)[0]['contacts']==0

def test_segment_rules():
    f=pd.DataFrame({'recency':[1,50,50,1],'gross':[100,100,1,1],'orders':[3,1,1,1]})
    assert list(segment(f,(20,50,2)))==['Champions','At-risk high value','Dormant / low value','Active / developing']

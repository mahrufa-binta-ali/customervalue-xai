"""Render decision-focused charts from the committed aggregate outputs."""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
R=ROOT/'results'; A=ROOT/'assets'; A.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#243950','text.color':'#243950','xtick.color':'#243950','ytick.color':'#243950','figure.facecolor':'#f8fafc','axes.facecolor':'#f8fafc'})
NAVY='#53769d'; TEAL='#087f79'; ORANGE='#d97732'; GRAY='#a1afbd'
def save(fig,n):
    fig.tight_layout(pad=1.8);fig.savefig(A/n,dpi=180,bbox_inches='tight');plt.close(fig)
s=pd.read_csv(R/'segments.csv').sort_values('future_gross',ascending=True)
fig,ax=plt.subplots(figsize=(9,4.8));y=np.arange(len(s));w=.34
for vals,off,color,label in [(s.customers/s.customers.sum()*100,-w/2,NAVY,'Customer share'),(s.future_gross/s.future_gross.sum()*100,w/2,TEAL,'Future gross revenue share')]:
    bars=ax.barh(y+off,vals,w,color=color,label=label);ax.bar_label(bars,fmt='%.1f%%',padding=4,fontsize=10)
ax.set_yticks(y,s.segment);ax.set_xlim(0,78);ax.set_xlabel('Share of October test cohort (%)');ax.set_title('Customer concentration: who drives revenue?',loc='left',fontweight='bold');ax.legend(loc='lower right',frameon=False);save(fig,'segment-concentration.png')
v=pd.read_csv(R/'value_metrics.csv');v=v[v.split=='test'];actual=v.actual_total.iloc[0];fig,ax=plt.subplots(figsize=(9,4.5));b=ax.barh(['Actual revenue',*v.model],[actual,*v.predicted_total],color=[TEAL,GRAY,NAVY,ORANGE]);ax.invert_yaxis();ax.bar_label(b,labels=[f'£{x/1e6:.3f}M' for x in [actual,*v.predicted_total]],padding=5);ax.set_xlim(0,1.85e6);ax.set_xlabel('Total gross revenue (£)');ax.set_title('Forecast bias: the simpler model is closer',loc='left',fontweight='bold');ax.ticklabel_format(axis='x',style='plain');save(fig,'forecast-bias.png')
c=pd.read_csv(R/'campaign_scenarios.csv');c=c[(c.margin==.3)&(c.budget==500)&(c.uplift==.1)].copy();c=c.sort_values('scenario_incremental_contribution');fig,ax=plt.subplots(figsize=(9,4.5));bars=ax.barh(c.policy,c.scenario_incremental_contribution,color=[TEAL if x=='Predicted value' else NAVY for x in c.policy]);ax.bar_label(bars,labels=[f'£{x:,.0f}' for x in c.scenario_incremental_contribution],padding=5);ax.set_xlim(0,32000);ax.set_xlabel('Hypothetical incremental contribution (£)');ax.set_title('Campaign targeting: same £500 contact budget',loc='left',fontweight='bold');fig.text(.5,.01,'Assumed 30% margin and 10% proportional gross-revenue uplift; not observed campaign profit.',ha='center',fontsize=9);save(fig,'campaign-decision.png')

"""Weather evidence and annual optimization sensitivity, 600 dpi."""
from pathlib import Path
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from make_figures import save
ROOT=Path(__file__).resolve().parent

def main():
 s=pd.read_csv(ROOT/'weather_site_resources.csv').sort_values('wind_cf');r=pd.read_csv(ROOT/'scenario_results.csv').set_index('scenario');c=pd.read_csv(ROOT/'weather_update_coverage.csv');fig,ax=plt.subplots(2,2,figsize=(13,16),layout='constrained',gridspec_kw={'height_ratios':[1.4,1]});y=np.arange(len(s))
 for a,col,label,ref in [(ax[0,0],'wind_cf','A | Wind at 100 m',22.26656),(ax[0,1],'pv_cf','B | Horizontal PV',13.57135)]:
  a.barh(y,s[col]*100,color='#46788e');a.set_yticks(y,s.name,fontsize=8);a.axvline(ref,ls='--',color='#8c4935',label='Central portfolio factor');a.set_xlabel('Screening capacity factor (%)');a.set_title(label,loc='left',fontweight='bold');a.legend(loc='upper center',bbox_to_anchor=(.5,-.17),fontsize=8);a.grid(axis='x',alpha=.15)
 names=['central','weather_sample_equal_capacity','weather_sample_low_wind_year','weather_sample_equal_no_gas'];labels=['Best 13 per technology','Equal sampled capacity','2025 low-wind year','Equal sample, no fossil gas'];q=r.loc[names];a=ax[1,0];a.barh(range(4),q.project_cost_BUSD,color='#46788e');a.axvline(q.reference_cost_BUSD.iloc[0],ls='--',color='#8c4935',label='Petroleum reference');a.set_yticks(range(4),labels,fontsize=8);a.invert_yaxis();a.set_xlabel('Annual energy-system expenditure (billion USD)');a.set_title('C | Cost response',loc='left',fontweight='bold');a.legend(loc='upper center',bbox_to_anchor=(.5,-.17),fontsize=8)
 a=ax[1,1];p=c.groupby(['region','frequency']).complete_baseline.sum().unstack();total=c[c.frequency=='hourly'].groupby('region').size();p=p.reindex(total.index);i=np.arange(len(p));a.barh(i,total,color='#dddcd9',label='Target sites');a.barh(i,p.hourly,color='#46788e',label='Complete hourly');a.scatter(p.daily,i,marker='D',color='#8c4935',label='Complete daily');a.set_yticks(i,p.index,fontsize=8);a.set_xlabel('Site count');a.set_title('D | Geographic coverage',loc='left',fontweight='bold');a.legend(loc='upper center',bbox_to_anchor=(.5,-.17),fontsize=8)
 fig.suptitle('Fig. S3 | Reanalysis resource screens and conditional annual costs',fontweight='bold',fontsize=15);save(fig,ROOT,'FigS3_Weather_Resource')
if __name__=='__main__':main()

"""Publication plots from computed tables; conditional scenario labels retained."""
from pathlib import Path
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from make_figures import save
R=Path(__file__).resolve().parent
BLUE='#245b87'; TEAL='#25745e'; GRAY='#8b9194'; RED='#b44d42'; GOLD='#c38a35'
def figure(title, size=(11,6)):
 fig,ax=plt.subplots(figsize=size);fig.suptitle(title,fontsize=15,fontweight='bold',y=.97);fig.subplots_adjust(left=.1,right=.96,top=.88,bottom=.18);return fig,ax
def labels(ax,bars,fmt='.1f'):
 for b in bars:ax.text(b.get_x()+b.get_width()/2,b.get_height()+max(ax.get_ylim()[1]*.015,.01),format(b.get_height(),fmt),ha='center',va='bottom',fontsize=9)
def main():
 m=pd.read_csv(R/'mode_chronology_v14.csv').set_index('case');c=pd.read_csv(R/'carbon_chronology_v14.csv').set_index('case');ref=m.iloc[0];b=m.loc['baseline_resources'];r=c.loc['baseline_resources / required_qualified_outlets'];p=c.loc['baseline_resources / qualified_products_soil'];g=m.loc['combined_no_fossil'];
 fig,axs=plt.subplots(1,2,figsize=(12,6));fig.suptitle('Fig. 1 | Domestic transport costs and partial emissions',fontweight='bold',fontsize=16);fig.subplots_adjust(left=.08,right=.98,top=.84,bottom=.25,wspace=.32)
 names=['Petroleum','Fixed mix','Optimized\nmix','Qualified\nproducts + soil','Required\ncarbon outlets','No fossil\ngas']; colors=[GRAY,BLUE,TEAL,TEAL,TEAL,GOLD];cost=[ref.reference_cost_BUSD,ref.system_plus_station_BUSD,b.system_plus_station_BUSD,p.system_plus_station_BUSD,r.system_plus_station_BUSD,g.system_plus_station_BUSD];em=[ref.reference_emissions_Mt,ref.partial_emissions_Mt,b.partial_emissions_Mt,p.partial_emissions_Mt,r.partial_emissions_Mt,g.partial_emissions_Mt];
 for ax,y,title,unit in zip(axs,[cost,em],['A | Annual system expenditure','B | Partial lifecycle emissions'],['2025 USD billion/year','Mt CO₂e/year']):
  bars=ax.bar(range(len(y)),y,color=colors,width=.72);ax.set_xticks(range(len(y)),names,rotation=35,ha='right');ax.set_ylabel(unit);ax.set_title(title,loc='left',fontweight='bold');ax.set_ylim(0,max(y)*1.20);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True);labels(ax,bars)
 fig.text(.5,.025,'Conditional technology-menu selection and daily-control chronological recourse; ownership and unverified co-product markets are separate.',ha='center',fontsize=9);save(fig,R,'Fig1_Transport')
 t=pd.read_csv(R/'reactor_chronology_v14.csv').query("case=='domestic'");fig,axs=plt.subplots(1,2,figsize=(13,6));fig.suptitle('Fig. S10 | Reactor technology comparison under the fixed transport mix',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.19,right=.97,top=.85,bottom=.12,wspace=.55);names=t.reactor.str.replace('850 C','850°C',regex=False).str.replace('950 C','950°C',regex=False)
 for ax,col,unit,title in zip(axs,['chronological_cost_BUSD','nuclear_GWth'],['USD billion/year (core)','GW thermal'],'A | Core cost;B | Reactor thermal capacity'.split(';')):
  vals=t[col];bars=ax.barh(names,vals,color=[TEAL if 'HTGR' in k else BLUE for k in names]);ax.invert_yaxis();ax.set_xlabel(unit);ax.set_title(title,loc='left',fontweight='bold');ax.set_xlim(0,max(vals)*1.22);ax.bar_label(bars,fmt='%.1f',padding=3,fontsize=9)
 fig.text(.5,.025,'Technology costs, efficiency and achievable heat extraction are screening assumptions. Not a commercial reactor deployment forecast.',ha='center',fontsize=9);save(fig,R,'FigS10_Reactor_Comparison')
 d=pd.read_csv(R/'marine_expansion_v14.csv');fig,axs=plt.subplots(1,2,figsize=(12,5.6));fig.suptitle('Fig. S11 | Seaweed expansion and synthetic-carbon requirements',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.1,right=.97,top=.84,bottom=.22,wspace=.3)
 for price,col in [(220,BLUE),(140,TEAL)]:
  v=d[d.assumed_feedstock_USD_t==price];axs[0].plot(v.area_ha/1e6,v.annual_system_plus_station_BUSD,'o-',color=col,label=f'${price}/dry t');axs[1].plot(v.area_ha/1e6,v.co2_DAC_Mt,'o-',color=col,label=f'${price}/dry t')
 axs[0].axhline(pd.read_csv(R/'mode_menu_optima_v14.csv').iloc[0].annual_system_plus_station_BUSD,color=GRAY,ls='--',label='No mandatory acreage');
 for ax,title,ylabel in zip(axs,['A | Conditional annual cost','B | Direct air capture requirement'],['USD billion/year','Mt CO₂/year']):ax.set_xlabel('Required offshore farm area (million ha)');ax.set_ylabel(ylabel);ax.set_title(title,loc='left',fontweight='bold');ax.grid(alpha=.15);ax.legend(loc='upper left',frameon=False,fontsize=9)
 fig.text(.5,.025,'All forced-area cases charge Grid Harvester equipment and electricity. Marine ecological feasibility and delivered cost are not established.',ha='center',fontsize=9);save(fig,R,'FigS11_Seaweed_Expansion')
 d=pd.read_csv(R/'carbon_cases_v14.csv').query("mode=='baseline_resources'");d=d[d.case.isin(['unqualified_oxidation','qualified_products_soil','required_qualified_outlets'])];fig,axs=plt.subplots(1,2,figsize=(12,6));fig.suptitle('Fig. S12 | Solid carbon allocation and soil carbon restitution',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.09,right=.98,top=.83,bottom=.26,wspace=.3);names=['Conservative','Products + soil','Required outlets'];x=np.arange(3);bottom=np.zeros(3)
 for key,l,col in [('retained_fossil_Mt_C','Retained over assumed horizon',TEAL),('oxidized_fossil_Mt_C','Oxidation potential',GRAY)]:
  # actual column names have no _C suffix
  vals=d[key].values;axs[0].bar(x,vals,bottom=bottom,color=col,label=l);bottom+=vals
 axs[0].set_xticks(x,names,rotation=20,ha='right');axs[0].set_ylabel('Mt fossil C/year');axs[0].set_title('A | Fate of each annual carbon cohort',loc='left',fontweight='bold');axs[0].legend(loc='upper center',bbox_to_anchor=(.5,-.22),frameon=False,fontsize=8)
 s=pd.read_csv(R/'soil_carbon_ledger_v14.csv').query("mode=='baseline_resources' and case=='qualified_products_soil'").iloc[0];keys=['aqueous_digestate','hydrochar','upgraded_biochar','pyrolysis_stable_C_Mt','external_replacement_Mt'];ls=['Digestate','Hydrochar','Biochar','Qualified fossil C','External replacement'];v=[s[k] for k in keys];b=axs[1].bar(range(5),v,color=['#a38561','#7f925f',TEAL,BLUE,GRAY]);axs[1].set_xticks(range(5),ls,rotation=32,ha='right');axs[1].set_ylim(0,.98);labels(axs[1],b,'.3f');axs[1].set_ylabel('Mt effective stable C/year');axs[1].set_title('B | Restoring modeled soil carbon',loc='left',fontweight='bold');fig.text(.5,.015,'Fossil-carbon retention is conditional, not atmospheric removal; soil replacement is not credited twice.',ha='center',fontsize=9);save(fig,R,'FigS12_Carbon_Balance')
 h=pd.read_csv(R/'grid_harvester_account_v14.csv');v=h[h.zone.eq('offshore')].groupby('design').agg(cycle_MJ=('cycle_MJ','first'),total=('total_harvest_electric_TWh','sum')).reindex(['conventional','bare_10','faired_10','faired_20','faired_30']);fig,axs=plt.subplots(1,2,figsize=(12,5.6));fig.suptitle('Fig. S13 | Grid Harvester energy and common auxiliaries',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.09,right=.98,top=.83,bottom=.24,wspace=.3);n=['Conventional','Bare 10%','Faired 10%','Faired 20%','Faired 30%'];
 for ax,vals,title,yl in zip(axs,[v.cycle_MJ,v.total],['A | Reference engineering cycle','B | Total annual harvesting energy'],['MJ / 1.44-ha cycle','TWh/year at 100,000 ha']):
  bars=ax.bar(range(5),vals,color=[GRAY,BLUE,TEAL,TEAL,TEAL]);ax.set_xticks(range(5),n,rotation=25,ha='right');ax.set_ylim(0,max(vals)*1.20);ax.set_ylabel(yl);ax.set_title(title,loc='left',fontweight='bold');labels(ax,bars,'.3f' if ax is axs[1] else '.1f');ax.grid(axis='y',alpha=.15)
 fig.text(.5,.025,'Reference cycle excludes common vessel/handling auxiliaries. The model uses the faired 20% case plus common energy and capital/O&M.',ha='center',fontsize=9);save(fig,R,'FigS13_Grid_Harvester')
if __name__=='__main__':main()

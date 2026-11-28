"""Owner-inclusive main cost figure and corrected supplement figures."""
from pathlib import Path
import pandas as pd,numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from make_figures import save
R=Path(__file__).resolve().parent
B='#245b87';T='#25745e';G='#929a9e';O='#c38a35';RED='#b44d42'
def main():
 c=pd.read_csv(R/'owner_chronology_v15.csv');r=c.iloc[0];f=c.iloc[1];m=pd.read_csv(R/'owner_uncertainty_v15.csv');v=m[m.feasible];fig,axs=plt.subplots(1,2,figsize=(12,5.7));fig.suptitle('Fig. 1 | Owner-inclusive domestic transport comparison',fontweight='bold',fontsize=16);fig.subplots_adjust(left=.085,right=.97,top=.82,bottom=.22,wspace=.31)
 names=['Petroleum','Selected mix','HTGR FOAK'];x=np.arange(3);cost=[r.reference_cost_BUSD,r.system_with_delivery_BUSD,f.system_with_delivery_BUSD];owners=[0,r.owner_BUSD,f.owner_BUSD];total=np.array(cost)+owners
 ax=axs[0];ax.bar(x[0],cost[0],color=G,label='Petroleum reference');ax.bar(x[1:],cost[1:],color=B,label='Alternative energy and delivery');ax.bar(x[1:],owners[1:],bottom=cost[1:],color=O,label='Incremental equipment');ax.set_ylim(0,120);ax.set_xticks(x,names);ax.set_ylabel('2025 USD billion/year');ax.set_title('A | Cost including ownership increments',loc='left',fontweight='bold');ax.legend(loc='upper left',bbox_to_anchor=(0,1.01),frameon=False,fontsize=9);ax.set_ylim(0,130)
 for i,y in enumerate(total):ax.text(i,y+2,f'{y:.2f}',ha='center',fontsize=10)
 ax=axs[1];em=[r.reference_emissions_Mt,r.partial_emissions_Mt,f.partial_emissions_Mt];bars=ax.bar(x,em,color=[G,T,T]);ax.set_xticks(x,names);ax.set_ylabel('Mt CO₂e/year');ax.set_title('B | Partial lifecycle emissions',loc='left',fontweight='bold');ax.set_ylim(0,385);ax.bar_label(bars,fmt='%.2f',padding=3)
 for ax in axs:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
 fig.text(.5,.04,'Incumbent equipment costs cancel; incremental nonfuel ownership and delivery are scenario assumptions. FOAK = first of a kind.',ha='center',fontsize=9);save(fig,R,'Fig1_Transport')
 d=pd.read_csv(R/'optimized_reactors_v14.csv');fig,axs=plt.subplots(1,2,figsize=(13,6));fig.suptitle('Fig. S10 | Reactor comparison at common selected transport shares',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.20,right=.97,top=.85,bottom=.15,wspace=.50);vals=d.chronological_cost_BUSD+r.additional_delivery_BUSD+r.owner_BUSD;names=d.case.str.replace('850 C','850°C',regex=False).str.replace('950 C','950°C',regex=False)
 for ax,y,xl,title in zip(axs,[vals,d.nuclear_GWth],['Owner-inclusive USD billion/year','GW thermal'],['A | Conditional comparative cost','B | Reactor thermal capacity']):
  bars=ax.barh(names,y,color=[T if 'HTGR' in k else B for k in names]);ax.invert_yaxis();ax.set_xlabel(xl);ax.set_title(title,loc='left',fontweight='bold');ax.set_xlim(0,max(y)*1.20);ax.bar_label(bars,fmt='%.1f',padding=3);ax.spines[['top','right']].set_visible(False)
 fig.text(.5,.025,'Same transport shares; assumed reactor costs and efficiencies. FOAK stress is separately reported in Fig. 1 and Table S4.',ha='center',fontsize=9);save(fig,R,'FigS10_Reactor_Comparison')
 d=pd.read_csv(R/'marine_expansion_v14.csv');fig,axs=plt.subplots(1,2,figsize=(12,5.8));fig.suptitle('Fig. S11 | Seaweed expansion and synthetic-carbon requirements',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.10,right=.97,top=.84,bottom=.23,wspace=.32)
 for p,col in [(220,B),(140,T)]:
  q=d[d.assumed_feedstock_USD_t==p];axs[0].plot(q.area_ha/1e6,q.annual_system_plus_station_BUSD,'o-',color=col,label=f'${p}/dry t')
 axs[0].axhline(pd.read_csv(R/'mode_menu_optima_v14.csv').iloc[0].annual_system_plus_station_BUSD,color=G,ls='--',label='No mandatory acreage');q=d[d.assumed_feedstock_USD_t==220];z=d[d.assumed_feedstock_USD_t==140];assert np.allclose(q.co2_DAC_Mt,z.co2_DAC_Mt);axs[1].plot(q.area_ha/1e6,q.co2_DAC_Mt,'o-',color=T,label='Both feedstock prices')
 for ax,title,yl in zip(axs,['A | Conditional annual energy cost','B | Direct air capture requirement'],['USD billion/year','Mt CO₂/year']):ax.set_xlabel('Required offshore farm area (million ha)');ax.set_ylabel(yl);ax.set_title(title,loc='left',fontweight='bold');ax.spines[['top','right']].set_visible(False);ax.grid(alpha=.15);ax.legend(loc='upper center',bbox_to_anchor=(.5,-.17),frameon=False,ncol=2,fontsize=9)
 fig.text(.5,.015,'Energy-system-only sensitivity at common high-electrification shares; all cases charge Grid Harvester capital, O&M and electricity.',ha='center',fontsize=9);save(fig,R,'FigS11_Seaweed_Expansion')
 u=pd.read_csv(R/'owner_uncertainty_uplift_v16.csv');w=u[(u.feasible)&(u.uplift_multiplier==1)];z=u[(u.feasible)&(u.uplift_multiplier==0)];fig,axs=plt.subplots(1,2,figsize=(12,5.7));fig.suptitle('Fig. S14 | Owner-inclusive annual uncertainty and chronological cost screen',fontsize=15,fontweight='bold');fig.subplots_adjust(left=.09,right=.96,top=.83,bottom=.22,wspace=.36)
 ax=axs[0];bins=np.arange(-40,81,5);ax.hist([z.screened_gap_BUSD,w.screened_gap_BUSD],bins=bins,color=[G,B],label=['Annual only','Central uplift'],rwidth=.90);ax.axvline(0,color=RED,ls='--',zorder=0);ax.set(xlabel='Alternative minus petroleum (USD billion/year)',ylabel='Number of draws');ax.set_title('A | Cost gap sensitivity',loc='left',fontweight='bold');ax.legend(loc='upper left',frameon=False,fontsize=9)
 ax=axs[1];sc=ax.scatter(w.car_delta_USD_y,w.screened_gap_BUSD,c=w.nuclear_capex_USD_kWth,cmap='viridis',s=24,alpha=.8);ax.axhline(0,color=RED,ls='--',zorder=0);ax.set(xlabel='Electric car ownership increment (USD/car/year)',ylabel='Screened cost gap (USD billion/year)');ax.set_title('B | Central uplift and ownership cost',loc='left',fontweight='bold');cb=fig.colorbar(sc,ax=ax);cb.set_label('Reactor capital cost (USD/kWth)')
 for ax in axs:ax.spines[['top','right']].set_visible(False);ax.grid(alpha=.12);ax.set_axisbelow(True)
 fig.text(.5,.035,'128 annual fixed-mix draws; central chronological uplift is a deterministic sensitivity, not hourly recourse or a probability.',ha='center',fontsize=9);save(fig,R,'FigS14_Owner_Uncertainty')
if __name__=='__main__':main()

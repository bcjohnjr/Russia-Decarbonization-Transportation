"""Publication figure from the conditional corridor/chronological optimization."""
from pathlib import Path
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
R=Path(__file__).resolve().parent

def main():
 d=pd.read_csv(R/'road_opt_cases_v10.csv');c=pd.read_csv(R/'road_opt_corridors_v10.csv');b=c[(c.scenario=='evidence_central')&c.ref.isin(['M4','M11','M12'])].sort_values('eligible_trucks_per_day_proxy',ascending=True)
 names=['Evidence central','Higher truck uptake','Half wire CAPEX','Favourable equipment & wire','Assumed additional traffic','Expanded favourable','Expanded: raw-way cost','Favourable: 2,000 km cap']
 fig,(ax,bx)=plt.subplots(1,2,figsize=(12.2,5.4),gridspec_kw={'width_ratios':[1.28,1]});fig.subplots_adjust(left=.245,right=.965,top=.84,bottom=.30,wspace=.55)
 y=np.arange(len(d));ax.barh(y,d.saving_vs_no_wire_BUSD*1000,color='#376f98');ax.set_yticks(y,names,fontsize=9);ax.invert_yaxis();ax.set_xlabel('Annual cost saving (million USD)',fontsize=10);ax.set_title('A | Least-cost corridor portfolios',loc='left',fontweight='bold',fontsize=12);ax.set_xlim(0,max(d.saving_vs_no_wire_BUSD*1000)*1.25)
 for i,v in enumerate(d.saving_vs_no_wire_BUSD*1000):ax.text(v+10,i,f'{v:.0f}',va='center',fontsize=9)
 bx.barh(b.ref,b.eligible_trucks_per_day_proxy,color='#3b8b73');th=float(b.break_even_equipped_trucks_per_day_at_base_dual.iloc[0]);bx.axvline(th,color='#a84242',ls='--',lw=1.5,label=f'Break-even ≈ {th:,.0f}');bx.set_xlim(0,th*1.22);bx.set_xlabel('Equipped trucks/day (conditional)',fontsize=10);bx.set_title('B | Central utilisation screen',loc='left',fontweight='bold',fontsize=12);bx.legend(loc='upper center',bbox_to_anchor=(.5,-.22),frameon=False,fontsize=9)
 for a in (ax,bx):a.grid(axis='x',alpha=.2);a.set_axisbelow(True);a.spines[['top','right']].set_visible(False)
 fig.suptitle('Conditional least-cost electrification of Russian highway corridors',fontsize=15,fontweight='bold',y=.965);fig.text(.5,.055,'Savings are relative to battery-only service within each scenario; traffic, truck adoption and equipment costs are assumptions.\nRoute-group lengths are diagnostic; no physical electrification chainage has been selected.',ha='center',fontsize=9)
 out=R/'FigS7_Road_Optimization';fig.savefig(out.with_suffix('.png'),dpi=600,facecolor='white');plt.close(fig)
 with Image.open(out.with_suffix('.png')) as im:im.convert('RGB').save(out.with_suffix('.tiff'),compression='tiff_lzw',dpi=(600,600))
if __name__=='__main__':main()

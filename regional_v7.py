"""Regional evidence and conditional economics/heat screens. All source transcriptions explicit."""
from pathlib import Path
import json, pandas as pd, numpy as np
from scipy.optimize import linprog
from ru_model import solve,crf
from forest_fire import screen
ROOT=Path(__file__).resolve().parent
A=json.loads((ROOT/'assumptions.json').read_text())
def save(d,n):d.to_csv(ROOT/n,index=False);return d
# Federal district values: MChS 2024 report, Rosleskhoz forest fund 1 Jan 2026 and 2025 harvest;
# grain from VSU table 2 (2024). South grain is withheld from spatial allocation pending border reconciliation.
rows=[('Central',22.831,12.6959,2358,631.35,21.1435,29.42),('Northwest',112.9385,70.5088,2587.29,2978.9,48.2463,1.20),('Volga',39.0862,26.2741,6572.78,6062.63,27.1028,27.95),('Ural',112.0228,87.4373,14010.74,530143.63,13.3821,6.43),('Siberia',298.7629,141.9353,333998.15,192519.24,53.445,15.91),('Far East',554.4692,252.8843,8097142.76,3780956.98,12.4734,1.66),('South',np.nan,np.nan,np.nan,np.nan,.3305,31.82),('North Caucasus',np.nan,np.nan,np.nan,np.nan,.0829,11.50)]
def main():
 d=pd.DataFrame(rows,columns=['district','forest_fund_Mha','exploitation_forest_Mha','fire_2024_ha','fire_2023_ha','harvest_2025_Mm3','grain_2024_Mt']);d['exposure_proxy']=d[['fire_2024_ha','fire_2023_ha']].mean(axis=1)/d.forest_fund_Mha/1e6;d['logging_cap_Mt']=d.harvest_2025_Mm3*A['wood_density_dry_t_m3']*A['logging_residue_to_industrial_roundwood']*A['logging_ecological_fraction']*A['logging_additional_fraction'];d['treatment_Mha_y_1pct']=d.exploitation_forest_Mha*.01/A['thinning_effective_years'];d['thinning_cap_Mt_1pct']=d.treatment_Mha_y_1pct*A['thinning_recovered_dry_t_ha'];grain=pd.read_csv(ROOT/'resource_caps.csv').iloc[:5].cap_Mt.sum();d['grain_residue_proxy_Mt']=d.grain_2024_Mt/d.grain_2024_Mt.sum()*grain;d['grain_allocatable_proxy_Mt']=d.grain_residue_proxy_Mt.where(d.district!='South',0);save(d,'regional_resources_v7.csv')
 fr=[]
 for r in d.dropna(subset=['exposure_proxy']).itertuples():
  for frac in [.01,.05,.10]:
   for label,prob,sev in [('no_effect',0,0),('moderate',.2,.3),('high',.6,.6)]:
    rate=r.exploitation_forest_Mha*frac/A['thinning_effective_years'];b={**A,'thinning_treated_Mha_y':rate,'fire_annual_probability':r.exposure_proxy,'fire_probability_reduction':prob,'fire_severity_emission_reduction':sev};fr.append({'district':r.district,'eligible_fraction_assumed':frac,'treatment_effect_assumed':label,'exposure_proxy':r.exposure_proxy,**screen(b,rate*A['thinning_recovered_dry_t_ha'])})
 save(pd.DataFrame(fr),'regional_fire_v7.csv')
 basecap=pd.read_csv(ROOT/'resource_caps.csv').query('pool=="logging residues"').cap_Mt.iloc[0];b={**A,'logging_additional_fraction':A['logging_additional_fraction']*d.logging_cap_Mt.sum()/basecap};cases=[]
 for label,ass in [('official_harvest_proxy',b),('harvest_and_withheld_south_grain',{**b,'crop_residue':{k:[*v[:3],v[3]*(d.grain_allocatable_proxy_Mt.sum()/grain if k in ['Wheat','Barley','Maize (corn)','Oats','Rye'] else 1)] for k,v in A['crop_residue'].items()}})]:
  x,*_=solve(ass,label);cases.append(x)
 save(pd.DataFrame(cases),'regional_annual_cases_v10.csv')
 c=pd.read_csv(ROOT/'chronological_cases_v10.csv').set_index('scenario').loc['top13_flexible']
 roads=pd.DataFrame([('M4',1542,179e6,np.nan,np.nan,'2025 trips all vehicles'),('M11',669,19e6,3.2e9,np.nan,'2025 trips and vehicle-km all vehicles'),('M12 Moscow–Kazan',np.nan,np.nan,np.nan,10900,'average daily traffic; all vehicles'),('M12 Diurtiuli–Achit',np.nan,np.nan,np.nan,6500,'average daily traffic; freight majority, exact fraction unknown')],columns=['corridor','published_km','trips_2025','vehicle_km_2025','vehicles_daily','scope']);roads['annual_wire_cost_BUSD']=roads.published_km*A['catenary_capex_USD_km']*(crf(A['discount_rate'],A['catenary_life_y'])+A['catenary_om_fraction'])/1e9;save(roads,'road_evidence_v7.csv')
 # Conditional food placement using measured site HDD and assumed site/product caps. Separate heat and electric account.
 w=pd.read_csv(ROOT/'weather_site_resources.csv').set_index('site'); names=['moscow','kazan','omsk','novosibirsk','krasnodar','astrakhan','murmansk','petrozavodsk','vladivostok','yuzhno_sakhalinsk','khabarovsk','nizhny_novgorod'];names=[n for n in names if n in w.index];v=[]
 for n in names:
  r=w.loc[n];reg=r.region;heat=r.gross_greenhouse_MWh_ha_y/400/1000*1000 # TWh/Mt = MWh/t
  for prod,cap,h,elec,tier in [('vegetables',.4,heat,2,'low'),('fish',.10,8,5,'low'),('shrimp',.025,15,8,'low'),('grain',4,.35,.05,'dry'),('seaweed',.05,2,.3,'dry')]:
   if prod=='shrimp' and n not in ['krasnodar','astrakhan','vladivostok']:continue
   if prod=='seaweed' and n not in ['murmansk','vladivostok','yuzhno_sakhalinsk']:continue
   if prod=='grain' and reg not in ['Central','Volga','Siberia','Ural','Northwest','Far East','South']:continue
   v.append(dict(site=n,district=reg,product=prod,cap_Mt=cap,heat_TWh_Mt=h,elec_TWh_Mt=elec,tier=tier))
 v=pd.DataFrame(v); targets={'vegetables':2,'fish':.5,'shrimp':.05,'grain':20,'seaweed':.1}; nv=len(v);cost=(v.heat_TWh_Mt*8+v.elec_TWh_Mt*60)/1000;cost=np.r_[cost,np.full(5,1000.)];eq=[];rhs=[];ub=[];lim=[]
 for i,(p,target) in enumerate(targets.items()):eq.append(np.r_[v['product'].eq(p).astype(float),np.eye(5)[i]]);rhs.append(target)
 for tier,available in [('low',c.low_heat_TWh),('dry',c.drying_heat_TWh)]:
  for n in names:ub.append(np.r_[v.heat_TWh_Mt*v.tier.eq(tier)*v.site.eq(n),np.zeros(5)]);lim.append(available/len(names)*.8)
 for r in d.itertuples():ub.append(np.r_[v['product'].eq('grain')*v.district.eq(r.district),np.zeros(5)]);lim.append(r.grain_2024_Mt*.2 if r.district!='South' else 0)
 cost[:nv]+=np.arange(nv)*1e-6;z=linprog(cost,A_ub=ub,b_ub=lim,A_eq=eq,b_eq=rhs,bounds=[(0,x) for x in v.cap_Mt]+[(0,None)]*5,method='highs');assert z.success;v['output_Mt']=z.x[:nv];v['heat_TWh']=v.output_Mt*v.heat_TWh_Mt;v['electric_TWh']=v.output_Mt*v.elec_TWh_Mt;v['variable_delivery_cost_BUSD']=(v.heat_TWh*8+v.electric_TWh*60)/1000;save(v,'regional_heat_v10.csv');g=v.groupby('product')[['output_Mt','heat_TWh','electric_TWh','variable_delivery_cost_BUSD']].sum().reindex(targets).reset_index();g['target_Mt']=list(targets.values());g['shortfall_Mt']=z.x[nv:];save(g,'regional_heat_summary_v10.csv');print(d.to_string(index=False));print(g.to_string(index=False))
if __name__=='__main__':main()

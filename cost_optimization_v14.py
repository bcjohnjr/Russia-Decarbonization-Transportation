"""Finite joint end-use/resource menu, annual LP at each point; selected chronological recourse.
Vehicle purchases borne by owners, not assigned to government. No unrestricted hourly optimum.
"""
from pathlib import Path
import itertools,json,argparse
import pandas as pd,numpy as np
from ru_model import solve
from integrated_reactors_v14 import patch
from chronological_v7 import optimize
from concurrent.futures import ProcessPoolExecutor
R=Path(__file__).resolve().parent

def settings():
 a=json.loads((R/'assumptions.json').read_text());p=a['co2_pools'];a=patch(a,next(d for d in a['reactor_designs'] if d['name']=='HTGR 850 C'))
 def bio(n):return {**p,'biogenic':{**p['biogenic'],'cap_Mt':n}}
 variants={'baseline_resources':{},'seaweed_100k':{'seaweed_farm_ha':100000},'seaweed_500k':{'seaweed_farm_ha':500000},'seaweed_1M':{'seaweed_farm_ha':1000000},'seaweed_2M':{'seaweed_farm_ha':2000000},'biogenic20':{'co2_pools':bio(20)},'biogenic30':{'co2_pools':bio(30)},'thinning1M':{'thinning_treated_Mha_y':1},'thinning3M':{'thinning_treated_Mha_y':3},'combined_no_thinning':{'seaweed_farm_ha':1000000,'co2_pools':bio(30)},'combined_thinning':{'seaweed_farm_ha':1000000,'thinning_treated_Mha_y':3,'co2_pools':bio(30)},'combined_no_fossil':{'seaweed_farm_ha':1000000,'co2_pools':bio(30),'gas_max_Mt_CH4':0},'seaweed_1M_low_cost':{'seaweed_farm_ha':1000000,'seaweed_delivered_USD_t':140},'combined_high_gas':{'seaweed_farm_ha':1000000,'co2_pools':bio(30),'gas_price_USD_MWh_LHV':30}}
 return a,variants

def station(d):return d[(d.subsector=='ROAD')&(d.fuel=='DISTILLATE')].electric_TWh.sum()*30/1000

def one_case(task):
 name,extra=task;a,_=settings();c=a['mode_cost_screen_v14'];menus=c['menus'];keys=list(menus);rows=[];best=None
 for inds in itertools.product(range(3),repeat=len(keys)):
  for ammonia in c['marine_ammonia_fraction_of_hydrogen_path']:
   b={**a,**extra,**{k:menus[k][i] for k,i in zip(keys,inds)},'marine_ammonia_fraction':ammonia};r,x,sl,d,p,f=solve(b,name);st=station(d);cost=r['project_cost_BUSD']+st if r['feasible'] else np.nan
   row={'case':name,'menu':''.join(map(str,inds)),'ammonia_fraction':ammonia,**{k+'_electric':b[k][0] for k in keys},**{k+'_H2':b[k][1] for k in keys},**{k+'_liquid':b[k][2] for k in keys},'seaweed_area_cap_ha':b['seaweed_farm_ha'],'biogenic_cap_Mt':b['co2_pools']['biogenic']['cap_Mt'],'forest_treatment_cap_Mha_y':b['thinning_treated_Mha_y'],'gas_price_USD_MWh':b['gas_price_USD_MWh_LHV'],'station_cost_BUSD':st,'annual_system_plus_station_BUSD':cost,**r};rows.append(row)
   if r['feasible'] and (best is None or cost<best[0]-1e-9):best=(cost,row,b)
 return rows,best

def chrono(task):
 name,b=task; p=pd.read_csv(R/'hourly_portfolios.csv');r,x,sl,d,pools,f=solve(b,name);st=station(d)
 try:
  v,prof=optimize(b,p,'top13',True,False);assert v['max_hourly_shortfall_GW']<1e-5;return {**v,'status':'optimal','case':name,'station_cost_BUSD':st,'system_plus_station_BUSD':v['chronological_cost_BUSD']+st,'seaweed_Mt':r['seaweed_Mt'],'seaweed_used_ha':r['seaweed_Mt']*1e6/b['seaweed_yield_dry_t_ha'],'ammonia_Mt':r['ammonia_Mt'],'harvester_units':r['grid_harvester_units'],'harvester_annual_cost_BUSD':r['grid_harvester_annual_cost_BUSD'],'forest_carbon_adjusted_annual_Mt':r.get('forest_combined_conditional_Mt_steady_y',np.nan)}
 except (ValueError,AssertionError,RuntimeError) as e:return {'case':name,'status':'not solved','reason':str(e)}

def run(workers=2,no_chrono=False):
 a,vs=settings();rows=[];bests=[];patches={}
 with ProcessPoolExecutor(max_workers=workers) as p:
  for name,(rr,b) in zip(vs,p.map(one_case,vs.items())):
   rows+=rr
   if b:
    _,row,patch_=b;bests.append(row);patches[name]=patch_;print(name,row['annual_system_plus_station_BUSD'],row['liquid_TWh'],row['seaweed_Mt'],flush=True)
 D=pd.DataFrame(rows);B=pd.DataFrame(bests);D.to_csv(R/'mode_menu_all_v14.csv',index=False);B.to_csv(R/'mode_menu_optima_v14.csv',index=False);D[D.menu=='0000'].query('ammonia_fraction==0').to_csv(R/'fixed_mix_resources_v14.csv',index=False);(R/'mode_selected_assumptions_v14.json').write_text(json.dumps(patches,indent=2)+'\n');assert len(D)==len(vs)*162;assert np.allclose(B.annual_system_plus_station_BUSD,D[D.feasible].groupby('case').annual_system_plus_station_BUSD.min().reindex(B.case).values)
 if no_chrono:return
 tasks=[('fixed_mix_reference',a)]+[(k,patches[k]) for k in ('baseline_resources','seaweed_1M','seaweed_2M','combined_no_thinning','combined_thinning','combined_no_fossil','seaweed_1M_low_cost') if k in patches];out=[]
 with ProcessPoolExecutor(max_workers=workers) as p:
  for r in p.map(chrono,tasks):
   out.append(r);print('chronology',r['case'],r['status'],r.get('system_plus_station_BUSD'),flush=True);pd.DataFrame(out).to_csv(R/'mode_chronology_v14.csv',index=False)
 C=pd.DataFrame(out);own=[]
 for r in C[C.status=='optimal'].itertuples():
  for delta in a['mode_cost_screen_v14']['owner_delta_USD_car_y']:
   owner=delta*a['mode_cost_screen_v14']['affected_cars']/1e9;own.append(dict(case=r.case,owner_delta_USD_car_y=delta,consumer_incremental_cost_BUSD=owner,system_cost_BUSD=r.system_plus_station_BUSD,combined_conditional_cost_BUSD=r.system_plus_station_BUSD+owner,reference_BUSD=r.reference_cost_BUSD,car_only_break_even_saving_USD_y=(r.system_plus_station_BUSD-r.reference_cost_BUSD)*1e9/a['mode_cost_screen_v14']['affected_cars']))
 pd.DataFrame(own).to_csv(R/'vehicle_owner_v14.csv',index=False)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=2);p.add_argument('--no-chrono',action='store_true');z=p.parse_args();run(z.workers,z.no_chrono)

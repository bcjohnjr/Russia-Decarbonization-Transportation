"""Finite corridor-choice master + chronological LP recourse, with dual-cut optimality certificate.
Only full candidate reference groups are modeled; lengths and future traffic conditional.
No observed truck VKT, segment-level adoption, or full modal-choice optimization is claimed.
"""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
from ru_model import crf,demand
from chronological_v7 import optimize
R=Path(__file__).resolve().parent

def choices(n):
 return ((np.arange(2**n,dtype=np.uint32)[:,None]>>np.arange(n,dtype=np.uint32))&1).astype(float)

def inputs(a,config,patch,roads):
 c={**config['common'],**patch};d=roads.copy()
 length=np.where(d.published_route_km.notna(),d.published_route_km,d.paired_oneway_proxy_km) if c['length_basis']=='published_where_available' else d.way_km.to_numpy()
 # Hold traffic fixed under infrastructure-length sensitivities; use reference-basis lengths for unobserved hypothetical traffic.
 traffic_length=np.where(d.published_route_km.notna(),d.published_route_km,d.paired_oneway_proxy_km)
 observed=d.ref.map(config['observed_all_vehicle_km_2025'])
 all_vkt=np.where(observed.notna(),observed,c['unknown_all_vehicle_AADT']*365*traffic_length)
 vkt=all_vkt*c['traffic_growth_2025_to_2050']*c['truck_share']*c['equipped_uptake']
 diesel=vkt*c['diesel_equivalent_kWh_km']/1e9
 rb=a['battery_ratio']*a['cold_multiplier'];rc=a['catenary_ratio']*a['cold_multiplier'];wf=a['catenary_wire_fraction']
 u=a['catenary_capex_USD_km']*c['wire_capex_multiplier']*(crf(a['discount_rate'],a['catenary_life_y'])+a['catenary_om_fraction'])
 owner_per_km=(c['battery_saved_kWh']*c['battery_USD_kWh']-c['pantograph_USD'])*crf(a['discount_rate'],c['truck_life_y'])/c['truck_km_y']
 d=d.assign(route_proxy_km=length,traffic_basis_km=traffic_length,all_vehicle_km_2025=all_vkt,traffic_basis=np.where(observed.notna(),'reported all-vehicle total, rounded',np.where(all_vkt>0,'unobserved illustrative AADT','missing; zero eligible demand')),
 eligible_truck_km_2050=vkt,diesel_equiv_TWh=diesel,extra_direct_TWh=(rc-rb)*diesel,wire_TWh=rc*wf*diesel,static_TWh_avoided=(rb-rc*(1-wf))*diesel,
 annual_wire_cost_BUSD=length*u/1e9,owner_saving_BUSD=vkt*owner_per_km/1e9,station_saving_BUSD=(rb-rc*(1-wf))*diesel*c['extra_station_cost_USD_MWh']/1000)
 d['nonpower_increment_BUSD']=d.annual_wire_cost_BUSD-d.owner_saving_BUSD-d.station_saving_BUSD
 d['eligible_trucks_per_day_proxy']=vkt/traffic_length/365
 return d,c,u,owner_per_km

def master(d,c,max_diesel,cuts):
 mat=choices(len(d)); ds=mat@d.diesel_equiv_TWh.to_numpy();ex=mat@d.extra_direct_TWh.to_numpy();km=mat@d.route_proxy_km.to_numpy()
 feasible=(ds<=max_diesel+1e-10)&(km<=c['max_wire_km']+1e-9)&((mat@(d.eligible_truck_km_2050.to_numpy()<=0).astype(float))==0)
 mat=mat[feasible];ex=ex[feasible];non=mat@d.nonpower_increment_BUSD.to_numpy()
 bounds=np.max(np.stack([v+m*(ex-x) for x,v,m in cuts]),axis=0)+non
 j=int(np.argmin(bounds));return mat[j],float(ex[j]),float(bounds[j]),len(mat)

def run(out=R):
 a=json.loads((R/'assumptions.json').read_text());cfg=json.loads((R/'road_optimization_inputs_v10.json').read_text());roads=pd.read_csv(R/'road_attributes_audit_v9.csv').query("ref != 'ALL'").reset_index(drop=True);p=pd.read_csv(R/'hourly_portfolios.csv')
 assert len(roads)==12 and len(p)==43824
 original=demand(a);road=original[(original.subsector=='ROAD')&(original.fuel=='DISTILLATE')].target_reference_TWh.sum();max_diesel=road*a['road_distillate_mix'][0];battery_TWh=max_diesel*a['battery_ratio']*a['cold_multiplier']
 b={**a,'catenary_fraction_of_road_distillate':0.,'assumed_catenary_km':0.,'return_load_dual':True}
 cache={};cuts=[]
 def eval_at(x):
  key=round(x,10)
  if key not in cache:
   print('CHRONOLOGICAL LP extra TWh',key,flush=True);res,profile=optimize(b,p,extra_direct_TWh=key)
   assert res['max_hourly_shortfall_GW']<1e-5 and res['max_eq_residual']<1e-5
   cache[key]=(res,profile);cuts.append((key,res['chronological_cost_BUSD'],res['marginal_extra_direct_BUSD_TWh']))
  return cache[key]
 base,prof0=eval_at(0.);F0=base['chronological_cost_BUSD'];rows=[];details=[]
 for name,patch in cfg['scenarios'].items():
  d,c,u,owner_per_km=inputs(a,cfg,patch,roads)
  static_base=battery_TWh*c['extra_station_cost_USD_MWh']/1000
  best_upper=float('inf');best=None
  for _ in range(20):
   z,ex,lb,nfeas=master(d,c,max_diesel,cuts);res,profile=eval_at(ex);non=float(z@d.nonpower_increment_BUSD);ub=res['chronological_cost_BUSD']+non
   if ub<best_upper:best_upper=ub;best=(z,ex,res,profile)
   if best_upper-lb<=1e-6:break
  else:raise RuntimeError('Uncertified master after 20 iterations')
  z,ex,res,profile=best;gap=max(0,best_upper-lb); assert best_upper>=lb-1e-6
  d['selected']=z.astype(int);d['scenario']=name
  marginal=base['marginal_extra_direct_BUSD_TWh'];d['marginal_energy_cost_BUSD']=d.extra_direct_TWh*marginal
  d['net_increment_at_zero_dual_BUSD']=d.nonpower_increment_BUSD+d.marginal_energy_cost_BUSD
  # Threshold for a full reference group on the base marginal cost; not observed freight flow.
  rb=a['battery_ratio']*a['cold_multiplier'];rc=a['catenary_ratio']*a['cold_multiplier'];wf=a['catenary_wire_fraction'];fuel=c['diesel_equivalent_kWh_km']
  saving_per_km=owner_per_km+fuel*(rb-rc*(1-wf))*c['extra_station_cost_USD_MWh']/1000-fuel*(rc-rb)*marginal
  d['break_even_equipped_trucks_per_day_at_base_dual']=u*d.route_proxy_km/d.traffic_basis_km/(365*saving_per_km) if saving_per_km>0 else np.nan
  s=d[d.selected==1];row=dict(scenario=name,selected_corridors=';'.join(s.ref),selected_count=len(s),selected_route_proxy_km=s.route_proxy_km.sum(),selected_diesel_equiv_TWh=s.diesel_equiv_TWh.sum(),extra_direct_TWh=ex,wire_TWh=s.wire_TWh.sum(),wire_cost_BUSD=s.annual_wire_cost_BUSD.sum(),owner_saving_BUSD=s.owner_saving_BUSD.sum(),station_saving_BUSD=s.station_saving_BUSD.sum(),baseline_extra_station_BUSD=static_base,core_system_cost_BUSD=res['chronological_cost_BUSD']+s.annual_wire_cost_BUSD.sum(),conditional_comparable_cost_BUSD=best_upper+static_base,no_wire_comparable_cost_BUSD=F0+static_base,saving_vs_no_wire_BUSD=F0-best_upper,certified_gap_BUSD=gap,master_feasible_choices=nfeas,annual_direct_electric_TWh=original.electric_TWh.sum()-road*a['catenary_fraction_of_road_distillate']*(rc-rb)+ex,partial_emissions_Mt=res['partial_emissions_Mt'],nuclear_GWth=res['nuclear_GWth'],wind_GW=res['wind_GW'],solar_GW=res['solar_GW'],low_heat_TWh=res['low_heat_TWh'],drying_heat_TWh=res['drying_heat_TWh'],max_shortfall_GW=res['max_hourly_shortfall_GW'],**{k:c[k] for k in c})
  row.update({k:v for k,v in res.items() if k.startswith(('co2_','matched_grid_','fossil_carbon_','upstream_methane_')) or k in ('reference_cost_BUSD','reference_emissions_Mt','efuel_CO2_capture_Mt','efuel_TWh','gas_Mt_CH4','pyrolysis_H2_Mt','SOEC_H2_Mt','solid_carbon_Mt','crop_Mt','wood_Mt','liquid_TWh','electric_TWh')})
  assert row['saving_vs_no_wire_BUSD']>=-1e-6 and row['selected_diesel_equiv_TWh']<=max_diesel+1e-8
  rows.append(row);details.append(d);print(name,row['selected_corridors'],row['conditional_comparable_cost_BUSD'],row['saving_vs_no_wire_BUSD'],gap,flush=True)
  if name=='evidence_central':profile.to_csv(out/'road_opt_hourly_central_v10.csv',index=False,float_format='%.8f')
 pd.DataFrame(rows).to_csv(out/'road_opt_cases_v10.csv',index=False,float_format='%.9f');pd.concat(details,ignore_index=True).to_csv(out/'road_opt_corridors_v10.csv',index=False,float_format='%.9f')
 pd.DataFrame(cuts,columns=['extra_direct_TWh','chronological_cost_without_wire_BUSD','marginal_BUSD_TWh']).to_csv(out/'road_opt_dual_cuts_v10.csv',index=False,float_format='%.12f')
 (out/'road_opt_summary_v10.json').write_text(json.dumps(dict(no_wire_core_cost_BUSD=F0,road_diesel_reference_TWh=road,max_battery_diesel_equiv_TWh=max_diesel,base_battery_direct_TWh=battery_TWh,base_marginal_electric_USD_MWh=1000*base['marginal_extra_direct_BUSD_TWh'],chronological_lp_solves=len(cache),years='2021–2025',controls='daily; constraints every hour',conditional_only=True),indent=2)+'\n')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=R);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);run(a.out)

"""Owner-inclusive finite menu: annual non-fuel incremental equipment costs and delivery."""
from pathlib import Path
import copy,json,itertools,functools
import numpy as np,pandas as pd
import ru_model as rm
from cost_optimization_v14 import settings,chrono
R=Path(__file__).resolve().parent
_orig=rm.read
@functools.lru_cache(None)
def cached(n):return _orig(n)
rm.read=lambda n:cached(n).copy()
def account(a,d):
 c=a['owner_screen_v15'];out={};infra=0
 masks={'car':(d.subsector=='ROAD')&(d.fuel=='MOTOR_GASOLINE'),'truck':(d.subsector=='ROAD')&(d.fuel=='DISTILLATE'),'other_road':(d.subsector=='ROAD')&~d.fuel.isin(['MOTOR_GASOLINE','DISTILLATE','ELECTRICITY']),'offroad':d.sector=='INDUSTRIAL','marine':(d.subsector=='DOMESNAV')&(d.fuel!='ELECTRICITY'),'rail':(d.subsector=='RAIL')&(d.fuel!='ELECTRICITY'),'other':(d.sector=='TRANSPORTATION')&~d.subsector.isin(['ROAD','RAIL','DOMESNAV','DOMESAIR','AVBUNK','MARBUNK','PIPELINE'])&(d.fuel!='ELECTRICITY')}
 for k,m in masks.items():
  q=d[m];v=c['classes'][k];service=q.target_reference_TWh.sum();n=v.get('fleet',service*1e6/v['MWh_service_per_unit_y']);e,h,l=a[v['mix']];am=a.get('marine_ammonia_fraction',0) if k=='marine' else 0
  out[k+'_equivalent_units']=n;out[k+'_owner_BUSD']=n*(e*v['electric_USD_y']+h*((1-am)*v['hydrogen_USD_y']+am*v.get('ammonia_USD_y',v['hydrogen_USD_y'])))/1e9
  ev=q.electric_TWh.sum();hd=q.hydrogen_Mt.sum()
  if k=='marine' and am:hd=max(0,hd-q.ammonia_Mt.sum()*a['mode_cost_screen_v14']['ammonia_H2_t_t']);ev=max(0,ev-q.ammonia_Mt.sum()*a['mode_cost_screen_v14']['ammonia_electric_MWh_t'])
  infra+=ev*v['extra_charging_USD_MWh']/1000+hd*c['extra_H2_delivery_USD_kg']
  if k=='marine':infra+=q.ammonia_Mt.sum()*c['ammonia_delivery_USD_t']/1000
 out['owner_BUSD']=sum(v for k,v in out.items() if k.endswith('_owner_BUSD'));out['additional_delivery_BUSD']=infra;return out

def annual(b,label):
 r,_,_,d,_,_=rm.solve(b,label);o=account(b,d);return {**r,**o,'combined_annual_BUSD':r['project_cost_BUSD']+o['owner_BUSD']+o['additional_delivery_BUSD'] if r['feasible'] else np.nan}
def chronological(b,label):
 r=chrono((label,b));o=account(b,rm.demand(b));r.update(o);r['system_with_delivery_BUSD']=r['chronological_cost_BUSD']+o['additional_delivery_BUSD'];r['combined_chrono_BUSD']=r['system_with_delivery_BUSD']+o['owner_BUSD'];return r

def run():
 a,_=settings();menus=a['owner_screen_v15']['menus'];rows=[];patches={}
 for ix in itertools.product(*(range(len(v)) for v in menus.values())):
  for am in (0,1):
   label=''.join(map(str,ix))+'-A'+str(am);b={**a,**{k:menus[k][i] for k,i in zip(menus,ix)},'marine_ammonia_fraction':am};r=annual(b,label);r.update(menu=label,ammonia_fraction=am,**{k+'_electric':b[k][0] for k in menus},**{k+'_H2':b[k][1] for k in menus},**{k+'_liquid':b[k][2] for k in menus});rows.append(r);patches[label]=b
 D=pd.DataFrame(rows);D.to_csv(R/'owner_menu_v15.csv',index=False);best=D[D.feasible].sort_values(['combined_annual_BUSD','menu']);sel=best.iloc[0];b=patches[sel.menu];(R/'owner_selected_v15.json').write_text(json.dumps(b,indent=2));print('ANNUAL',sel.menu,sel.combined_annual_BUSD,sel.owner_BUSD,sel.additional_delivery_BUSD,flush=True)
 rng=np.random.default_rng(20261128);w=rm.read('hourly_resource_screen.csv').query('year>0');draw=[]
 for i in range(128):
  z=copy.deepcopy(b);ww=w.iloc[rng.integers(len(w))];z['wind_cf']=float(ww.wind_cf);z['solar_cf']=float(ww.pv_cf);z['cold_multiplier']=rng.uniform(1.05,1.4);z['nuclear_capex_USD_kWth']=rng.uniform(1400,3200);z['gas_price_USD_MWh_LHV']=rng.uniform(7,20);z['fuel_price_USD_MWh_LHV']['NATURAL_GAS']=z['gas_price_USD_MWh_LHV'];z['co2_pools']['biogenic']['cap_Mt']=rng.uniform(0,10);z['co2_pools']['DAC']['cap_Mt']=rng.uniform(30,90);z['co2_pools']['DAC']['USD_t']=rng.uniform(100,350);z['wood_additional_fraction']=rng.uniform(.05,.3);z['logging_additional_fraction']=rng.uniform(.2,.6);z['upstream_methane_leak']=rng.uniform(.005,.04);z['efuel_cost_USD_MWh']=rng.uniform(70,150);z['crop_residue']={k:[*v[:3],v[3]*rng.uniform(.5,1.3)] for k,v in z['crop_residue'].items()};mult=rng.uniform(.25,2);delta=rng.uniform(-350,550);z['owner_screen_v15']['classes']['car']['electric_USD_y']=delta
  for k,v in z['owner_screen_v15']['classes'].items():
   if k!='car':v['electric_USD_y']*=mult
   v['hydrogen_USD_y']*=mult
   if 'ammonia_USD_y' in v:v['ammonia_USD_y']*=mult
   v['extra_charging_USD_MWh']*=mult
  z['owner_screen_v15']['extra_H2_delivery_USD_kg']*=mult;r=annual(z,f'draw_{i:03d}');r.update(owner_multiplier=mult,car_delta_USD_y=delta,nuclear_capex_USD_kWth=z['nuclear_capex_USD_kWth'],wind_cf=z['wind_cf'],solar_cf=z['solar_cf'],gas_price=z['gas_price_USD_MWh_LHV'],biogenic_cap=z['co2_pools']['biogenic']['cap_Mt'],DAC_cap=z['co2_pools']['DAC']['cap_Mt']);draw.append(r)
 pd.DataFrame(draw).to_csv(R/'owner_uncertainty_v15.csv',index=False);print('DRAWS',pd.DataFrame(draw).feasible.sum(),flush=True)
 out=[]
 for label,z in [(sel.menu,b),('HTGR_FOAK',{**b,'nuclear_capex_USD_kWth':4000})]:
  out.append(chronological(z,label));pd.DataFrame(out).to_csv(R/'owner_chronology_v15.csv',index=False);print('CHRONO',label,out[-1]['combined_chrono_BUSD'],flush=True)
if __name__=='__main__':run()

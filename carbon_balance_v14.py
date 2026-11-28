"""Finite fossil-carbon markets, soil restitution and conditional retention. No product qualification or permanence claimed."""
from pathlib import Path
import json,argparse
import pandas as pd
from ru_model import solve
from nutrient import ledger
from cost_optimization_v14 import chrono
R=Path(__file__).resolve().parent

def run(no_chrono=False):
 a=json.loads((R/'assumptions.json').read_text()); f=a['carbon_fate_screen_v14']; selected=json.loads((R/'mode_selected_assumptions_v14.json').read_text())
 products={k:v for k,v in f['markets'].items() if k!='managed_storage'}
 variants={'unqualified_oxidation':None,'qualified_soil':{'markets':{},'soil_retained_fraction':.8},'qualified_products':{'markets':products,'soil_retained_fraction':0},'qualified_products_soil':{'markets':products,'soil_retained_fraction':.8},'qualified_products_soil_no_sales':{'markets':{k:{**v,'sale_USD_t':0} for k,v in products.items()},'soil_retained_fraction':.8},'required_qualified_outlets':{'markets':f['markets'],'soil_retained_fraction':.8,'require_qualified_outlet':True}}
 rows=[]; flows=[]; soils=[]; tasks=[]
 for mode in ('baseline_resources','combined_no_thinning','combined_thinning','combined_no_fossil'):
  for name,fate in variants.items():
   b={**selected[mode],'carbon_fate_screen_v14':f};
   if fate is not None:b.update(carbon_fate_active=fate,pyro_soil_cap_Mt_C=f['soil_cap_Mt_C'] if fate['soil_retained_fraction'] else 0)
   res,x,_,d,pools,_=solve(b,mode+' / '+name); assert res['feasible']; n,_=ledger(b,x,pools,res['scenario']); soil=n[n.element=='stable_C'].iloc[0].to_dict(); assert soil['balance_Mt']>=-1e-7
   fossil=res['fossil_solid_carbon_Mt']; biogenic=res['biogenic_solid_carbon_Mt']; soil_c=x['pyro_soil_C']; specs=fate['markets'] if fate else {}; accepted=sum(x['carbon:'+m] for m in specs); rem=fossil-soil_c-accepted; assert rem>=-1e-7
   streams=[('soil replacement',soil_c,fate['soil_retained_fraction'] if fate else 0)]+[(m,x['carbon:'+m],v['retained_fraction']) for m,v in specs.items()]+[('unallocated fossil carbon (conservative oxidation)',max(rem,0),0)]
   retained=sum(m*q for _,m,q in streams); ox=sum(m*(1-q) for _,m,q in streams); assert abs(fossil-retained-ox)<1e-7
   for route,m,q in streams:flows.append(dict(mode=mode,case=name,route=route,allocated_Mt_C=m,retained_Mt_C=m*q,oxidized_Mt_C=m*(1-q),potential_oxidation_CO2_Mt=m*(1-q)*44/12,horizon_y=f['horizon_years']))
   soils.append(dict(mode=mode,case=name,gross_crop_C_removed_Mt=res['crop_Mt']*f['crop_gross_C_fraction'],gross_wood_C_removed_Mt=res['wood_Mt']*f['wood_gross_C_fraction'],gross_marine_C_harvested_Mt=res['seaweed_Mt']*f['seaweed_gross_C_fraction'],**soil))
   rows.append(dict(mode=mode,case=name,annual_cost_BUSD=res['project_cost_BUSD'],partial_emissions_Mt=res['partial_emissions_Mt'],fossil_carbon_Mt=fossil,biogenic_carbon_Mt=biogenic,qualified_soil_Mt_C=soil_c,qualified_products_Mt_C=accepted,unallocated_fossil_Mt_C=max(rem,0),retained_fossil_Mt_C=retained,oxidized_fossil_Mt_C=ox,oxidation_CO2_Mt=ox*44/12,carbon_net_processing_cost_BUSD=res.get('carbon_market_net_BUSD',0),carbon_processing_power_TWh=res.get('carbon_market_power_TWh',0),stable_soil_required_Mt=soil['removed_Mt'],stable_soil_return_Mt=soil['total_return_Mt'],external_stable_C_Mt=soil['external_replacement_Mt'],captured_CO2_feedstock_Mt=res['efuel_CO2_capture_Mt'],fossil_CH4_Mt=res['gas_Mt_CH4']))
   if mode=='baseline_resources' and name in ('qualified_products_soil','qualified_products_soil_no_sales','required_qualified_outlets'):tasks.append((mode+' / '+name,b))
 pd.DataFrame(rows).to_csv(R/'carbon_cases_v14.csv',index=False);pd.DataFrame(flows).to_csv(R/'carbon_fate_ledger_v14.csv',index=False);pd.DataFrame(soils).to_csv(R/'soil_carbon_ledger_v14.csv',index=False)
 print(pd.DataFrame(rows).query("mode=='baseline_resources'").to_string(index=False),flush=True)
 if not no_chrono:
  from concurrent.futures import ProcessPoolExecutor
  with ProcessPoolExecutor(max_workers=2) as p: out=list(p.map(chrono,tasks))
  pd.DataFrame(out).to_csv(R/'carbon_chronology_v14.csv',index=False);print([(r['case'],r['status'],r.get('system_plus_station_BUSD'),r.get('partial_emissions_Mt')) for r in out],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--no-chrono',action='store_true');run(p.parse_args().no_chrono)

"""Explicit conditional acreage deployment (not a site suitability assessment)."""
from pathlib import Path
import json,math
import pandas as pd
from ru_model import solve,crf
R=Path(__file__).resolve().parent

def run():
 a=json.loads((R/'assumptions.json').read_text());sel=json.loads((R/'mode_selected_assumptions_v14.json').read_text());base=sel['baseline_resources'];sites=pd.read_csv(R/'seaweed_sites.csv');rows=[];alloc=[]
 for cost in (220,140):
  for ha in (100000,500000,1000000,2000000):
   b={**base,'seaweed_farm_ha':ha,'minimum_fuel_seaweed_Mt':ha*a['seaweed_yield_dry_t_ha']/1e6,'seaweed_delivered_USD_t':cost};r,x,sl,d,p,f=solve(b,f'{ha}_{cost}');st=d[(d.subsector=='ROAD')&(d.fuel=='DISTILLATE')].electric_TWh.sum()*30/1000
   rows.append(dict(area_ha=ha,assumed_feedstock_USD_t=cost,annual_system_plus_station_BUSD=r['project_cost_BUSD']+st if r['feasible'] else None,**r))
   if r['feasible']:
    assert abs(r['seaweed_Mt']-b['minimum_fuel_seaweed_Mt'])<1e-6
    for s in sites[sites.offshore_fraction>0].itertuples():
     area=ha*s.offshore_fraction;mass=area*a['seaweed_yield_dry_t_ha'];units=math.ceil(mass/a['grid_harvester_dry_t_unit_year']-1e-8)
     alloc.append(dict(total_area_ha=ha,feedstock_USD_t=cost,site=s.id,anchor=s.anchor,species=s.species,area_ha=area,dry_t=mass,harvester_units=units,harvest_electric_TWh=mass*a['grid_harvester_electric_MWh_t']/1e6,harvester_capital_om_BUSD=units*a['grid_harvester_capex_USD']*(crf(a['discount_rate'],a['grid_harvester_life_y'])+a['grid_harvester_om_fraction'])/1e9))
 pd.DataFrame(rows).to_csv(R/'marine_expansion_v14.csv',index=False);pd.DataFrame(alloc).to_csv(R/'marine_expansion_sites_v14.csv',index=False);print(pd.DataFrame(rows)[['area_ha','assumed_feedstock_USD_t','feasible','annual_system_plus_station_BUSD','seaweed_Mt','co2_DAC_Mt','grid_harvester_units']].to_string(index=False))
if __name__=='__main__':run()

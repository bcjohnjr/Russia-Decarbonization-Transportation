"""Reprice existing conditional physical-flow cases with owner/delivery account; not reoptimization."""
from pathlib import Path
import json,pandas as pd,numpy as np
from owner_optimization_v15 import account
from cost_optimization_v14 import settings
from ru_model import demand
R=Path(__file__).resolve().parent
def run():
 a,_=settings();s=json.loads((R/'mode_selected_assumptions_v14.json').read_text());m=pd.read_csv(R/'mode_chronology_v14.csv');c=pd.read_csv(R/'carbon_chronology_v14.csv');rows=[]
 for _,r in pd.concat([m,c],ignore_index=True).iterrows():
  k=r['case'].split(' / ')[0];b=a if k=='fixed_mix_reference' else {**s[k],'owner_screen_v15':a['owner_screen_v15']};o=account(b,demand(b));cost=r.chronological_cost_BUSD+o['additional_delivery_BUSD'];rows.append({'case':r['case'],'reference_cost_BUSD':r.reference_cost_BUSD,'old_energy_station_BUSD':r.system_plus_station_BUSD,'energy_and_delivery_BUSD':cost,**o,'combined_BUSD':cost+o['owner_BUSD'],'partial_emissions_Mt':r.partial_emissions_Mt,'liquid_TWh':r.liquid_TWh,'scope':'Fixed-flow conditional repricing; not owner-inclusive mix reoptimization for these resource cases.'})
 d=pd.DataFrame(rows);d.to_csv(R/'owner_conditional_v15.csv',index=False);p=d.set_index('case');z=pd.read_csv(R/'export_optimized_v14.csv');base={'optimized_mix':'baseline_resources','required_outlets':'baseline_resources / required_qualified_outlets','no_new_fossil':'combined_no_fossil'};delta={k:p.loc[v].combined_BUSD-p.loc[v].old_energy_station_BUSD for k,v in base.items()};z['owner_delivery_increment_BUSD']=z.transport_case.map(delta);z['alternative_cost_BUSD']+=z.owner_delivery_increment_BUSD;z['remaining_cost_premium_BUSD']+=z.owner_delivery_increment_BUSD;z.to_csv(R/'export_owner_v15.csv',index=False)
 q=pd.read_csv(R/'owner_menu_v15.csv');q=q[q.feasible];rows=[]
 for name,car,mult in [('favorable',-350,.25),('central',150,1),('adverse',550,2)]:
  # Recompute car electric and hydrogen contributions separately; other nonfuel increments and delivery scale together.
  carcost=47.5e6*(q.road_gasoline_mix_electric*car+q.road_gasoline_mix_H2*1200*mult)/1e9
  tot=q.project_cost_BUSD+carcost+(q.owner_BUSD-q.car_owner_BUSD+q.additional_delivery_BUSD)*mult;i=tot.idxmin();r=q.loc[i];rows.append({'case':name,'car_electric_delta_USD_y':car,'other_cost_multiplier':mult,'menu':r.menu,'annual_combined_BUSD':tot.loc[i],'reference_BUSD':r.reference_cost_BUSD,'liquid_TWh':r.liquid_TWh,'partial_emissions_Mt':r.partial_emissions_Mt})
 pd.DataFrame(rows).to_csv(R/'owner_menu_cost_sensitivity_v15.csv',index=False)
if __name__=='__main__':run()

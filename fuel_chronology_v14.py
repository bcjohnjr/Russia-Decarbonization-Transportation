"""Civilian aggregate resource-to-flow screen for selected chronological reactor capacities."""
from pathlib import Path
import json
import pandas as pd
R=Path(__file__).resolve().parent
if __name__=='__main__':
 a=json.loads((R/'assumptions.json').read_text()); f=a['reactor_fuel_resource_screen']; out=[]
 for row in pd.read_csv(R/'optimized_reactors_v14.csv').itertuples():
  thermal=row.nuclear_GWth*8.76*a['nuclear_cf']; u=thermal/(8.76*.9/.33)*f['once_through_tU_GWe_y']
  cases=[('once-through reference',u,f['uranium_tU_130'],f['existing_U_demand_t_y'])]
  if row.case in ('BN sodium fast','BREST lead fast'):
   cases += [(f'conditional closed uranium {m}x',u/m,f['uranium_tU_130'],f['existing_U_demand_t_y']) for m in f['fast_utilization_multipliers']]
  if row.case=='Thorium MSR':
   cases += [(f'conditional thorium utilization {z:.0%}',thermal/(f['thorium_thermal_TWh_t_full']*z),f['thorium_in_situ_tTh'],0) for z in f['thorium_effective_utilization']]
  for cycle,flow,resource,background in cases:
   for fraction in f['resource_allocation_fractions']:
    out.append(dict(reactor=row.case,cycle=cycle,annual_thermal_TWh=thermal,resource_t=resource,allocated_fraction=fraction,annual_feed_t=flow,transport_only_years=resource*fraction/flow,with_existing_U_demand_years=resource/(flow+background) if background else None,existing_U_demand_t_y=background,excludes_startup_inventory=True))
 pd.DataFrame(out).to_csv(R/'fuel_chronology_v14.csv',index=False)
 print('PASS: aggregate civilian resource-to-flow ratios, not a closed-cycle deployment forecast')

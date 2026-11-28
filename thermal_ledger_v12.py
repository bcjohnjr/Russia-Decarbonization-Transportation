"""Reconstruct and check central first-law balances and separate dryer opportunity cost."""
from pathlib import Path
import json,pandas as pd,numpy as np
from ru_model import solve,heat_ledger
R=Path(__file__).resolve().parent
a=json.loads((R/'assumptions.json').read_text());h=pd.read_csv(R/'chronological_cases_v10.csv').set_index('scenario').loc['top13_flexible'];b,x,*_=solve(a);q=8.76*a['nuclear_cf']*h.nuclear_GWth;top=x['top'];steam=h.mean_reactor_steam_GW*8.76;dry=x['dry'];e=q*a['nuclear_efficiency']-a['nuclear_efficiency']*top-.30*steam-.15*dry
low,extra,rejected=heat_ledger(q,e,top,steam,dry,q*a['heat_dry_fraction'],a['heat_low_recovery']);assert abs(q-e-top-steam-dry-rejected)<1e-8;np.testing.assert_allclose([low,extra],[h.low_heat_TWh,h.drying_heat_TWh],atol=1e-7)
pd.DataFrame([dict(reactor_thermal_TWh=q,net_physical_electricity_TWh=e,top_heat_TWh=top,steam_heat_TWh=steam,drying_process_heat_TWh=dry,rejected_heat_TWh=rejected,optional_extra_drying_TWh=extra,optional_extra_drying_electricity_penalty_TWh=.15*extra,low_grade_after_dry_reservation_TWh=low,low_recovery_fraction=a['heat_low_recovery'],assumed_process_supply_C=120,assumed_DAC_regeneration_C=100,rejected_heat_min_C=35,rejected_heat_max_C=70)]).to_csv(R/'reactor_heat_ledger_v12.csv',index=False)
g=pd.read_csv(R/'regional_heat_summary_v10.csv');g['additional_drying_electricity_penalty_TWh']=g.heat_TWh.where(g['product'].isin(['grain','seaweed']),0)*.15;g['illustrative_replacement_power_cost_BUSD']=g.additional_drying_electricity_penalty_TWh*85.680821816/1000;g.to_csv(R/'regional_heat_opportunity_v12.csv',index=False)
print('PASS: central first-law ledger and separate dryer replacement electricity screen')

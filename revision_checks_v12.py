from pathlib import Path
import pandas as pd,numpy as np
from ru_model import heat_ledger
R=Path(__file__).resolve().parent
# First law, additional extraction charge, and no heat credit for unspent reserve.
lo,dry,reject=heat_ledger(100,30,10,5,5,10,.35)
assert abs(reject-50)<1e-10 and abs(lo-(50-.85*5)*.35)<1e-10 and dry==5
f=pd.read_csv(R/'export_fuel_inventory_v12.csv');x=pd.read_csv(R/'export_scenarios_v12.csv');b=pd.read_csv(R/'export_break_even_v12.csv').iloc[0]
assert (x.sold_total_million_bbl<=x.capacity_million_bbl_day*365*x.global_demand_multiplier+1e-8).all()
assert (x.sold_gasoline_million_bbl<=f.freed_million_bbl.iloc[0]+1e-8).all() and (x.sold_diesel_million_bbl<=f.freed_million_bbl.iloc[1]+1e-8).all()
assert (x.incremental_opportunity_value_BUSD>=-1e-9).all()
np.testing.assert_allclose(x.remaining_cost_premium_BUSD,x.alternative_cost_BUSD-x.reference_cost_BUSD-x.incremental_opportunity_value_BUSD,atol=1e-8)
np.testing.assert_allclose(x.global_partial_avoidance_Mt,x.territorial_partial_avoidance_Mt-x.incremental_foreign_partial_emissions_Mt,atol=1e-8)
assert x[x.market.eq('closed_market')].incremental_opportunity_value_BUSD.eq(0).all()
relax=pd.read_csv(R/'capture_relaxation_v12.csv');draws=pd.read_csv(R/'sensitivity_draws.csv');assert len(relax)==(~draws.feasible).sum();assert (relax.relaxed_shortfall_TWh<=relax.original_shortfall_TWh+1e-7).all();assert relax.feasible_after_capture_relaxation.all() and (relax.relaxed_shortfall_TWh<1e-7).all()
h=pd.read_csv(R/'dac_heat_sensitivity_v12.csv');np.testing.assert_allclose(h.regeneration_heat_TWh.iloc[1],h.rejected_heat_source_TWh.iloc[1]+h.heat_pump_electricity_TWh.iloc[1],atol=1e-8)
print('PASS: V12 first law, export bounds/valuation/emissions, capture relaxation and DAC heat-pump closure')

# Matched fuel opportunity values and independent annual gas-price checks.
import json
a=json.loads((R/'assumptions.json').read_text());cfg=a['export_screen'];c=pd.read_csv(R/'road_opt_cases_v10.csv').set_index('scenario').loc['evidence_central'];d=pd.read_csv(R/'transport_demand.csv');g0=a['gas_price_USD_MWh_LHV'];
assert len(x)==1050
np.testing.assert_allclose(x.reference_cost_BUSD,c.reference_cost_BUSD+x.gas_reference_TWh*(x.gas_opportunity_USD_MWh-g0)/1000,atol=1e-8)
np.testing.assert_allclose(x.alternative_cost_BUSD,c.conditional_comparable_cost_BUSD+x.gas_alternative_TWh*(x.gas_opportunity_USD_MWh-g0)/1000,atol=1e-8)
np.testing.assert_allclose(x.gas_reference_TWh,d.loc[d.fuel.eq('NATURAL_GAS'),'target_reference_TWh'].sum(),atol=1e-8)
np.testing.assert_allclose(x.gas_alternative_TWh,c.gas_Mt_CH4*13.89,atol=1e-8)
assert (x.remaining_cost_premium_BUSD>0).all()
assert set(h.pathway)=={'direct_extraction','heat_pump_COP3','heat_pump_COP2','heat_pump_COP1.5'}
np.testing.assert_allclose(h.regeneration_heat_TWh.iloc[1:],h.rejected_heat_source_TWh.iloc[1:]+h.heat_pump_electricity_TWh.iloc[1:],atol=1e-8)
r=pd.read_csv(R/'gas_reoptimization_v13.csv');assert r.feasible.all();np.testing.assert_allclose(r.annual_cost_difference_BUSD,0,atol=1e-7)
print('PASS: V13 paired gas opportunity, 1,050 export cases, annual gas repricing, lower COPs')

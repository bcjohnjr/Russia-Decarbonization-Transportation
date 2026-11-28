"""Check V14 results and numerical ledgers. Not independent field validation."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parent
read=lambda n:pd.read_csv(R/n)
def close(a,b):return np.allclose(a,b,rtol=1e-7,atol=1e-7)
def run():
 m=read('mode_menu_all_v14.csv');o=read('mode_menu_optima_v14.csv');assert len(m)==2268 and len(o)==14
 assert close(m[m.feasible].groupby('case').annual_system_plus_station_BUSD.min().sort_index(),o.set_index('case').annual_system_plus_station_BUSD.sort_index())
 for mode in ['road_gasoline','road_distillate','offroad','marine']:
  assert close(sum(m[f'{mode}_mix_{s}'] for s in ['electric','H2','liquid']),1)
 print('PASS: 2268 menu cases, 14 minima, modal share closure')
 for f,n in [('mode_chronology_v14.csv',8),('reactor_chronology_v14.csv',9),('optimized_reactors_v14.csv',7),('carbon_chronology_v14.csv',3)]:
  d=read(f);assert len(d)==n and (d.status=='optimal').all() and (d.max_hourly_shortfall_GW.abs()<1e-6).all();assert (d.max_eq_residual.abs()<1e-5).all()
 print('PASS: 27 chronological cases, hourly feasibility and balance residuals')
 d=read('reactor_comparison_v14.csv');assert len(d)==28;assert close(d.thermal_TWh,d.net_electric_TWh+d.reactor_top_TWh+d.reactor_steam_TWh+d.reactor_drying_TWh+d.rejected_TWh);assert (d.rejected_TWh>=-1e-7).all()
 f=read('fuel_chronology_v14.csv');assert close(f.resource_t*f.allocated_fraction,f.annual_feed_t*f.transport_only_years)
 print('PASS: 28 reactor cases, heat closure, fuel-resource ratios')
 d=read('carbon_cases_v14.csv');assert len(d)==24;assert close(d.fossil_carbon_Mt,d.retained_fossil_Mt_C+d.oxidized_fossil_Mt_C);assert close(d.oxidation_CO2_Mt,d.oxidized_fossil_Mt_C*44/12);assert close(d.stable_soil_required_Mt,d.stable_soil_return_Mt)
 f=read('carbon_fate_ledger_v14.csv');assert close(f.allocated_Mt_C,f.retained_Mt_C+f.oxidized_Mt_C);s=f.groupby(['mode','case']).allocated_Mt_C.sum();assert close(s.sort_index(),d.set_index(['mode','case']).fossil_carbon_Mt.sort_index());assert close(d[d.case.eq('required_qualified_outlets')].unallocated_fossil_Mt_C,0)
 s=read('soil_carbon_ledger_v14.csv');assert close(s.removed_Mt,s.total_return_Mt)
 print('PASS: 24 carbon cases, carbon fate, oxidation, soil restitution')
 h=read('grid_harvester_account_v14.csv');assert close(h.total_harvest_electric_TWh,h.cycle_electric_TWh+h.common_aux_electric_TWh);assert close(h.query("zone=='offshore' and design=='faired_20'").total_harvest_electric_TWh.sum(),.08)
 d=read('marine_expansion_v14.csv');assert len(d)==8;assert close(d.area_ha*8/1e6,d.seaweed_Mt);assert close(d.grid_harvester_units,d.seaweed_Mt*1e6/500)
 s=read('marine_expansion_sites_v14.csv');assert close(s.groupby(['total_area_ha','feedstock_USD_t']).area_ha.sum().values,np.repeat(sorted(d.area_ha.unique()),2))
 p=read('seaweed_farm_footprints_v14.csv');assert len(p)==6 and close(p.area_ha.sum(),110000);assert len(json.loads((R/'seaweed_farm_footprints_v14.geojson').read_text())['features'])==6
 print('PASS: marine area, harvester energy, unit counts and map footprint inventory')
 d=read('export_optimized_v14.csv');assert len(d)==3150 and d.paired_gas_case.sum()==900; a=json.loads((R/'assumptions.json').read_text()); m=read('mode_chronology_v14.csv').set_index('case'); c=read('carbon_chronology_v14.csv').set_index('case'); base={'optimized_mix':m.loc['baseline_resources'].system_plus_station_BUSD,'required_outlets':c.loc['baseline_resources / required_qualified_outlets'].system_plus_station_BUSD,'no_new_fossil':m.loc['combined_no_fossil'].system_plus_station_BUSD}; assert close(d.alternative_cost_BUSD,d.transport_case.map(base)+d.gas_alternative_TWh*(d.gas_opportunity_USD_MWh-a['gas_price_USD_MWh_LHV'])/1000); assert close(d.reference_cost_BUSD, m.loc['baseline_resources'].reference_cost_BUSD+d.gas_reference_TWh*(d.gas_opportunity_USD_MWh-a['gas_price_USD_MWh_LHV'])/1000); assert close(d.alternative_cost_BUSD-d.opportunity_adjusted_reference_BUSD,d.remaining_cost_premium_BUSD);assert close(d.territorial_partial_avoidance_Mt-d.incremental_foreign_partial_emissions_Mt,d.global_partial_avoidance_Mt)
 print('PASS: paired fuel repricing, export costs and emissions screen')
if __name__=='__main__':run()

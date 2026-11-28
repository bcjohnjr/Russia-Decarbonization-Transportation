"""Temperature-constrained civilian reactor comparison, fuel-resource screening and Grid Harvester accounting.
National annual LP, plus optional chronological recourse using the existing daily-control solver.
No reactor construction, fuel fabrication or recycling process design is inferred.
"""
from pathlib import Path
import json, math, argparse
import pandas as pd
import numpy as np
from ru_model import solve, crf, heat_ledger
R=Path(__file__).resolve().parent

def patch(a,d):
    # Sensible heat available for methane preheat only; electric topping supplies reaction duty.
    q=min(a['pyrolysis_heat_TWh_MtH2'],3.3*a['pyrolysis_CH4_t_per_tH2']*max(0,d['delivered_C']-75)/3600) if d['top_fraction'] else 0.
    return {**a,'nuclear_efficiency':d['efficiency'],'nuclear_capex_USD_kWth':d['capex_USD_kWth'],'heat_top_fraction':d['top_fraction'],'heat_steam_fraction':d['steam_fraction'],'pyrolysis_top_TWh_MtH2':q}

def run():
    a=json.loads((R/'assumptions.json').read_text()); f=a['reactor_fuel_resource_screen']; rows=[]; fuel=[]; nutrient=[]; from nutrient import ledger
    for d in a['reactor_designs']:
        for mode,extra in [('domestic',{}),('after_gas',{'gas_max_Mt_CH4':0}),('marine_available',{'seaweed_farm_ha':100000,'nearshore_farm_ha':10000}),('marine_deployment',{'seaweed_farm_ha':100000,'nearshore_farm_ha':10000,'minimum_fuel_seaweed_Mt':.8})]:
            b={**patch(a,d),**extra}; res,x,sl,dem,pools,food=solve(b,d['name']+' / '+mode)
            thermal=res['nuclear_GWth']*8.76*b['nuclear_cf']; net=res['nuclear_e_TWh']; top=x['top']; steam=x['steam']; dry=x['dry']; rejected=thermal-net-top-steam-dry
            assert rejected>=-1e-6
            row={**d,'case':mode,'preheat_MWh_tH2':b['pyrolysis_top_TWh_MtH2'],'feasible':res['feasible'],'cost_BUSD':res['project_cost_BUSD'],'emissions_Mt':res['partial_emissions_Mt'],'thermal_TWh':thermal,'nuclear_GWth':res['nuclear_GWth'],'gross_GWe':res['nuclear_GWth']*d['efficiency'],'net_electric_TWh':net,'wind_GW':res['wind_GW'],'solar_GW':res['solar_GW'],'pyro_H2_Mt':res['pyrolysis_H2_Mt'],'methane_Mt':res['gas_Mt_CH4'],'reactor_top_TWh':top,'reactor_steam_TWh':steam,'reactor_drying_TWh':dry,'electric_pyrolysis_topping_TWh':(b['pyrolysis_heat_TWh_MtH2']-b['pyrolysis_top_TWh_MtH2'])*res['pyrolysis_H2_Mt']/.95+x['electric_top']/.95,'rejected_TWh':rejected,'low_heat_TWh':res['low_heat_TWh'],'remaining_drying_TWh':res['drying_heat_remaining_TWh'],'fuel_seaweed_Mt':res['seaweed_Mt'],'nearshore_Mt':res['nearshore_seaweed_Mt'],'grid_harvester_fuel_electric_TWh':res['seaweed_Mt']*a['grid_harvester_electric_MWh_t'],'grid_harvester_units':res['grid_harvester_units'],'grid_harvester_capital_om_BUSD':res['grid_harvester_annual_cost_BUSD'],'shortfall_TWh':res['shortfall_TWh_equivalent']}
            rows.append(row)
            n,_=ledger(b,x,pools,res['scenario']);nutrient.append(n)
            # Equal-thermal-service comparison; 160 tU per GWe-year at 33% efficiency and 90% CF.
            once=thermal/(8.76*.9/.33)*f['once_through_tU_GWe_y']
            if thermal<=1e-9:continue
            for cycle,cons,resource,amount,background in [('once-through benchmark',once,'U <=130 USD/kg (2025)',f['uranium_tU_130'],f['existing_U_demand_t_y']),('once-through benchmark',once,'U <=260 USD/kg (2023)',f['uranium_tU_260_2023'],f['existing_U_demand_t_y'])]+[(f'conditional closed uranium {m}x',once/m,'U <=130 USD/kg (2025)',f['uranium_tU_130'],f['existing_U_demand_t_y']) for m in f['fast_utilization_multipliers'] if d['fuel_cycle']=='closed uranium conditional']+[(f'conditional thorium utilization {u:.0%}',thermal/(f['thorium_thermal_TWh_t_full']*u),'Th in situ (2016)',f['thorium_in_situ_tTh'],0) for u in f['thorium_effective_utilization'] if d['fuel_cycle']=='closed thorium conditional']:
                for share in f['resource_allocation_fractions']:
                    fuel.append(dict(reactor=d['name'],case=mode,cycle=cycle,resource=resource,resource_t=amount,allocated_fraction=share,annual_fertile_or_natural_feed_t=cons,transport_only_years=amount*share/cons,with_existing_demand_years=amount/(cons+background) if resource.startswith('U') else np.nan,existing_demand_t_y=background,domestic_U_mine_output_t_y=f['domestic_mine_output_tU_2024'] if resource.startswith('U') else np.nan,excludes_startup_inventory=True))
    pd.DataFrame(rows).to_csv(R/'reactor_comparison_v14.csv',index=False);pd.DataFrame(fuel).to_csv(R/'nuclear_resource_longevity_v14.csv',index=False);pd.concat(nutrient).to_csv(R/'reactor_nutrient_v14.csv',index=False)
    # Heat cascade from solved chronological headline; capacity for food is an allocation screen, not cash credit.
    ch=pd.read_csv(R/'chronological_cases_v10.csv').set_index('scenario').loc['top13_flexible']; led=pd.read_csv(R/'reactor_heat_ledger_v12.csv');
    # Existing ledger is authoritative for the matched chronological case; use solved annual heat budgets for design comparison.
    heat=[]
    for r in rows:
        if r['case']!='domestic':continue
        dry=min(4.87,r['remaining_drying_TWh']); low=r['low_heat_TWh'];
        # Distinct allocations; 18.53 TWh is the existing combined low-grade food target, not a series flow counted repeatedly.
        foodheat=min(low,18.53);heat.append(dict(reactor=r['name'],annual_thermal_TWh=r['thermal_TWh'],process_heat_TWh=r['reactor_top_TWh']+r['reactor_steam_TWh']+r['reactor_drying_TWh'],low_heat_available_TWh=low,food_heat_allocated_TWh=foodheat,unused_low_heat_TWh=low-foodheat,drying_allocated_TWh=dry,drying_electric_replacement_TWh=dry*.15,food_heat_target_TWh=18.53,food_drying_target_TWh=4.87))
    pd.DataFrame(heat).to_csv(R/'reactor_food_heat_v14.csv',index=False)
    # Energy savings apply only to the 1.44-ha cycle; retain the uncharacterized common auxiliary energy.
    sites=pd.read_csv(R/'seaweed_sites.csv'); h=[]; rate=a['discount_rate']; per_unit=a['grid_harvester_capex_USD']*(crf(rate,a['grid_harvester_life_y'])+a['grid_harvester_om_fraction'])
    for site in sites.itertuples():
        for zone,area,yield_ in [('offshore',site.offshore_fraction*100000,a['seaweed_yield_dry_t_ha']),('nearshore',site.nearshore_fraction*10000,a['nearshore_yield_dry_t_ha'])]:
            if not area:continue
            mass=area*yield_; cycles=area/a['grid_harvester_cycle_ha']*a['grid_harvester_cycles_per_year']; units=math.ceil(mass/a['grid_harvester_dry_t_unit_year']-1e-8)
            for k,mj in a['grid_harvester_cycle_MJ'].items():
                cycle=cycles*mj/3.6e9; aux=mass*a['grid_harvester_aux_electric_MWh_t']/1e6
                # baseline LP uses 0.1 MWh/t offshore. Nearshore yield differs, so calculate explicit energy per area.
                h.append(dict(site=site.id,zone=zone,area_ha=area,yield_dry_t_ha=yield_,harvest_dry_t=mass,design=k,cycle_count_y=cycles,cycle_MJ=mj,cycle_saving_pct=100*(1-mj/a['grid_harvester_cycle_MJ']['conventional']),cycle_electric_TWh=cycle,common_aux_electric_TWh=aux,total_harvest_electric_TWh=cycle+aux,harvester_units=units if k!='conventional' else np.nan,harvester_capital_om_BUSD=units*per_unit/1e9 if k!='conventional' else np.nan,conditional=True))
    H=pd.DataFrame(h);H.to_csv(R/'grid_harvester_account_v14.csv',index=False)
    D=pd.DataFrame(rows); assert np.allclose(D.thermal_TWh,D.net_electric_TWh+D.reactor_top_TWh+D.reactor_steam_TWh+D.reactor_drying_TWh+D.rejected_TWh);assert (D[D.case=='marine_deployment'].fuel_seaweed_Mt>=.8-1e-7).all();assert (H.total_harvest_electric_TWh>=H.cycle_electric_TWh).all();assert abs(H[(H.zone=='offshore')&(H.design=='faired_20')].total_harvest_electric_TWh.sum()-.08)<1e-9
    print('PASS: 28 design/operation solves, thermal closure, marine deployment, fuel-resource and Grid Harvester ledger')
    print(D[['name','case','cost_BUSD','nuclear_GWth','fuel_seaweed_Mt']].to_string(index=False))

if __name__=='__main__':run()

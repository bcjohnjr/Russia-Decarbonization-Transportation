"""Explicit 2025 tax adjustment, owner-cost and scale sensitivity.
Road fuels: retail net of VAT and excise. Jet fuel: 2025 exchange quote net of VAT. Residual fuel oil, LPG and electricity remain assumed resource-cost proxies.
The excise-retained bracket (VAT removed only) is an upper resource-cost proxy, not an observed export netback.
"""
from pathlib import Path
import json
import pandas as pd
from ru_model import demand,crf
R=Path(__file__).resolve().parent

def run():
 a=json.loads((R/'assumptions.json').read_text());f=a['road_fuel_price_inputs'];fx=f['fx_RUB_USD']; vat=f['VAT']; pp={}; rows=[]
 for k in ('MOTOR_GASOLINE','DISTILLATE'):
  x=f[k];retail=x['retail_RUB_L'];exc=x['density_kg_L']*x['excise_RUB_t']/1000;conv=1000/fx/x['LHV_kWh_L'];pp[k]={'retail':retail*conv,'vat_only':retail/(1+vat)*conv,'statutory_proxy':(retail/(1+vat)-exc)*conv};rows.append({'fuel':k,**x,'fx_RUB_USD':fx,'VAT':vat,'excise_RUB_L':exc,'net_proxy_RUB_L':retail/(1+vat)-exc,**{v+'_USD_MWh':q for v,q in pp[k].items()}})
 pd.DataFrame(rows).to_csv(R/'fuel_price_basis_v10.csv',index=False)
 c=pd.read_csv(R/'road_opt_cases_v10.csv').set_index('scenario').loc['evidence_central'];prices=a['fuel_price_USD_MWh_LHV'];rows=[];fleet=47.5*.90
 for label,rate in [('statutory_proxy',1),('net_proxy_minus10pct',.9),('net_proxy_plus10pct',1.1),('retail_less_20pct',.8),('retail_less_30pct',.7),('retail_gross_NOT_COMPARABLE',1),('vat_only',1)]:
  p=prices.copy()
  for k in pp:
   p[k]=pp[k]['retail']*rate if label.startswith('retail') else pp[k]['vat_only'] if label=='vat_only' else pp[k]['statutory_proxy']*rate
  jf=a['jet_fuel_price_inputs'];jet_vat_incl=jf['exchange_RUB_t']/fx/jf['LHV_MWh_t']
  if label.startswith('retail'): p['JET_FUEL']=jet_vat_incl
  ref=demand({**a,'fuel_price_USD_MWh_LHV':p}).reference_cost_BUSD.sum()
  for premium in [-.1,0,.1,.2]:
   for nonfuel in [-100,0,100]:
    own=3.54e6/fx*premium*crf(.05,12)+nonfuel;alt=c.conditional_comparable_cost_BUSD+own*fleet/1000;rows.append(dict(price_basis=label,gasoline_USD_MWh=p['MOTOR_GASOLINE'],diesel_USD_MWh=p['DISTILLATE'],jet_USD_MWh=p['JET_FUEL'],vehicle_price_premium_fraction=premium,annual_nonfuel_opex_delta_USD=nonfuel,affected_cars_M=fleet,owner_delta_USD_car_y=own,owner_delta_BUSD_y=own*fleet/1000,reference_BUSD_y=ref,alternative_BUSD_y=alt,difference_BUSD_y=alt-ref,required_owner_savings_USD_car_y=(c.conditional_comparable_cost_BUSD-ref)*1000/fleet))
 pd.DataFrame(rows).to_csv(R/'price_owner_v10.csv',index=False)
 # Matched-cycle mass accounting: CO2 feedstock eventually released; no permanent removal.
 emission={'Fossil solid carbon eventual oxidation':c.fossil_carbon_oxidation_Mt,'Upstream methane leakage':c.upstream_methane_MtCO2e,'Other gas supply':c.gas_Mt_CH4*13.89*a['gas_other_kgCO2e_MWh']/1000,'Common existing grid':c.matched_grid_emissions_Mt,'CO2 supply lifecycle proxy':c.co2_supply_emissions_Mt};emission['Other modeled emissions']=c.partial_emissions_Mt-sum(emission.values())
 pd.DataFrame(list(emission.items()),columns=['source','MtCO2e_y']).to_csv(R/'emissions_breakdown_v10.csv',index=False)
 pd.DataFrame([{'pool':k,'cap_Mt':v['cap_Mt'],'used_Mt':c['co2_'+k+'_Mt'],'nonenergy_price_USD_t':v['USD_t'],'nonenergy_cost_BUSD':c['co2_'+k+'_Mt']*v['USD_t']/1000,'capture_electricity_TWh':c['co2_'+k+'_Mt']*v.get('electric_MWh_t',0),'capture_heat_TWh':c['co2_'+k+'_Mt']*v.get('heat_MWh_t',0),'supply_emissions_Mt':c['co2_'+k+'_Mt']*v['kgCO2e_t']/1000,'gross_fuel_cycle_uptake_Mt':-c['co2_'+k+'_Mt'],'gross_eventual_CO2_release_Mt':c['co2_'+k+'_Mt'],'net_cycle_Mt':0.0} for k,v in a['co2_pools'].items()]).to_csv(R/'co2_balance_v10.csv',index=False)
 profile=pd.read_csv(R/'road_opt_hourly_central_v10.csv');nuclear=c.nuclear_GWth*a['nuclear_efficiency'];gross=nuclear*a['nuclear_cf']*8.76;net=profile.nuclear_net_GW.mean()*8.76
 pd.DataFrame([dict(capture_electric_TWh=c.co2_capture_electric_TWh,capture_heat_TWh=c.co2_capture_heat_TWh,new_nuclear_GWth=c.nuclear_GWth,new_nuclear_gross_GWe=nuclear,planned_all_sector_additions_GWe=29.299,ratio_to_plan=nuclear/29.299,gross_electric_TWh_y=gross,net_electric_TWh_y=net,projected_national_consumption_2042_TWh=1449.72,gross_share_of_projected_national=gross/1449.72,average_new_GWe_y_if_2026_2050=nuclear/24)]).to_csv(R/'build_scale_v10.csv',index=False)
if __name__=='__main__':run()

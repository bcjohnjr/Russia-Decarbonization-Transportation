"""Conditional dual-purpose industrial hemp screen at selected owner-inclusive transport mix.
Full cultivation/collection and seed-processing costs allocated to transport; no protein revenue.
Use generic HTL/FT fuel coefficients. Separate seed NPK export is in the LP/ledger.
"""
from pathlib import Path
import json, copy
import pandas as pd
import numpy as np
import ru_model as rm
from owner_optimization_v15 import account, chronological
from nutrient import ledger
R=Path(__file__).resolve().parent

def run():
 p=json.loads((R/'hemp_assumptions_v17.json').read_text());base=json.loads((R/'owner_selected_v15.json').read_text());rows=[];ledgers=[];details=[];cases={}
 area,y,flag=rm.fao('crops_livestock','Hempseed','Area harvested','ha',2024);seed,_,sf=rm.fao('crops_livestock','Hempseed','Production','t',2024)
 pd.DataFrame([dict(year=y,hempseed_area_ha=area,area_flag=flag,seed_production_t=seed,production_flag=sf,seed_yield_t_ha=seed/area)]).to_csv(R/'hemp_observed_v17.csv',index=False)
 for spec in p['scenarios']:
  q={**p['base'],**spec}; a=copy.deepcopy(base); sy=q['gross_stalk_dry_t_ha']*q['stalk_removal_fraction']; ratio=q['seed_dry_t_ha']/sy
  a.update(hemp_new_ha=q['area_cap_ha'],hemp_stalk_dry_t_ha=sy,hemp_delivered_USD_t=(q['field_and_collection_USD_ha']+q['seed_processing_USD_t']*q['seed_dry_t_ha'])/sy,minimum_hemp_Mt=q['area_cap_ha']*sy/1e6 if q.get('required') else 0,hemp_active_v17={**q,'seed_per_stalk':ratio}); cases[q['case']]=a
  res,x,_,d,resources,_=rm.solve(a,q['case']); own=account(a,d); ht=x['htl:new hemp'];ft=x['ft:new hemp'];st=ht+ft;ha=st*1e6/sy; sd=st*ratio; food=sd*q['edible_seed_recovery']; protein=food*q['seed_protein_mass_fraction'];tot=res['project_cost_BUSD']+own['owner_BUSD']+own['additional_delivery_BUSD'] if res['feasible'] else np.nan
  nut,det=ledger(a,x,resources,q['case']);nut.insert(0,'case',q['case']);ledgers.append(nut);details.append(det[det.pool.isin(['new hemp','hemp food seed'])]); assert (nut.balance_Mt>=-1e-7).all()
  rows.append(dict(case=q['case'],area_cap_ha=q['area_cap_ha'],required=q.get('required',False),area_used_ha=ha,stalk_yield_gross_dry_t_ha=q['gross_stalk_dry_t_ha'],stalk_removal_fraction=q['stalk_removal_fraction'],stalk_available_dry_t_ha=sy,stalk_used_Mt=st,stalk_retained_Mt=ha*(q['gross_stalk_dry_t_ha']-sy)/1e6,htl_stalk_Mt=ht,ft_stalk_Mt=ft,hemp_liquid_TWh=ht*a['htl_liquid_TWh_Mt']+ft*a['ft_liquid_TWh_Mt'],seed_dry_Mt=sd,food_seed_Mt=food,food_protein_Mt=protein,seed_processing_TWh=sd*q['seed_processing_MWh_t'],field_and_seed_cost_BUSD=st*a['hemp_delivered_USD_t']/1000,hemp_feedstock_USD_t=a['hemp_delivered_USD_t'],hemp_extra_supply_emissions_Mt=st*q['extra_supply_kgCO2e_t_stalk']/1000,combined_annual_BUSD=tot,owner_BUSD=own['owner_BUSD'],delivery_BUSD=own['additional_delivery_BUSD'],**{k:res[k] for k in ['feasible','reference_cost_BUSD','partial_emissions_Mt','efuel_TWh','co2_DAC_Mt','co2_biogenic_Mt','crop_Mt','wood_Mt','seaweed_Mt','grid_harvester_units']}))
  print(q['case'],ha,st,protein,tot,res['co2_DAC_Mt'],flush=True)
 D=pd.DataFrame(rows);D.to_csv(R/'hemp_cases_v17.csv',index=False);pd.concat(ledgers,ignore_index=True).to_csv(R/'hemp_nutrients_v17.csv',index=False);pd.concat(details,ignore_index=True).to_csv(R/'hemp_nutrient_detail_v17.csv',index=False)
 out=[]
 for name in p['chronological_cases']:
  if not bool(D.loc[D.case.eq(name),'feasible'].iloc[0]):continue
  if D.loc[D.case.eq(name),'area_used_ha'].iloc[0]<1e-6:continue
  z=chronological(cases[name],name);out.append(z);pd.DataFrame(out).to_csv(R/'hemp_chronology_v17.csv',index=False);print('CHRONO',name,z.get('status'),z.get('combined_chrono_BUSD'),flush=True)
 if not out:pd.DataFrame(columns=['case','status']).to_csv(R/'hemp_chronology_v17.csv',index=False)
if __name__=='__main__':run()

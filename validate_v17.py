"""Validate the hemp extension against the unchanged owner-inclusive baseline."""
from pathlib import Path
import json
import pandas as pd,numpy as np
R=Path(__file__).resolve().parent
read=lambda n:pd.read_csv(R/n)
def close(a,b):return np.allclose(a,b,rtol=1e-8,atol=1e-7)
def run():
 p=json.loads((R/'hemp_assumptions_v17.json').read_text());d=read('hemp_cases_v17.csv').set_index('case');n=read('hemp_nutrients_v17.csv');detail=read('hemp_nutrient_detail_v17.csv');c=read('hemp_chronology_v17.csv');o=read('owner_chronology_v15.csv').iloc[0];b=read('hemp_observed_v17.csv').iloc[0]
 assert len(d)==len(p['scenarios'])==11 and d.feasible.all() and close(d.loc['zero_hemp','combined_annual_BUSD'],o.annual_base_cost_BUSD+o.owner_BUSD+o.additional_delivery_BUSD)
 assert close(b.seed_production_t/b.hempseed_area_ha,b.seed_yield_t_ha) and b.hempseed_area_ha==6357
 for spec in p['scenarios']:
  q={**p['base'],**spec};r=d.loc[q['case']];assert 0<=r.area_used_ha<=r.area_cap_ha+1e-5
  assert close(r.stalk_used_Mt,r.area_used_ha*r.stalk_available_dry_t_ha/1e6) and close(r.stalk_used_Mt,r.htl_stalk_Mt+r.ft_stalk_Mt)
  assert close(r.seed_dry_Mt,r.area_used_ha*q['seed_dry_t_ha']/1e6) and close(r.food_protein_Mt,r.seed_dry_Mt*q['edible_seed_recovery']*q['seed_protein_mass_fraction'])
  assert close(r.hemp_liquid_TWh,r.htl_stalk_Mt*2.25+r.ft_stalk_Mt*2.1) and close(r.seed_processing_TWh,r.seed_dry_Mt*q['seed_processing_MWh_t'])
  for i,element in enumerate('NPK'):
   assert close(detail.loc[(detail.scenario==q['case'])&(detail.pool=='hemp food seed')&(detail.element==element),'removed_Mt'].sum(),r.seed_dry_Mt*q['seed_npk_t_t'][i])
  assert close(r.co2_DAC_Mt+r.co2_biogenic_Mt,r.efuel_TWh*.265)
 assert len(n)==44 and (n.balance_Mt>=-1e-7).all()
 assert len(c)==3 and c.status.eq('optimal').all() and c.hours.eq(43824).all() and (c.max_hourly_shortfall_GW<1e-6).all()
 assert close(c.combined_chrono_BUSD,c.chronological_cost_BUSD+c.owner_BUSD+c.additional_delivery_BUSD)
 print('PASS: 11 hemp scenarios, observed inventory, area/mass/protein/CO2 identities, 44 nutrient balances and 3 chronological cases with 43,824 hours each.')
if __name__=='__main__':run()

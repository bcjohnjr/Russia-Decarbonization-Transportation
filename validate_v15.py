"""Regression/identity checks for the incremental owner-cost selection."""
from pathlib import Path
import json, numpy as np,pandas as pd
R=Path(__file__).resolve().parent
read=lambda n:pd.read_csv(R/n)
def close(a,b):return np.allclose(a,b,rtol=1e-8,atol=1e-7)
def run():
 m=read('owner_menu_v15.csv');d=read('owner_uncertainty_v15.csv');c=read('owner_chronology_v15.csv');o=read('owner_conditional_v15.csv');e=read('export_owner_v15.csv');s=read('owner_menu_cost_sensitivity_v15.csv');a=json.loads((R/'owner_selected_v15.json').read_text());q=m[m.feasible];v=d[d.feasible]
 assert len(m)==512 and m.menu.nunique()==512 and len(q)>0
 for k in a['owner_screen_v15']['menus']:assert close(m[k+'_electric']+m[k+'_H2']+m[k+'_liquid'],1)
 for t in (q,v,c,o):assert close(t.owner_BUSD,t[[x for x in t if x.endswith('_owner_BUSD')]].sum(axis=1))
 assert close(q.combined_annual_BUSD,q.project_cost_BUSD+q.owner_BUSD+q.additional_delivery_BUSD); assert c.iloc[0]['case']==q.sort_values(['combined_annual_BUSD','menu']).iloc[0].menu
 assert len(d)==128 and d.scenario.nunique()==128 and close(v.combined_annual_BUSD,v.project_cost_BUSD+v.owner_BUSD+v.additional_delivery_BUSD)
 assert len(c)==2 and (c.status=='optimal').all() and c.hours.eq(43824).all() and (c.max_hourly_shortfall_GW.abs()<1e-6).all() and (c.max_eq_residual.abs()<1e-5).all()
 assert close(c.system_with_delivery_BUSD,c.chronological_cost_BUSD+c.additional_delivery_BUSD) and close(c.combined_chrono_BUSD,c.system_with_delivery_BUSD+c.owner_BUSD)
 assert close(s.loc[s.case.eq('central'),'annual_combined_BUSD'],q.combined_annual_BUSD.min())
 assert close(o.combined_BUSD,o.energy_and_delivery_BUSD+o.owner_BUSD) and len(e)==3150 and close(e.remaining_cost_premium_BUSD,e.alternative_cost_BUSD-e.opportunity_adjusted_reference_BUSD)
 assert 'ammonia_Mt' in read('regional_annual_cases_v10.csv')
 print(f'PASS: {len(m)} distinct owner-inclusive cases; {len(q)} feasible; selected annual minimum {q.combined_annual_BUSD.min():.8f} BUSD')
 print(f'PASS: {len(d)} draws, {len(v)} feasible; {sum(v.combined_annual_BUSD<v.reference_cost_BUSD)} below reference; quantiles {v.combined_annual_BUSD.quantile([.05,.5,.95]).tolist()}')
 print('PASS: both chronological solves; owner, delivery, conditional repricing, export identities and regional ammonia field')
if __name__=='__main__':run()

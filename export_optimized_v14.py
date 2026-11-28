"""Reprice selected new transport flows at the existing finite export-market scenarios.
Not a global equilibrium or gas-price reoptimization of transport shares."""
from pathlib import Path
import pandas as pd,numpy as np,json
R=Path(__file__).resolve().parent

def run():
 a=json.loads((R/'assumptions.json').read_text()); x=pd.read_csv(R/'export_scenarios_v12.csv');m=pd.read_csv(R/'mode_chronology_v14.csv').set_index('case');c=pd.read_csv(R/'carbon_chronology_v14.csv').set_index('case');out=[]
 for name,r in [('optimized_mix',m.loc['baseline_resources']),('required_outlets',c.loc['baseline_resources / required_qualified_outlets']),('no_new_fossil',m.loc['combined_no_fossil'])]:
  d=x.copy();d['transport_case']=name;d['gas_alternative_TWh']=r.gas_Mt_CH4*13.89;d['alternative_cost_BUSD']=r.system_plus_station_BUSD+d.gas_alternative_TWh*(d.gas_opportunity_USD_MWh-a['gas_price_USD_MWh_LHV'])/1000;d['remaining_cost_premium_BUSD']=d.alternative_cost_BUSD-d.opportunity_adjusted_reference_BUSD;d['territorial_partial_avoidance_Mt']=r.reference_emissions_Mt-r.partial_emissions_Mt;d['global_partial_avoidance_Mt']=d.territorial_partial_avoidance_Mt-d.incremental_foreign_partial_emissions_Mt;out.append(d)
 q=pd.concat(out,ignore_index=True);assert len(q)==3150;np.testing.assert_allclose(q.remaining_cost_premium_BUSD,q.alternative_cost_BUSD-q.reference_cost_BUSD-q.incremental_opportunity_value_BUSD);q.to_csv(R/'export_optimized_v14.csv',index=False)
 print(q.groupby('transport_case').remaining_cost_premium_BUSD.agg(['min','max']).to_string())
if __name__=='__main__':run()

"""Chronological-uplift sensitivity for the fixed-selected-mix annual draws.
This is a deterministic adjustment, not a chronological solve or probability model.
"""
from pathlib import Path
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parent
MULTIPLIERS=(0., .5, 1., 1.5, 2.)
def run():
    draws=pd.read_csv(R/'owner_uncertainty_v15.csv')
    c=pd.read_csv(R/'owner_chronology_v15.csv').iloc[0]
    uplift=float(c.chronological_cost_BUSD-c.annual_base_cost_BUSD)
    assert uplift>=0 and len(draws)==128 and draws.scenario.is_unique
    assert np.isclose(uplift, c.combined_chrono_BUSD-(c.annual_base_cost_BUSD+c.additional_delivery_BUSD+c.owner_BUSD))
    rows=[]; summary=[]
    for multiplier in MULTIPLIERS:
        d=draws[['scenario','feasible','reference_cost_BUSD','combined_annual_BUSD','car_delta_USD_y','owner_multiplier','nuclear_capex_USD_kWth']].copy()
        d['uplift_multiplier']=multiplier
        d['central_uplift_BUSD']=uplift
        d['applied_uplift_BUSD']=multiplier*uplift
        d['screened_combined_BUSD']=np.where(d.feasible,d.combined_annual_BUSD+multiplier*uplift,np.nan)
        d['screened_gap_BUSD']=d.screened_combined_BUSD-d.reference_cost_BUSD
        d['below_reference']=d.feasible & (d.screened_gap_BUSD<0)
        rows.append(d)
        v=d[d.feasible]; q=v.screened_combined_BUSD.quantile([.05,.5,.95]); below=v[v.below_reference]
        summary.append(dict(uplift_multiplier=multiplier,applied_uplift_BUSD=multiplier*uplift,draws=len(d),annual_feasible=len(v),below_reference=int(d.below_reference.sum()),p05_BUSD=q.loc[.05],median_BUSD=q.loc[.5],p95_BUSD=q.loc[.95],below_with_negative_car_delta=int((below.car_delta_USD_y<0).sum())))
    out=pd.concat(rows,ignore_index=True); s=pd.DataFrame(summary)
    assert len(out)==640 and s.below_reference.is_monotonic_decreasing
    out.to_csv(R/'owner_uncertainty_uplift_v16.csv',index=False)
    s.to_csv(R/'owner_uncertainty_summary_v16.csv',index=False)
    print(s.to_string(index=False));return out,s
if __name__=='__main__':run()

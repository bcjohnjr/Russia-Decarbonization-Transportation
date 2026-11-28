"""Test the adjustment identities without claiming draw-specific hourly solves."""
from pathlib import Path
import pandas as pd
import numpy as np
R=Path(__file__).resolve().parent
s=pd.read_csv(R/'owner_uncertainty_summary_v16.csv');d=pd.read_csv(R/'owner_uncertainty_uplift_v16.csv');a=pd.read_csv(R/'owner_uncertainty_v15.csv');c=pd.read_csv(R/'owner_chronology_v15.csv').iloc[0]
u=c.chronological_cost_BUSD-c.annual_base_cost_BUSD
assert len(d)==640 and not d.duplicated(['scenario','uplift_multiplier']).any()
for m,g in d.groupby('uplift_multiplier'):
    g=g.merge(a[['scenario','combined_annual_BUSD','reference_cost_BUSD','feasible']],on='scenario',suffixes=('','_orig'),validate='one_to_one');v=g[g.feasible]
    assert len(g)==128 and (g.feasible==g.feasible_orig).all()
    assert np.allclose(v.screened_combined_BUSD,v.combined_annual_BUSD_orig+m*u)
    assert np.allclose(v.screened_gap_BUSD,v.screened_combined_BUSD-v.reference_cost_BUSD_orig)
    assert (v.below_reference==(v.screened_gap_BUSD<0)).all()
    row=s[s.uplift_multiplier==m].iloc[0];assert row.below_reference==v.below_reference.sum()
    assert np.allclose(v.screened_combined_BUSD.quantile([.05,.5,.95]),row[['p05_BUSD','median_BUSD','p95_BUSD']].astype(float))
assert s.below_reference.is_monotonic_decreasing
print('PASS: 640 uplift-adjusted rows, matched comparators, quantiles, parity counts and central chronology identity')

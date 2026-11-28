"""Cohort sensitivity, illustrative independent draws rather than empirical probabilities."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from forest_fire import screen
ROOT=Path(__file__).resolve().parent

def main():
 a=json.loads((ROOT/'assumptions.json').read_text());a['thinning_treated_Mha_y']=1
 rng=np.random.default_rng(20261128);rows=[]
 for i in range(128):
  b={**a,'fire_annual_probability':rng.uniform(.005,.05),'fire_probability_reduction':rng.uniform(-.2,.5),'fire_severity_emission_reduction':rng.uniform(0,.6),'fire_CO2e_t_ha_event':rng.uniform(30,150),'fire_postfire_recovery_fraction':rng.uniform(.25,.75),'thinning_foregone_growth_CO2e_t_ha':rng.uniform(0,8),'thinning_soil_disturbance_CO2e_t_ha':rng.uniform(0,5)}
  x=screen(b,8);rows.append({'draw':i,**{k:b[k] for k in b if k.startswith('fire_') or k.startswith('thinning_')},**x})
 pd.DataFrame(rows).to_csv(ROOT/'forest_sensitivity_draws.csv',index=False)
if __name__=='__main__':main()

"""Chronological sensitivity cases, with finite CO2 procurement and matched boundaries.
Daily constant controls; one constraint per observed hour. Annual material pathways fixed per case.
"""
from pathlib import Path
import argparse,json
import pandas as pd
from chronological_v7 import optimize
from ru_model import solve
R=Path(__file__).resolve().parent

def run(out=R):
 a=json.loads((R/'assumptions.json').read_text());p=pd.read_csv(R/'hourly_portfolios.csv');rows=[]
 cases=[('top13_flexible','top13',True,False,0,{}),('top13_fixed','top13',False,False,0,{}),('equal_flexible','equal',True,False,0,{}),('top13_no_gas','top13',True,True,0,{}),('top13_reserve10','top13',True,False,.10,{}),('pipeline_electrified','top13',True,False,0,{'exclude_pipeline':False}),('existing_grid_replaced','top13',True,False,0,{'matched_existing_grid':False}),('nuclear_build_envelope','top13',True,False,0,{'nuclear_cap_GWth':29.299/a['nuclear_efficiency']}),('with_international_marine_bunkers','top13',True,False,0,{'include_marbunk':True})]
 for name,pf,flex,ng,margin,patch in cases:
  print('SOLVING',name,flush=True)
  b={**a,**patch}
  try:
   res,h=optimize(b,p,pf,flex,ng,margin);res.update(scenario=name,status='optimal');rows.append(res)
   if name=='top13_flexible':
    h.to_csv(out/'chronological_hourly_v10.csv',index=False,float_format='%.8f')
    # Add unchanged compression operations to both sides, exactly once; no recourse change.
    full,*_=solve({**a,'exclude_pipeline':False,'pipeline_unchanged':True});small,*_=solve(a); delta_cost=full['reference_cost_BUSD']-small['reference_cost_BUSD']; delta_em=full['reference_emissions_Mt']-small['reference_emissions_Mt']
    z={**res,'scenario':'pipeline_unchanged','reference_cost_BUSD':res['reference_cost_BUSD']+delta_cost,'chronological_cost_BUSD':res['chronological_cost_BUSD']+delta_cost,'annual_base_cost_BUSD':res['annual_base_cost_BUSD']+delta_cost,'reference_emissions_Mt':res['reference_emissions_Mt']+delta_em,'partial_emissions_Mt':res['partial_emissions_Mt']+delta_em,'matched_other_cost_BUSD':full['matched_other_cost_BUSD'],'matched_other_emissions_Mt':full['matched_other_emissions_Mt'],'matched_grid_cost_BUSD':full['matched_grid_cost_BUSD'],'matched_grid_emissions_Mt':full['matched_grid_emissions_Mt'],'matched_grid_TWh':full['matched_grid_TWh']};rows.append(z)
   print(name,res['chronological_cost_BUSD'],res['nuclear_GWth'],flush=True)
  except (ValueError,RuntimeError,AssertionError) as e:
   rows.append(dict(scenario=name,status='not solved',reason=str(e) or 'Annual feasibility or chronology compatibility assertion failed'));print('UNSOLVED',name,str(e),flush=True)
  pd.DataFrame(rows).to_csv(out/'chronological_cases_v10.csv',index=False)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=R);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True);run(args.out)

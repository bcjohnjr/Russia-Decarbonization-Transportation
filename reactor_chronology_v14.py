"""Daily-control/hourly-constraint recourse for each reactor technology; road assumptions fixed."""
from pathlib import Path
import json, argparse
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
from integrated_reactors_v14 import patch
from chronological_v7 import optimize
R=Path(__file__).resolve().parent

def one(task):
    d,case,extra=task; a=json.loads((R/'assumptions.json').read_text()); a={**patch(a,d),**extra}; p=pd.read_csv(R/'hourly_portfolios.csv')
    try:
        v,_=optimize(a,p,'top13',True,False); return {'reactor':d['name'],'case':case,'status':'optimal',**v}
    except (AssertionError,ValueError,RuntimeError) as e:
        return {'reactor':d['name'],'case':case,'status':'not solved','reason':str(e) or 'Annual path requires unsupported chronology'}

def run(workers=2):
    a=json.loads((R/'assumptions.json').read_text()); tasks=[(d,'domestic',{}) for d in a['reactor_designs']]; ht=next(d for d in a['reactor_designs'] if d['name']=='HTGR 850 C'); tasks.extend([(ht,'marine_deployment',{'seaweed_farm_ha':100000,'nearshore_farm_ha':10000,'minimum_fuel_seaweed_Mt':.8}),(ht,'after_gas',{'gas_max_Mt_CH4':0})]); rows=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(one,tasks):
            rows.append(row); print(row['reactor'],row['case'],row['status'],row.get('chronological_cost_BUSD'),flush=True);pd.DataFrame(rows).to_csv(R/'reactor_chronology_v14.csv',index=False)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=2);args=ap.parse_args();run(args.workers)

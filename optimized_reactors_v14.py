"""Compare reactor designs at common selected transport shares; not a joint mixed-fleet optimization."""
from pathlib import Path
import json, argparse
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
from integrated_reactors_v14 import patch
from cost_optimization_v14 import chrono
from ru_model import solve
R=Path(__file__).resolve().parent

def run():
 a=json.loads((R/'assumptions.json').read_text()); b=json.loads((R/'mode_selected_assumptions_v14.json').read_text())['baseline_resources']; tasks=[(d['name'],patch(b,d)) for d in a['reactor_designs']]; rows=[]
 with ProcessPoolExecutor(max_workers=2) as p:
  for v in p.map(chrono,tasks):
   rows.append(v); print(v['case'],v['status'],v.get('system_plus_station_BUSD'),flush=True)
   pd.DataFrame(rows).to_csv(R/'optimized_reactors_v14.csv',index=False)
if __name__=='__main__':run()

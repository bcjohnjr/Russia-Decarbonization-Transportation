"""Offline reproduction of the transport model and figures."""
import argparse,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--reproduce',action='store_true',help='also independently repeat annual solve in a temporary directory');p.add_argument('--no-figures',action='store_true');p.add_argument('--skip-road-geometry',action='store_true',help='reuse bundled road audit/attribute tables (for environments without pyproj)');a=p.parse_args()
 stages=[['regional_screen.py'],['evidence_stage3.py'],['weather_stage4.py'],['hourly_stage6.py','--resource-only'],['ru_model.py','--draws','128'],['forest_sensitivity.py'],['food_crossfeed.py'],['hourly_stage6.py']+(['--no-figures'] if a.no_figures else []),['chronological_v10.py'],['regional_v7.py']]+([] if a.skip_road_geometry else [['road_audit_v8.py'],['road_attributes_v9.py']])+[['optimize_roads_v10.py'],['price_basis_v10.py'],['export_economics_v12.py'],['thermal_ledger_v12.py'],['revision_checks_v12.py'],['integrated_reactors_v14.py'],['reactor_chronology_v14.py'],['cost_optimization_v14.py'],['marine_expansion_v14.py'],['optimized_reactors_v14.py'],['fuel_chronology_v14.py'],['carbon_balance_v14.py'],['export_optimized_v14.py'],['owner_optimization_v15.py'],['owner_reprice_v15.py'],['uncertainty_v16.py'],['hemp_v17.py']]
 if not a.no_figures:stages += [['stage2_figures.py'],['stage3_figures.py'],['stage4_figures.py'],['figures_v10.py'],['figures_v9.py'],['export_economics_v12.py','--figure'],['maps_v14.py'],['figures_v14.py'],['figures_v15.py'],['poster_v17.py'],['update_documents.py']]
 stages += [['validate_v17.py'],['validate_v16.py'],['validate_v15.py'],['validate_v14.py'],['validate_v10.py']+(['--reproduce'] if a.reproduce else [])]
 for cmd in stages:subprocess.run([sys.executable,*cmd],cwd=ROOT,check=True)

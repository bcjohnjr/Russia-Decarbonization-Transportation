"""Offline reproducibility and invariants. Optional --reproduce re-solves every model draw."""
from pathlib import Path
import argparse,json,sys,tempfile,subprocess,hashlib, unittest
import numpy as np
import pandas as pd
from PIL import Image
from ru_model import solve, resources, demand, B2T
from forest_fire import screen
ROOT=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.a=json.loads((ROOT/'assumptions.json').read_text());cls.sc=pd.read_csv(ROOT/'scenario_results.csv').set_index('scenario');cls.x=cls.sc.loc['central'];cls.v=pd.read_csv(ROOT/'central_variables.csv').set_index('variable').value
 def test_v11_boundary(self):
  d=demand(self.a);self.assertFalse((d.subsector=='MARBUNK').any());self.assertGreater(self.sc.loc['with_international_marine_bunkers','reference_cost_BUSD'],self.x.reference_cost_BUSD)
  r=pd.read_csv(ROOT/'transport_inventory_reconciliation.csv').set_index('IPCC_2006_sector');self.assertTrue((r.relative_difference_pct.abs()<15).all());self.assertTrue(bool(self.sc.loc['edgar_matched_fuel_sensitivity','feasible']))
 def test_units(self):self.assertAlmostEqual(B2T,0.29307107017,10)
 def test_no_duplicates(self):
  for n,keys in [('marine_sst_monthly.csv',['region','year','month']),('noaa_monthly.csv',['id','year','month','element']),('era_daily_available.csv',['site','time'])]:self.assertFalse(pd.read_csv(ROOT/n).duplicated(keys).any(),n)
 def test_resource_caps(self):
  for r in resources(self.a).itertuples():self.assertLessEqual(sum(self.v.get(f'{q}:{r.pool}',0) for q in ['htl','ft']),r.cap_Mt+1e-8)
 def test_demand_match(self):
  d=demand(self.a);self.assertAlmostEqual(d.electric_TWh.sum(),self.x.electric_TWh,7);self.assertAlmostEqual(d.reference_cost_BUSD.sum(),self.x.reference_cost_BUSD,7)
 def test_aviation(self):self.assertGreater(self.sc.loc['both_aviation_entries','jet_TWh'],self.x.jet_TWh)
 def test_lp(self):
  x,v,sl,*_=solve(self.a);self.assertTrue(x['feasible']);self.assertGreaterEqual(sl.slack.min(),-1e-6);self.assertAlmostEqual(x['project_cost_BUSD'],self.x.project_cost_BUSD,7)
 def test_scenarios(self):
  self.assertEqual(self.sc.loc['no_fossil_gas','gas_Mt_CH4'],0);self.assertEqual(self.sc.loc['no_wood','wood_Mt'],0);self.assertFalse(bool(self.sc.loc['biomass_only_no_efuel','feasible']));self.assertTrue((self.sc.credited_fire_avoidance_Mt==0).all());self.assertEqual(self.sc.loc['thinning_1Mha_conditional','thinning_used_Mt'],8)
 def test_pyrolysis(self):self.assertAlmostEqual(self.x.solid_carbon_Mt,self.x.gas_Mt_CH4*.75,7)
 def test_fire(self):
  a={**self.a,'thinning_treated_Mha_y':1,'fire_probability_reduction':0,'fire_severity_emission_reduction':0};r=screen(a,8);self.assertEqual(r['forest_gross_avoided_Mt_steady_y'],0);self.assertLess(r['forest_net_avoidance_Mt_steady_y'],0);self.assertGreater(self.sc.loc['thinning_high_fire_benefit','forest_net_avoidance_Mt_steady_y'],0);self.assertLess(self.sc.loc['thinning_adverse_fire','forest_net_avoidance_Mt_steady_y'],0)
 def test_draws(self):
  for n in ['sensitivity_draws.csv','forest_sensitivity_draws.csv']:self.assertEqual(len(pd.read_csv(ROOT/n)),128)
 def test_food(self):
  d=pd.read_csv(ROOT/'food_heat_screen.csv');self.assertLessEqual(d[d['product'].isin(['greenhouse_vegetables','RAS_fish','RAS_shrimp'])].heat_TWh.sum(),self.x.low_heat_TWh+1e-7);self.assertLessEqual(d[d['product'].isin(['grain_dried','seaweed_dried'])].heat_TWh.sum(),self.x.drying_heat_remaining_TWh+1e-7);self.assertGreater(d.additional_electric_TWh.sum(),0)
 def test_figure_files(self):
  for p in ROOT.glob('Fig*.tiff'):
   with Image.open(p) as im:self.assertAlmostEqual(im.info['dpi'][0],600,0);self.assertGreater(im.width,4000)
  self.assertEqual(len(list(ROOT.glob('Fig*.tiff'))),17)
 def test_nutrient_partition(self):
  a=self.a
  for route,streams in a['nutrient_routes'].items():
   x=np.array(list(streams.values()));self.assertTrue((x>=0).all());self.assertTrue((x.sum(axis=0)<=1+1e-10).all())
  self.assertLessEqual(sum(a['htl_stable_C_streams_t_per_t'].values()),a['crop_stable_C_t_t'])
 def test_nutrient_ledger(self):
  n=pd.read_csv(ROOT/'nutrient_balance.csv');d=pd.read_csv(ROOT/'nutrient_by_feedstock.csv');self.assertEqual(len(n),4*len(self.sc));self.assertTrue((n.balance_Mt>=-1e-7).all());self.assertTrue((d.unrecovered_Mt>=-1e-9).all());cols=['aqueous_digestate','hydrochar','upgraded_biochar','ft_ash','unrecovered_Mt'];np.testing.assert_allclose(d[cols].sum(axis=1),d.removed_Mt,atol=1e-9);np.testing.assert_allclose(n[['aqueous_digestate','hydrochar','upgraded_biochar','ft_ash','pyrolysis_stable_C_Mt','external_replacement_Mt']].sum(axis=1),n.total_return_Mt,atol=1e-9)
 def test_qualified_pyro(self):
  s=self.sc; q=s.loc['qualified_pyrolysis_soil_carbon'];self.assertEqual(self.x.pyro_soil_C_Mt,0);self.assertAlmostEqual(q.pyro_soil_C_Mt,1,7);self.assertAlmostEqual(q.pyro_stable_C_Mt,.8,7);self.assertAlmostEqual(self.x.external_stable_C_Mt-q.external_stable_C_Mt,.8,7);self.assertEqual(s.loc['qualified_pyrolysis_no_fossil_gas','pyro_soil_C_Mt'],0);self.assertTrue((s.pyro_soil_C_Mt<=s.solid_carbon_Mt+1e-8).all())
 def test_htl_methane(self):
  s=self.sc;np.testing.assert_allclose(s.HTL_gross_methane_Mt,s.HTL_biomethane_used_Mt+s.HTL_methane_leaked_Mt+s.HTL_methane_own_use_Mt,atol=1e-9);np.testing.assert_allclose(s.pyrolysis_total_CH4_Mt,s.gas_Mt_CH4+s.HTL_biomethane_used_Mt,atol=1e-8);np.testing.assert_allclose(s.solid_carbon_Mt,s.fossil_solid_carbon_Mt+s.biogenic_solid_carbon_Mt,atol=1e-8);self.assertGreater(s.loc['htl_methane_recovery_conditional','HTL_biomethane_used_Mt'],0);self.assertEqual(self.x.HTL_biomethane_used_Mt,0);self.assertAlmostEqual(s.loc['htl_methane_no_fossil_gas_conditional','gas_Mt_CH4'],0,8)
 def test_regional_screens(self):
  m=pd.read_csv(ROOT/'marine_species_screen.csv');c=pd.read_csv(ROOT/'regional_climate_screen.csv');self.assertEqual(len(c),52);self.assertEqual(len(m),7);self.assertAlmostEqual(m.offshore_candidate_ha.sum(),100000);self.assertAlmostEqual(m.nearshore_candidate_ha.sum(),10000);self.assertAlmostEqual(m.offshore_dry_Mt_conditional.sum(),self.sc.loc['marine_conditional','seaweed_Mt']);self.assertAlmostEqual(m.nearshore_dry_Mt_conditional.sum(),self.sc.loc['marine_conditional','nearshore_seaweed_Mt']);self.assertTrue((m.months==420).all())
 def test_observed_inputs(self):
  self.assertEqual(pd.read_csv(ROOT/'noaa_monthly.csv').id.nunique(),152);self.assertEqual(pd.read_csv(ROOT/'marine_sst_monthly.csv').groupby('region').size().min(),420)
 def test_edgar_evidence(self):
  x=pd.read_csv(ROOT/'transport_inventory_reconciliation.csv');self.assertEqual(len(x),5);self.assertAlmostEqual(x.EDGAR_direct_CO2_Mt.sum(),276.116033736213,6);self.assertGreater(self.sc.loc['edgar_matched_fuel_sensitivity','electric_TWh'],self.x.electric_TWh);self.assertGreater(self.sc.loc['edgar_agriculture_inventory_sensitivity','manure_net_avoidance_Mt'],0);self.assertLess(self.x.manure_net_avoidance_Mt,0)
 def test_weather_evidence(self):
  x=pd.read_csv(ROOT/'weather_snapshot_audit.csv');self.assertEqual(len(x),104);self.assertEqual(x.loc[x.frequency=='hourly','local_manifest_OK_files'].sum(),165);self.assertEqual(x.loc[x.frequency=='hourly','uploaded_complete_months'].sum(),0);self.assertEqual(len(pd.read_csv(ROOT/'era_daily_degree_days.csv')),45)
 def test_weather_update(self):
  a=pd.read_csv(ROOT/'weather_source_audit.csv');w=pd.read_csv(ROOT/'weather_resource_monthly.csv');s=pd.read_csv(ROOT/'weather_site_resources.csv');self.assertEqual(len(a),280);self.assertTrue(a.hash_match.all());self.assertEqual(len(s),52);self.assertEqual(len(w),4320);self.assertEqual(w.loc[w.frequency=='hourly','observed_rows'].sum(),2278848);self.assertAlmostEqual(s.wind_cf.mean(),.168475,5);self.assertEqual(len(self.sc),46)
 def test_weather_solve(self):
  for r in pd.read_csv(ROOT/'weather_resource_cases.csv').itertuples():
   b={**self.a,'wind_cf':r.wind_cf,'solar_cf':r.solar_cf};
   if r.scenario.endswith('no_gas'):b['gas_max_Mt_CH4']=0
   x,*_=solve(b);self.assertTrue(x['feasible']);self.assertAlmostEqual(x['project_cost_BUSD'],self.sc.loc[r.scenario,'project_cost_BUSD'],7)
 def test_greenhouse_heat(self):
  d=pd.read_csv(ROOT/'greenhouse_climate_screen.csv');self.assertEqual(len(d),52);np.testing.assert_allclose(d.gross_heating_MWh_ha_y,d.annual_HDD18_month_mean_proxy*.72,equal_nan=True)
 def test_hourly_profiles(self):
  from hourly_stage6 import longest,storage_screen
  import zipfile
  with zipfile.ZipFile(ROOT/'RU_HOURLY_PROFILES_source.zip') as z:
   a=pd.read_csv(z.open('hourly_profile_audit.csv')); self.assertEqual(len(a),260);self.assertEqual(a.hours.sum(),2278848);self.assertTrue(a.status.eq('OK').all())
  p=pd.read_csv(ROOT/'hourly_portfolios.csv');s=pd.read_csv(ROOT/'hourly_site_validation.csv');self.assertEqual(len(p),43824);self.assertEqual(len(s),52);self.assertEqual(len(set(p.time_utc)),43824)
  self.assertAlmostEqual(p.wind_equal_cf.mean(),s.wind_cf.mean(),8);self.assertAlmostEqual(p.pv_equal_cf.mean(),s.pv_cf.mean(),8)
  self.assertEqual(longest(np.array([1,1,0,1,1,1],bool)),3)
  d=pd.read_csv(ROOT/'hourly_residual_screen.csv');self.assertEqual(len(d),6);self.assertTrue((d.peak_deficit_GW>=0).all())
  self.assertEqual(storage_screen(np.array([1.,-1.]),0)['backup_peak_GW'],1.)
  self.assertAlmostEqual(storage_screen(np.array([-1.,1.]),1,power_GW=1,roundtrip=1)['backup_peak_GW'],0.)
  b=pd.read_csv(ROOT/'hourly_storage_backup_screen.csv');self.assertEqual(len(b),24);self.assertTrue((b.backup_TWh_y+1e-8>=b.spill_TWh_y).all());np.testing.assert_allclose(b.backup_TWh_y-b.spill_TWh_y,b.storage_losses_TWh_y,atol=1e-7)
 def test_co2(self):
  c=pd.read_csv(ROOT/'co2_balance_v10.csv');self.assertTrue((c.used_Mt<=c.cap_Mt+1e-8).all());np.testing.assert_allclose(c.used_Mt*c.nonenergy_price_USD_t/1000,c.nonenergy_cost_BUSD,atol=1e-9);P=self.a['co2_pools'];np.testing.assert_allclose(c.capture_electricity_TWh,[c.used_Mt[i]*P[k]['electric_MWh_t'] for i,k in enumerate(c.pool)],atol=1e-9);np.testing.assert_allclose(c.capture_heat_TWh,[c.used_Mt[i]*P[k]['heat_MWh_t'] for i,k in enumerate(c.pool)],atol=1e-9);np.testing.assert_allclose(self.x.co2_capture_electric_TWh,c.capture_electricity_TWh.sum(),atol=1e-8);self.assertGreater(self.v['co2:DAC'],0);np.testing.assert_allclose(c.gross_fuel_cycle_uptake_Mt+c.gross_eventual_CO2_release_Mt,c.net_cycle_Mt,atol=1e-9);np.testing.assert_allclose(self.sc.co2_biogenic_Mt+self.sc.co2_DAC_Mt,self.sc.efuel_CO2_capture_Mt,atol=1e-8);self.assertFalse(self.sc.loc[['limited_capture','no_capture'],'feasible'].any());self.assertGreater(self.sc.loc['limited_capture','shortfall_TWh_equivalent'],0)
 def test_prices(self):
  f=pd.read_csv(ROOT/'fuel_price_basis_v10.csv');z=(f.retail_RUB_L/(1+f.VAT)-f.density_kg_L*f.excise_RUB_t/1000)*1000/f.fx_RUB_USD/f.LHV_kWh_L;np.testing.assert_allclose(z,f.statutory_proxy_USD_MWh);self.assertEqual(self.a['gas_price_USD_MWh_LHV'],self.a['fuel_price_USD_MWh_LHV']['NATURAL_GAS']);self.assertEqual(len(pd.read_csv(ROOT/'price_owner_v10.csv')),84)
 def test_weather_draw_pairs(self):
  w=pd.read_csv(ROOT/'hourly_resource_screen.csv').query('year>0');s=pd.read_csv(ROOT/'sensitivity_draws.csv');self.assertTrue(all(((abs(w.wind_cf-r.draw_wind_cf)<1e-10)&(abs(w.pv_cf-r.draw_solar_cf)<1e-10)).any() for r in s.itertuples()));self.assertTrue((s.co2_biogenic_Mt<=s.draw_co2_biogenic_cap_Mt+1e-8).all());self.assertTrue((s.co2_DAC_Mt<=s.draw_co2_DAC_cap_Mt+1e-8).all())
 def test_chronological(self):
  c=pd.read_csv(ROOT/'chronological_cases_v10.csv').set_index('scenario');self.assertEqual(len(c),10);self.assertTrue(c.status.eq('optimal').all());self.assertTrue((c.max_hourly_shortfall_GW<1e-6).all());self.assertTrue((c.max_eq_residual<1e-5).all());r=c.loc['top13_flexible'];q=c.loc['pipeline_unchanged'];self.assertAlmostEqual(q.reference_cost_BUSD-r.reference_cost_BUSD,q.chronological_cost_BUSD-r.chronological_cost_BUSD,7);self.assertAlmostEqual(q.reference_emissions_Mt-r.reference_emissions_Mt,q.partial_emissions_Mt-r.partial_emissions_Mt,7);self.assertLessEqual(c.loc['nuclear_build_envelope','nuclear_GWth']*self.a['nuclear_efficiency'],29.299+1e-7)
 def test_road_optimization(self):
  r=pd.read_csv(ROOT/'road_opt_cases_v10.csv');self.assertEqual(len(r),8);self.assertTrue((r.certified_gap_BUSD<1e-6).all());self.assertTrue((r.max_shortfall_GW<1e-6).all());self.assertTrue((r.saving_vs_no_wire_BUSD>=-1e-8).all());x=r.iloc[0];self.assertEqual(x.selected_count,0);self.assertEqual(x.master_feasible_choices,8);self.assertAlmostEqual(x.conditional_comparable_cost_BUSD,x.core_system_cost_BUSD+x.baseline_extra_station_BUSD,8);self.assertAlmostEqual(x.partial_emissions_Mt,pd.read_csv(ROOT/'emissions_breakdown_v10.csv').MtCO2e_y.sum(),8)
 def test_road_geometry(self):
  a=json.loads((ROOT/'road_audit_summary_v8.json').read_text());b=json.loads((ROOT/'road_attributes_summary_v9.json').read_text());self.assertEqual(a['ways'],22866);self.assertEqual(a['refs'],12);self.assertEqual(b['original_ways'],a['ways']);self.assertEqual(b['node_coordinate_conflicts'],0);self.assertEqual(b['missing_russian_network_way_ids'],0)
 def test_hourly_balance(self):
  p=pd.read_csv(ROOT/'road_opt_hourly_central_v10.csv');self.assertEqual(len(p),43824);self.assertFalse(p.isna().any().any());self.assertTrue((p.spill_GW>=-1e-7).all());net=p.wind_GW+p.solar_GW+p.nuclear_net_GW+p.discharge_GW-p.load_fixed_GW-p.electrolysis_GW-p.efuel_GW_LHV*self.a['efuel_electric_TWh_TWh']-p.charge_GW-p.spill_GW;self.assertLess(abs(net).max(),1e-6)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--reproduce',action='store_true');a=p.parse_args();res=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests));
 if not res.wasSuccessful():sys.exit(1)
 if a.reproduce:
  with tempfile.TemporaryDirectory() as t:
   subprocess.run([sys.executable,str(ROOT/'ru_model.py'),'--out',t,'--draws','128'],check=True,capture_output=True)
   for n in ['scenario_results.csv','sensitivity_draws.csv','transport_demand.csv','resource_caps.csv','food_heat_screen.csv','central_variables.csv','central_constraints.csv','nutrient_balance.csv','nutrient_by_feedstock.csv','capture_relaxation_v12.csv','dac_heat_sensitivity_v12.csv']:
    pd.testing.assert_frame_equal(pd.read_csv(ROOT/n),pd.read_csv(Path(t)/n),check_exact=False,rtol=1e-10,atol=1e-10);print('REPRODUCED',n)
 print('PASS: offline model checks; not field validation or Windows execution.')

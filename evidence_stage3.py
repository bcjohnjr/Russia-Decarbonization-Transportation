"""Normalize actual supplied EDGAR rows; audit local weather coverage; no national extrapolation."""
from pathlib import Path
import json, re, calendar, zipfile
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parent
MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
def build(out=ROOT):
 from ru_model import demand, fao
 out=Path(out)
 # Reproduce the normalization directly from the supplied compact ZIP, preserving the original row numbers and headers.
 with zipfile.ZipFile(ROOT/'RU_STAGE2_COMPACT_source.zip') as archive, archive.open('workbook_matches.jsonl') as source, (out/'edgar_rus_source_rows.jsonl').open('w',encoding='utf8') as dest:
  for line in source:
   x=json.loads(line);c=x['cells']; headers=x['first_12_rows']; h=next((r for r in headers if 'Country_code_A3' in r),None)
   if x['sheet']!='IPCC 2006' or not h or len(c)!=len(h) or c[h.index('Country_code_A3')]!='RUS':continue
   meta={r[0]:r[1] for r in headers if len(r)>1 and r[0] in ('Unit:','Compound:')}
   dest.write(json.dumps({'source':x['source'],'sheet':x['sheet'],'row':x['row'],'unit':meta.get('Unit:',''),'fields':dict(zip(h,c))},ensure_ascii=False)+'\n')
 a=json.loads((ROOT/'assumptions.json').read_text()); annual=[];monthly=[]
 for l in (out/'edgar_rus_source_rows.jsonl').open(encoding='utf8'):
  x=json.loads(l);r=x['fields'];assert r['Country_code_A3']=='RUS' and x['unit']=='Gg' and x['sheet']=='IPCC 2006'
  base=dict(source=x['source'],sheet=x['sheet'],source_row=x['row'],country='RUS',sector=r['ipcc_code_2006_for_standard_report'],sector_name=r['ipcc_code_2006_for_standard_report_name'],substance=r['Substance'],fossil_bio=r['fossil_bio'],unit='Gg')
  for k,v in r.items():
   if re.fullmatch(r'Y_\d{4}',k):annual.append(dict(**base,year=int(k[2:]),value_Gg=float(v) if v!='' else np.nan))
  if 'Year' in r:
   for i,m in enumerate(MONTHS,1):monthly.append(dict(**base,year=int(r['Year']),month=i,value_Gg=float(r[m]) if r[m]!='' else np.nan))
 A=pd.DataFrame(annual);M=pd.DataFrame(monthly);keys=['source','sector','substance','fossil_bio','year'];assert not A.duplicated(keys).any();assert not M.duplicated(keys+['month']).any(); A.to_csv(out/'edgar_annual_rus.csv',index=False);M.to_csv(out/'edgar_monthly_rus.csv',index=False)
 # Inventory comparison only: historical direct fossil CO2 and matched mode definitions, no bunkers, no grid/upstream, no 2050 scaling.
 # Reconcile the full historical inventory, independent of the headline scope (pipeline operations are excluded only from the headline comparison).
 d=demand({**a,'exclude_pipeline':False}); mp={'DOMESAIR':'1.A.3.a','ROAD':'1.A.3.b','RAIL':'1.A.3.c','DOMESNAV':'1.A.3.d','PIPELINE':'1.A.3.e','TRNONSPE':'1.A.3.e'};d=d[(d.sector=='TRANSPORTATION')&d.subsector.isin(mp)&(d.fuel!='ELECTRICITY')].copy();d['sector_code']=d.subsector.map(mp);d['direct_CO2_Mt']=d.baseline_LHV_TWh*d.fuel.map(a['fuel_kgCO2_GJ_LHV'])*3.6/1000
 q=A[(A.substance=='CO2')&(A.fossil_bio=='fossil')&(A.year==a['baseline_year'])&A.sector.isin(mp.values())].set_index('sector');v=d.groupby('sector_code').direct_CO2_Mt.sum();comp=pd.DataFrame({'EIA_fuel_direct_CO2_Mt':v,'EDGAR_direct_CO2_Mt':q.value_Gg/1000});comp['difference_Mt']=comp.EIA_fuel_direct_CO2_Mt-comp.EDGAR_direct_CO2_Mt;comp['relative_difference_pct']=100*comp.difference_Mt/comp.EDGAR_direct_CO2_Mt;comp.index.name='IPCC_2006_sector';comp.to_csv(out/'transport_inventory_reconciliation.csv')
 # EDGAR vs FAO, same year, physical methane before applying GWP. EDGAR fossil_bio label is retained as source metadata, not methane origin classification.
 b=[]
 for code,item in [('3.A.1','Enteric Fermentation'),('3.A.2','Manure Management')]:
  f,y,flag=fao('emissions_totals',item,'Emissions (CH4)','kt',2024,'FAO TIER 1'); q=A[(A.sector==code)&(A.substance=='CH4')&(A.year==y)];assert len(q) and q.value_Gg.notna().all(); b.append(dict(sector=code,item=item,year=y,FAO_CH4_Mt=f/1000,EDGAR_CH4_Mt=q.value_Gg.sum()/1000,FAO_flag=flag))
 pd.DataFrame(b).to_csv(out/'methane_inventory_comparison.csv',index=False)
 # Compare two distinct upload snapshots, successful manifests do not prove data availability here.
 status=pd.read_csv(ROOT/'latest_download_status.csv');cov=pd.read_csv(ROOT/'weather_coverage.csv');sites=pd.read_csv(ROOT/'sites.csv');w=status[status.path.str.startswith('raw/weather/') & status.status.eq('OK')].copy();w['frequency']=w.path.str.split('/').str[2];rows=[]
 for site in sites.id:
  for freq,expected in [('daily',420),('hourly',60)]:
   q=cov[(cov.site==site)&(cov.frequency==freq)]; good=q[(q.expected_rows==q.unique_rows)&q.duplicate_times.eq(0)]; n=w[(w.site==site)&(w.frequency==freq)];rows.append(dict(site=site,frequency=freq,expected_months=expected,uploaded_complete_months=good.month.nunique(),local_manifest_OK_files=len(n),local_manifest_rows=int(n.rows.sum()),status='local file manifest only; upload required' if len(n) and good.month.nunique()<expected else 'see uploaded coverage'))
 pd.DataFrame(rows).to_csv(out/'weather_snapshot_audit.csv',index=False)
 # Seasonal climate statistics from actual compact export; use sums only in correct units.
 w=pd.read_csv(ROOT/'weather_monthly.csv');w=w[(w.n_rows==w.n_valid)&w.duplicate_times.eq(0)];w['year']=w.month.str[:4].astype(int);w['month_num']=w.month.str[5:].astype(int);w['expected']=[calendar.monthrange(y,m)[1]*(24 if f=='hourly' else 1) for y,m,f in zip(w.year,w.month_num,w.frequency)];w=w[w.n_rows==w.expected];w.to_csv(out/'weather_monthly_verified.csv',index=False)
 # Compare exact daily degree-days with the monthly station proxy, without extrapolating the two sites nationwide.
 daily=pd.read_csv(ROOT/'era_daily_available.csv');daily['date']=pd.to_datetime(daily.time);daily['year']=daily.date.dt.year;daily['hdd18']=np.maximum(18-daily.temperature_2m_mean,0);daily['cold_day']=daily.temperature_2m_min<0
 dd=[]
 for (site,year),g in daily.groupby(['site','year']):
  if len(g)==(366 if calendar.isleap(year) else 365) and g.date.nunique()==len(g) and g[['temperature_2m_mean','temperature_2m_min']].notna().all().all():
   dd.append(dict(site=site,year=year,daily_HDD18_K_days=g.hdd18.sum(),days_min_below_0C=int(g.cold_day.sum()),mean_temperature_C=g.temperature_2m_mean.mean()))
 pd.DataFrame(dd).to_csv(out/'era_daily_degree_days.csv',index=False)
 # Floor-area effective conductance 3 W/m2/K; a transparent heat-loss screen, no solar/internal gains or storage.
 # 1 ha x 3 W/m2/K x 24 hours / 1e6 = 0.72 MWh/K-day.
 climates=pd.read_csv(ROOT/'regional_climate_screen.csv');climates['assumed_effective_W_m2K']=3.0;climates['gross_heating_MWh_ha_y']=climates.annual_HDD18_month_mean_proxy*.72;climates['status']='monthly station proxy; gross sensible heat screen; no solar, internal gains, ventilation model or site allocation';climates.to_csv(out/'greenhouse_climate_screen.csv',index=False)
 return comp,pd.DataFrame(b)
if __name__=='__main__':
 c,b=build();print(c.to_string());print(b.to_string(index=False))

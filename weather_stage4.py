"""Reproducible monthly weather resource intake; no unobserved values imputed."""
from pathlib import Path
import calendar,zipfile
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent

def intake(root=ROOT):
 with zipfile.ZipFile(root/'RU_WEATHER_UPDATE_source.zip') as z:
  w=pd.read_csv(z.open('weather_resource_monthly.csv')); audit=pd.read_csv(z.open('weather_file_audit.csv')); status=pd.read_csv(z.open('download_status.csv')); sites=pd.read_csv(z.open('sites.csv'))
 assert not w.duplicated(['site','frequency','year','month']).any()
 assert not audit.source.duplicated().any() and not status.path.duplicated().any()
 matched=audit.merge(status[['path','sha256','status']],left_on='source',right_on='path',how='left',suffixes=('_extract','_download'),validate='one_to_one')
 matched['hash_match']=(matched.sha256_extract==matched.sha256_download)&matched.status_extract.eq('OK')&matched.status_download.eq('OK')
 if not matched.hash_match.all():raise ValueError('Unmatched source hash or failed extraction')
 assert set(w.source)==set(audit.source)
 assert w.groupby('source').size().sort_index().equals(audit.set_index('source').months.sort_index())
 expected=np.array([calendar.monthrange(y,m)[1]*(24 if f=='hourly' else 1) for y,m,f in zip(w.year,w.month,w.frequency)])
 assert (w.expected_rows==expected).all() and (w.observed_rows==expected).all() and w.status.eq('complete').all()
 h=w[w.frequency.eq('hourly')].copy(); d=w[w.frequency.eq('daily')].copy()
 for col,v in [('wind_cf_screen','wind_valid'),('pv_horizontal_cf_screen','solar_valid'),('HDD18_K_days','temp_valid')]:
  assert (h[v]==h.expected_rows).all() and h[col].notna().all()
 assert h.wind_cf_screen.between(0,.9).all() and h.pv_horizontal_cf_screen.between(0,1).all()
 assert np.allclose(h.pv_horizontal_cf_screen,h.solar_horizontal_kWh_m2*.85/h.expected_rows)
 assert set(h.site)<=set(sites.id) and set(d.site)<=set(sites.id)
 annual=[]
 for (site,y),q in h.groupby(['site','year']):
  if set(q.month)!=set(range(1,13)):continue
  hrs=q.expected_rows.sum(); wt=q.expected_rows
  annual.append(dict(site=site,year=y,hours=hrs,wind_cf=np.average(q.wind_cf_screen,weights=wt),pv_cf=np.average(q.pv_horizontal_cf_screen,weights=wt),HDD18_K_days=q.HDD18_K_days.sum(),hours_below_0C=q.hours_below_0C.sum(),hours_below_minus20C=q.hours_below_minus20C.sum(),longest_low_wind_run_within_month_h=q.longest_low_wind_run_hours_in_month.max(),gross_greenhouse_MWh_ha=q.HDD18_K_days.sum()*.72))
 annual=pd.DataFrame(annual); full=annual.groupby('site').year.agg(lambda x:set(x)==set(range(2021,2026))); annual=annual[annual.site.isin(full[full].index)]
 site_rows=[]
 for site,q in annual.groupby('site'):
  site_rows.append(dict(site=site,years=len(q),hours=q.hours.sum(),wind_cf=np.average(q.wind_cf,weights=q.hours),pv_cf=np.average(q.pv_cf,weights=q.hours),HDD18_K_days=q.HDD18_K_days.mean(),hours_below_0C=q.hours_below_0C.mean(),hours_below_minus20C=q.hours_below_minus20C.mean(),longest_low_wind_run_within_month_h=q.longest_low_wind_run_within_month_h.max(),gross_greenhouse_MWh_ha_y=q.gross_greenhouse_MWh_ha.mean()))
 ss=pd.DataFrame(site_rows).merge(sites,left_on='site',right_on='id',validate='one_to_one').drop(columns='id'); n=max(1,len(ss)//4); wy=annual.groupby('year')[['wind_cf','pv_cf']].mean(); worst=int(wy.wind_cf.idxmin())
 cases=pd.DataFrame([dict(scenario='weather_sample_equal_capacity',wind_cf=ss.wind_cf.mean(),solar_cf=ss.pv_cf.mean(),basis='equal installed capacity per sampled site; not national weighting'),dict(scenario='weather_sample_top_quartile',wind_cf=ss.nlargest(n,'wind_cf').wind_cf.mean(),solar_cf=ss.nlargest(n,'pv_cf').pv_cf.mean(),basis=f'independent top {n} sites for each technology; no siting or land constraints'),dict(scenario='weather_sample_low_wind_year',wind_cf=wy.loc[worst,'wind_cf'],solar_cf=wy.loc[worst,'pv_cf'],basis=f'{worst} lowest sampled portfolio wind year; paired PV'),dict(scenario='weather_sample_equal_no_gas',wind_cf=ss.wind_cf.mean(),solar_cf=ss.pv_cf.mean(),basis='equal sampled portfolio; zero fossil gas')])
 # Coverage distinguishes partial daily histories and complete hourly years.
 cov=[]
 for s in sites.itertuples():
  for f,start,end in [('daily',1991,2025),('hourly',2021,2025)]:
   q=w[(w.site==s.id)&(w.frequency==f)&w.year.between(start,end)]; years=sorted(int(y) for y,g in q.groupby('year') if set(g.month)==set(range(1,13)))
   cov.append(dict(site=s.id,region=s.region,frequency=f,months=len(q),target_months=(end-start+1)*12,complete_years=len(years),years=';'.join(map(str,years)),complete_baseline=len(years)==end-start+1))
 daily=[]
 for (site,y),q in d.groupby(['site','year']):
  if set(q.month)==set(range(1,13)) and q.HDD18_K_days.notna().all():daily.append(dict(site=site,year=y,HDD18_K_days=q.HDD18_K_days.sum(),gross_greenhouse_MWh_ha=q.HDD18_K_days.sum()*.72))
 for name,frame in [('weather_resource_monthly',w),('weather_source_audit',matched),('weather_annual_hourly',annual),('weather_site_resources',ss),('weather_resource_cases',cases),('weather_update_coverage',pd.DataFrame(cov)),('weather_daily_annual',pd.DataFrame(daily))]:frame.to_csv(root/(name+'.csv'),index=False)
 print(cases.to_string(index=False));print('Hourly sites',len(ss),'annual rows',len(annual),'source files',len(matched))
 return cases
if __name__=='__main__':intake()

"""Geographic screens, no claimed local yields, farm or highway siting."""
from pathlib import Path
import pandas as pd, numpy as np, json
ROOT=Path(__file__).resolve().parent

def main():
 s=pd.read_csv(ROOT/'marine_sst_monthly.csv');reg=pd.read_csv(ROOT/'seaweed_sites.csv');a=json.loads((ROOT/'assumptions.json').read_text()); marine=[]
 for r in reg.itertuples():
  d=s[s.region==r.marine_box];m=d.groupby('month').sst_C.mean(); n=len(d);marine.append(dict(id=r.id,anchor=r.anchor,species=r.species,marine_box=r.marine_box,months=n,mean_SST_C=d.sst_C.mean(),coldest_climatological_month_C=m.min(),warmest_climatological_month_C=m.max(),offshore_candidate_ha=100000*r.offshore_fraction,nearshore_candidate_ha=10000*r.nearshore_fraction,offshore_dry_Mt_conditional=100000*r.offshore_fraction*a['seaweed_yield_dry_t_ha']/1e6,nearshore_dry_Mt_conditional=10000*r.nearshore_fraction*a['nearshore_yield_dry_t_ha']/1e6,evidence=r.evidence))
 pd.DataFrame(marine).to_csv(ROOT/'marine_species_screen.csv',index=False)
 m=pd.read_csv(ROOT/'noaa_station_metadata.csv');d=pd.read_csv(ROOT/'noaa_monthly.csv');m=m[m.id.isin(d.id.unique())].copy();sites=pd.read_csv(ROOT/'sites.csv');out=[]
 for r in sites.itertuples():
  phi=np.radians(r.latitude); ph=np.radians(m.latitude); dl=np.radians(m.longitude-r.longitude);dist=6371*2*np.arcsin(np.sqrt(np.clip(np.sin((ph-phi)/2)**2+np.cos(phi)*np.cos(ph)*np.sin(dl/2)**2,0,1)));idx=dist.idxmin();q=m.loc[idx];t=d[(d.id==q.id)&(d.element=='TAVG')].copy();t=t[t.n>=20];t['month_days']=pd.to_datetime(dict(year=t.year,month=t.month,day=1)).dt.days_in_month; t['hdd18_month_mean_proxy']=np.maximum(18-t['mean'],0)*t.month_days;annual=t.groupby('year').agg(months=('month','nunique'),hdd=('hdd18_month_mean_proxy','sum'));full=annual[annual.months==12]
  out.append(dict(site=r.id,anchor=r.name,station_id=q.id,station_name=q['name'],distance_km=dist.loc[idx],tavg_months=len(t),complete_years=len(full),january_mean_C=t[t.month==1]['mean'].mean(),annual_HDD18_month_mean_proxy=full.hdd.mean(),status='nearest station proxy; not site measurement; not applied to LP'))
 pd.DataFrame(out).to_csv(ROOT/'regional_climate_screen.csv',index=False)
if __name__=='__main__':main()

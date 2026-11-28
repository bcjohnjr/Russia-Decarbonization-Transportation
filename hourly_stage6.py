"""Synchronized resource and conditional residual-load screen; no network."""
from pathlib import Path
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent

def longest(mask):
    edges=np.diff(np.r_[False,mask,False].astype(int)); starts=np.flatnonzero(edges==1); ends=np.flatnonzero(edges==-1)
    return int(max(ends-starts,default=0))

def storage_screen(residual, capacity_GWh, power_GW=40., roundtrip=.85):
    """Surplus-only storage, backup after discharge, cyclic initial SOC; no backup charging."""
    eta=roundtrip**.5
    def cycle(soc):
        start=soc; back=np.zeros(len(residual)); spill=np.zeros(len(residual)); charged=discharged=0.
        for i,r in enumerate(residual):
            if r>0:
                discharge=min(r,power_GW,soc*eta); soc=max(0.,soc-discharge/eta); back[i]=r-discharge; discharged+=discharge
            else:
                charge=min(-r,power_GW,(capacity_GWh-soc)/eta);soc=min(capacity_GWh,soc+charge*eta);spill[i]=-r-charge;charged+=charge
        return soc,back,spill,charged,discharged
    soc=0.
    for _ in range(100):
        end,back,spill,c,d=cycle(soc)
        if abs(end-soc)<1e-7:break
        soc=end
    else: raise RuntimeError('No cyclic SOC convergence')
    assert np.isclose(c*eta-d/eta,end-soc,atol=1e-5)
    assert np.isclose(back.sum()-spill.sum(),residual.sum()+c-d,atol=1e-5)
    return dict(storage_TWh=capacity_GWh/1000,storage_power_GW=power_GW if capacity_GWh else 0.,roundtrip_efficiency=roundtrip,backup_peak_GW=back.max(),backup_TWh_y=back.sum()/5000,backup_hours=int((back>1e-8).sum()),spill_TWh_y=spill.sum()/5000,storage_losses_TWh_y=(c-d)/5000,cyclic_SOC_GWh=soc)

def main():
    with zipfile.ZipFile(ROOT/'RU_HOURLY_PROFILES_source.zip') as z:
        audit=pd.read_csv(z.open('hourly_profile_audit.csv')); status=pd.read_csv(z.open('download_status.csv')).set_index('path'); sites=pd.read_csv(z.open('sites.csv')); ids=sites.id.tolist()
        assert len(ids)==len(set(ids))==52 and len(audit)==260 and not audit.duplicated(['site','year']).any()
        assert (audit.status=='OK').all() and int(audit.hours.sum())==2278848
        prior_audit=pd.read_csv(ROOT/'weather_source_audit.csv').set_index('source')
        assert len(set(audit.source))==260
        assert all(prior_audit.loc[r.source,'sha256_extract']==r.sha256 and prior_audit.loc[r.source,'hash_match'] for r in audit.itertuples())
        for r in audit.itertuples():
            assert status.loc[r.source,'status']=='OK' and status.loc[r.source,'sha256']==r.sha256
        time=pd.date_range('2021-01-01','2026-01-01',freq='h',inclusive='left'); w=[]; p=[]; t=[]; annual=[]
        for site in ids:
            parts=[]
            for year in range(2021,2026):
                d=pd.read_csv(z.open(f'{site}_{year}.csv')); expected=time[time.year==year]; assert pd.DatetimeIndex(pd.to_datetime(d.time_utc)).equals(expected)
                vals=d[['wind100_ms','irradiance_W_m2','temperature_C']].to_numpy(); assert np.isfinite(vals).all() and (vals[:,:2]>=0).all()
                parts.append(vals)
            v,rad,temp=np.concatenate(parts).T
            wind=np.where((v>=3)&(v<25),np.minimum(1,(v**3-27)/(1728-27)),0)*.9; pv=rad*.85/1000
            assert (pv<=1).all(); w.append(wind);p.append(pv);t.append(temp)
            annual.append((site,wind.mean(),pv.mean(),len(temp)))
    w,p,t=map(np.array,(w,p,t)); a=pd.DataFrame(annual,columns=['site','wind_cf','pv_cf','hours']); prior=pd.read_csv(ROOT/'weather_site_resources.csv'); q=a.merge(prior,on='site'); assert len(q)==52
    np.testing.assert_allclose(q.wind_cf_x,q.wind_cf_y,atol=1e-10); np.testing.assert_allclose(q.pv_cf_x,q.pv_cf_y,atol=1e-10)
    a.to_csv(ROOT/'hourly_site_validation.csv',index=False)
    windtop=np.argsort(w.mean(1))[-13:]; pvtop=np.argsort(p.mean(1))[-13:]
    hdd=np.maximum(18-t,0).mean(0); rows=[]; prof=pd.DataFrame({'time_utc':time,'wind_equal_cf':w.mean(0),'pv_equal_cf':p.mean(0),'wind_top13_cf':w[windtop].mean(0),'pv_top13_cf':p[pvtop].mean(0),'mean_temperature_C':t.mean(0),'mean_HDD18_hour_K':hdd})
    for key in ['equal','top13']:
        ww=prof[f'wind_{key}_cf'].to_numpy(); pp=prof[f'pv_{key}_cf'].to_numpy()
        for yr in [0,*range(2021,2026)]:
            mask=np.ones(len(time),bool) if not yr else time.year==yr; ww1=ww[mask];pp1=pp[mask]; low=(ww1<.1)&(pp1<.05)
            rows.append(dict(portfolio=key,year=yr,hours=len(ww1),wind_cf=ww1.mean(),pv_cf=pp1.mean(),joint_low_hours=int(low.sum()),longest_joint_low_h=longest(low),wind_min_72h_cf=pd.Series(ww1).rolling(72).mean().min(),pv_min_72h_cf=pd.Series(pp1).rolling(72).mean().min()))
    pd.DataFrame(rows).to_csv(ROOT/'hourly_resource_screen.csv',index=False)
    import sys
    if '--resource-only' in sys.argv:
        print('PASS: resource-only prerequisite regenerated from 260 site-year profiles')
        return
    results=pd.read_csv(ROOT/'scenario_results.csv').set_index('scenario'); dispatch=[]; storage=[]
    for scenario,key in [('weather_sample_equal_capacity','equal'),('weather_sample_top_quartile','top13'),('weather_sample_equal_no_gas','equal')]:
        r=results.loc[scenario]; renewable=r.wind_GW*prof[f'wind_{key}_cf'].to_numpy()+r.solar_GW*prof[f'pv_{key}_cf'].to_numpy(); nuclear=r.nuclear_e_TWh/8.76; supply=renewable+nuclear; avg=supply.mean()
        for share in [0,.10]:
            # Equal annual energy by construction, 10% of load proportional to equal-site heating proxy.
            demand=avg*((1-share)+share*hdd/hdd.mean()); residual=demand-supply; residual[np.abs(residual)<1e-10]=0; deficit=np.maximum(residual,0); surplus=np.maximum(-residual,0); cum=np.r_[0,np.cumsum(residual)]
            assert abs(deficit.sum()-surplus.sum())<1e-5
            dispatch.append(dict(scenario=scenario,heating_shape_share=share,mean_load_GW=avg,nuclear_flat_GW=nuclear,peak_deficit_GW=deficit.max(),deficit_hours=int((deficit>1e-8).sum()),deficit_TWh_per_year=deficit.sum()/5000,longest_deficit_h=longest(deficit>1e-8),ideal_lossless_cyclic_storage_TWh=(cum.max()-cum.min())/1000,peak_surplus_GW=surplus.max(),max_72h_mean_deficit_GW=pd.Series(residual).rolling(72).mean().max()))
            prof[f'{scenario}_residual_{int(share*100)}pct_GW']=residual
            for capacity in [0,250,1000,5000]:
                storage.append(dict(scenario=scenario,heating_shape_share=share,**storage_screen(residual,capacity)))
    pd.DataFrame(storage).to_csv(ROOT/'hourly_storage_backup_screen.csv',index=False); pd.DataFrame(dispatch).to_csv(ROOT/'hourly_residual_screen.csv',index=False); prof.to_csv(ROOT/'hourly_portfolios.csv',index=False,float_format='%.8f')
    import sys
    if '--no-figures' not in sys.argv:
        fig,ax=plt.subplots(2,1,figsize=(10,7),layout='constrained'); days=prof.set_index('time_utc').resample('D').mean(); ax[0].plot(days.index,days.wind_equal_cf*100,lw=.6,label='Equal-site wind');ax[0].plot(days.index,days.wind_top13_cf*100,lw=.6,label='Top-13 wind');ax[0].set_ylabel('Daily mean capacity factor (%)');ax[0].legend();ax[0].set_title('A  |  Synchronized wind resource, 2021–2025',loc='left');
        k='weather_sample_top_quartile_residual_10pct_GW'; rr=prof[k]; ix=int(rr.idxmax()); lo=max(0,ix-168);hi=min(len(prof),ix+169); ax[1].plot(time[lo:hi],rr.iloc[lo:hi],lw=1);ax[1].axhline(0,color='black',lw=.8);ax[1].set_ylabel('Residual load (GW)');ax[1].set_title('B  |  Best-site mix, illustrative winter-shaped load',loc='left');ax[0].set_xlabel('Year');ax[1].set_xlabel('Date (UTC)');ax[1].tick_params(axis='x',labelrotation=25);fig.savefig(ROOT/'FigS4_Hourly_Resource.png',dpi=600);fig.savefig(ROOT/'FigS4_Hourly_Resource.tiff',dpi=600,pil_kwargs={'compression':'tiff_lzw'});plt.close(fig)
    print('PASS: 260 complete UTC site-years, 52 matched resource averages, 6 residual screens, 24 storage/backup screens')
if __name__=='__main__':main()

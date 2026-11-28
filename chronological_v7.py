"""Five-year chronology with daily constant industrial/storage controls and all-hour power constraints.
Fixed annual material pathways, copperplate and constant derated reactor operation."""
from pathlib import Path
import json, argparse
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.optimize import linprog
from ru_model import solve,crf,heat_ledger
ROOT=Path(__file__).resolve().parent

def optimize(a,p,pf='top13',flex=True,ng=False,margin=0,block=24,extra_direct_TWh=0.):
 n=len(p); assert n%block==0; m=n//block; t=np.arange(m); h=np.arange(n)//block; Y=8.76; r=a['discount_rate']
 w=p[f'wind_{pf}_cf'].to_numpy(); s=p[f'pv_{pf}_cf'].to_numpy(); hd=p.mean_HDD18_hour_K.to_numpy()
 b={**a,'wind_cf':w.mean(),'solar_cf':s.mean()}
 if ng:b['gas_max_Mt_CH4']=0
 base,x,*_=solve(b); assert base['feasible'] and x['alk']<1e-8
 e0=x['soec']*a['steam_electric_TWh_MtH2']/Y; f0=base['efuel_TWh']/Y; hr=a['steam_heat_TWh_MtH2']/a['steam_electric_TWh_MtH2']; hy=33.33/a['steam_electric_TWh_MtH2']; hf=a['efuel_H2_Mt_TWh']*33.33; fe=a['efuel_electric_TWh_TWh']; hfix=e0*hy-f0*hf
 load=(base['nuclear_e_TWh']+Y*(w.mean()*x['wind']+s.mean()*x['solar'])-x['curtail'])/Y-e0-fe*f0+base['electric_TWh']/Y*.1*(hd/hd.mean()-1)
 load=load+extra_direct_TWh/Y*(1+.1*(hd/hd.mean()-1))
 top=x['top']/Y; dry=x['dry']/Y; steam=x['steam']/Y-e0*hr
 if steam< -1e-7:raise ValueError('baseline requires nonreactor SOEC steam; not covered')
 steam=max(0,steam); eta=a['nuclear_efficiency']; cf=a['nuclear_cf']; be=np.sqrt(.85)
 cw=a['wind_capex_USD_kW']*(crf(r,25)+.025)/1000; cs=a['solar_capex_USD_kW']*(crf(r,25)+.015)/1000; cn=(a['nuclear_capex_USD_kWth']*crf(r,60)+a['nuclear_fixed_om_USD_kWth_y'])/1000+Y*cf*a['nuclear_fuel_USD_MWhth']/1000
 costs=np.array([cw,cs,cn,180*(crf(r,15)+.025)/1000,120*(crf(r,15)+.01)/1000,700*(crf(r,20)+.025)/1000,400*(crf(r,25)+.025)/1000,20*(crf(r,25)+.015)/1000,8*(crf(r,25)+.01)/1000,30*(crf(r,25)+.01)/1000]); names='wind_GW solar_GW nuclear_GWth battery_power_GW battery_energy_GWh soec_power_GW efuel_power_GW_LHV H2_storage_GWh_LHV liquid_storage_GWh_LHV heat_storage_GWhth'.split()
 W,S,N,BP,BE,EP,FP,HS,FS,TS=range(10); C,D,E,F,Q,BS,HX,FX,TX=[10+j*m+t for j in range(9)]; size=10+9*m; obj=np.zeros(size);obj[:10]=costs;obj[C]=obj[D]=1e-9
 if a['nuclear_cap_GWth'] <= 29.299/a['nuclear_efficiency']+1e-6: obj[C]=obj[D]=1e-6
 ub=[];eq=[]
 def add(dest,terms,rhs):
  rhs=np.atleast_1d(np.asarray(rhs,float)); count=len(rhs); dest.append(([(np.broadcast_to(j,(count,)),np.broadcast_to(v,(count,))) for j,v in terms],rhs))
 add(ub,[(W,-w),(S,-s),(N,-eta*cf*(1-margin)),(C[h],1),(D[h],-1),(E[h],1),(F[h],fe),(Q[h],.30)],-load-eta*top-.30*steam-.15*dry)
 for arr,cap in [(C,BP),(D,BP),(BS,BE),(E,EP),(F,FP),(HX,HS),(FX,FS),(TX,TS)]:add(ub,[(arr,1),(cap,-1)],np.zeros(m))
 add(ub,[(Q,1),(N,-cf*a['heat_steam_fraction'])],np.full(m,-steam));add(ub,[(Q,1),(N,-cf)],np.full(m,-steam-top-dry));add(ub,[(N,-cf*a['heat_top_fraction'])],-top);add(ub,[(N,-cf*a['heat_dry_fraction'])],-dry)
 def prev(v):return np.roll(v,1)
 add(eq,[(BS,1),(prev(BS),-1),(C,-block*be),(D,block/be)],np.zeros(m));add(eq,[(HX,1),(prev(HX),-1),(E,-block*hy),(F,block*hf)],np.full(m,-block*hfix));add(eq,[(FX,1),(prev(FX),-1),(F,-block)],np.full(m,-block*f0));add(eq,[(TX,1),(prev(TX),-(1-.001*block/6)),(Q,-block),(E,block*hr)],np.zeros(m))
 # solar share limit uses minimum average steam withdrawal; check actual below
 add(ub,[(S,s.mean()),(W,-2/3*w.mean()),(N,-2/3*eta*cf)],-2/3*(eta*top+.30*(steam+e0*hr)+.15*dry))
 def matrix(rows):
  rr=[];cc=[];vv=[];rhs=[];o=0
  for terms,bv in rows:
   nr=len(bv); ix=np.arange(o,o+nr);o+=nr;rhs.extend(bv)
   for j,v in terms:rr.append(ix);cc.append(j);vv.append(v)
  return coo_matrix((np.concatenate(vv),(np.concatenate(rr),np.concatenate(cc))),shape=(o,size)).tocsr(),np.asarray(rhs)
 U,u=matrix(ub);A,v=matrix(eq); bounds=[(0,a['wind_cap_GW']),(0,a['solar_cap_GW']),(0,a['nuclear_cap_GWth']),(0,200),(0,5000),(e0,e0*3 if flex else e0),(f0,f0*2 if flex else f0),(0,10000 if flex else 0),(0,20000 if flex else 0),(0,5000 if flex else 0)]+[(0,None)]*(size-10)
 if not flex:
  for j in E:bounds[j]=(e0,e0)
  for j in F:bounds[j]=(f0,f0)
 sol=linprog(obj,A_ub=U,b_ub=u,A_eq=A,b_eq=v,bounds=bounds,method='highs-ipm',options={'time_limit':90})
 if not sol.success:raise RuntimeError(sol.message)
 z=sol.x; er=float(np.abs(A@z-v).max()); assert er<1e-4 and max(U@z-u)<1e-4
 q=z[Q]; e=z[E]; f=z[F]; c=z[C]; d=z[D]; nn=eta*cf*(1-margin)*z[N]-eta*top-.30*(steam+q)-.15*dry; spill=w*z[W]+s*z[S]+nn[h]+d[h]-load-c[h]-e[h]-fe*f[h];assert spill.min()>-1e-4
 assert s.mean()*z[S]<=2/3*(w.mean()*z[W]+eta*cf*z[N]-eta*top-.30*(steam+q.mean())-.15*dry)+1e-5
 newcost=base['project_cost_BUSD']-(x['wind']*cw+x['solar']*cs+x['nuclear']*cn)+costs@z[:10]-costs[EP]*e0-costs[FP]*f0+extra_direct_TWh*a['charging_grid_USD_MWh']/1000
 oldem=Y*(x['wind']*w.mean()*a['wind_kgCO2e_MWh']+x['solar']*s.mean()*a['solar_kgCO2e_MWh']+x['nuclear']*cf*eta*a['nuclear_kgCO2e_MWh_e_equiv'])/1000; newem=Y*(z[W]*w.mean()*a['wind_kgCO2e_MWh']+z[S]*s.mean()*a['solar_kgCO2e_MWh']+z[N]*cf*eta*a['nuclear_kgCO2e_MWh_e_equiv'])/1000
 thermal=Y*cf*z[N]; process_top=Y*top; process_steam=Y*(steam+q.mean()); process_dry=Y*dry
 physical_e=Y*(eta*cf*z[N]-eta*top-.30*(steam+q.mean())-.15*dry)
 low,dryleft,rejected=heat_ledger(thermal,physical_e,process_top,process_steam,process_dry,thermal*a['heat_dry_fraction'],a['heat_low_recovery'])
 result=dict(zip(names,z[:10]));result.update(portfolio=pf,flex=flex,gas_free=ng,firm_margin=margin,block_h=block,hours=n,reference_cost_BUSD=base['reference_cost_BUSD'],annual_base_cost_BUSD=base['project_cost_BUSD'],chronological_cost_BUSD=newcost,partial_emissions_Mt=base['partial_emissions_Mt']-oldem+newem,curtailment_TWh_y=spill.mean()*Y,battery_losses_TWh_y=(c.mean()-d.mean())*Y,max_hourly_shortfall_GW=max(0,-spill.min()),max_eq_residual=er,mean_electrolysis_GW=e.mean(),mean_efuel_GW_LHV=f.mean(),mean_reactor_steam_GW=q.mean()+steam,low_heat_TWh=low,drying_heat_TWh=dryleft,baseline_soec_GW=e0,baseline_efuel_GW=f0)
 profile=pd.DataFrame(dict(time_utc=p.time_utc,load_fixed_GW=load,wind_GW=w*z[W],solar_GW=s*z[S],nuclear_net_GW=nn[h],electrolysis_GW=e[h],efuel_GW_LHV=f[h],charge_GW=c[h],discharge_GW=d[h],spill_GW=spill,battery_GWh_end_block=z[BS][h],hydrogen_GWh_end_block=z[HX][h],fuel_GWh_end_block=z[FX][h],heat_GWh_end_block=z[TX][h]))
 if 'co2_pools' in a:
  result.update({k:v for k,v in base.items() if k.startswith(('co2_','matched_grid_','matched_other_','fossil_carbon_','upstream_methane_')) or k in ('efuel_CO2_capture_Mt','efuel_TWh','gas_Mt_CH4','pyrolysis_H2_Mt','SOEC_H2_Mt','solid_carbon_Mt','crop_Mt','wood_Mt','liquid_TWh','electric_TWh','reference_emissions_Mt')})
 if extra_direct_TWh or a.get('return_load_dual',False):
  result['extra_direct_TWh']=extra_direct_TWh
  result['marginal_extra_direct_BUSD_TWh']=float(-np.dot(sol.ineqlin.marginals[:n],(1+.1*(hd/hd.mean()-1))/Y)+a['charging_grid_USD_MWh']/1000)
 return result,profile


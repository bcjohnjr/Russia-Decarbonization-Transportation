"""Elemental annual mass accounting. Mt elements/y and Mt stable C/y, dry biomass basis.
All partition and acceptance coefficients are explicit research assumptions, not measured Russian recoveries.
"""
import pandas as pd

def fractions(a,route,typ):
 return a['nutrient_routes'][route] if typ in ('crop','wood') else {}

def stable_streams(a,route,typ):
 if route!='htl' or typ!='crop': return {}
 return a['htl_stable_C_streams_t_per_t']

def ledger(a,x,R,scenario):
 records=[]
 for row in R.itertuples():
  if row.type not in ('crop','wood'):continue
  for route in ('htl','ft'):
   m=x.get(f'{route}:{row.pool}',0)
   if m<=1e-10:continue
   for i,element in enumerate('NPK'):
    removed=m*a[row.type+'_npk_t_per_t'][i]; streams={s:removed*v[i] for s,v in fractions(a,route,row.type).items()}
    records.append(dict(scenario=scenario,pool=row.pool,route=route,element=element,removed_Mt=removed,**streams,unrecovered_Mt=removed-sum(streams.values())))
    if row.pool=='new hemp' and a.get('hemp_active_v17'):
     seed_removed=m*a['hemp_active_v17']['seed_per_stalk']*a['hemp_active_v17']['seed_npk_t_t'][i]
     records.append(dict(scenario=scenario,pool='hemp food seed',route='food coproduct',element=element,removed_Mt=seed_removed,unrecovered_Mt=seed_removed))
   removed=m*a[row.type+'_stable_C_t_t'];streams={s:m*v for s,v in stable_streams(a,route,row.type).items()}
   records.append(dict(scenario=scenario,pool=row.pool,route=route,element='stable_C',removed_Mt=removed,**streams,unrecovered_Mt=removed-sum(streams.values())))
 cols=['scenario','pool','route','element','removed_Mt','aqueous_digestate','hydrochar','upgraded_biochar','ft_ash','unrecovered_Mt'];detail=pd.DataFrame(records).reindex(columns=cols).fillna(0)
 out=[]
 for n in ['N','P','K','stable_C']:
  d=detail[detail.element==n]; totals={k:float(d[k].sum()) for k in cols[4:]}; pyro=x.get('pyro_soil_C',0) if n=='stable_C' else 0; ext=x['stable_C'] if n=='stable_C' else x['fertilizer_'+n]; supplied=sum(totals[k] for k in cols[5:9])+pyro*a['pyro_soil_stable_fraction']+ext
  out.append(dict(scenario=scenario,element=n,**totals,pyrolysis_carbon_applied_Mt=pyro,pyrolysis_stable_C_Mt=pyro*a['pyro_soil_stable_fraction'],external_replacement_Mt=ext,total_return_Mt=supplied,balance_Mt=supplied-totals['removed_Mt']))
 return pd.DataFrame(out),detail

"""Annual screening LP. Units: TWh/y, Mt/y, GW, billion USD/y, MtCO2e/y.
No claim of observed future resource availability, hourly dispatch or optimized siting."""
from pathlib import Path
import argparse, csv, json, math, copy
from functools import lru_cache
import pandas as pd
import numpy as np
from scipy.optimize import linprog
from forest_fire import screen as fire_screen
from nutrient import fractions, stable_streams, ledger
ROOT=Path(__file__).resolve().parent
B2T=0.2930710701722222 # trillion Btu -> TWh
GWP_BIO=27.2; GWP_FOSSIL=29.8

@lru_cache(maxsize=None)
def read(n): return pd.read_csv(ROOT/n)
def crf(r,n): return r/(1-(1+r)**-n)
def heat_ledger(q,e,top,steam,dry,dry_cap,recovery):
 # Reserve the unused drying tier as an optional future extraction; no simultaneous credit.
 rejected=q-e-top-steam-dry
 assert rejected>=-1e-6,(q,e,top,steam,dry)
 dryleft=max(0,min(dry_cap-dry,rejected/.85))
 # Additional drying withdrawal costs 0.15 MWh electricity/MWh heat; net rejection drops by 0.85.
 low=max(0,(rejected-.85*dryleft)*recovery)
 return low,dryleft,max(0,rejected)

def fao(n,item,element,unit,year=None,source=None):
 d=read('fao_'+n+'.csv'); q=d[(d.Item==item)&(d.Element==element)&(d.Unit==unit)]
 if source is not None: q=q[q.Source==source]
 if year is None: year=q.Year.max()
 q=q[q.Year==year]; assert len(q)==1,(n,item,element,unit,year,len(q)); return float(q.Value.iloc[0]),int(year),str(q.Flag.iloc[0])

def demand(a,include_avbunk=False):
 d=read('eia_enduse.csv'); d=d[(d.year==a['baseline_year'])&(d['Direct or Tranformed']=='Direct')].copy()
 rows=[]
 for r in d.itertuples(index=False,name=None):
  reg,geo,root,fuel,direct,sector,sub,year,trills=r
  if fuel not in a['hhv_to_lhv']: continue
  if sector=='TRANSPORTATION':
   if sub=='AVBUNK' and not include_avbunk: continue
   if a.get('exclude_pipeline',False) and sub=='PIPELINE': continue
   if sub=='MARBUNK' and not a.get('include_marbunk',True): continue # international marine bunkers outside the national-inventory headline
   share=1
  elif sector=='INDUSTRIAL' and root=='Petroleum' and sub in a['offroad_petroleum_share']: share=a['offroad_petroleum_share'][sub]
  else: continue
  if not np.isfinite(trills): raise ValueError('missing EIA data')
  scale=a.get('domestic_fuel_scale',{}).get(sub,1.0) if sector=='TRANSPORTATION' and fuel!='ELECTRICITY' else 1.0
  x=trills*B2T*a['hhv_to_lhv'][fuel]*share*a['demand_growth']*scale; e=h=l=j=wire=nh3=0
  if a.get('pipeline_unchanged',False) and sub=='PIPELINE': pass
  elif fuel=='ELECTRICITY': e=0 if a.get('matched_existing_grid',False) else x
  elif sub in ['DOMESAIR','AVBUNK']: j=x; l=x
  elif sub=='PIPELINE': e=x*a['pipeline_gas_electric_ratio']
  else:
   if sub=='ROAD':
    mix=a['road_gasoline_mix'] if fuel=='MOTOR_GASOLINE' else a['road_distillate_mix'] if fuel=='DISTILLATE' else a['other_road_mix']
   elif sub=='RAIL': mix=a['rail_mix']
   elif sub in ['DOMESNAV','MARBUNK']: mix=a['marine_mix']
   elif sector=='INDUSTRIAL': mix=a['offroad_mix']
   else: mix=a['other_mix']
   assert abs(sum(mix)-1)<1e-8
   cat=a['catenary_fraction_of_road_distillate'] if sub=='ROAD' and fuel=='DISTILLATE' else 0
   assert cat<=mix[0]
   e=x*((mix[0]-cat)*a['battery_ratio']*a['cold_multiplier']+cat*a['catenary_ratio']*a['cold_multiplier']); wire=x*cat*a['catenary_ratio']*a['cold_multiplier']*a['catenary_wire_fraction']; h=x*mix[1]*a['hydrogen_ratio']/33.33; l=x*mix[2]
  # Conditional ammonia conversion for domestic navigation; split H2 service, not added service.
  if sub=='DOMESNAV' and fuel!='ELECTRICITY' and a.get('marine_ammonia_fraction',0):
   z=a['marine_ammonia_fraction']; c=a['mode_cost_screen_v14']; assert 0<=z<=1
   service=x*a['marine_mix'][1]*z; nh3=service*c['ammonia_fuel_ratio']/c['ammonia_LHV_MWh_t']; h-=service*a['hydrogen_ratio']/33.33; h+=nh3*c['ammonia_H2_t_t']; e+=nh3*c['ammonia_electric_MWh_t']
  base_cost=x*a['fuel_price_USD_MWh_LHV'][fuel]/1000
  base_em=x*(a['grid_existing_kgCO2e_MWh'] if fuel=='ELECTRICITY' else 3.6*a['fuel_kgCO2_GJ_LHV'][fuel]+a['petroleum_upstream_kgCO2e_MWh'])/1000
  if fuel=='NATURAL_GAS' and a.get('consistent_gas_emissions',False):
   leak=a['upstream_methane_leak']; base_em=x*(3.6*a['fuel_kgCO2_GJ_LHV'][fuel]+a['gas_other_kgCO2e_MWh']+1000/13.89*leak/(1-leak)*GWP_FOSSIL)/1000
  rows.append(dict(sector=sector,subsector=sub,fuel=fuel,year=year,trillion_Btu=trills,share=share,inventory_scale=scale,baseline_LHV_TWh=x/a['demand_growth'],target_reference_TWh=x,electric_TWh=e,hydrogen_Mt=h,liquid_TWh=l,jet_TWh=j,catenary_wire_TWh=wire,ammonia_Mt=nh3,reference_cost_BUSD=base_cost,reference_emissions_Mt=base_em))
 return pd.DataFrame(rows)

def resources(a):
 rows=[]
 for item,(ratio,dm,rem,add) in a['crop_residue'].items():
  v,y,f=fao('crops_livestock',item,'Production','t',2024); rows.append(dict(pool=item,type='crop',observed=v,observed_unit='t harvested crop',year=y,flag=f,cap_Mt=v/1e6*ratio*dm*rem*add,cost_USD_t=a['crop_delivered_USD_t']))
 v,y,f=fao('forestry','Wood chips, particles and residues','Production','m3',2024); rows.append(dict(pool='mill residues',type='wood',observed=v,observed_unit='m3',year=y,flag=f,cap_Mt=v/1e6*a['wood_density_dry_t_m3']*a['wood_additional_fraction'],cost_USD_t=a['forest_mill_USD_t']))
 v,y,f=fao('forestry','Industrial roundwood','Production','m3',2024); rows.append(dict(pool='logging residues',type='wood',observed=v,observed_unit='m3',year=y,flag=f,cap_Mt=v/1e6*a['wood_density_dry_t_m3']*a['logging_residue_to_industrial_roundwood']*a['logging_ecological_fraction']*a['logging_additional_fraction'],cost_USD_t=a['forest_logging_USD_t']))
 for name,typ,cap,cost in [('wildfire treatment biomass','wood',a['thinning_treated_Mha_y']*a['thinning_recovered_dry_t_ha'],a['thinning_cost_USD_t']),('extra timber','wood',a['forest_extra_harvest_Mt_dry'],120),('energy plantations','wood',a['forest_plantation_Mt_dry'],100),('offshore seaweed','seaweed',a['seaweed_farm_ha']*a['seaweed_yield_dry_t_ha']/1e6,a['seaweed_delivered_USD_t']),('new hemp','crop',a['hemp_new_ha']*a['hemp_stalk_dry_t_ha']/1e6,a.get('hemp_delivered_USD_t',100))]: rows.append(dict(pool=name,type=typ,observed=np.nan,observed_unit='scenario only',year=np.nan,flag='scenario',cap_Mt=cap,cost_USD_t=cost))
 return pd.DataFrame(rows)

class LP:
 def __init__(self): self.names=[];self.cost=[];self.bounds=[];self.ineq=[];self.eq=[]
 def var(self,k,c=0,cap=None): self.names.append(k);self.cost.append(c);self.bounds.append((0,cap));return k
 def le(self,c,b,name): self.ineq.append((c,b,name))
 def equal(self,c,b,name): self.eq.append((c,b,name))
 def solve(self):
  def arrays(rows): return np.array([[c.get(n,0) for n in self.names] for c,b,k in rows]),np.array([b for c,b,k in rows])
  A,b=arrays(self.ineq); E,f=arrays(self.eq); s=linprog(self.cost,A_ub=A,b_ub=b,A_eq=E,b_eq=f,bounds=self.bounds,method='highs'); assert s.success,s.message
  assert np.max(A@s.x-b)<1e-5 and np.max(np.abs(E@s.x-f))<1e-5
  return dict(zip(self.names,s.x)),float(s.fun),pd.DataFrame([(k,rhs,float(rhs-v)) for (_,rhs,k),v in zip(self.ineq,A@s.x)],columns=['constraint','rhs','slack'])

def solve(a,name='central',include_avbunk=False):
 d=demand(a,include_avbunk); R=resources(a); totals=d.select_dtypes('number').sum(); e,h,l,j=[totals[k] for k in ['electric_TWh','hydrogen_Mt','liquid_TWh','jet_TWh']]; P=LP(); r=a['discount_rate'];
 for typ,life,om in [('wind',25,.025),('solar',25,.015)]: P.var(typ,a[typ+'_capex_USD_kW']*(crf(r,life)+om)/1000,a[typ+'_cap_GW'])
 Q=8.76*a['nuclear_cf']; W=8.76*a['wind_cf']; S=8.76*a['solar_cf']; eta=a['nuclear_efficiency']; P.var('nuclear',(a['nuclear_capex_USD_kWth']*crf(r,60)+a['nuclear_fixed_om_USD_kWth_y'])/1000+Q*a['nuclear_fuel_USD_MWhth']/1000,a['nuclear_cap_GWth']); P.var('top');P.var('steam');P.var('dry');P.var('electric_top');P.var('electric_steam');P.var('electric_dry')
 P.var('pyro',a['pyrolysis_nonenergy_USD_kgH2']+a['pyrolysis_CH4_t_per_tH2']*13.89*a['gas_price_USD_MWh_LHV']/1000,None); P.var('htl_biomethane',13.89*(a['htl_CH4_recovery_USD_MWh']-a['gas_price_USD_MWh_LHV'])/1000,None if a['htl_methane_recovery_enabled'] else 0); P.var('soec',a['steam_nonenergy_USD_kgH2']); P.var('alk',a['alkaline_nonenergy_USD_kgH2']); P.var('efuel_jet',a['efuel_cost_USD_MWh']/1000);P.var('efuel_other',a['efuel_cost_USD_MWh']/1000);P.var('import_jet',a['import_USD_MWh']/1000);P.var('import_other',a['import_USD_MWh']/1000);P.var('uco',a['uco_cost_USD_t']/1000,a['uco_Mt']); P.var('curtail');P.var('short_jet',10);P.var('short_other',10);P.var('short_e',10);P.var('short_h',300)
 E={'wind':W,'solar':S,'nuclear':Q*eta,'top':-eta,'steam':-.30,'dry':-.15,'electric_top':-1/.95,'electric_steam':-1/.95,'electric_dry':-1/.95,'pyro':-max(0,a['pyrolysis_heat_TWh_MtH2']-a['pyrolysis_top_TWh_MtH2'])/.95,'soec':-a['steam_electric_TWh_MtH2'],'alk':-a['alkaline_electric_TWh_MtH2'],'efuel_jet':-a['efuel_electric_TWh_TWh'],'efuel_other':-a['efuel_electric_TWh_TWh'],'uco':-.3,'curtail':-1,'short_e':1}
 H={'pyro':1,'soec':1,'alk':1,'efuel_jet':-a['efuel_H2_Mt_TWh'],'efuel_other':-a['efuel_H2_Mt_TWh'],'uco':-a['uco_H2_Mt_Mt'],'short_h':1}; J={'efuel_jet':1,'import_jet':1,'uco':a['uco_liquid_TWh_Mt']*a['uco_jet_fraction'],'short_jet':1}; L={'efuel_other':1,'import_other':1,'uco':a['uco_liquid_TWh_Mt']*(1-a['uco_jet_fraction']),'short_other':1}; T={'top':1,'electric_top':1,'pyro':-a['pyrolysis_top_TWh_MtH2']}; V={'steam':1,'electric_steam':1,'soec':-a['steam_heat_TWh_MtH2']}; D={'dry':1,'electric_dry':1}; nutrient=[{}, {}, {}]; carbon={}; bio_names=[]
 for row in R.itertuples():
  pool=[]
  for route in ['htl','ft']:
   if row.type=='wood' and route=='htl': continue
   harvester_cost=(a['grid_harvester_capex_USD']*(crf(r,a['grid_harvester_life_y'])+a['grid_harvester_om_fraction'])/a['grid_harvester_dry_t_unit_year']) if row.type=='seaweed' and not a.get('grid_harvester_cost_in_delivered_feedstock',False) else 0
   k=P.var(f'{route}:{row.pool}',(row.cost_USD_t+a[route+'_nonenergy_USD_t']+harvester_cost)/1000); pool.append(k); bio_names.append((k,row.type,row.pool)); E[k]=-a[route+'_electric_TWh_Mt']-(a['grid_harvester_electric_MWh_t'] if row.type=='seaweed' else 0); H[k]=-a[route+'_H2_Mt_Mt']; V[k]=-a[route+'_steam_TWh_Mt']; D[k]=-a.get(route+'_drying_TWh_Mt',0); J[k]=a[route+'_liquid_TWh_Mt']*a[route+'_jet_fraction']; L[k]=a[route+'_liquid_TWh_Mt']*(1-a[route+'_jet_fraction']);
   if row.pool=='new hemp' and a.get('hemp_active_v17'):
    E[k]-=a['hemp_active_v17']['seed_per_stalk']*a['hemp_active_v17']['seed_processing_MWh_t']
   if row.type in ['crop','wood']:
    for i in range(3): nutrient[i][k]=a[row.type+'_npk_t_per_t'][i]*(1-sum(v[i] for v in fractions(a,route,row.type).values()))
    carbon[k]=a[row.type+'_stable_C_t_t']-sum(stable_streams(a,route,row.type).values())
    if row.pool=='new hemp' and a.get('hemp_active_v17'):
     for i in range(3):nutrient[i][k]+=a['hemp_active_v17']['seed_per_stalk']*a['hemp_active_v17']['seed_npk_t_t'][i]
  P.le(dict.fromkeys(pool,1),row.cap_Mt,'cap:'+row.pool)
 if a.get('minimum_hemp_Mt',0)>0:
  P.le({k:-1 for k,typ,pool in bio_names if pool=='new hemp'},-a['minimum_hemp_Mt'],'conditional minimum hemp deployment')
 if a.get('minimum_fuel_seaweed_Mt',0)>0:
  P.le({k:-1 for k,typ,pool in bio_names if typ=='seaweed'},-a['minimum_fuel_seaweed_Mt'],'conditional minimum seaweed deployment')
 # separate potential food and nearshore accounts; no food or nutrient sale revenue
 for i,n in enumerate('NPK'):
  k=P.var('fertilizer_'+n,a['fertilizer_USD_t_element'][i]/1000); nutrient[i][k]=-1;P.le(nutrient[i],0,'nutrient:'+n)
 P.var('stable_C',a['stable_C_USD_t']/1000,a['external_stable_C_cap_Mt']);carbon['stable_C']=-1;P.var('pyro_soil_C',a['pyro_soil_USD_t_C']/1000,a['pyro_soil_cap_Mt_C']);carbon['pyro_soil_C']=-a['pyro_soil_stable_fraction'];P.le({'pyro_soil_C':1,'pyro':-a['pyrolysis_CH4_t_per_tH2']*.75},0,'pyrolysis carbon availability');P.le(carbon,0,'stable soil C')
 # Optional qualified fossil-carbon markets: accepted carbon mass, finite caps, processing power and net revenue.
 fate=a.get('carbon_fate_active',{}); fatevars={}
 if fate:
  for market,spec in fate.get('markets',{}).items():
   k=P.var('carbon:'+market,(spec['processing_USD_t']-spec['sale_USD_t'])/1000,spec['cap_Mt_C']);fatevars[market]=k;E[k]=-spec['electric_MWh_t']
  (P.equal if fate.get('require_qualified_outlet',False) else P.le)({'pyro_soil_C':1,**{k:1 for k in fatevars.values()},'pyro':-a['pyrolysis_CH4_t_per_tH2']*.75,'htl_biomethane':.75},0,'qualified fossil carbon allocation')
 netCH4=1-a['htl_CH4_leak_fraction']-a['htl_CH4_own_use_fraction'];assert 0<netCH4<=1
 P.le({'pyro':a['pyrolysis_CH4_t_per_tH2'],'htl_biomethane':-1},a['gas_max_Mt_CH4'],'fossil methane supply');P.le({'htl_biomethane':1,'pyro':-a['pyrolysis_CH4_t_per_tH2']},0,'biomethane used only in pyrolysis');P.le({'htl_biomethane':1,**{k:-a['htl_aqueous_CH4_t_per_t_dry_crop']*netCH4 for k,typ,pool in bio_names if typ=='crop' and k.startswith('htl:')}},0,'HTL aqueous methane recovery')
 for k,f in [('top','heat_top_fraction'),('steam','heat_steam_fraction'),('dry','heat_dry_fraction')]: P.le({k:1,'nuclear':-Q*a[f]},0,'heat tier:'+k)
 P.le({'top':1,'steam':1,'dry':1,'nuclear':-Q},0,'total thermal withdrawals');P.le({'solar':S,'wind':-W*2/3,'nuclear':-Q*eta*2/3,'top':eta*2/3,'steam':.30*2/3,'dry':.15*2/3},0,'solar <=40% gross electricity')
 P.le({'nuclear':-Q*eta,'top':eta,'steam':.30,'dry':.15},-.15*e,'firm annual energy proxy'); P.le({'efuel_jet':1,'efuel_other':1},a['efuel_cap_TWh'],'e-fuel capacity');P.le({'import_jet':1,'import_other':1},a['import_cap_TWh'],'import cap')
 # Finite delivered CO2 pools: all-in external procurement price and non-cycle lifecycle emissions.
 pools=a['co2_pools']
 assert set(pools)=={'biogenic','DAC'} and all(v['cap_Mt']>=0 and v['USD_t']>0 for v in pools.values())
 if pools is not None:
  co2eq={'efuel_jet':-a['efuel_CO2_Mt_TWh'],'efuel_other':-a['efuel_CO2_Mt_TWh']}
  for pool,spec in pools.items():
   k=P.var('co2:'+pool,spec['USD_t']/1000,spec['cap_Mt']);co2eq[k]=1
   # Capture energy is supplied inside the modeled system: electricity from the electricity balance, ~100 C sorbent-regeneration heat from the drying-heat tier (reactor or electric).
   E[k]=-spec.get('electric_MWh_t',0);D[k]=-spec.get('heat_MWh_t',0)
   if pool=='DAC' and a.get('dac_heat_pump_COP'):
    cop=a['dac_heat_pump_COP']; heat=spec['heat_MWh_t']; assert cop>1
    E[k]-=heat/cop;D[k]=0
    P.le({k:heat*(1-1/cop),'nuclear':-Q*(1-eta)*a['heat_low_recovery'],'top':(1-eta)*a['heat_low_recovery'],'steam':.70*a['heat_low_recovery'],'dry':.85*a['heat_low_recovery']},0,'DAC heat pump recovered heat')
  P.equal(co2eq,0,'captured CO2 mass balance')
 # fixed coproduct ratio; allow uncredited surplus of one cut, not double counting
 P.var('surplus_jet');P.var('surplus_other');J['surplus_jet']=-1; L['surplus_other']=-1
 for c,b,n in [(E,e,'electricity'),(H,h,'hydrogen'),(J,j,'jet'),(L,l-j,'other liquids'),(T,0,'top heat'),(V,0,'steam heat'),(D,0,'dry heat')]: P.equal(c,b,n)
 x,obj,slack=P.solve(); short=x['short_e']+x['short_jet']+x['short_other']+x['short_h']*33.33; fixed=a['assumed_catenary_km']*a['catenary_capex_USD_km']*(crf(r,a['catenary_life_y'])+a['catenary_om_fraction'])/1e9+e*a['charging_grid_USD_MWh']/1000+h*a['hydrogen_delivery_USD_kg']; project=obj+fixed+totals.ammonia_Mt*a.get('mode_cost_screen_v14',{}).get('ammonia_nonenergy_USD_t',0)/1000 if short<1e-6 else None
 biomass=sum(x[k] for k,typ,pool in bio_names); wood=sum(x[k] for k,typ,pool in bio_names if typ=='wood'); seaweed=sum(x[k] for k,typ,pool in bio_names if typ=='seaweed'); crop=sum(x[k] for k,typ,pool in bio_names if typ=='crop'); ch4_total=x['pyro']*a['pyrolysis_CH4_t_per_tH2']; htl_ch4=x['htl_biomethane']; ch4=max(0,ch4_total-htl_ch4); nuclear_e=Q*eta*x['nuclear']-eta*x['top']-.30*x['steam']-.15*x['dry']; low_heat,dry_remaining,rejected=heat_ledger(Q*x['nuclear'],nuclear_e,x['top'],x['steam'],x['dry'],Q*x['nuclear']*a['heat_dry_fraction'],a['heat_low_recovery']); carbon_solid=ch4_total*.75; ef=x['efuel_jet']+x['efuel_other'];
 emissions=(W*x['wind']*a['wind_kgCO2e_MWh']+S*x['solar']*a['solar_kgCO2e_MWh']+Q*eta*x['nuclear']*a['nuclear_kgCO2e_MWh_e_equiv']+ch4*13.89*a['gas_other_kgCO2e_MWh']+biomass*a['bio_supply_kgCO2e_t']+wood*a['wood_forest_debt_kgCO2e_t']+sum(x['fertilizer_'+n]*a['fertilizer_kgCO2e_t_element'][i] for i,n in enumerate('NPK'))+x['stable_C']*a['stable_C_supply_kgCO2e_t']+ef*a['efuel_nonpower_kgCO2e_MWh']+(x['import_jet']+x['import_other'])*a['import_kgCO2e_MWh'])/1000+ch4*a['upstream_methane_leak']/(1-a['upstream_methane_leak'])*GWP_FOSSIL+ch4*13.89*0 # no gas combustion; account all fossil input carbon below
 # All fossil carbon conservatively oxidized by default; 4.08 Mt CH4 input -> 3.06 Mt carbon per Mt H2.
 emissions+=ch4*.75*44/12*a['carbon_oxidation_fraction']+x['pyro_soil_C']*a['pyro_soil_kgCO2e_t_C']/1000+htl_ch4/netCH4*a['htl_CH4_leak_fraction']*GWP_BIO+htl_ch4*13.89*a['htl_CH4_nonleak_kgCO2e_MWh']/1000
 retained_fossil_C=0.; carbon_market_net_BUSD=0.; carbon_market_power_TWh=0.; carbon_market_emissions_Mt=0.
 if fate:
  retained_fossil_C=x['pyro_soil_C']*fate.get('soil_retained_fraction',0.)+sum(x[k]*fate['markets'][m]['retained_fraction'] for m,k in fatevars.items())
  assert retained_fossil_C<=ch4*.75+1e-7
  carbon_market_net_BUSD=sum(x[k]*(fate['markets'][m]['processing_USD_t']-fate['markets'][m]['sale_USD_t'])/1000 for m,k in fatevars.items())
  carbon_market_power_TWh=sum(x[k]*fate['markets'][m]['electric_MWh_t'] for m,k in fatevars.items())
  carbon_market_emissions_Mt=sum(x[k]*fate['markets'][m]['nonenergy_kgCO2e_t']/1000 for m,k in fatevars.items())
  emissions+=-retained_fossil_C*44/12*a['carbon_oxidation_fraction']+carbon_market_emissions_Mt
 if a.get('hemp_active_v17'):
  hemp=sum(x[k] for k,typ,pool in bio_names if pool=='new hemp'); emissions+=hemp*a['hemp_active_v17']['extra_supply_kgCO2e_t_stalk']/1000
 if pools is not None: emissions+=sum(x['co2:'+k]*v['kgCO2e_t']/1000 for k,v in pools.items())
 grid=d[d.fuel=='ELECTRICITY'] if a.get('matched_existing_grid',False) else d.iloc[:0]
 matched=d[(d.fuel.eq('ELECTRICITY') & a.get('matched_existing_grid',False)) | (d.subsector.eq('PIPELINE') & a.get('pipeline_unchanged',False))]
 matched_cost=matched.reference_cost_BUSD.sum();matched_em=matched.reference_emissions_Mt.sum()
 if project is not None: project+=matched_cost
 emissions+=matched_em+totals.ammonia_Mt*a.get('mode_cost_screen_v14',{}).get('ammonia_nonpower_kgCO2e_t',0)/1000
 food=[]
 for k,share in {**a['food_low_heat_shares'],**a['food_dry_heat_shares']}.items():
  heat=(low_heat if k in a['food_low_heat_shares'] else dry_remaining)*share; qty=min(a['food_market_cap_Mt'][k],heat/a['food_heat_MWh_t'][k]); food.append(dict(product=k,output_Mt=qty,heat_TWh=qty*a['food_heat_MWh_t'][k],additional_electric_TWh=qty*a['food_electric_MWh_t'][k]))
 # methane program separate, uncredited delivery; gross counterfactual capped by national FAO inventory
 manure_dry=0; cattle=0
 for item,rate in a['manure_dry_t_head_y'].items():
  unit='1000 An' if item=='Chickens' else 'An'; v,_,_=fao('crops_livestock',item,'Stocks',unit,2024); heads=v*(1000 if unit=='1000 An' else 1); manure_dry+=heads*rate/1e6*a['manure_collect_fraction']*(1-a['manure_existing_use_reserve']); cattle=heads if item=='Cattle' else cattle
 manch4=manure_dry*a['manure_CH4_yield_t_t_dry']; baseline_ch4=fao('emissions_totals','Manure Management','Emissions (CH4)','kt',2024,'FAO TIER 1')[0]/1000; baseline_ch4=a.get('manure_inventory_CH4_Mt',baseline_ch4); avoided=min(manch4,baseline_ch4*a['manure_avoided_fraction_of_inventory']); manure_net=(avoided-manch4*a['manure_leak'])*GWP_BIO-manure_dry*a['manure_nonmethane_kgCO2e_t_dry']/1000; delivered=manch4*(1-a['manure_leak']-a['manure_flare']-a['manure_own_use'])*13.89
 enteric_base=fao('emissions_totals','Enteric Fermentation','Emissions (CH4)','kt',2024,'FAO TIER 1')[0]/1000; enteric_base=a.get('enteric_inventory_CH4_Mt',enteric_base); # species aggregate is upper screen, not cattle-only verified
 seaweed_feed=cattle*a['enteric_eligible_fraction']*a['seaweed_dose_dry_kg_head_day']*365/1e9; feed_heat=seaweed_feed*a['asparagopsis_heat_MWh_t']; feed_net=enteric_base*a['enteric_eligible_fraction']*a['enteric_reduction']*GWP_BIO-seaweed_feed*a['asparagopsis_kgCO2e_t_dry']/1000
 ag=dict(manure_dry_Mt=manure_dry,manure_CH4_Mt=manch4,manure_delivered_TWh=delivered,manure_net_avoidance_Mt=manure_net,manure_cost_BUSD=manure_dry*a['manure_USD_t_dry']/1000,enteric_conditional_upper_avoidance_Mt=feed_net,asparagopsis_dry_Mt=seaweed_feed,asparagopsis_heat_TWh=feed_heat,asparagopsis_cost_BUSD=seaweed_feed*a['asparagopsis_USD_t_dry']/1000,credited_enteric_avoidance_Mt=0,nearshore_seaweed_Mt=a['nearshore_farm_ha']*a['nearshore_yield_dry_t_ha']/1e6)
 ag['nearshore_N_removed_Mt']=ag['nearshore_seaweed_Mt']*a['seaweed_npk_t_per_t'][0];ag['nearshore_P_removed_Mt']=ag['nearshore_seaweed_Mt']*a['seaweed_npk_t_per_t'][1];ag['grid_harvester_units']=math.ceil((seaweed+ag['nearshore_seaweed_Mt'])*1e6/a['grid_harvester_dry_t_unit_year']-1e-8);ag['grid_harvester_annual_cost_BUSD']=ag['grid_harvester_units']*a['grid_harvester_capex_USD']*(crf(r,a['grid_harvester_life_y'])+a['grid_harvester_om_fraction'])/1e9
 result=dict(scenario=name,feasible=short<1e-6,shortfall_TWh_equivalent=short,reference_cost_BUSD=totals.reference_cost_BUSD,reference_emissions_Mt=totals.reference_emissions_Mt,project_cost_BUSD=project,owner_delta_BUSD=a['owner_cost_delta_BUSD'],owner_cost_verified=a['owner_cost_verified'],total_cost_BUSD=None if project is None else project+a['owner_cost_delta_BUSD'],partial_emissions_Mt=None if project is None else emissions,electric_TWh=e,hydrogen_direct_Mt=h,ammonia_Mt=totals.ammonia_Mt,liquid_TWh=l,jet_TWh=j,catenary_wire_TWh=totals.catenary_wire_TWh,wind_GW=x['wind'],solar_GW=x['solar'],nuclear_GWth=x['nuclear'],nuclear_e_TWh=nuclear_e,gas_Mt_CH4=ch4,pyrolysis_total_CH4_Mt=ch4_total,HTL_biomethane_used_Mt=htl_ch4,HTL_biomethane_used_TWh=htl_ch4*13.89,HTL_gross_methane_Mt=htl_ch4/netCH4,HTL_methane_leaked_Mt=htl_ch4/netCH4*a['htl_CH4_leak_fraction'],HTL_methane_own_use_Mt=htl_ch4/netCH4*a['htl_CH4_own_use_fraction'],fossil_solid_carbon_Mt=ch4*.75,biogenic_solid_carbon_Mt=htl_ch4*.75,pyrolysis_H2_Mt=x['pyro'],SOEC_H2_Mt=x['soec'],alkaline_H2_Mt=x['alk'],solid_carbon_Mt=carbon_solid,pyro_soil_C_Mt=x['pyro_soil_C'],pyro_stable_C_Mt=x['pyro_soil_C']*a['pyro_soil_stable_fraction'],external_stable_C_Mt=x['stable_C'],biomass_Mt=biomass,crop_Mt=crop,wood_Mt=wood,seaweed_Mt=seaweed,efuel_TWh=ef,efuel_CO2_capture_Mt=ef*a['efuel_CO2_Mt_TWh'],low_heat_TWh=low_heat,drying_heat_remaining_TWh=dry_remaining,**ag)
 thinning=sum(x[k] for k,typ,pool in bio_names if pool=='wildfire treatment biomass'); fire=fire_screen(a,thinning)
 if project is not None and thinning>0: fire['forest_combined_conditional_Mt_steady_y']=emissions-thinning*a['wood_forest_debt_kgCO2e_t']/1000-fire['forest_net_avoidance_Mt_steady_y']
 result.update(fire)
 if pools is not None:
  result.update(co2_capture_electric_TWh=sum(x['co2:'+k]*v.get('electric_MWh_t',0) for k,v in pools.items()),co2_capture_heat_TWh=sum(x['co2:'+k]*v.get('heat_MWh_t',0) for k,v in pools.items()),co2_procurement_BUSD=sum(x['co2:'+k]*v['USD_t']/1000 for k,v in pools.items()),co2_supply_emissions_Mt=sum(x['co2:'+k]*v['kgCO2e_t']/1000 for k,v in pools.items()),matched_grid_cost_BUSD=grid.reference_cost_BUSD.sum(),matched_grid_emissions_Mt=grid.reference_emissions_Mt.sum(),matched_grid_TWh=grid.target_reference_TWh.sum(),matched_other_cost_BUSD=matched_cost-grid.reference_cost_BUSD.sum(),matched_other_emissions_Mt=matched_em-grid.reference_emissions_Mt.sum(),fossil_carbon_oxidation_Mt=(ch4*.75-retained_fossil_C)*44/12*a['carbon_oxidation_fraction'],upstream_methane_MtCO2e=ch4*a['upstream_methane_leak']/(1-a['upstream_methane_leak'])*GWP_FOSSIL,**{'co2_'+k+'_Mt':x['co2:'+k] for k in pools})
 if fate:
  result.update(carbon_retained_fossil_Mt=retained_fossil_C,carbon_market_net_BUSD=carbon_market_net_BUSD,carbon_market_power_TWh=carbon_market_power_TWh,carbon_market_emissions_Mt=carbon_market_emissions_Mt,**{'carbon_product_'+m+'_Mt':x[k] for m,k in fatevars.items()})
 return result,x,slack,d,R,pd.DataFrame(food)

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT);p.add_argument('--draws',type=int,default=128);p.add_argument('--assumptions',type=Path,default=ROOT/'assumptions.json');z=p.parse_args();z.out.mkdir(exist_ok=True,parents=True);a=json.loads(z.assumptions.read_text()); scenarios={'central':{},'no_fossil_gas':{'gas_max_Mt_CH4':0},'no_wood':{'wood_additional_fraction':0,'logging_additional_fraction':0},'conservative_resources':{'wood_additional_fraction':.05,'logging_additional_fraction':.25,'crop_residue':{k:[*v[:3],v[3]*.5] for k,v in a['crop_residue'].items()}},'biomass_only_no_efuel':{'efuel_cap_TWh':0},'managed_wood_expansion_conditional':{'forest_extra_harvest_Mt_dry':10,'forest_plantation_Mt_dry':5},'thinning_1Mha_conditional':{'thinning_treated_Mha_y':1},'thinning_3Mha_conditional':{'thinning_treated_Mha_y':3},'thinning_no_fire_benefit':{'thinning_treated_Mha_y':1,'fire_probability_reduction':0,'fire_severity_emission_reduction':0},'thinning_high_fire_benefit':{'thinning_treated_Mha_y':1,'fire_annual_probability':.04,'fire_probability_reduction':.4,'fire_severity_emission_reduction':.5,'fire_CO2e_t_ha_event':120,'fire_postfire_recovery_fraction':.25},'thinning_adverse_fire':{'thinning_treated_Mha_y':1,'fire_probability_reduction':-.2,'fire_severity_emission_reduction':0},'both_aviation_entries':{},'severe_winter':{'cold_multiplier':1.40,'wind_cf':a['wind_cf'],'solar_cf':a['solar_cf']},'marine_conditional':{'seaweed_farm_ha':100000,'nearshore_farm_ha':10000},'light_water_reactor_proxy':{'nuclear_efficiency':.33,'heat_top_fraction':0,'heat_steam_fraction':.05,'nuclear_capex_USD_kWth':1800},'fast_reactor_proxy':{'nuclear_efficiency':.38,'heat_top_fraction':.10,'heat_steam_fraction':.07,'nuclear_capex_USD_kWth':2600},'molten_salt_reactor_proxy':{'nuclear_efficiency':.43,'heat_top_fraction':.20,'heat_steam_fraction':.10,'nuclear_capex_USD_kWth':2400},'high_temperature_reactor_proxy':{'nuclear_efficiency':.44,'heat_top_fraction':.35,'nuclear_capex_USD_kWth':2600},'fusion_electric_only_proxy':{'nuclear_efficiency':.35,'heat_top_fraction':0,'heat_steam_fraction':0,'heat_dry_fraction':0,'heat_low_recovery':0,'nuclear_capex_USD_kWth':4000},'high_forest_carbon':{'wood_forest_debt_kgCO2e_t':1800},'no_carbon_oxidation_conditional':{'carbon_oxidation_fraction':0}}
 scenarios.update({'htl_methane_recovery_conditional':{'htl_methane_recovery_enabled':True,'htl_CH4_recovery_USD_MWh':15},'htl_methane_no_fossil_gas_conditional':{'htl_methane_recovery_enabled':True,'gas_max_Mt_CH4':0},'qualified_pyrolysis_soil_carbon':{'pyro_soil_cap_Mt_C':1},'qualified_pyrolysis_no_fossil_gas':{'pyro_soil_cap_Mt_C':1,'gas_max_Mt_CH4':0},'low_nutrient_recovery':{'nutrient_routes':{route:{stream:[q*.5 for q in values] for stream,values in streams.items()} for route,streams in a['nutrient_routes'].items()},'htl_stable_C_streams_t_per_t':{k:v*.5 for k,v in a['htl_stable_C_streams_t_per_t'].items()}}})
 # Alternative observed inventory bases: no change to central EIA service assumptions.
 recon=read('transport_inventory_reconciliation.csv').set_index('IPCC_2006_sector'); methane=read('methane_inventory_comparison.csv').set_index('sector')
 mp={'DOMESAIR':'1.A.3.a','ROAD':'1.A.3.b','RAIL':'1.A.3.c','DOMESNAV':'1.A.3.d','PIPELINE':'1.A.3.e','TRNONSPE':'1.A.3.e'}
 scale={k:float(recon.loc[v,'EDGAR_direct_CO2_Mt']/recon.loc[v,'EIA_fuel_direct_CO2_Mt']) for k,v in mp.items()}
 scenarios.update({'edgar_matched_fuel_sensitivity':{'domestic_fuel_scale':scale},'edgar_agriculture_inventory_sensitivity':{'manure_inventory_CH4_Mt':float(methane.loc['3.A.2','EDGAR_CH4_Mt']),'enteric_inventory_CH4_Mt':float(methane.loc['3.A.1','EDGAR_CH4_Mt'])}})
 for row in read('weather_resource_cases.csv').itertuples():
  scenarios[row.scenario]={'wind_cf':float(row.wind_cf),'solar_cf':float(row.solar_cf),**({'gas_max_Mt_CH4':0} if row.scenario.endswith('no_gas') else {})}
 if 'co2_pools' in a:
  weather=read('weather_resource_cases.csv').set_index('scenario'); low=weather.loc['weather_sample_low_wind_year'];scenarios['severe_winter'].update(wind_cf=float(low.wind_cf),solar_cf=float(low.solar_cf))
  dac0=a['co2_pools']['DAC']
  def pools(bio=10,dac=80,dc=dac0['USD_t'],de=dac0['electric_MWh_t'],dh=dac0['heat_MWh_t']):return {'biogenic':{**a['co2_pools']['biogenic'],'cap_Mt':bio},'DAC':{**dac0,'cap_Mt':dac,'USD_t':dc,'electric_MWh_t':de,'heat_MWh_t':dh}}
  scenarios.update({'no_capture':{'co2_pools':pools(0,0)},'limited_capture':{'co2_pools':pools(10,20)},'no_biogenic_capture':{'co2_pools':pools(0,80)},'low_capture_cost':{'co2_pools':pools(dc=100)},'high_capture_cost':{'co2_pools':pools(dc=350)},'dac_2050_energy':{'co2_pools':pools(de=.182,dh=1.102)},'dac_high_energy':{'co2_pools':pools(de=.35,dh=2.5)},'with_international_marine_bunkers':{'include_marbunk':True},'gas_price_low':{'gas_price_USD_MWh_LHV':7,'fuel_price_USD_MWh_LHV':{**a['fuel_price_USD_MWh_LHV'],'NATURAL_GAS':7}},'gas_price_high':{'gas_price_USD_MWh_LHV':20,'fuel_price_USD_MWh_LHV':{**a['fuel_price_USD_MWh_LHV'],'NATURAL_GAS':20}},'pipeline_unchanged':{'exclude_pipeline':False,'pipeline_unchanged':True},'pipeline_electrified':{'exclude_pipeline':False},'existing_grid_replaced':{'matched_existing_grid':False},'nuclear_build_envelope':{'nuclear_cap_GWth':29.299/a['nuclear_efficiency']}})
  # The prospective fusion proxy is retained only as an explicitly speculative annual test.
 results=[];nut=[];details=[]
 for name,patch in scenarios.items():
  b={**a,**patch}; res,x,sl,d,R,food=solve(b,name,name=='both_aviation_entries');results.append(res);n,nd=ledger(b,x,R,name);nut.append(n);details.append(nd)
  if name=='central':
   pd.DataFrame(x.items(),columns=['variable','value']).to_csv(z.out/'central_variables.csv',index=False);sl.to_csv(z.out/'central_constraints.csv',index=False);d.to_csv(z.out/'transport_demand.csv',index=False);R.to_csv(z.out/'resource_caps.csv',index=False);food.to_csv(z.out/'food_heat_screen.csv',index=False)
 pd.DataFrame(results).to_csv(z.out/'scenario_results.csv',index=False)
 pd.concat(nut,ignore_index=True).to_csv(z.out/'nutrient_balance.csv',index=False);pd.concat(details,ignore_index=True).to_csv(z.out/'nutrient_by_feedstock.csv',index=False)
 rng=np.random.default_rng(20261127); draws=[];relax=[]
 for i in range(z.draws):
  b=copy.deepcopy(a); b['cold_multiplier']=rng.uniform(1.05,1.4);
  if 'co2_pools' in a:
   # Draw paired annual means from the 2 observed portfolios, not independent invented national CFs.
   weather_draw=read('hourly_resource_screen.csv').query('year > 0').iloc[rng.integers(10)];b['wind_cf']=float(weather_draw.wind_cf);b['solar_cf']=float(weather_draw.pv_cf);b['co2_pools']['biogenic']['cap_Mt']=rng.uniform(0,10);b['co2_pools']['DAC']['cap_Mt']=rng.uniform(30,90);b['co2_pools']['DAC']['USD_t']=rng.uniform(100,350)
  b['wood_additional_fraction']=rng.uniform(.05,.3);b['logging_additional_fraction']=rng.uniform(.2,.6);b['gas_price_USD_MWh_LHV']=rng.uniform(7,20);b['fuel_price_USD_MWh_LHV']['NATURAL_GAS']=b['gas_price_USD_MWh_LHV'];b['upstream_methane_leak']=rng.uniform(.005,.04);b['manure_leak']=rng.uniform(.002,.03);b['nuclear_capex_USD_kWth']=rng.uniform(1400,3200);b['efuel_cost_USD_MWh']=rng.uniform(70,150);b['crop_residue']={k:[*v[:3],v[3]*rng.uniform(.5,1.3)] for k,v in a['crop_residue'].items()};res,*_=solve(b,f'draw_{i:03d}');res.update(draw_wind_cf=b['wind_cf'],draw_solar_cf=b['solar_cf'],draw_gas_USD_MWh=b['gas_price_USD_MWh_LHV']);
  if 'co2_pools' in a:res.update(draw_co2_biogenic_cap_Mt=b['co2_pools']['biogenic']['cap_Mt'],draw_co2_DAC_cap_Mt=b['co2_pools']['DAC']['cap_Mt'],draw_DAC_USD_t=b['co2_pools']['DAC']['USD_t'])
  if not res['feasible']:
   trial=copy.deepcopy(b)
   for pool in trial['co2_pools'].values():pool['cap_Mt']=1000
   counter,*_=solve(trial,f'draw_{i:03d}_capture_relaxed')
   relax.append(dict(draw=i,original_shortfall_TWh=res['shortfall_TWh_equivalent'],relaxed_shortfall_TWh=counter['shortfall_TWh_equivalent'],feasible_after_capture_relaxation=counter['feasible'],relaxed_cost_BUSD=counter['project_cost_BUSD']))
  draws.append(res)
 pd.DataFrame(draws).to_csv(z.out/'sensitivity_draws.csv',index=False)
 pd.DataFrame(relax).to_csv(z.out/'capture_relaxation_v12.csv',index=False)
 direct,dx,*_=solve(a); rows=[]
 for cop in [None,3,2,1.5]:
  hp=copy.deepcopy(a)
  if cop:hp['dac_heat_pump_COP']=cop
  r,x,*_=solve(hp) if cop else (direct,dx)
  tag='heat_pump_COP'+str(cop) if cop else 'direct_extraction'
  dac=r['co2_DAC_Mt'];heat=dac*a['co2_pools']['DAC']['heat_MWh_t'];hp_power=heat/cop if cop else 0
  rows.append(dict(pathway=tag,feasible=r['feasible'],annual_cost_BUSD=r['project_cost_BUSD'],partial_emissions_Mt=r['partial_emissions_Mt'],DAC_Mt=dac,regeneration_heat_TWh=heat,heat_pump_electricity_TWh=hp_power,rejected_heat_source_TWh=heat-hp_power if hp_power else 0,capture_total_electricity_TWh=r['co2_capture_electric_TWh']+hp_power,nuclear_GWth=r['nuclear_GWth']))
 pd.DataFrame(rows).to_csv(z.out/'dac_heat_sensitivity_v12.csv',index=False)
 print(pd.DataFrame(results)[['scenario','feasible','project_cost_BUSD','partial_emissions_Mt','shortfall_TWh_equivalent','wood_Mt','efuel_TWh']].to_string(index=False))
if __name__=='__main__':main()

"""Conditional opportunity-cost and global emissions screen, not an export forecast.
No fiscal transfers counted as national resource savings; no extra petroleum sale revenue
is added to the already avoided domestic fuel cost. Prices in constant 2025 USD.
"""
from pathlib import Path
import argparse,json,itertools
import numpy as np,pandas as pd
R=Path(__file__).resolve().parent

def run():
 a=json.loads((R/'assumptions.json').read_text());d=pd.read_csv(R/'transport_demand.csv');c=pd.read_csv(R/'road_opt_cases_v10.csv').set_index('scenario').loc['evidence_central'];f=a['road_fuel_price_inputs'];cfg=a['export_screen'];rows=[]
 # Only gasoline and distillate have product-specific export evidence. No crude/product conflation.
 for fuel,price in zip(['MOTOR_GASOLINE','DISTILLATE'],cfg['anchors']['sep2025'][:2]):
  x=d[d.fuel.eq(fuel)]; energy=x.target_reference_TWh.sum();mwh_bbl=f[fuel]['LHV_kWh_L']*158.987294928/1000;mbbl=energy/mwh_bbl
  rows.append(dict(fuel=fuel,freed_TWh=energy,freed_million_bbl=mbbl,freed_million_bbl_day=mbbl/365,domestic_proxy_USD_MWh=a['fuel_price_USD_MWh_LHV'][fuel],FOB_Sep2025_USD_bbl=price,MWh_LHV_bbl=mwh_bbl,domestic_proxy_USD_bbl=a['fuel_price_USD_MWh_LHV'][fuel]*mwh_bbl,reference_partial_emissions_Mt=x.reference_emissions_Mt.sum(),combustion_Mt=energy*3.6*a['fuel_kgCO2_GJ_LHV'][fuel]/1000))
 f=pd.DataFrame(rows);f.to_csv(R/'export_fuel_inventory_v12.csv',index=False)
 ref=float(c.reference_cost_BUSD);alt=float(c.conditional_comparable_cost_BUSD);avoid=float(c.reference_emissions_Mt-c.partial_emissions_Mt);total=f.freed_million_bbl.sum()
 gas_ref=d.loc[d.fuel.eq('NATURAL_GAS'),'target_reference_TWh'].sum();gas_alt=float(c.gas_Mt_CH4)*13.89;gas_base=a['gas_price_USD_MWh_LHV']
 cases=[]
 for name,(g,dsl,deflator,gp) in cfg['anchors'].items():cases.append((name,np.array([g,dsl])/deflator,1.,gp))
 for name,crude in cfg['crude_price'].items():
  if name=='base2025':continue
  gas=cfg['china_gas_HHV_USD_MMBtu'][name]*3.412141633*cfg['gas_HHV_LHV_ratio']-cfg['gas_delivery_deduction']
  cases.append((name,f.FOB_Sep2025_USD_bbl.to_numpy()*crude/cfg['crude_price']['base2025'],cfg['oil_demand'][name]/cfg['oil_demand']['base2025'],max(0,gas)))
 scenarios=[]
 for (price_case,fo,global_factor,paired_gas),cap,logistics,additional in itertools.product(cases,cfg['market_caps'],cfg['logistics'],cfg['leakage']):
  market={0:'closed_market',.25:'constrained',.5:'partial_access',1:'expanded_access','full':'full_absorption'}[cap];cap=total/365 if cap=='full' else cap
  p=np.maximum(fo-logistics,0);premium=p-f.domestic_proxy_USD_bbl.to_numpy();remaining=cap*365*global_factor;sold=np.zeros(len(f))
  for i in np.argsort(-premium):
   if premium[i]>0:sold[i]=min(f.freed_million_bbl.iloc[i],remaining);remaining-=sold[i]
  frac=sold/f.freed_million_bbl.to_numpy();gain=float(np.dot(sold,premium)/1000);gross=float(np.dot(sold,p)/1000);extra=float(np.dot(frac,f.reference_partial_emissions_Mt))*additional
  for gp in sorted(set([paired_gas,*cfg['gas_netbacks']])):
   adjref=ref+gas_ref*(gp-gas_base)/1000;adjalt=alt+gas_alt*(gp-gas_base)/1000
   scenarios.append(dict(price_case=price_case,market=market,capacity_million_bbl_day=cap,global_demand_multiplier=global_factor,gas_opportunity_USD_MWh=gp,paired_gas_case=gp==paired_gas,gas_reference_TWh=gas_ref,gas_alternative_TWh=gas_alt,gasoline_FOB_USD_bbl=fo[0],diesel_FOB_USD_bbl=fo[1],logistics_USD_bbl=logistics,additional_foreign_consumption_fraction=additional,sold_gasoline_million_bbl=sold[0],sold_diesel_million_bbl=sold[1],sold_total_million_bbl=sold.sum(),gross_export_netback_BUSD=gross,incremental_opportunity_value_BUSD=gain,reference_cost_BUSD=adjref,opportunity_adjusted_reference_BUSD=adjref+gain,alternative_cost_BUSD=adjalt,remaining_cost_premium_BUSD=adjalt-adjref-gain,territorial_partial_avoidance_Mt=avoid,incremental_foreign_partial_emissions_Mt=extra,global_partial_avoidance_Mt=avoid-extra))
 out=pd.DataFrame(scenarios);out.to_csv(R/'export_scenarios_v12.csv',index=False)
 # Price-basis sensitivity replaces, rather than adds to, domestic fuel valuation.
 nb=[]
 for log in cfg['logistics']:
  p=(f.FOB_Sep2025_USD_bbl-log).clip(lower=0); delta=float(np.dot(f.freed_million_bbl,p-f.domestic_proxy_USD_bbl)/1000)
  nb.append(dict(logistics_USD_bbl=log,gasoline_netback_USD_MWh=p.iloc[0]/f.MWh_LHV_bbl.iloc[0],diesel_netback_USD_MWh=p.iloc[1]/f.MWh_LHV_bbl.iloc[1],reference_BUSD=ref+delta,alternative_BUSD=alt,remaining_premium_BUSD=alt-ref-delta))
 pd.DataFrame(nb).to_csv(R/'export_price_basis_v12.csv',index=False)
 # Illustrative firm-level revenue comparison; not national welfare or actual corporate profit.
 # Domestic producer realization approximated by tax-adjusted retail less distribution margin plus damper.
 firm=[]
 for (price_case,fo,_,_),margin,damper,log in itertools.product(cases,[0,10,20],[0,10,20],cfg['logistics']):
  for r in f.itertuples():
   netback=fo[r.Index]-log;domestic=r.domestic_proxy_USD_bbl-margin+damper
   firm.append(dict(fuel=r.fuel,price_case=price_case,distribution_margin_USD_bbl=margin,damper_USD_bbl=damper,logistics_USD_bbl=log,export_netback_USD_bbl=netback,domestic_producer_revenue_proxy_USD_bbl=domestic,export_revenue_advantage_USD_bbl=netback-domestic))
 pd.DataFrame(firm).to_csv(R/'export_producer_sensitivity_v12.csv',index=False)
 # Fiscal exposure is a separate account. No annualization of volatile monthly observations.
 fiscal=[]
 for month,observed in [('2026-09',305.5),('2026-10',415.0)]:
  for share in [0,.25,.5,1]:fiscal.append(dict(month=month,reported_total_damper_B_RUB=observed,illustrative_avoidable_share=share,hypothetical_gross_budget_relief_B_RUB=observed*share,net_budget_effect='not estimated: lost VAT/excise and export taxes omitted'))
 pd.DataFrame(fiscal).to_csv(R/'damper_fiscal_screen_v12.csv',index=False)
 # Equal common netback for every barrel, all released road fuels sold; threshold uses same max(0,premium) rule.
 from scipy.optimize import brentq
 breakeven=[]
 for gp in cfg['gas_netbacks']:
  rr=ref+gas_ref*(gp-gas_base)/1000;aa=alt+gas_alt*(gp-gas_base)/1000;gap=aa-rr;fn=lambda p:float(np.dot(f.freed_million_bbl,np.maximum(p-f.domestic_proxy_USD_bbl,0))/1000-gap);threshold=brentq(fn,0,500)
  breakeven.append(dict(gas_opportunity_USD_MWh=gp,domestic_reference_BUSD=rr,alternative_BUSD=aa,annual_gap_BUSD=gap,freed_million_bbl=total,full_absorption_common_netback_break_even_USD_bbl=threshold,break_even_FOB_if_5_logistics=threshold+5,break_even_FOB_if_15_logistics=threshold+15,full_additional_export_partial_emissions_Mt=f.reference_partial_emissions_Mt.sum(),max_additional_fraction_for_positive_global_avoidance=avoid/f.reference_partial_emissions_Mt.sum()))
 pd.DataFrame(breakeven).to_csv(R/'export_break_even_v12.csv',index=False)
 # Independent annual gas-price optimization checks the fixed-flow valuation.
 import copy
 from ru_model import solve
 annual0,*_=solve(a); checks=[]
 for gp in sorted(out.gas_opportunity_USD_MWh.unique()):
  b=copy.deepcopy(a);b['gas_price_USD_MWh_LHV']=float(gp);b['fuel_price_USD_MWh_LHV']['NATURAL_GAS']=float(gp);r,*_=solve(b);fixed=annual0['project_cost_BUSD']+gas_alt*(gp-gas_base)/1000
  checks.append(dict(gas_opportunity_USD_MWh=gp,feasible=r['feasible'],annual_optimized_cost_BUSD=r['project_cost_BUSD'],annual_fixed_flow_cost_BUSD=fixed,annual_cost_difference_BUSD=r['project_cost_BUSD']-fixed,gas_Mt_CH4=r['gas_Mt_CH4'],efuel_TWh=r['efuel_TWh']))
 pd.DataFrame(checks).to_csv(R/'gas_reoptimization_v13.csv',index=False)
 return f,out

def figure(out):
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 from PIL import Image
 q=out.query('logistics_USD_bbl==5 and additional_foreign_consumption_fraction==0 and paired_gas_case');fig,ax=plt.subplots(1,2,figsize=(11,5.4));colors=['#253f63','#437e92','#bb7639','#43835c'];labels={'sep2025':'Sep\n2025','jul2026':'Jul\n2026','may2026_shock':'May 2026\nshock','CPS':'CPS\n2050','STEPS':'STEPS\n2050','ARC':'ARC\n2050'}
 for i,market in enumerate(['closed_market','partial_access','expanded_access','full_absorption']):
  z=q[q.market.eq(market)];ax[0].scatter([list(labels).index(k)+(i-1.5)*.12 for k in z.price_case],z.remaining_cost_premium_BUSD,s=30,label=market.replace('_',' '),color=colors[i]);
 ax[0].set_xticks(range(len(labels)),list(labels.values()));ax[0].axhline(0,color='#666666',lw=.8,zorder=0);ax[0].set(ylabel='Remaining cost premium ($B/year)',title='A | Matched fuel opportunity values');ax[0].tick_params(axis='x',rotation=0,labelsize=9);ax[0].legend(fontsize=8,loc='lower center',bbox_to_anchor=(.5,-.34),ncol=2,frameon=False)
 b=pd.read_csv(R/'export_break_even_v12.csv').iloc[0];leak=np.array(json.loads((R/'assumptions.json').read_text())['export_screen']['leakage']);avoid=float(out.territorial_partial_avoidance_Mt.iloc[0]);ax[1].plot(leak*100,avoid-leak*b.full_additional_export_partial_emissions_Mt,marker='o',color=colors[1]);ax[1].axhline(0,color='#666666',lw=.8);ax[1].set(xlabel='Additional foreign consumption (%)',ylabel='Conditional global avoidance (Mt CO₂e/year)',title='B | Full absorption: leakage stress');
 for a in ax:a.spines[['top','right']].set_visible(False);a.grid(axis='y',alpha=.15)
 fig.subplots_adjust(left=.085,right=.98,bottom=.32,top=.81,wspace=.31);fig.suptitle('Fig. S9 | Export opportunity and emissions displacement',fontweight='bold',y=.96);fig.savefig(R/'FigS9_Export_Opportunity.png',dpi=600);fig.savefig(R/'FigS9_Export_Opportunity.tiff',dpi=600,pil_kwargs={'compression':'tiff_lzw'});plt.close(fig)
 with Image.open(R/'FigS9_Export_Opportunity.png') as im:im.convert('RGB').save(R/'FigS9_Export_Opportunity.tiff',dpi=(600,600),compression='tiff_lzw')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--figure',action='store_true');args=p.parse_args();f,o=run();
 if args.figure:figure(o)
 print('Export opportunity scenarios:',len(o))

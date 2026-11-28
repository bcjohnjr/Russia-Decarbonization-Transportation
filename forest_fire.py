"""Conditional first-fire cohort accounting, not an observed Russian treatment effect."""
def screen(a, used_Mt):
    rate=a['thinning_treated_Mha_y']; recovered=a['thinning_recovered_dry_t_ha']; cap=rate*recovered
    if not (0<=used_Mt<=cap+1e-7 and recovered>0): raise ValueError('invalid thinning cap')
    assert abs(a['thinning_small_tree_dry_t_ha']+a['thinning_surface_fuel_dry_t_ha']-recovered)<1e-8, 'thinning and surface fuel recovery must sum to total'
    area=used_Mt/recovered; horizon=int(a['thinning_effective_years']); p=a['fire_annual_probability']; r=a['fire_probability_reduction']; s=a['fire_severity_emission_reduction']; pt=p*(1-r)
    if not (0<=p<=1 and -1<=r<=1 and 0<=s<=1 and 0<=pt<=1 and horizon>0): raise ValueError('invalid probability')
    gross=a['fire_CO2e_t_ha_event']; netfactor=1-a['fire_postfire_recovery_fraction']
    untreated=(1-(1-p)**horizon)*gross; treated=(1-(1-pt)**horizon)*gross*(1-s); avoided=(untreated-treated)*netfactor
    removed=recovered*a['thinning_total_removed_per_recovered']; release=removed*a['wood_carbon_fraction']*44/12
    debt=release+a['thinning_soil_disturbance_CO2e_t_ha']+a['thinning_foregone_growth_CO2e_t_ha']-a['thinning_extra_regrowth_CO2e_t_ha']; net=avoided-debt
    return dict(thinning_small_tree_Mt=area*a['thinning_small_tree_dry_t_ha'],thinning_surface_fuel_Mt=area*a['thinning_surface_fuel_dry_t_ha'],thinning_cap_Mt=cap,thinning_used_Mt=used_Mt,thinning_treated_Mha_y=area,fire_effective_years=horizon,fire_untreated_probability_horizon=1-(1-p)**horizon,fire_treated_probability_horizon=1-(1-pt)**horizon,fire_gross_avoided_CO2e_t_ha=untreated-treated,fire_net_recovery_adjusted_avoided_CO2e_t_ha=avoided,thinning_carbon_debt_CO2e_t_ha=debt,forest_net_avoidance_CO2e_t_ha=net,forest_gross_avoided_Mt_steady_y=area*(untreated-treated),forest_recovery_adjusted_avoided_Mt_steady_y=area*avoided,forest_debt_Mt_steady_y=area*debt,forest_net_avoidance_Mt_steady_y=area*net,credited_fire_avoidance_Mt=0,forest_combined_conditional_Mt_steady_y=None)

# Response to the latest referee report

| Referee point | Revision and evidence | Remaining limitation |
|---|---|---|
| Observed netback | Main Discussion reports $56.43B/$50.35B petroleum comparators and $29.48B/$35.57B gaps. Excise-retained case relabeled fiscal-price sensitivity. | Product-specific netback proxies, not audited refinery costs. |
| Matched gas valuation | Both sides repriced using 7.55899 and 416.7 TWh of gas respectively; six annual reoptimizations match fixed-flow costs. See gas_reoptimization_v13.csv. | Future gas netbacks are proxies; chronology remains conditional fixed-flow repricing. |
| Price anchors and demand | Observed May/July 2026 product FOB quotations; WEO 2026 CPS/STEPS/ARC crude and gas benchmarks; 1,050 scenarios. Inputs in assumptions.json export_screen. | 3% nominal-to-2025 deflator and delivery deductions assumed; no forecast of product margins or access. |
| Leakage | Abstract states reversal above 67% and −88 Mt avoidance at full additional consumption. Added 20% and 60% cases anchored to literature. | No global market-equilibrium or gas leakage model. |
| Political wording and scope | Removed peace-policy sentence. Export analysis in S15 and Fig. S9; concise Discussion only. | Market absorption exogenous. |
| Ties | Regional index penalty 1e-6 and reactor-envelope cycling penalty 1e-6; reran affected cases. | Not a lexicographic guarantee of solver-independent dispatch. |
| WEO | Replaced unverified NZE volume with verified CPS 114, STEPS 96, ARC 85 mb/d. | Aggregate demand ratios are illustrative cap multipliers. |
| References | Corrected IAEA NP-T-1.17 title; main numbering in order of appearance, complete SI reference list, source registry updated. | Specific procurement assumptions remain conditional. |
| Figure S9 | Rebuilt at 600 dpi, matching style, separate legend below axes. | Other maps remain screening figures. |
| DAC COP | Added COP 2 and 1.5 annual solves, first-law checks for all. | Heat pump capital costs and field performance remain unverified. |
| Author and formatting | User confirmed all authors approve; centered names, affiliations and title, 12 pt Times New Roman, line numbering, double-spaced main text, left-aligned tables with repeated headers. AI disclosure identifies both actual tools. | Funding, competing interests, CRediT roles, commit and DOI still need confirmation. |

## V14 author-requested revisions

| Issue | Change | Residual limitation |
|---|---|---|
| Fixed end-use shares and high costs | 2,268 annual menu/resource solves; selected chronological recourse; charging included; private owner sensitivities separate. | No exhaustive chronological or joint mixed-fleet optimum, or verified full vehicle cost. |
| Reactor technology and heat cascade | Seven design proxies, delivered temperature and electrical topping, heat closure, separately costed productive heat; common selected-share chronological comparison. | No validated turbine/exchanger or detailed siting design. |
| Fuel longevity | Updated identified-resource and historical in-situ thorium estimates; annual and selected chronological capacity screens; existing uranium demand included separately. | Conditional closed-cycle utilization; initial inventories, mining expansion and fuel-cycle infrastructure unmodeled. |
| Grid Harvester and seaweed | Equipment, power and maintenance in fuel-seaweed account; separate nearshore account; original figures retained; 0.1–2 million ha conditional cases; Russia-only system and six-panel marine maps. | Actual farm feasibility and harvesting performance unverified; mapped 110,000 ha base footprints illustrative, larger regional allocations tabulated. |
| Pyrolysis carbon products and soil | Finite qualified battery/durable/storage/soil outlets, associated costs/power and conditional retention; strict destination equality; separate gross crop removal and effective stable-C restitution. | Market, qualification and long-horizon retention are assumptions; no atmospheric-removal credit. |
| CO2 and exports | Captured CO2 is a feedstock; new export repricing matches both fuels and preserves consumption leakage screen. | Fixed-flow repricing rather than new joint export optimization. |
| Declarations | No funding; author approval retained. | CRediT roles, competing interests and repository commit still need confirmation. |

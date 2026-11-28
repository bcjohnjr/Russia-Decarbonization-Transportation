# Petroleum-free transportation in Russia

Conditional 2050 domestic transportation and machinery study, in assumed 2025 USD. The headline selects from a finite technology menu with incremental nonfuel ownership and energy-delivery costs, followed by chronological electricity recourse. The code and data remain flat. This is a scenario model, not a forecast or construction plan.

## Reproduction
Python 3.11–3.12 recommended. Install `python -m pip install -r requirements.txt`. Run `python -u run_all.py --reproduce --no-figures` for numerical reproduction; omit `--no-figures` for figures and Word files. No new downloads are needed. Keep all files together. Full chronological solves require substantial CPU time and memory. See VALIDATION.txt for execution scope. For the new calculations alone run `python owner_optimization_v15.py`, `python owner_reprice_v15.py`, `python validate_v15.py`. `python uncertainty_v16.py` regenerates the chronological uplift screen; `python validate_v16.py` tests the screen. `python figures_v15.py` updates the owner-inclusive figures; `python update_documents.py` builds the separate Word documents. TIFFs are 600 dpi.

## Main result and scope
Petroleum reference $62.59B/year; selected alternative chronological energy and incremental delivery $68.44B/year, plus $14.33B/year incremental private nonfuel ownership = $82.77B/year (32.2% premium). Partial emissions 81.05 vs 324.16 Mt CO2e/year. The central menu selects its high-adoption bounds, not a continuous global optimum. Costs and service-equivalent fleets are illustrative; Russian like-for-like equipment cost observations remain unavailable. Absolute common ownership costs cancel. The 128 uncertainty draws reoptimize annual supply at the selected mix; 16 are below the matched reference annually, falling to 8 under the $5.66B central chronological uplift (4 at twice that uplift). This is a deterministic sensitivity screen, not draw-specific hourly recourse or a probability forecast.

## Modules
- `owner_optimization_v15.py`: 512 candidate annual technology combinations, additional delivery and equipment terms in menu ranking, 128 fixed-mix annual uncertainty draws, central and FOAK chronological recourse, three equipment-price rerankings.
- `owner_reprice_v15.py`: conditional fixed-flow repricing of physical scenarios, including carbon outlets, seaweed and export opportunity. Not a new joint optimization.
- `ru_model.py`, `assumptions.json`: annual LP, material, energy, nutrient and finite CO2 supply. `cost_optimization_v14.py`: retained energy-only benchmark. Existing corridor optimization remains a fixed-share sensitivity.
- `integrated_reactors_v14.py`, `reactor_chronology_v14.py`, `optimized_reactors_v14.py`, `fuel_chronology_v14.py`: design-specific heat and cost screening, civilian aggregate resource longevity, food heat. Fuel-cycle deployment and initial inventories not established.
- `marine_expansion_v14.py`, `grid_harvester_account_v14.csv`: seaweed and Grid Harvester energy, equipment and maintenance. Mapped footprints are hypothetical water-screened geometries, not actual leases.
- `carbon_balance_v14.py`: finite qualified carbon destinations, retention and soil restitution. No extra atmospheric-removal credit for soil replacement or product sales.
- `chronological_v10.py`, `chronological_v7.py`, `optimize_roads_v10.py`: chronology, storage and binary corridor recourse at fixed shares. Historical export and reactor results remain for comparisons, not as the headline.
- `Manuscript_Russia_V16.docx`, `Supplementary_Methods_Russia_V16.docx`, Markdown sources, 18 publication TIFFs, original Grid Harvester illustrations, REFEREE_RESPONSE.md, DATA_GAPS.md and MANIFEST.sha256.

## Data availability and rights
Repository: https://github.com/bcjohnjr/Russia-Decarbonization-Transportation. The corresponding author reports earlier data deposited there. The previously verified repository head ee71b8bda0b36448e6636384e3587d361411fcae predates this release. An immutable commit for this release must be confirmed after upload; no archival DOI is assigned. OpenStreetMap-derived data are attributed under ODbL 1.0; see https://www.openstreetmap.org/copyright and ROAD_DATA_PROVENANCE.md. Third-party data retain their source terms. Check redistribution rights before public release; no blanket license is asserted.

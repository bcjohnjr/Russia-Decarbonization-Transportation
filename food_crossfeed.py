"""Illustrative food coproduct and feed screen; no transport revenue or emissions credits.
Wet output, dry meal and protein are distinguished. Feed safety/approval unverified.
"""
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent

def main():
 f=pd.read_csv(ROOT/'food_heat_screen.csv').set_index('product').output_Mt
 fish,shrimp,veg=[f[k] for k in ('RAS_fish','RAS_shrimp','greenhouse_vegetables')]
 # Explicit assumed recoverable coproduct fractions, dry meal yield and protein content.
 rows=[]
 for name,mass,co,meal,protein,destination in [('Fish processing',fish,.30,.23,.60,'shrimp'),('Shrimp processing',shrimp,.30,.20,.45,'fish'),('Greenhouse residues via insects',veg,.10,.08,.45,'fish')]:
  wet=mass*co;dry=wet*meal;rows.append(dict(source=name,wet_coproduct_Mt=wet,dry_meal_Mt=dry,protein_Mt=dry*protein,destination=destination,assumed=True))
 d=pd.DataFrame(rows);d.to_csv(ROOT/'food_crossfeed.csv',index=False)
 req={'fish':fish*1.3*.40,'shrimp':shrimp*1.5*.38};summary=[]
 for k,v in req.items():
  supply=d[d.destination==k].protein_Mt.sum();summary.append(dict(species=k,feed_protein_demand_Mt=v,internal_protein_Mt=min(v,supply),external_protein_Mt=max(0,v-supply),surplus_protein_Mt=max(0,supply-v)))
 pd.DataFrame(summary).to_csv(ROOT/'food_feed_balance.csv',index=False)
if __name__=='__main__':main()

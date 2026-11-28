"""Offline audit of user-supplied OSM candidate road ways; not a routed centerline inventory."""
from pathlib import Path
import hashlib,json,zipfile,collections,math
import numpy as np
import pandas as pd
from pyproj import Geod
R=Path(__file__).resolve().parent
G=Geod(ellps='WGS84')

def digest(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()

def graph_stats(edges):
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]]; x=parent[x]
  return x
 for u,v in edges:
  a,b=root(u),root(v)
  if a!=b:parent[b]=a
 totals=collections.defaultdict(float)
 for (u,v),length in edges.items():totals[root(u)]+=length
 return len(totals), max(totals.values(),default=0), sum(totals.values())

def main():
 p=R/'RU_ROADS_V7_source.zip'
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  raw=z.read('candidate_roads.geojson'); meta_raw=z.read('road_extract_metadata.json')
 j=json.loads(raw);meta=json.loads(meta_raw)
 refs=set(pd.read_csv(R/'candidate_highways.csv').ref); counts=collections.Counter(); ids=set(); per=collections.defaultdict(dict); all_edges={}; gross=collections.Counter(); main=collections.Counter(); links=collections.Counter(); shared=0; zero=0
 for f in j['features']:
  pr=f['properties']; c=np.array(f['geometry']['coordinates'],dtype=float); rid=pr['osm_way_id']; rr=pr['refs']; assert rid not in ids and set(rr)<=refs and rr and f['geometry']['type']=='LineString';ids.add(rid);assert len(c)>1 and np.isfinite(c).all() and (abs(c[:,0])<=180).all() and (abs(c[:,1])<=90).all()
  lengths=G.inv(c[:-1,0],c[:-1,1],c[1:,0],c[1:,1])[2]/1000
  islink=pr['highway'].endswith('_link'); shared+=len(rr)>1
  for ref in rr:
   counts[ref]+=1;gross[ref]+=sum(lengths);links[ref]+=sum(lengths) if islink else 0;main[ref]+=sum(lengths) if not islink else 0
  if islink:continue
  for u,v,l in zip(c[:-1],c[1:],lengths):
   if l==0:zero+=1;continue
   key=tuple(sorted((tuple(u),tuple(v))))
   all_edges[key]=l
   for ref in rr:per[ref][key]=l
 assert dict(counts)==meta['counts'] and set(counts)==refs
 evidence=pd.read_csv(R/'road_evidence_v7.csv').set_index('corridor')
 rows=[]
 for ref in sorted(refs):
  n,b,t=graph_stats(per[ref]); published=float(evidence.loc[ref,'published_km']) if ref in evidence.index else np.nan
  rows.append(dict(ref=ref,ways=counts[ref],gross_way_km=gross[ref],link_way_km=links[ref],mainline_way_km=main[ref],unique_exact_segment_km=t,exact_duplicate_km=main[ref]-t,coordinate_components=n,largest_component_km=b,largest_component_share=b/t,published_route_km=published,way_to_published_ratio=t/published if published>0 else np.nan))
 df=pd.DataFrame(rows);df.to_csv(R/'road_geometry_audit_v8.csv',index=False,float_format='%.9f')
 n,b,t=graph_stats(all_edges);a=json.loads((R/'assumptions.json').read_text());r=a['discount_rate'];life=a['catenary_life_y'];unit=a['catenary_capex_USD_km']*(r/(1-(1+r)**-life)+a['catenary_om_fraction'])/1e9
 # Cost-only sensitivities, no assumption that raw way lengths equal route km.
 cases=[('illustrative 10000 km',10000),('illustrative 15000 km',15000),('illustrative 20000 km',20000),('half way-length diagnostic',t/2),('all unique way segments diagnostic',t)]
 pd.DataFrame([dict(case=k,assumed_cost_km=v,annual_wire_cost_BUSD=v*unit,interpretation='Wire cost only; not selected route length or feasible traffic allocation') for k,v in cases]).to_csv(R/'road_cost_screen_v8.csv',index=False,float_format='%.9f')
 result={'source_zip_sha256':digest(p),'reported_pbf_sha256':meta['source_sha256'],'pbf_hash_independently_verified':False,'geojson_sha256':hashlib.sha256(raw).hexdigest(),'ways':len(ids),'refs':len(refs),'multi_ref_ways':shared,'zero_length_segments':zero,'unique_mainline_way_segment_km':t,'summed_per_ref_unique_km':float(df.unique_exact_segment_km.sum()),'coordinate_components_all_refs':n,'largest_component_km':b,'annual_wire_cost_USD_per_assumed_km':unit*1e9,'note':'Exact segment deduplication does not merge separate carriageways. Shared coordinates imply geometric contact only, not legal routing; disconnected components can be tag gaps. No node IDs, directions, lane counts or route relations in source. No independently checked jurisdiction mask.'}
 (R/'road_audit_summary_v8.json').write_text(json.dumps(result,indent=2)+'\n'); (R/'candidate_roads.geojson').write_bytes(raw); (R/'road_extract_metadata.json').write_bytes(meta_raw)
 print(df.to_string(index=False));print(json.dumps(result,indent=2))
if __name__=='__main__':main()

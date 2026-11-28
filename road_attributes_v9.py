"""Reproducible OSM tag, topology and cost screen; not legal routing or centerline extraction."""
from pathlib import Path
import collections as co, hashlib, json, zipfile
import numpy as np
import pandas as pd
from pyproj import Geod
R=Path(__file__).resolve().parent
G=Geod(ellps='WGS84')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def components(edges):
    parent={}
    def root(x):
        parent.setdefault(x,x)
        while x!=parent[x]:parent[x]=parent[parent[x]];x=parent[x]
        return x
    for u,v in edges:
        a,b=root(u),root(v)
        if a!=b:parent[b]=a
    totals=co.Counter()
    for (u,v),l in edges.items():totals[root(u)]+=l
    return len(totals),max(totals.values(),default=0),sum(totals.values())
def direction(t):
    v=t.get('oneway')
    if v in ('yes','1','true','-1'):return 'explicit_oneway'
    if v in ('no','0','false'):return 'explicit_twoway'
    if v is None and (t.get('highway')=='motorway' or t.get('junction')=='roundabout'):return 'implicit_oneway'
    return 'unknown'
def main():
    p=R/'RU_ROADS_ATTRIBUTES_source.zip'; q=R/'RU_ROADS_V7_source.zip'
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        meta=json.loads(z.read('road_attributes_metadata.json')); rows=list(map(json.loads,z.read('road_attributes.jsonl').splitlines())); rel=json.loads(z.read('road_relations.json'))
    with zipfile.ZipFile(q) as z:
        g=json.loads(z.read('candidate_roads.geojson')); old=json.loads(z.read('road_extract_metadata.json'))
    assert meta['road_zip_sha256']==sha(q) and meta['pbf_sha256']==old['source_sha256']
    ways={x['id']:x for x in rows}; geo={f['properties']['osm_way_id']:f for f in g['features']}; ids=set(geo)
    assert len(ways)==len(rows) and len(geo)==len(g['features']) and ids=={i for i,w in ways.items() if w['in_original_extract']}
    assert len(ids)==meta['original_ways'] and len(ways)-len(ids)==meta['additional_relation_ways'] and len(rel)==meta['relation_count']
    all_members={m['ref'] for r in rel for m in r['members'] if m['type']=='w'}
    assert all_members-set(ways)==set(meta['missing_relation_way_ids'])
    by_ref=co.defaultdict(list); lengths={}; node_coords={}; coord_conflicts=0; node_edges={}
    for i,w in ways.items():
        f=geo.get(i); coords=f['geometry']['coordinates'] if f else w.get('coordinates'); nodes=w['nodes']
        if coords is None:continue
        c=np.asarray(coords,dtype=float); assert len(c)==len(nodes) and len(c)>1 and np.isfinite(c).all() and (abs(c[:,0])<=180).all() and (abs(c[:,1])<=90).all()
        for n,xy in zip(nodes,c):
            prev=node_coords.setdefault(n,tuple(xy)); coord_conflicts+=not np.allclose(prev,xy,atol=1e-6,rtol=0)
        seg=G.inv(c[:-1,0],c[:-1,1],c[1:,0],c[1:,1])[2]/1000; lengths[i]=float(sum(seg)); node_edges[i]={tuple(sorted((u,v))):float(l) for u,v,l in zip(nodes[:-1],nodes[1:],seg) if l>0 and u!=v}
        if f:
            assert w['tags']['highway']==f['properties']['highway']
            if not w['tags']['highway'].endswith('_link'):
                for ref in f['properties']['refs']:by_ref[ref].append(i)
    assert coord_conflicts==0
    evidence=pd.read_csv(R/'road_evidence_v7.csv').set_index('corridor')
    out=[]
    def summary(ref,group):
        s=co.Counter();edges={}; counts=co.Counter()
        for i in sorted(set(group)):
            w=ways[i];t=w['tags'];l=lengths[i];d=direction(t);s[d]+=l;counts[d]+=1;edges.update(node_edges[i]);s['total']+=l
            if t.get('lanes','').isdigit() and int(t['lanes'])>0:s['lane_tag_km']+=l;s['lane_km']+=l*int(t['lanes'])
            if t.get('maxspeed'):s['speed_tag_km']+=l
            if t.get('hgv'):s['hgv_tag_km']+=l
            if t.get('access'):s['access_tag_km']+=l
            if t.get('hgv') in ('no','private','destination','delivery') or t.get('access') in ('no','private','destination','delivery'):s['explicit_restriction_km']+=l
        n,b,total=components(edges);one=s['explicit_oneway']+s['implicit_oneway'];proxy=s['total']-.5*one
        pub=float(evidence.loc[ref,'published_km']) if ref in evidence.index else np.nan
        return dict(ref=ref,mainline_ways=len(set(group)),way_km=s['total'],explicit_oneway_km=s['explicit_oneway'],implicit_oneway_km=s['implicit_oneway'],explicit_twoway_km=s['explicit_twoway'],unknown_direction_km=s['unknown'],tagged_lane_way_km=s['lane_tag_km'],observed_lane_km=s['lane_km'],speed_tag_way_km=s['speed_tag_km'],hgv_tag_way_km=s['hgv_tag_km'],access_tag_way_km=s['access_tag_km'],explicit_restriction_way_km=s['explicit_restriction_km'],node_components=n,largest_component_km=b,node_unique_segment_km=total,paired_oneway_proxy_km=proxy,published_route_km=pub,proxy_to_published_ratio=proxy/pub if pub>0 else np.nan)
    for ref,group in sorted(by_ref.items()):out.append(summary(ref,group))
    union=summary('ALL',set().union(*map(set,by_ref.values())));out.append(union)
    pd.DataFrame(out).to_csv(R/'road_attributes_audit_v9.csv',index=False,float_format='%.9f')
    relrows=[]; ru_members=set(); extra=set(); other=set()
    for r in sorted(rel,key=lambda x:x['id']):
        network=r['tags'].get('network',''); m={v['ref'] for v in r['members'] if v['type']=='w'};present=m&ways.keys();usable={i for i in present if i in lengths}; added=usable-ids
        if network=='ru:national':ru_members|=m;extra|=added
        else:other|=m
        relrows.append(dict(relation_id=r['id'],refs=';'.join(r['refs']),network=network,name=r['tags'].get('name',''),way_members=len(m),present_way_members=len(present),missing_way_members=len(m-present),additional_geometry_ways=len(added),additional_geometry_km=sum(lengths[i] for i in added),status='Russian network tag; jurisdiction not verified' if network=='ru:national' else 'not included in Russian relation augmentation'))
    pd.DataFrame(relrows).to_csv(R/'road_relations_audit_v9.csv',index=False,float_format='%.9f')
    # Strictly diagnostic: add Russian-tagged relation-only main road classes, not links, proposed, construction or service.
    candidates={i for i in extra if ways[i]['tags'].get('highway') in ('motorway','trunk','primary','secondary','tertiary')}
    orig_main=set().union(*map(set,by_ref.values())); augmented=summary('ALL',orig_main|candidates)
    a=json.loads((R/'assumptions.json').read_text());rate=a['discount_rate'];life=a['catenary_life_y'];unit=a['catenary_capex_USD_km']*(rate/(1-(1+rate)**-life)+a['catenary_om_fraction'])/1e9
    cases=[('illustrative 15000 km',15000),('original ways paired-oneway proxy',union['paired_oneway_proxy_km']),('Russian-tagged relation augmented proxy',augmented['paired_oneway_proxy_km'])]
    pd.DataFrame([dict(case=k,diagnostic_route_km=l,annual_wire_cost_BUSD=l*unit,interpretation='Wire cost only; not validated centerline or selected route') for k,l in cases]).to_csv(R/'road_attribute_cost_v9.csv',index=False,float_format='%.9f')
    result=dict(attributes_zip_sha256=sha(p),road_zip_sha256=sha(q),reported_matching_pbf_sha256=meta['pbf_sha256'],pbf_independently_verified=False,original_ways=len(ids),additional_ways=len(ways)-len(ids),relations=len(rel),russian_network_relations=sum(r['tags'].get('network')=='ru:national' for r in rel),missing_relation_way_ids=len(all_members-set(ways)),missing_russian_network_way_ids=len(ru_members-set(ways)),node_coordinate_conflicts=int(coord_conflicts),russian_relation_additional_mainroad_ways=len(candidates),russian_relation_additional_mainroad_km=sum(lengths[i] for i in candidates),original=union,augmented=augmented,note='Direction-weighted proxy halves tagged one-way lengths without matching pairs; unknowns retained at full length. Not bounds. Relation tags do not establish national jurisdiction. Node graph undirected; no turn rules or legal routing. Original map retained; no additional geometry assigned to electrification.')
    for block in (union,augmented):
        for k in ('published_route_km','proxy_to_published_ratio'):
            if not np.isfinite(block[k]):block[k]=None
    (R/'road_attributes_summary_v9.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()

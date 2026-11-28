"""Reproducible cartography using bundled Natural Earth generalized boundary and OSM road ways.
Farm footprints are area-equivalent illustrative rectangles, not surveyed or leased plots.
"""
from pathlib import Path
import json, math
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Patch
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
from mpl_toolkits.basemap import Basemap
from pyproj import CRS, Transformer
from make_figures import save
R=Path(__file__).resolve().parent
SEA='#dceef4';LAND='#f1eddd';COAST='#72858b';BLUE='#1557a6';TEAL='#087e75';AQUA='#af4f8e';GREEN='#2e774c';ORANGE='#c28326';RED='#b74238'

def footprint(lon,lat,area):
    p=CRS.from_proj4(f'+proj=laea +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m'); inv=Transformer.from_crs(p,4326,always_xy=True); half=math.sqrt(area*10000)/2
    x=np.array([-half,half,half,-half,-half]); y=np.array([-half,-half,half,half,-half]); return np.array(inv.transform(x,y)).T

def make_areas():
    s=pd.read_csv(R/'seaweed_sites.csv'); water=Basemap(projection='cyl',resolution='i'); rows=[]; fs=[]
    for r in s.itertuples():
        if r.offshore_fraction<=0:continue
        for zone,area in [('offshore',r.offshore_fraction*100000),('nearshore',r.nearshore_fraction*10000)]:
            # Search separate rectangles in the broad zone, requiring sampled water points.
            center=(r.longitude,r.latitude)
            if zone=='nearshore': center=(r.longitude-.35/math.cos(math.radians(r.latitude)),r.latitude)
            options=[]
            for i in np.arange(-3,4)*.06:
                for j in np.arange(-3,4)*.06:
                    options.append((i*i+j*j,center[0]+i/max(.3,math.cos(math.radians(center[1]))),center[1]+j))
            for _,lon,lat in sorted(options):
                coords=footprint(lon,lat,area)
                lo,hi=coords.min(0),coords.max(0)
                if any(water.is_land(x,y) for x in np.linspace(lo[0],hi[0],7) for y in np.linspace(lo[1],hi[1],7)):continue
                if any(not (hi[0]<o['min_lon'] or lo[0]>o['max_lon'] or hi[1]<o['min_lat'] or lo[1]>o['max_lat']) for o in rows if o['site']==r.id):continue
                break
            else:raise RuntimeError('No coarse water-only rectangle for '+r.id+zone)
            row=dict(site=r.id,zone=zone,anchor=r.anchor,species=r.species,area_ha=area,lon=lon,lat=lat,min_lon=lo[0],max_lon=hi[0],min_lat=lo[1],max_lat=hi[1],status='illustrative area-equivalent footprint; coarse water mask only; no verified depth, ice, lease or nearshore distance');rows.append(row);fs.append({'type':'Feature','properties':row,'geometry':{'type':'Polygon','coordinates':[coords.tolist()]}})
    pd.DataFrame(rows).to_csv(R/'seaweed_farm_footprints_v14.csv',index=False);(R/'seaweed_farm_footprints_v14.geojson').write_text(json.dumps({'type':'FeatureCollection','features':fs},indent=2));return rows,fs

def geo_polys(geom):
    return geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]

def project_ring(m,r):
    xy=np.array(r); x,y=m(xy[:,0],xy[:,1]); return np.column_stack([x,y])

def national(ax):
    m=Basemap(projection='lcc',lat_1=45,lat_2=70,lat_0=63,lon_0=100,width=10000000,height=6100000,resolution='l',ax=ax)
    m.drawmapboundary(fill_color=SEA,linewidth=0);m.drawparallels([45,55,65,75],linewidth=.3,dashes=[2,4],color='#b4cbd3');m.drawmeridians(np.arange(20,201,20),linewidth=.3,dashes=[2,4],color='#b4cbd3')
    for f in json.loads((R/'russia_boundary_naturalearth.geojson').read_text())['features']:
        for poly in geo_polys(f['geometry']):
            ax.add_patch(Polygon(project_ring(m,poly[0]),closed=True,facecolor=LAND,edgecolor='#64776f',lw=.8,zorder=2))
            for hole in poly[1:]:ax.add_patch(Polygon(project_ring(m,hole),closed=True,facecolor=SEA,edgecolor='none',zorder=3))
    return m

def regional(ax,lon,lat,width,height):
    m=Basemap(projection='lcc',lat_1=45,lat_2=70,lat_0=lat,lon_0=lon,width=width,height=height,resolution='i',ax=ax);m.drawmapboundary(fill_color=SEA,linewidth=.7,color='#80959b');m.fillcontinents(color=LAND,lake_color=SEA);m.drawcoastlines(linewidth=.65,color=COAST);m.drawcountries(linewidth=.4,color=COAST);return m

def main():
    rows,fs=make_areas(); geo=json.loads((R/'candidate_roads.geojson').read_text());g=pd.read_csv(R/'geographic_regions.csv');sea=pd.read_csv(R/'seaweed_sites.csv')
    import sys
    if "--marine-only" not in sys.argv:
        fig=plt.figure(figsize=(15,10.5),facecolor='white');gs=fig.add_gridspec(2,1,height_ratios=[3.35,1],hspace=.08,left=.035,right=.965,top=.90,bottom=.07);ax=fig.add_subplot(gs[0]);m=national(ax)
        segments=[]
        for f in geo['features']:
            geom=f['geometry'];lines=[geom['coordinates']] if geom['type']=='LineString' else geom['coordinates'] if geom['type']=='MultiLineString' else []
            for line in lines:
                if len(line)>1:segments.append(project_ring(m,line))
        ax.add_collection(LineCollection(segments,colors='white',linewidths=2.5,zorder=3));ax.add_collection(LineCollection(segments,colors=BLUE,linewidths=1.6,zorder=4))
        colors={'crop':ORANGE,'forest':GREEN,'heat':RED,'excluded':'#8b8b8b','aquaculture':AQUA};marks={'crop':'s','forest':'^','heat':'D','excluded':'x','aquaculture':'o'}
        offsets={'C1':(-8,-15),'C2':(-14,1),'C3':(9,-12),'C4':(3,-13),'C5':(-7,9),'F1':(-12,10),'F2':(4,10),'F3':(3,10),'F4':(3,10),'F5':(3,-13),'F6':(15,9),'F7':(5,10),'H1':(-10,11),'H2':(0,12),'H3':(12,-5),'H4':(0,11),'H5':(0,11),'H6':(-14,-10),'A1':(-8,12),'A2':(-12,-12),'A3':(5,-16),'A4':(-16,10),'A5':(-17,-10),'A6':(10,8)}
        for r in g.itertuples():
            x,y=m(r.longitude,r.latitude);c=colors[r.category];mk=marks[r.category];ax.scatter(x,y,s=45,marker=mk,c=c,edgecolors='white' if mk!='x' else c,linewidths=.6,zorder=6);ax.annotate(r.id,(x,y),xytext=offsets.get(r.id,(0,10)),textcoords='offset points',ha='center',color=c,fontsize=9,fontweight='bold',bbox=dict(facecolor='white',alpha=.9,edgecolor='none',pad=.3),zorder=8)
        for f in fs:
            ax.add_patch(Polygon(project_ring(m,f['geometry']['coordinates'][0]),facecolor=TEAL,edgecolor='#014f47',lw=.8,zorder=6))
        for r in sea.itertuples():
            x,y=m(r.longitude,r.latitude);ax.scatter(x,y,s=75,marker='o',facecolors=TEAL if r.offshore_fraction else 'white',edgecolors=TEAL,lw=1.3,zorder=7); off={'S1':(9,8),'S2':(12,-10),'S3':(15,-7),'S4':(10,10),'S5':(-13,-12),'S6':(-10,-16),'S7':(13,0)}[r.id];ax.annotate(r.id,(x,y),xytext=off,textcoords='offset points',ha='center',fontsize=9,fontweight='bold',color=TEAL,zorder=8,bbox=dict(facecolor='white',alpha=.9,edgecolor='none',pad=.4))
        for text,lon,lat in [('EUROPEAN RUSSIA',38,61),('URAL',64,63),('SIBERIA',100,67),('FAR EAST',150,65),('ARCTIC OCEAN',104,80)]:
            x,y=m(lon,lat);ax.text(x,y,text,fontsize=11,color='#72817d',ha='center',va='center',fontweight='bold',alpha=.85,zorder=4)
        # Subtitle omitted to leave clear space for legend
        key=fig.add_subplot(gs[1]);key.axis('off');left=['C1 Rostov/Krasnodar • C2 Voronezh','C3 Saratov • C4 Altai • C5 Amur','F1 Karelia • F2 Arkhangelsk • F3 Urals','F4 Krasnoyarsk • F5 Irkutsk • F6 Far East','F7 Yakutia: excluded screen'];middle=['H1 Moscow • H2 Nizhny Novgorod • H3 Kazan','H4 Omsk • H5 Novosibirsk • H6 Khabarovsk','A1 Murmansk • A2 Karelia • A3 Astrakhan','A4 Krasnodar • A5 Primorye • A6 Sakhalin'];right=['S1 White Sea: 15,000 + 1,500 ha','S2 Primorye: 60,000 + 6,000 ha','S3 Sakhalin: 25,000 + 2,500 ha','S4–S7: research screens, zero allocated area','Farm footprints shown at scale in fig. S8.']
        for x,head,lines,c in [(0.01,'CROP & FOREST RESOURCES',left,GREEN),(.36,'HEAT HUBS & AQUACULTURE',middle,RED),(.72,'CONDITIONAL SEAWEED FARMS',right,TEAL)]:
            key.text(x,.98,head,color=c,fontsize=11,fontweight='bold',va='top');
            for i,t in enumerate(lines):key.text(x,.75-i*.145,t,fontsize=10,va='top')
        handles=[Line2D([0],[0],color=BLUE,lw=2,label='Candidate eHighway routes (not selected centrally)'),Line2D([0],[0],marker='D',color=RED,linestyle='None',label='Heat-demand hubs'),Line2D([0],[0],marker='s',color=ORANGE,linestyle='None',label='Crop residues'),Line2D([0],[0],marker='^',color=GREEN,linestyle='None',label='Managed forest'),Line2D([0],[0],marker='o',color=AQUA,linestyle='None',label='Aquaculture'),Line2D([0],[0],marker='o',color=TEAL,linestyle='None',label='Seaweed (conditional)')];fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,.955),ncol=3,frameon=False,fontsize=10)
        fig.suptitle('Fig. 2 | Russia: integrated transport, energy and coastal production',fontsize=19,fontweight='bold',y=.99);fig.text(.5,.015,'Generalized Natural Earth boundary; road geometry © OpenStreetMap contributors (ODbL). No foreign land depicted.\nSeaweed locations are conditional area-equivalent screens, not licensed farms. Central eHighway construction and seaweed acreage are zero.',ha='center',fontsize=9,color='#45525b');save(fig,R,'Fig2_System_Map')
    # Six-panel marine geography: regional context and actual area-equivalent offshore/nearshore rectangles at true map scale.
    fig,axs=plt.subplots(2,3,figsize=(15,10.5));fig.subplots_adjust(left=.025,right=.975,bottom=.13,top=.89,wspace=.10,hspace=.22);configs=[('White Sea / Onega Bay',36.0,64.7,240000,210000,'S1'),('Primorye / Sea of Japan',134.1,43.15,250000,200000,'S2'),('Southern Sakhalin / Aniva Bay',142.6,46.4,235000,190000,'S3'),('Barents and Baltic trial screens',32,65,1700000,1500000,None),('Black Sea trial screen',39,44.5,700000,420000,None),('Kamchatka Pacific shelf trial',159,53,850000,650000,None)]
    for ax,(title,lon,lat,w,h,site) in zip(axs.ravel(),configs):
        m=regional(ax,lon,lat,w,h);ax.set_title(title,loc='left',fontweight='bold',fontsize=12)
        for f in fs:
            if site!=f['properties']['site']:continue
            r=f['properties'];coords=project_ring(m,f['geometry']['coordinates'][0]);ax.add_patch(Polygon(coords,facecolor=TEAL if r['zone']=='offshore' else '#73c7aa',edgecolor='#07564f',lw=1.2,hatch='///' if r['zone']=='nearshore' else None,zorder=6)); x,y=m(r['lon'],r['lat']);ax.annotate(f"{r['zone']}\n{r['area_ha']:,.0f} ha",(x,y),xytext=(0,22 if r['zone']=='offshore' else -34),textcoords='offset points',ha='center',va='center',fontsize=10,fontweight='bold',color='#0a5750',bbox=dict(boxstyle='round,pad=.25',facecolor='white',edgecolor='#a3c5bf'),arrowprops=dict(arrowstyle='-',color=TEAL),zorder=8)
        if site is None:
            for r in sea[sea.offshore_fraction==0].itertuples():
                x,y=m(r.longitude,r.latitude)
                if m.xmin<x<m.xmax and m.ymin<y<m.ymax:ax.scatter(x,y,s=80,facecolor='white',edgecolor=TEAL,lw=1.5,zorder=5);ax.annotate(r.id,(x,y),xytext=(7,8),textcoords='offset points',color=TEAL,fontsize=10,fontweight='bold')
        for r in g[g.category=='aquaculture'].itertuples():
            x,y=m(r.longitude,r.latitude)
            if m.xmin<x<m.xmax and m.ymin<y<m.ymax:ax.scatter(x,y,s=45,color=AQUA,marker='^',zorder=5);ax.annotate(r.id,(x,y),xytext=(-9,-12),textcoords='offset points',color=AQUA,fontsize=9,fontweight='bold')
        ax.plot([.06*w,.06*w+50000],[.06*h,.06*h],color='#304754',lw=2,zorder=9);ax.text(.06*w+25000,.09*h,'50 km',ha='center',fontsize=8,color='#304754')
        if site:
            r=sea[sea.id==site].iloc[0];ax.text(.025,.975,r.species.replace('; ','\n'),transform=ax.transAxes,va='top',fontsize=9,color='#0a5750',bbox=dict(facecolor='white',edgecolor='none',alpha=.9))
    fig.suptitle('Fig. S8 | Conditional Russian seaweed farm footprints and species screens',fontsize=17,fontweight='bold',y=.975);fig.legend(handles=[Patch(facecolor=TEAL,label='Offshore fuel seaweed'),Patch(facecolor='#73c7aa',hatch='///',label='Separate nearshore screen'),Line2D([0],[0],marker='o',color=TEAL,markerfacecolor='white',ls='none',label='Trial only (no acreage)'),Line2D([0],[0],marker='^',color=AQUA,ls='none',label='Aquaculture anchor')],loc='lower center',bbox_to_anchor=(.5,.075),ncol=4,frameon=False,fontsize=10);fig.text(.5,.025,'Equal-area rectangles are illustrative geometry, not observed farms or suitable lease areas; coarse water-mask check only.\nNearshore distance, depth, ice, wave exposure and ecological capacity remain unverified.',ha='center',fontsize=9);save(fig,R,'FigS8_Marine_Map')

if __name__=='__main__':main()

"""Additional figures; all geographic symbols are research anchors, never claimed farm locations."""
from pathlib import Path
import json, argparse
import pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
try:
 from mpl_toolkits.basemap import Basemap # needed only for the map figures (Fig. 2, Fig. S8)
except ImportError:
 Basemap=None
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
from make_figures import save,base
ROOT=Path(__file__).resolve().parent

def regional(ax,lon,lat,width,height):
 m=Basemap(projection='lcc',lat_1=45,lat_2=65,lat_0=lat,lon_0=lon,width=width,height=height,resolution='l',ax=ax)
 m.drawmapboundary(fill_color='#e6f0f4');m.fillcontinents(color='#f5f2e9',lake_color='#e6f0f4');m.drawcoastlines(linewidth=.55,color='#65737b');m.drawcountries(linewidth=.6,color='#65737b');return m

def inside(m,x,y):return m.xmin<x<m.xmax and m.ymin<y<m.ymax

def roads(m,ax,geo,way):
 if geo.exists():
  obj=json.loads(geo.read_text());segments=[]
  for f in obj['features']:
   g=f['geometry'];lines=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
   for line in lines:
    if len(line)>1:
     p=np.array(line);x,y=m(p[:,0],p[:,1]);segments.append(np.column_stack([x,y]))
  ax.add_collection(LineCollection(segments,colors='#365b9d',linewidths=.8,zorder=3));return 'Road geometry: © OpenStreetMap contributors (ODbL 1.0); candidate ways only, not selected electrification' 
 for ref,g in way.groupby('ref',sort=False):
  if ref=='R254':
   chunks=[g[g.sequence<5],g[g.sequence>=9]]
  else:chunks=[g]
  for q in chunks:
   if len(q)<2:continue
   x,y=m(q.lon.values,q.lat.values);ax.plot(x,y,'--',lw=1.1,color='#365b9d',zorder=3,alpha=.88)
 return 'Dashed: candidate corridors, town-waypoint approximations (not surveyed road geometry)'

def main():
 p=argparse.ArgumentParser();p.add_argument('--roads',type=Path,default=ROOT/'candidate_roads.geojson');p.add_argument('--system-only',action='store_true');a=p.parse_args();g=pd.read_csv(ROOT/'geographic_regions.csv');w=pd.read_csv(ROOT/'road_waypoints.csv');sea=pd.read_csv(ROOT/'seaweed_sites.csv');cl=pd.read_csv(ROOT/'marine_species_screen.csv');
 fig=plt.figure(figsize=(14,12),layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[1.5,1.1],width_ratios=[1.4,1]);axs=[fig.add_subplot(gs[0,:]),fig.add_subplot(gs[1,0])];keyax=fig.add_subplot(gs[1,1]);m1=base(axs[0]);route_label=roads(m1,axs[0],a.roads,w);m2=regional(axs[1],43,55.5,3300000,2700000);roads(m2,axs[1],a.roads,w)
 colors={'crop':'#b77712','forest':'#26704a','heat':'#9e3540','excluded':'#666'};marks={'crop':'s','forest':'^','heat':'D','excluded':'x'}
 # Different offsets for closely placed symbols; national view focuses on east while inset covers west.
 offs={'C1':(-10,-13),'C2':(-15,-8),'C3':(8,-12),'C4':(0,-12),'C5':(-9,8),'F1':(-12,10),'F2':(0,9),'F3':(0,10),'F4':(0,10),'F5':(0,-11),'F6':(12,10),'F7':(0,10),'H1':(-8,9),'H2':(0,11),'H3':(10,9),'H4':(0,10),'H5':(0,10),'H6':(-12,-12)}
 for i,(ax,m) in enumerate(zip(axs,[m1,m2])):
  for r in g[g.category.isin(colors)].itertuples():
   x,y=m(r.longitude,r.latitude)
   if not inside(m,x,y):continue
   ax.scatter(x,y,s=42,marker=marks[r.category],color=colors[r.category],zorder=5,linewidths=.5,edgecolors='white' if r.category!='excluded' else None)
   if i==0 and r.longitude<55:continue
   off=offs[r.id];ax.annotate(r.id,(x,y),xytext=off,textcoords='offset points',ha='center',fontsize=8,fontweight='bold',color=colors[r.category],zorder=6,bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=.6))
  ax.set_title('A | National research geography' if i==0 else 'B | European Russia and Volga corridor detail',loc='left',fontweight='bold')
 handles=[Line2D([0],[0],marker=marks[k],color='none',markerfacecolor=v,markeredgecolor=v,label=l) for k,v,l in [('crop',colors['crop'],'C: crop residues'),('forest',colors['forest'],'F: managed forest screen'),('heat',colors['heat'],'H: heat-demand anchor'),('excluded',colors['excluded'],'F7: excluded permafrost screen')]]
 handles.append(Line2D([0],[0],color='#365b9d',linestyle='-' if a.roads.exists() else '--',label='OSM federal road candidates'))
 axs[0].legend(handles=handles,loc='lower right',fontsize=8,framealpha=.95);keyax.axis('off');keyax.set_title('C | Resource and heat-anchor key',loc='left',fontweight='bold');
 for i,r in enumerate(g[g.category.isin(colors)].itertuples()):
  keyax.text(.01,.98-i*.053,r.id,fontsize=8.5,color=colors[r.category],fontweight='bold',va='top');keyax.text(.12,.98-i*.053,r.anchor,fontsize=8.5,va='top')
 fig.suptitle('Fig. 2 | Russian regional resources and candidate eHighway corridors',fontweight='bold',fontsize=15)
 fig.text(.5,.005,route_label+'\nSymbols indicate regional anchors; no acreage, reactor sites or line-km assigned. See geographic_regions.csv for key. Generalized boundaries.',ha='center',fontsize=8)
 fig.get_layout_engine().set(rect=(0,.045,1,.95));save(fig,ROOT,'Fig2_System_Map')
 if a.system_only:return
 # Marine: three map panels and a readable full-width species table.
 fig=plt.figure(figsize=(13,9.5),layout='constrained');gs=fig.add_gridspec(2,3,height_ratios=[1.15,1]);configs=[('Northwest',32,65,2000000,1700000),('Pacific',143,48,3200000,2400000),('Southern seas',43,45,2100000,1400000)]
 for idx,(title,lon,lat,width,height) in enumerate(configs):
  ax=fig.add_subplot(gs[0,idx]);m=regional(ax,lon,lat,width,height);ax.set_title(title,loc='left',fontweight='bold')
  for r in sea.itertuples():
   x,y=m(r.longitude,r.latitude)
   if inside(m,x,y):
    ax.scatter(x,y,s=80,marker='o',facecolors='#17796e' if r.offshore_fraction else 'none',edgecolors='#17796e',zorder=5);ax.annotate(r.id,(x,y),xytext=((-12,10) if r.id=='S7' else (8,8)),textcoords='offset points',fontsize=10,color='#14574e',fontweight='bold')
  for r in g[g.category=='aquaculture'].itertuples():
   x,y=m(r.longitude,r.latitude)
   if inside(m,x,y):
    ax.scatter(x,y,s=50,marker='^',color='#aa6536',zorder=5);ax.annotate(r.id,(x,y),xytext=((-20,10) if r.id=='A6' else (-9,-13)),textcoords='offset points',fontsize=9,color='#884b26',fontweight='bold')
 ax=fig.add_subplot(gs[1,:]);ax.axis('off');left=[f'{r.id}  {r.anchor}\n     {r.species}' for r in sea.itertuples()];right=[f'{r.id}  {r.anchor}\n     {r.species_or_feedstock}' for r in g[g.category=='aquaculture'].itertuples()]
 ax.text(.01,.99,'Seaweed: filled = conditional farm area; open = trial screen only',fontweight='bold',fontsize=10,va='top',color='#14574e');ax.text(.52,.99,'Seafood: regional production/species anchors',fontweight='bold',fontsize=10,va='top',color='#884b26')
 for k,t in enumerate(left):ax.text(.01,.89-k*.124,t,fontsize=9,va='top')
 for k,t in enumerate(right):ax.text(.52,.89-k*.124,t,fontsize=9,va='top')
 fig.suptitle('Fig. S8 | Russian coastal species and aquaculture screening geography',fontweight='bold',fontsize=15);fig.text(.5,.005,'Broad regional anchors, not licensed farm sites. Arctic ice-bound and Caspian waters receive no offshore fuel-seaweed allocation.\nSST observations and conditional area/yield assumptions are in marine_species_screen.csv; salinity and ice validation outstanding.',ha='center',fontsize=8);fig.get_layout_engine().set(rect=(0,.04,1,.95));save(fig,ROOT,'FigS8_Marine_Map')
 # nutrient balances
 d=pd.read_csv(ROOT/'nutrient_balance.csv');c=d[d.scenario=='central'].set_index('element');q=d[d.scenario=='qualified_pyrolysis_soil_carbon'].set_index('element');fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout='constrained');cols=['aqueous_digestate','hydrochar','upgraded_biochar','ft_ash','pyrolysis_stable_C_Mt','external_replacement_Mt'];labels=['HTL aqueous digestate','Hydrochar','Upgraded biochar','FT ash','Methane-derived stable C','External replacement'];colors=['#438ca2','#a87747','#5e7251','#9a9a9a','#40434a','#bdb2df'];x=np.arange(3);bottom=np.zeros(3)
 for k,l,col in zip(cols,labels,colors):
  vals=c.loc[list('NPK'),k].values*1000;axs[0].bar(x,vals,bottom=bottom,color=col,label=l);bottom+=vals
 axs[0].scatter(x,c.loc[list('NPK'),'removed_Mt']*1000,marker='_',s=350,color='black',zorder=6);axs[0].set_xticks(x,['N','P','K']);axs[0].set_ylabel('Thousand tonnes of element / year');axs[0].set_title('A | Elemental nutrients: central',loc='left',fontweight='bold');bottom=np.zeros(2)
 for k,l,col in zip(cols,labels,colors):
  vals=np.array([c.loc['stable_C',k],q.loc['stable_C',k]]);axs[1].bar([0,1],vals,bottom=bottom,color=col,label=l);bottom+=vals
 axs[1].scatter([0,1],[c.loc['stable_C','removed_Mt'],q.loc['stable_C','removed_Mt']],marker='_',s=350,color='black',zorder=6);axs[1].set_xticks([0,1],['Central','Qualified methane C']);axs[1].set_ylabel('Million tonnes stable C / year');axs[1].set_title('B | Soil carbon replacement',loc='left',fontweight='bold');axs[1].legend(loc='upper left',bbox_to_anchor=(1.01,1),fontsize=8);fig.suptitle('Fig. 4 | Conditional nutrient and stable-carbon balance',fontweight='bold');save(fig,ROOT,'Fig4_Nutrient_Balance')
if __name__=='__main__':main()

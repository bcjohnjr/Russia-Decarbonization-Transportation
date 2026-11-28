"""Data-driven Russia-only poster; no invented eHighway alignments or commissioned sites."""
from pathlib import Path
import json
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon,Patch
from matplotlib.collections import LineCollection
from maps_v14 import national,project_ring
from make_figures import save
R=Path(__file__).resolve().parent
C={'crop':'#b97918','forest':'#236540','heat':'#c63934','excluded':'#8c9498','aquaculture':'#8d3d8d'}
M={'crop':'s','forest':'^','heat':'o','excluded':'x','aquaculture':'D'}
def run():
 g=pd.read_csv(R/'geographic_regions.csv');sea=pd.read_csv(R/'seaweed_sites.csv');fs=json.loads((R/'seaweed_farm_footprints_v14.geojson').read_text())['features'];geo=json.loads((R/'candidate_roads.geojson').read_text())['features']
 fig=plt.figure(figsize=(15,10.5),facecolor='white'); ax=fig.add_axes([.035,.34,.93,.55]);m=national(ax)
 seg=[]
 for f in geo:
  t=f['geometry'];lines=[t['coordinates']] if t['type']=='LineString' else t['coordinates'] if t['type']=='MultiLineString' else []
  for line in lines:
   if len(line)>1:seg.append(project_ring(m,line))
 ax.add_collection(LineCollection(seg,colors='white',linewidths=3.0,zorder=3));ax.add_collection(LineCollection(seg,colors='#1462d2',linewidths=1.95,zorder=4))
 # Keep geographic markers exact; offset text only. Marker pairs at shared anchors use distinct rings.
 offsets={'C1':(-13,-20),'C2':(-17,5),'C3':(4,-17),'C4':(2,-16),'C5':(-6,13),'F1':(5,18),'F2':(-16,21),'F3':(4,13),'F4':(3,14),'F5':(3,-16),'F6':(17,12),'F7':(6,12),'H1':(-15,11),'H2':(0,13),'H3':(13,-6),'H4':(0,14),'H5':(0,15),'H6':(-18,-12),'A1':(-13,15),'A2':(-14,-15),'A3':(7,-14),'A4':(-15,9),'A5':(-17,-12),'A6':(12,9)}
 def label(code,x,y,offset,color):ax.annotate(code,(x,y),xytext=offset,textcoords='offset points',ha='center',va='center',fontsize=9,fontweight='bold',color=color,bbox=dict(facecolor='white',alpha=.95,edgecolor='none',pad=.35),zorder=10)
 for r in g.itertuples():
  x,y=m(r.longitude,r.latitude);c=C[r.category];mk=M[r.category]
  if r.category=='heat':ax.scatter(x,y,s=160,marker='o',facecolors='none',edgecolors='#ae8734',linewidths=1.1,zorder=5)
  ax.scatter(x,y,s=65 if r.category!='heat' else 74,marker=mk,c=c,edgecolors='white' if mk!='x' else c,linewidths=.75,zorder=6);label(r.id,x,y,offsets[r.id],c)
 # Actual geometry for conditional offshore and nearshore farms (very small nationally); square symbols exaggerated for visibility.
 for f in fs:ax.add_patch(Polygon(project_ring(m,f['geometry']['coordinates'][0]),facecolor='#168c80',edgecolor='#005b55',lw=.8,zorder=6))
 for r in sea.itertuples():
  x,y=m(r.longitude,r.latitude);mk='s' if r.offshore_fraction else 'o';ax.scatter(x,y,s=105 if r.offshore_fraction else 62,marker=mk,facecolors='#168c80' if r.offshore_fraction else 'white',edgecolors='#00675e',linewidths=1.2,zorder=7);label(r.id,x,y,{'S1':(20,-19),'S2':(18,-12),'S3':(17,-8),'S4':(12,11),'S5':(-18,-12),'S6':(-10,-19),'S7':(15,1)}[r.id],'#00675e')
 # Hemp candidates are screening regions, not regional area allocations. Only Pre-Urals has specific cultivar evidence.
 for code,lon,lat,off in [('P1',39.18,51.67,(-20,-12)),('P2',46.03,51.53,(14,9)),('P3',56.25,58.01,(-5,17))]:
  x,y=m(lon,lat);ax.scatter(x,y,s=230,marker='*',facecolor='none',edgecolor='#b47713',lw=.6,zorder=7);label(code,x,y,off,'#805510')
 for t,lon,lat in [('URAL',67,65),('SIBERIA',101,70),('FAR EAST',151,66),('ARCTIC OCEAN',104,80)]:
  x,y=m(lon,lat);ax.text(x,y,t,color='#617e83',fontsize=11,fontweight='bold',ha='center',zorder=3)
 fig.text(.5,.96,'Fig. 2 | RUSSIA: Integrated transport, energy and food production',ha='center',fontsize=21,fontweight='bold',color='#173344');fig.text(.5,.925,'Conditional 2050 resource geography • actual OSM candidate roads • food and fuel feedstocks',ha='center',fontsize=11,color='#405d68')
 handles=[Line2D([0],[0],color='#1462d2',lw=2.8,label='Candidate eHighways'),Line2D([0],[0],marker='o',color=C['heat'],ls='none',label='Reactor / process-heat demand anchor'),Line2D([0],[0],marker='o',markerfacecolor='none',markeredgecolor='#ae8734',ls='none',label='Greenhouse / drying co-location screen'),Line2D([0],[0],marker='^',color=C['forest'],ls='none',label='Managed forest / thinning'),Line2D([0],[0],marker='s',color=C['crop'],ls='none',label='Agriculture / crop residues'),Line2D([0],[0],marker='*',color='#d78f18',ls='none',label='Hemp regional screen'),Line2D([0],[0],marker='D',color=C['aquaculture'],ls='none',label='Seafood / aquaculture'),Line2D([0],[0],marker='s',color='#168c80',ls='none',label='Conditional seaweed farm'),Line2D([0],[0],marker='o',markerfacecolor='white',markeredgecolor='#00675e',ls='none',label='Seaweed trial only')]
 fig.legend(handles=handles,ncol=3,loc='upper center',bbox_to_anchor=(.5,.326),frameon=False,fontsize=9,columnspacing=1.3,handletextpad=.5)
 # Three keys make dense western geography legible without placing names over road lines.
 columns=[(.045,'LAND & FEEDSTOCKS', '#236540',['F1 Karelia • F2 Arkhangelsk • F3 Urals','F4 Krasnoyarsk • F5 Irkutsk • F6 Far East','F7 Yakutia: excluded screen','C1 Rostov/Krasnodar • C2 Voronezh • C3 Saratov','C4 Altai • C5 Amur','P1 Chernozem • P2 Volga • P3 Pre-Urals']),(.38,'REACTOR HEAT & FOOD', '#a3322b',['H1 Moscow • H2 Nizhny Novgorod • H3 Kazan','H4 Omsk • H5 Novosibirsk • H6 Khabarovsk','A1 Murmansk • A2 Karelia • A3 Astrakhan','A4 Krasnodar • A5 Primorye • A6 Sakhalin','Heat cascade: pyrolysis → process heat →','drying, greenhouses and seafood']),(.71,'MARINE PRODUCTION', '#00675e',['S1 White Sea: 15,000 + 1,500 ha','S2 Primorye: 60,000 + 6,000 ha','S3 Sakhalin: 25,000 + 2,500 ha','S4 Barents • S5 Baltic • S6 Black Sea','S7 Kamchatka: trial only; no acreage','Grid Harvester retained for all modeled farms'])]
 for xx,head,c,lines in columns:
  fig.text(xx,.204,head,fontsize=11,fontweight='bold',color=c)
  for i,t in enumerate(lines):fig.text(xx,.182-i*.022,t,fontsize=9.0,color='#273d47')
 fig.text(.5,.031,'Generalized Natural Earth boundary; road geometry © OpenStreetMap contributors (ODbL). No foreign land depicted. Farm symbols enlarged for visibility; actual conditional footprints in Fig. S8.\nAll hubs, forests, farms and hemp regions are screening anchors, not commissioned facilities or verified harvest parcels. Central eHighway construction and seaweed acreage are zero.',ha='center',fontsize=8.3,color='#52646e')
 save(fig,R,'Fig2_System_Map')
if __name__=='__main__':run()

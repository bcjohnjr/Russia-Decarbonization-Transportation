"""Rebuild 600-dpi figures. Basemap generalized coastlines/borders; no invented road geometries."""
from pathlib import Path
import argparse, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
try:
 from mpl_toolkits.basemap import Basemap # needed only for the map figures (Fig. 2, Fig. S8)
except ImportError:
 Basemap=None
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent
plt.rcParams.update({'font.size':10,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False})
def save(fig, out, name):
 fig.savefig(out/(name+'.png'),dpi=600,bbox_inches='tight',pad_inches=.18);fig.savefig(out/(name+'.tiff'),dpi=600,bbox_inches='tight',pad_inches=.18,pil_kwargs={'compression':'tiff_lzw'});plt.close(fig)
def base(ax):
 m=Basemap(projection='lcc',lat_1=45,lat_2=70,lat_0=63,lon_0=100,width=10000000,height=6100000,resolution='l',ax=ax)
 m.drawmapboundary(fill_color='#e9f4f8');m.fillcontinents(color='#f1eee7',lake_color='#e9f4f8');m.drawcoastlines(linewidth=.48,color='#647078');m.drawcountries(linewidth=.5,color='#626c77');m.drawparallels([45,55,65,75],linewidth=.25,dashes=[2,4],color='#a6adb0');m.drawmeridians(np.arange(20,201,20),linewidth=.25,dashes=[2,4],color='#a6adb0');return m

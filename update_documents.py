"""Build Word research drafts from the corresponding Markdown sources."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
ROOT=Path(__file__).resolve().parent

def build(src,dst):
 d=Document(); sec=d.sections[0];sec.page_width=Inches(8.27);sec.page_height=Inches(11.69);sec.top_margin=Inches(1);sec.bottom_margin=Inches(1);sec.left_margin=Inches(1);sec.right_margin=Inches(1)
 if src.name=='manuscript.md':
  from docx.oxml.ns import qn
  ln=OxmlElement('w:lnNumType');ln.set(qn('w:countBy'),'1');ln.set(qn('w:restart'),'continuous');sec._sectPr.append(ln)
 normal=d.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(12);normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;normal.paragraph_format.space_after=Pt(6);normal.paragraph_format.line_spacing=1.0
 for name in ['Title','Heading 1','Heading 2']:
  st=d.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0);st.font.bold=True;st.font.size=Pt(16 if name=='Title' else 12);st.paragraph_format.keep_with_next=True
 d.styles['Title'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
 refs=False; table=[]
 def flush():
  rows=[[c.strip() for c in r.strip('|').split('|')] for r in table if not set(r.replace('|','').strip())<=set('-: ')]
  if rows:
   t=d.add_table(rows=len(rows),cols=len(rows[0]));t.style='Table Grid';t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
   for i,r in enumerate(rows):
    for j,v in enumerate(r):
     cell=t.cell(i,j);cell.text='';run=cell.paragraphs[0].add_run(v);run.font.size=Pt(10);run.bold=(i==0);cell.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.LEFT;cell.paragraphs[0].paragraph_format.line_spacing=1.0;cell.paragraphs[0].paragraph_format.space_after=Pt(3)
  table.clear()
 for line in src.read_text(encoding='utf-8').splitlines():
  line=line.strip()
  if line.startswith('|'):table.append(line);continue
  if table:flush()
  if not line:continue
  line=line.replace('`','')
  if line.startswith('# '):p=d.add_paragraph(line[2:],'Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
  elif line.startswith('## '):
   refs=line[3:].startswith('References');d.add_paragraph(line[3:],'Heading 1')
  elif line.startswith('**') and line.endswith('**'):
   p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run(line[2:-2]).bold=True
  else:
   p=d.add_paragraph(line.replace('**',''))
   if refs:
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT;p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1.0
   if line.startswith(('¹ Independent','² Technical','³ University','*Correspondence:','Research Article')):p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.line_spacing=1.0
   # Avoid splitting reference numbers across pages if short.
   if len(line)<120:p.paragraph_format.keep_together=True
 if table:flush()
 from PIL import Image
 pattern='Fig[1-4]_*' if src.name=='manuscript.md' else 'FigS*_*'
 candidates={f.stem:f for f in ROOT.glob(pattern+'.tiff')}
 candidates.update({f.stem:f for f in ROOT.glob(pattern+'.png')})
 figures=sorted(candidates.values(),key=lambda f:int(f.stem.split('_')[0][3:].lstrip('S')))
 for fig in figures:
  num=fig.stem.split('_')[0].replace('Fig','Fig. ');p=d.add_paragraph(num+' | '+fig.stem.split('_',1)[1].replace('_',' '),'Heading 2');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.page_break_before=True
  from io import BytesIO
  with Image.open(fig) as im:
   w,h=im.size; width=min(6.20,7.35*w/h); im.thumbnail((int(width*240),int(7.35*240))); buf=BytesIO(); im.convert('RGB').save(buf,format='PNG'); buf.seek(0)
  p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.line_spacing=1;p.paragraph_format.space_after=Pt(0);p.add_run().add_picture(buf,width=Inches(width))
 if src.name!='manuscript.md':
  d.add_page_break(); p=d.add_paragraph('Grid Harvester | Author-provided engineering reference','Heading 2');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
  for filename in ['Grid_Harvester_Original_Schematic.jpg','Grid_Harvester_Original_Energy_Chart.jpg']:
   if filename.startswith('Grid_Harvester_Original_Energy'):d.add_page_break()
   with Image.open(ROOT/filename) as im:
    w,h=im.size; width=min(6.20,7.35*w/h)
   p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.line_spacing=1;p.add_run().add_picture(str(ROOT/filename),width=Inches(width))
   d.add_paragraph('Author-provided reference image; original resolution retained. Modeled calculations and assumptions are in section S19.')
 footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER;footer.add_run('Russia transportation decarbonization').font.size=Pt(9)
 d.save(dst)
if __name__=='__main__':
 build(ROOT/'manuscript.md',ROOT/'Manuscript_Russia_V17.docx');build(ROOT/'supplementary_methods.md',ROOT/'Supplementary_Methods_Russia_V17.docx')

"""Verify the complete release after applying the differential ZIP."""
from pathlib import Path
import hashlib,sys
r=Path(__file__).resolve().parent
bad=[];n=0
for line in (r/'MANIFEST.sha256').read_text(encoding='utf-8').splitlines():
    if not line.strip():continue
    expected,name=line.split('  ',1);p=r/name;n+=1
    if not p.is_file():bad.append(f'MISSING {name}')
    elif hashlib.sha256(p.read_bytes()).hexdigest()!=expected:bad.append(f'DIFFERENT {name}')
for name in ['Manuscript_Russia_V14.docx','Supplementary_Methods_Russia_V14.docx','Manuscript_Russia_V15.docx','Supplementary_Methods_Russia_V15.docx']:
    if (r/name).exists():bad.append(f'SUPERSEDED manuscript file: {name}')
if bad:print('\n'.join(bad));sys.exit(1)
print(f'PASS: {n} V16 release file hashes; no superseded manuscript DOCX files')

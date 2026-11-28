"""Verify the expected GitHub scientific release, before regenerating outputs.
Unchanged PNG duplicates are optional; publication TIFFs are required.
"""
from pathlib import Path
import hashlib,sys
r=Path(__file__).resolve().parent
bad=[];n=0
for line in (r/'MANIFEST.sha256').read_text(encoding='utf-8').splitlines():
 if not line.strip():continue
 expected,name=line.split('  ',1);p=r/name;n+=1
 if not p.is_file():bad.append(f'MISSING {name}')
 elif hashlib.sha256(p.read_bytes()).hexdigest()!=expected:bad.append(f'DIFFERENT {name}')
if bad:print('\n'.join(bad));sys.exit(1)
print(f'PASS: {n} V17 release file hashes')

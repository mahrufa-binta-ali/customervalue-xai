"""Embed aggregate real-data outputs in README; review provenance before committing."""
from pathlib import Path
import json
import re
root=Path(__file__).resolve().parent
out=root/'results'
audit=json.loads((out/'data_audit.json').read_text())
if audit['raw_rows']!=541909:
    raise SystemExit('Expected original UCI workbook row count (541,909). Check provenance; do not publish synthetic data.')
summary=(out/'SUMMARY.md').read_text(encoding='utf-8')
summary=re.sub(r'!\[([^\]]+)\]\(([^)]+\.png)\)',r'![\1](results/\2)',summary)
summary=summary.replace('# Observed experiment results','### Observed experiment results',1)
summary=re.sub(r'^## (.+)$',r'#### \1',summary,flags=re.M)
p=root/'README.md';doc=p.read_text(encoding='utf-8');start='<!-- RESULTS_START -->';end='<!-- RESULTS_END -->'
if doc.count(start)!=1 or doc.count(end)!=1:raise SystemExit('Missing result markers')
a=doc.index(start)+len(start);b=doc.index(end)
p.write_text(doc[:a]+'\n\n'+summary+'\n'+doc[b:],encoding='utf-8')
print('README updated. Check the figures, source provenance and interpretation before publishing.')

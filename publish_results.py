"""Refresh a generated results report without overwriting the curated README."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'results'
EXPECTED_SHA = '43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d'

def main():
    audit = json.loads((OUT / 'data_audit.json').read_text(encoding='utf-8'))
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    if audit['raw_rows'] != 541909 or manifest.get('sha256') != EXPECTED_SHA:
        raise SystemExit('Input does not match the documented workbook. Review provenance before publishing.')
    summary = (OUT / 'SUMMARY.md').read_text(encoding='utf-8')
    for name in re.findall(r'!\[[^\]]+\]\(([^)]+\.png)\)', summary):
        if not (OUT / name).is_file():
            raise SystemExit(f'Missing figure: {name}')
    # The report stays beside the PNGs, so relative links remain valid.
    report = OUT / 'BENCHMARK_REPORT.md'
    report.write_text(summary, encoding='utf-8')
    print(f'Wrote {report}. The curated README was not changed.')
    print('If you reran the experiment, reconcile any changed results with README.md and regenerate the additional decision charts.')

if __name__ == '__main__':
    main()

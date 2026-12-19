"""Small reproducible fixture, not a production accuracy benchmark."""
import csv
import json
from pathlib import Path
from app.agent import run_quality
root = Path(__file__).resolve().parents[1]
with (root/'data/ventas_demo.csv').open(encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
result = run_quality(rows)
expected = json.loads((root/'data/expected.json').read_text())
actual_changed = {c['line'] for c in result['changes']}
expected_changed = set(expected['corrected_lines'])
report = {'mode': result['mode'], 'rows': len(rows), 'ready': result['after']['ready'],
          'quarantine': result['after']['quarantine'], 'changed_lines': sorted(actual_changed),
          'unexpected_changed_lines': sorted(actual_changed - expected_changed),
          'expected_changed_lines_not_changed': sorted(expected_changed - actual_changed),
          'unchanged_clean_rows': sum(result['rows'][i-2] == rows[i-2] for i in expected['unchanged_clean_lines'])}
report['fixture_passed'] = (report['ready'] == expected['ready_after'] and report['quarantine'] == expected['quarantine_after']
                            and actual_changed == expected_changed and report['unchanged_clean_rows'] == 4)
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(0 if report['fixture_passed'] else 1)

import csv
import json
from pathlib import Path
from app.agent import run_quality
from app.quality import validate, transform_rows

ROOT = Path(__file__).resolve().parents[1]

def sample(name='ventas_demo.csv'):
    with (ROOT / 'data' / name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))

def test_known_errors_and_clean_rows():
    original = sample()
    frozen = json.dumps(original)
    result = run_quality(original)
    expected = json.loads((ROOT / 'data/expected.json').read_text())
    assert len(result['findings']) == expected['rows']
    assert result['after']['ready'] == expected['ready_after']
    assert result['after']['quarantine'] == expected['quarantine_after']
    assert {c['line'] for c in result['changes']} == set(expected['corrected_lines'])
    assert json.dumps(original) == frozen  # Raw rows never changed.
    for line in expected['unchanged_clean_lines']:
        assert result['rows'][line - 2] == original[line - 2]
    assert result['rows'][8]['total'] == '41.00'  # Do not overwrite a conflicting value.
    assert all('duplicate_id' in result['findings'][i]['issues'] for i in (3, 4))

def test_second_analysis_makes_no_extra_changes():
    first = run_quality(sample())
    second = run_quality(first['rows'])
    assert second['rows'] == first['rows']
    assert second['changes'] == []

def test_clean_dataset_is_untouched():
    rows = sample('ventas_limpias.csv')
    result = run_quality(rows)
    assert result['after']['ready'] == 2
    assert result['changes'] == []

def test_invalid_numbers_and_ambiguous_separators_are_quarantined():
    for price in ['NaN', 'Infinity', '1,234', '1.234,50', '=1+1', '999999999999999']:
        row = dict(sample()[0], unit_price=price)
        result = run_quality([row])
        assert result['after']['quarantine'] == 1

def test_unknown_tool_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        transform_rows.invoke({'rows': sample(), 'action': 'execute_sql'})

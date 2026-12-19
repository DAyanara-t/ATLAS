"""Deterministic validation; no LLM decides whether a row is fit to publish."""
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from copy import deepcopy
from langchain_core.tools import tool

COLUMNS = ['sale_id', 'branch', 'date', 'sku', 'quantity', 'unit_price', 'total']
CATALOG = {'P001': 'Arroz 5 kg', 'P002': 'Aceite 1 L', 'P003': 'Azúcar 1 kg'}
BRANCHES = {'LIMA', 'CUSCO', 'AREQUIPA'}
ACTIONS = ['trim_text', 'normalize_date', 'normalize_decimal', 'normalize_codes', 'fill_missing_total']

def money(value):
    text = str(value)
    if not re.fullmatch(r'\d{1,10}(\.\d{1,2})?', text):
        raise ValueError('Importe inválido o fuera de rango')
    return Decimal(text)

def iso_date(value):
    return datetime.strptime(value, '%Y-%m-%d').strftime('%Y-%m-%d') == value

def validate(rows):
    ids = Counter(r.get('sale_id', '') for r in rows)
    results = []
    for index, row in enumerate(rows, 2):
        issues = []
        sid = row.get('sale_id', '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', sid):
            issues.append('invalid_sale_id')
        if sid and ids[sid] > 1:
            issues.append('duplicate_id')  # All conflicting rows stay in quarantine.
        if row.get('branch') not in BRANCHES:
            issues.append('unknown_branch')
        if row.get('sku') not in CATALOG:
            issues.append('unknown_sku')
        try:
            if not iso_date(row.get('date', '')):
                issues.append('invalid_date')
        except (ValueError, TypeError):
            issues.append('invalid_date')
        q = row.get('quantity', '')
        if not re.fullmatch(r'[1-9]\d{0,8}', q):
            issues.append('invalid_quantity')
        try:
            p = money(row.get('unit_price', ''))
            total = money(row.get('total', ''))
            if re.fullmatch(r'[1-9]\d{0,8}', q) and p * int(q) != total:
                issues.append('total_mismatch')
        except (ValueError, InvalidOperation):
            issues.append('invalid_money')
        results.append({'line': index, 'data': row, 'issues': issues, 'status': 'quarantine' if issues else 'ready'})
    return results

@tool
def transform_rows(rows: list[dict], action: str) -> dict:
    """Apply one allowlisted reversible data normalization and report every cell change."""
    if action not in ACTIONS:
        raise ValueError('Transformación no permitida')
    output = deepcopy(rows)
    changes = []
    for index, row in enumerate(output, 2):
        before = dict(row)
        if action == 'trim_text':
            for key in COLUMNS:
                row[key] = row.get(key, '').strip()
        elif action == 'normalize_codes':
            for key in ['branch', 'sku']:
                row[key] = row.get(key, '').upper()
        elif action == 'normalize_date':
            value = row.get('date', '')
            # CSV contract is DD/MM/YYYY; ambiguous alternative formats are not inferred.
            try:
                if re.fullmatch(r'\d{2}/\d{2}/\d{4}', value):
                    row['date'] = datetime.strptime(value, '%d/%m/%Y').strftime('%Y-%m-%d')
            except ValueError:
                pass
        elif action == 'normalize_decimal':
            for key in ['unit_price', 'total']:
                value = row.get(key, '')
                # No thousands separators are accepted: "1,234" stays quarantined.
                if re.fullmatch(r'\d{1,10},\d{1,2}', value):
                    row[key] = value.replace(',', '.')
        elif action == 'fill_missing_total' and row.get('total') == '':
            try:
                q = row.get('quantity', '')
                if re.fullmatch(r'[1-9]\d{0,8}', q):
                    total = money(row.get('unit_price', '')) * int(q)
                    money(str(total))  # Enforce the destination's precision limit.
                    row['total'] = f'{total:.2f}'
            except (ValueError, InvalidOperation):
                pass
        for key in COLUMNS:
            if before.get(key, '') != row.get(key, ''):
                changes.append({'line': index, 'column': key, 'before': before.get(key, ''), 'after': row[key], 'action': action})
    return {'rows': output, 'changes': changes}

def candidates(rows):
    return [a for a in ACTIONS if transform_rows.invoke({'rows': rows, 'action': a})['changes']]

def profile(rows):
    findings = validate(rows)
    return {'rows': len(rows), 'ready': sum(not x['issues'] for x in findings),
            'quarantine': sum(bool(x['issues']) for x in findings),
            'issues': dict(Counter(i for x in findings for i in x['issues'])),
            'available_actions': candidates(rows)}

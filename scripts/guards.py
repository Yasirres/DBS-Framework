"""Pure reference checks. This module cannot issue requests or authorize a write."""
import csv
from decimal import Decimal
from fractions import Fraction
import io
import re


def write_decision(state, *, original_id, lookup_id, original_key, retry_key,
                   authorized, remaining):
    """Apply only to an authoritative lookup. Map unavailable or stale data to unknown."""
    if not isinstance(original_id, str) or not original_id.strip() or original_id != lookup_id:
        return 'hold'
    if state == 'succeeded':
        return 'reuse'
    if state != 'not_executed' or authorized is not True:
        return 'hold'
    if type(remaining) is not int or remaining <= 0:
        return 'hold'
    if not isinstance(original_key, str) or not original_key.strip() or original_key != retry_key:
        return 'hold'
    return 'retry'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def quantity_reference(source):
    """Strict oracle for the item,qty fixture. Never evaluate untrusted programs."""
    source = source.removeprefix('\ufeff').rstrip('\r\n')
    reader = csv.reader(io.StringIO(source, newline=''), strict=True)
    require(next(reader, None) == ['item', 'qty'], 'wrong CSV header')
    groups, rejected = {}, []
    total = Fraction(0)
    while True:
        line = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            break
        require(len(row) == 2 and row[0].strip(), 'malformed CSV record')
        label, qty = (cell.strip() for cell in row)
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', qty):
            rejected.append(line)
            continue
        number = Fraction(Decimal(qty))
        groups[label] = groups.get(label, Fraction(0)) + number
        total += number
    require(total == sum(groups.values()), 'unreconciled rows')
    return dict(status='partial' if rejected else 'complete', groups=groups,
                total=total, errors=rejected)

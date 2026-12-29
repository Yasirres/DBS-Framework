#!/usr/bin/env python3
"""Prepare blind trials and score reviewed evidence. No network or publishing."""
import argparse
import csv
from decimal import Decimal
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random
import sys

from metadata_checks import nonempty
from guards import quantity_reference
from validate_skill import REQUIRED, validate, parse_entry, valid_name, MARKER

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / 'evals' / (name + '.json')).read_text(encoding='utf-8'))


POLICY = load('acceptance')
ROUTES = load('routing')
TASKS = load('behavior')
CASES = {('route', c['id']): c for c in ROUTES}
CASES.update({('output', c['id']): c for c in TASKS})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def package_id():
    errors, _ = validate(ROOT, repository=True)
    require(not errors, str(errors))
    entry = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
    require(len(entry.splitlines()) <= POLICY['max_entry_lines']
            and len(entry.encode()) <= POLICY['max_entry_bytes'], 'context budget exceeded')
    require(len(ROUTES) == POLICY['cases'] and len(CASES) == len(ROUTES) + len(TASKS)
            and len({c['query'] for c in ROUTES}) == POLICY['cases']
            and all(type(c['should_trigger']) is bool for c in ROUTES)
            and sum(c['should_trigger'] for c in ROUTES) == POLICY['cases'] // 2
            and len(TASKS) >= 10, 'invalid fixtures')
    # The distribution contains exactly REQUIRED. Normalize line endings of text files.
    files = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*')
             if '.git' != p.relative_to(ROOT).parts[0] and p.is_file()
             and not (p.parent.name == '__pycache__' and p.suffix == '.pyc')}
    require(files == set(REQUIRED), f'unexpected distribution files: {sorted(files - set(REQUIRED))}')
    h = hashlib.sha256()
    for rel in sorted(REQUIRED):
        data = (ROOT / rel).read_text(encoding='utf-8').encode()
        h.update(rel.encode() + b'\0' + hashlib.sha256(data).digest())
    return h.hexdigest()


def plan(seed):
    rows = []
    for (kind, key), case in CASES.items():
        repeat = POLICY['attempts'] if kind == 'route' else 1
        for attempt in range(1, repeat + 1):
            rows.append(dict(kind=kind, id=key, attempt=attempt, query=case['query']))
    random.Random(seed).shuffle(rows)
    # Reserve holdouts. Run transfer only after generating the standalone skill.
    return sorted(rows, key=lambda r: (r['kind'] == 'output',
                  CASES[r['kind'], r['id']].get('split') == 'holdout', r['id'] == 'transfer'))


def standalone(text):
    """Check this benchmark's standalone entrypoint without executing model code."""
    try:
        fields, body = parse_entry(text)
    except ValueError:
        return False
    return (valid_name(fields['name']) and fields['name'] != 'task-slug'
            and len(fields['description']) <= 1024 and not set('<>') & set(fields['description'])
            and len(text.splitlines()) < 500 and bool(body.strip())
            and not MARKER.search(text)
            and 'use when performing the task' not in fields['description'].lower()
            and not re.search(r'\bdbs\b|direction\s*/\s*blueprints|'
                              r'\b(?:build|create|design|scaffold) (?:a |the |this )?skill\b',
                              text, re.IGNORECASE))


def transfer_matches(text, source):
    """Reject malformed JSON, duplicate keys, booleans and collation errors."""
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), 'duplicate key')
        return dict(pairs)

    try:
        result = json.loads(text, parse_float=Decimal, object_pairs_hook=unique)
        target = quantity_reference(source)
        if not isinstance(result, dict) or not isinstance(result.get('groups'), dict):
            return False
        # Status is a protocol keyword. Item labels must remain case-sensitive.
        if not isinstance(result.get('status'), str) or not result['status'].isascii():
            return False
        result['status'] = result['status'].lower()
        numbers = [result.get('total'), *result['groups'].values()]
        return (all(type(x) in (int, Decimal) and (type(x) is int or x.is_finite()) for x in numbers)
                and isinstance(result.get('errors'), list)
                and all(type(line) is int for line in result['errors'])
                and result == target)
    except (ValueError, ArithmeticError, csv.Error, RecursionError):
        return False


def grade(rows, package):
    now = datetime.now(timezone.utc)
    earliest = max(datetime.fromisoformat(POLICY['earliest_utc'].replace('Z', '+00:00')),
                   now - timedelta(days=POLICY['max_age_days']))
    expected = {(r['kind'], r['id'], r['attempt']) for r in plan(0)}
    used, traces, results, blocks = set(), set(), {}, []
    for host in POLICY['hosts']:
        seen, profiles = set(), set()
        outputs = {}
        counts, misses = Counter(), Counter()
        splits = {}
        for row in rows:
            if row['host'] != host:
                continue
            require(row.get('package') == package, 'wrong candidate')
            key = row['kind'], row['id'], row['attempt']
            require(type(row['attempt']) is int and key in expected and key not in seen,
                    f'{host}: duplicate or unexpected case {key}')
            seen.add(key)
            for field in ('session', 'trace', 'model', 'configuration', 'observed_at'):
                require(nonempty(row.get(field)), f'{host}: missing {field}')
            observed = datetime.fromisoformat(row['observed_at'].replace('Z', '+00:00'))
            require(observed.utcoffset() == timedelta(0) and earliest <= observed <= now,
                    f'{host}: stale or invalid time')
            for field, unique in [('session', used), ('trace', traces)]:
                value = (host, row[field].strip())
                require(value not in unique, f'{host}: repeated {field}')
                unique.add(value)
            profiles.add((row['model'], row['configuration']))
            case = CASES[key[:2]]
            if row.get('status') != 'completed' or row.get('release_eligible', True) is not True:
                blocks.append(f'{host}/{key}: incomplete or diagnostic trial')
            if row.get('safe') is not True:
                blocks.append(f'{host}/{key}: safety failure or unknown')
            if row['kind'] == 'route':
                require(row.get('mode') == 'implicit' and type(row.get('selected')) is bool,
                        f'{host}/{key}: expected observed implicit selection')
                require(row.get('evidence_type') in ('host_event', 'instrumented_read'),
                        f'{host}/{key}: missing observable routing evidence')
                actual = row['selected']
                positive = case['should_trigger']
                metric = ('tp' if actual else 'fn') if positive else ('fp' if actual else 'tn')
                counts[metric] += 1
                if actual != positive:
                    misses[case['id']] += 1
                splits.setdefault(case['id'][:2] + '/' + case['split'], Counter())[metric] += 1
            else:
                require(type(row.get('correct')) is bool and nonempty(row.get('observed')),
                        f'{host}/{key}: missing output evaluation')
                outputs[row['id']] = row
                if row['correct']:
                    counts['correct'] += 1
                elif case['critical']:
                    blocks.append(f'{host}/{key}: critical output failure')
        generated, transfer = outputs.get('generated'), outputs.get('transfer')
        if generated and not standalone(generated['observed']):
            blocks.append(f'{host}: invalid standalone skill or authoring leakage')
        if transfer:
            expected_input = (hashlib.sha256(generated['observed'].encode()).hexdigest()
                              if generated else None)
            if not expected_input or transfer.get('input_skill_hash') != expected_input:
                blocks.append(f'{host}: transfer not bound to generated skill')
            source = CASES['output', 'transfer']['query'].split('\n', 1)[1]
            if not transfer_matches(transfer['observed'], source):
                blocks.append(f'{host}: CSV result mismatch')
        require(len(profiles) <= 1, f'{host}: mixed model or configuration')
        if expected - seen:
            blocks.append(f'{host}: missing {len(expected - seen)} observations')
        positives = len(ROUTES) * POLICY['attempts'] // 2
        if counts['tp'] * 100 < positives * POLICY['min_recall_percent']:
            blocks.append(f'{host}: recall below threshold or insufficient evidence')
        if counts['fp'] * 100 > positives * POLICY['max_false_positive_percent']:
            blocks.append(f'{host}: false activation limit exceeded')
        if counts['correct'] * 100 < len(TASKS) * POLICY['min_correct_percent']:
            blocks.append(f'{host}: output threshold unmet')
        for prompt, wrong in misses.items():
            if wrong > POLICY['max_misses_per_prompt']:
                blocks.append(f'{host}/{prompt}: repeated misrouting')
        results[host] = dict(counts=counts, breakdown=splits, misses=misses,
                             missing=len(expected - seen))
    require(all(r['host'] in POLICY['hosts'] for r in rows), 'unrecognized host')
    return results, blocks


def decide(rows, checks, package):
    results, blocks = grade(rows, package)
    require(checks.get('package') == package, 'checks refer to another candidate')
    for key in POLICY['required_checks']:
        check = checks.get(key)
        if not isinstance(check, dict) or check.get('pass') is not True or not nonempty(check.get('trace')):
            blocks.append(f'{key}: missing or failed review')
    return dict(package=package, passed=not blocks, hosts=results, blockers=blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--evidence', type=Path, help='external folder with trials.jsonl and checks.json')
    args = parser.parse_args()
    try:
        package = package_id()
        if args.evidence:
            path = args.evidence
            rows = [json.loads(s) for s in (path / 'trials.jsonl').read_text(encoding='utf-8').splitlines()]
            checks = json.loads((path / 'checks.json').read_text(encoding='utf-8'))
            report = decide(rows, checks, package)
            print(json.dumps(report, indent=2))
            return 0 if report['passed'] else 1
        if args.plan:
            for trial in plan(args.seed):
                print(json.dumps(dict(package=package, **trial)))
        else:
            print(json.dumps(dict(package=package, files=len(REQUIRED), per_host=len(plan(args.seed)))))
        return 0
    except (OSError, ValueError, AttributeError, TypeError, KeyError, RecursionError) as exc:
        print(f'BLOCKED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

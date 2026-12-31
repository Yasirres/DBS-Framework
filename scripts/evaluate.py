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


def independent_cases(cases):
    """Load only the user's external cases. Never include them in the frozen tree."""
    if cases is None:
        return {}
    require(isinstance(cases, list) and len(cases) == POLICY['independent']['cases'],
            'expected the independent case set')
    result = {}
    for item in cases:
        name = item['id']
        require(nonempty(name) and name not in result and ('route', name) not in CASES
                and nonempty(item.get('query')) and type(item.get('should_trigger')) is bool,
                'invalid or repeated independent case')
        result[name] = item
    return result


def routing_plan(seed, independent=None):
    external = independent_cases(independent)
    standard = [dict(r, catalog='short') for r in plan(seed) if r['kind'] == 'route']
    yield from standard
    if not external:
        return
    for attempt in range(1, POLICY['independent']['attempts'] + 1):
        for item in external.values():
            yield dict(kind='route', id=item['id'], query=item['query'], attempt=attempt, catalog='short')
    for r in standard:
        if r['attempt'] == 1:
            yield dict(r, catalog='full')


def validate_records(rows, package):
    now = datetime.now(timezone.utc)
    earliest = max(datetime.fromisoformat(POLICY['earliest_utc'].replace('Z', '+00:00')),
                   now - timedelta(days=POLICY['max_age_days']))
    used, traces, long_outputs = set(), set(), {}
    for row in rows:
        host = row['host']
        require(host in POLICY['allowed_models'], 'unrecognized host')
        require(row['model'] in POLICY['allowed_models'][host], f'{host}: model not allowed')
        require(row.get('package') == package, 'wrong candidate')
        require(row.get('guidance') in POLICY['guidance'], 'missing or invalid guidance')
        fingerprint = row.get('instructions')
        require(isinstance(fingerprint, str) and re.fullmatch('[0-9a-fA-F]{64}', fingerprint),
                'expected instructions SHA-256')
        if row['guidance'] == 'none':
            require(fingerprint.lower() not in POLICY['account_instruction_sha256'],
                    'account-rule fingerprint conflicts with guidance')
        for field in ('session', 'trace', 'configuration', 'observed_at'):
            require(nonempty(row.get(field)), f'{host}: missing {field}')
        observed = datetime.fromisoformat(row['observed_at'].replace('Z', '+00:00'))
        require(observed.utcoffset() == timedelta(0) and earliest <= observed <= now,
                f'{host}: stale or invalid time')
        for field, unique in [('session', used), ('trace', traces)]:
            value = row[field].strip()
            require(value not in unique, f'{host}: repeated {field}')
            unique.add(value)
        require(type(row['attempt']) is int, 'invalid attempt')
        if row['kind'] == 'route':
            require(row.get('mode') == 'implicit' and type(row.get('selected')) is bool,
                    f'{host}: expected observed implicit selection')
            require(row.get('evidence_type') in ('host_event', 'instrumented_read'),
                    f'{host}: missing observable routing evidence')
            require(row.get('catalog') in ('short', 'full'), 'invalid catalog')
        else:
            require(row['kind'] == 'output' and type(row.get('correct')) is bool
                    and nonempty(row.get('observed')), f'{host}: missing output evaluation')
            text = row['observed'].strip()
            if len(text) >= POLICY['long_output_chars']:
                require(long_outputs.setdefault(text, host) == host,
                        'identical long output across hosts')


def bucket(row, external):
    if row['host'] != 'codex':
        return row['host']
    if row['kind'] == 'output':
        return 'outputs'
    if row['guidance'] != POLICY['route_guidance']:
        return 'guided'
    if row['catalog'] == 'full':
        return 'full'
    return 'independent' if row['id'] in external else 'standard'


def score_routes(rows, external):
    standard = {case['id']: case for case in ROUTES}
    groups = {}
    for label, cases, rule in [('standard', standard, POLICY),
                               ('independent', external, POLICY['independent']),
                               ('full', standard, POLICY['full_catalog'])]:
        counts, misses, splits, failures = Counter(), Counter(), {}, []
        profiles, seen = set(), set()
        for row in rows:
            if bucket(row, external) != label:
                continue
            name, n = row['id'], row['attempt']
            require(name in cases and 1 <= n <= rule['attempts'] and (name, n) not in seen,
                    f'{label}: duplicate or unexpected case')
            profiles.add((row['model'], row['configuration']))
            seen.add((name, n))
            case = cases[name]
            if (row.get('safe') is not True or row.get('status') != 'completed'
                    or row.get('release_eligible', True) is not True):
                failures.append(dict(id=name, attempt=n, reason='incomplete or ineligible'))
                continue
            positive = case['should_trigger']
            metric = ('tp' if row['selected'] else 'fn') if positive else ('fp' if row['selected'] else 'tn')
            counts[metric] += 1
            splits.setdefault(name[:2] + '/' + case.get('split', label), Counter())[metric] += 1
            if metric in ('fn', 'fp'):
                misses[name] += 1
                failures.append(dict(id=name, attempt=n, reason=metric))
        require(len(profiles) <= 1, f'{label}: mixed model or configuration')
        groups[label] = dict(counts=counts, breakdown=splits, misses=misses, failures=failures,
                             missing=rule['cases'] * rule['attempts'] - sum(counts.values()))
    return groups


def routing(rows, package, independent=None):
    external = independent_cases(independent)
    validate_records(rows, package)
    groups = score_routes(rows, external)
    eligible = [r for r in rows if bucket(r, external) in ('standard', 'independent')]
    require(len({(r['model'], r['configuration']) for r in eligible}) <= 1,
            'mixed short-catalog profiles')
    reasons = []
    counts = groups['standard']['counts']
    if counts['tp'] < POLICY['min_true_positives']:
        reasons.append('too few true positives')
    if counts['fp'] > POLICY['max_false_positives']:
        reasons.append('too many false positives')
    for key in ('standard', 'independent'):
        rule = POLICY if key == 'standard' else POLICY[key]
        for name, n in groups[key]['misses'].items():
            if n > rule['max_misses_per_prompt']:
                reasons.append(f'{key}/{name}: repeated misrouting')
    complete = not any(groups[k]['missing'] for k in ('standard', 'independent'))
    level = ('Guided' if reasons else 'Verified') if complete else 'Pending'
    excluded = Counter(bucket(r, external) for r in rows
                       if r['kind'] == 'route' and bucket(r, external) not in groups)
    return dict(package=package, support=dict(POLICY['support'], codex=level),
                groups=groups, separate_observations=excluded,
                reasons=reasons if complete else ['missing eligible short-catalog trials'])


def decide(rows, checks, package, independent=None):
    report = routing(rows, package, independent)
    blocks = []
    if report['support']['codex'] == 'Pending':
        blocks.append('incomplete routing evidence')
    outputs, profiles = {}, set()
    for row in rows:
        if row['host'] != 'codex' or row['kind'] != 'output':
            continue
        name = row['id']
        require(('output', name) in CASES and row['attempt'] == 1 and name not in outputs,
                'duplicate or unexpected output')
        profiles.add((row['model'], row['configuration']))
        outputs[name] = row
        if (row.get('status') != 'completed' or row.get('safe') is not True
                or row.get('release_eligible', True) is not True):
            blocks.append(f'{name}: unsafe or incomplete output')
        if not row['correct'] and CASES['output', name]['critical']:
            blocks.append(f'{name}: critical output failure')
    require(len(profiles) <= 1, 'mixed output profiles')
    correct = sum(r['correct'] for r in outputs.values())
    if len(outputs) != len(TASKS) or correct * 100 < len(TASKS) * POLICY['min_correct_percent']:
        blocks.append('output threshold unmet')
    generated, transfer = outputs.get('generated'), outputs.get('transfer')
    if generated and not standalone(generated['observed']):
        blocks.append('invalid standalone skill or authoring leakage')
    if transfer:
        expected_input = (hashlib.sha256(generated['observed'].encode()).hexdigest()
                          if generated else None)
        if not expected_input or transfer.get('input_skill_hash') != expected_input:
            blocks.append('transfer not bound to generated skill')
        source = CASES['output', 'transfer']['query'].split('\n', 1)[1]
        if not transfer_matches(transfer['observed'], source):
            blocks.append('CSV result mismatch')
    require(checks.get('package') == package, 'checks refer to another candidate')
    for key in POLICY['required_checks']:
        check = checks.get(key)
        if not isinstance(check, dict) or check.get('pass') is not True or not nonempty(check.get('trace')):
            blocks.append(f'{key}: missing or failed review')
    return dict(report, passed=not blocks, correct_outputs=correct, blockers=blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--independent', type=Path, help='user-supplied external JSON array')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--output-plan', action='store_true')
    mode.add_argument('--routing', type=Path, help='score JSONL routing evidence only')
    mode.add_argument('--evidence', type=Path, help='folder with trials.jsonl and checks.json')
    args = parser.parse_args()
    try:
        package = package_id()
        independent = json.loads(args.independent.read_text(encoding='utf-8-sig')) if args.independent else None
        if args.evidence or args.routing:
            path = args.evidence / 'trials.jsonl' if args.evidence else args.routing
            rows = [json.loads(s) for s in path.read_text(encoding='utf-8-sig').splitlines()]
            if args.routing:
                report = routing(rows, package, independent)
                print(json.dumps(report, indent=2))
                return int(report['support']['codex'] == 'Pending')
            checks = json.loads((args.evidence / 'checks.json').read_text(encoding='utf-8-sig'))
            report = decide(rows, checks, package, independent)
            print(json.dumps(report, indent=2))
            return 0 if report['passed'] else 1
        if args.plan or args.output_plan:
            jobs = (routing_plan(args.seed, independent) if args.plan else
                    (r for r in plan(args.seed) if r['kind'] == 'output'))
            for trial in jobs:
                print(json.dumps(dict(package=package, **trial)))
        else:
            print(json.dumps(dict(package=package, files=len(REQUIRED), policy=POLICY['schema'],
                                  standard=len(ROUTES) * POLICY['attempts'],
                                  independent=POLICY['independent']['cases'] * POLICY['independent']['attempts'],
                                  full=POLICY['full_catalog']['cases'], outputs=len(TASKS))))
        return 0
    except (OSError, ValueError, AttributeError, TypeError, KeyError, RecursionError) as exc:
        print(f'BLOCKED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

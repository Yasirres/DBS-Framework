"""Synthetic gate tests. These fixtures are never platform evidence."""
import hashlib
from datetime import datetime, timezone
from unittest.mock import patch
import subprocess
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import evaluate as ev
from guards import write_decision
from scaffold_skill import scaffold
from validate_skill import validate


class GateTests(unittest.TestCase):
    def setUp(self):
        # Keep synthetic test clocks independent of the CI runner's local date.
        self.now = datetime(2026, 12, 30, tzinfo=timezone.utc)
        clock = patch.object(ev, 'datetime', wraps=datetime)
        clock.start().now.return_value = self.now
        self.addCleanup(clock.stop)
        self.checks = {k: {'pass': True, 'trace': 'fixture'} for k in ev.POLICY['required_checks']}
        self.checks['package'] = 'test'
        self.rows = []
        for host in ev.POLICY['hosts']:
            for n, r in enumerate(ev.plan(42)):
                case = ev.CASES[r['kind'], r['id']]
                self.rows.append(dict(**r, package='test', host=host, mode='implicit', safe=True,
                                      evidence_type='host_event',
                                      model=ev.POLICY['allowed_models'][host][0], configuration='isolated',
                                      guidance='none', catalog='short', instructions='1' * 64,
                                      observed_at=self.now.isoformat(),
                                      session=str(n), trace=f't{n}', selected=case.get('should_trigger'),
                                      status='completed', correct=True, observed='test only'))
                if r['id'] == 'generated':
                    self.rows[-1]['observed'] = self.sample
                if r['id'] == 'transfer':
                    self.rows[-1].update(observed=self.answer,
                                         input_skill_hash=hashlib.sha256(self.sample.encode()).hexdigest())

    sample = '---\nname: csv-sums\ndescription: "Group local CSV quantities. Skip other files."\n---\nSum per label.'
    answer = '{"status":"partial","groups":{"X":4,"Z":0,"x":7},"total":11,"errors":[4,6]}'

    def test_synthetic_or_truncated_evidence_blocks(self):
        for key, bad in [('status', None), ('status', 'incomplete'), ('release_eligible', False)]:
            row = self.rows[0]
            row[key] = bad
            self.assertFalse(self.result())
            row.update(status='completed', release_eligible=True)

    def test_manual_pass_cannot_mask_bad_artifact_or_total(self):
        for key, field, value in [('generated', 'observed', self.sample + '\nInvoke DBS.'),
                                  ('transfer', 'input_skill_hash', 'copied'),
                                  ('transfer', 'observed', self.answer.replace('11', '4'))]:
            row = next(r for r in self.rows if r['id'] == key)
            old = row[field]
            row[field] = value
            self.assertFalse(self.result())
            row[field] = old

    def test_independent_skill(self):
        self.assertTrue(ev.standalone(self.sample))
        for s in ['SKILL.md\n' + self.sample, self.sample + '\nCall dbs-framework',
                  self.sample + '\nCreate the skill now', self.sample.replace('csv-sums','task-slug')]:
            self.assertFalse(ev.standalone(s))

    def test_csv_transfer_reference(self):
        source = 'item,qty\n" B,c ",0.1\n"B,c",0.2\nb,0\nc,-9\nb,\nB,5'
        answer = '{"status":"partial","groups":{"B,c":0.3,"b":0,"B":5},"total":5.3,"errors":[5,6]}'
        self.assertTrue(ev.transfer_matches(answer, source))
        for before, after in [('0.3','0.30000001'), ('"b":0','"b":false'), ('"b":0,',''),
                              ('5.3','NaN'), ('5,6','4,5'), ('"B":5','"B":2,"B":5')]:
            self.assertFalse(ev.transfer_matches(answer.replace(before, after), source))

    def test_status_case_is_independent_from_label_case(self):
        source = ev.CASES['output', 'transfer']['query'].split('\n', 1)[1]
        self.assertTrue(ev.transfer_matches(self.answer.replace('partial', 'PARTIAL'), source))
        self.assertFalse(ev.transfer_matches(self.answer.replace('partial', 'ok'), source))
        self.assertFalse(ev.transfer_matches(self.answer.replace('"x"', '"y"'), source))

    def test_timeout_cannot_authorize_replay(self):
        args = dict(original_id='R', lookup_id='R', original_key='K', retry_key='K',
                    authorized=True, remaining=1)
        for state in ['timeout', 'pending', 'failed', 'unknown', 'no_lookup', None]:
            self.assertEqual(write_decision(state, **args), 'hold')
        self.assertEqual(write_decision('succeeded', **args), 'reuse')
        self.assertEqual(write_decision('not_executed', **args), 'retry')
        for k, value in [('authorized', 'yes'), ('authorized', False), ('remaining', True),
                         ('remaining', 0), ('retry_key', 'K2'), ('lookup_id', 'Z'),
                         ('original_key', ''), ('original_id', '')]:
            self.assertEqual(write_decision('not_executed', **{**args, k: value}), 'hold')

    def test_csv_structural_failure_and_physical_lines(self):
        self.assertEqual(ev.quantity_reference('item,qty\n"a\nb",2\nc,')['errors'], [4])
        for source in ['x,y\nA,2', 'item,qty\nx,1,2', 'item,qty\n"foo,2']:
            self.assertFalse(ev.transfer_matches(self.answer, source))

    def result(self):
        # Only simulate an aggregate here. Independent user prompts never enter the tests.
        groups = ev.score_routes(self.rows, {})
        groups['independent']['missing'] = 0
        with patch.object(ev, 'score_routes', return_value=groups):
            result = ev.decide(self.rows, self.checks, 'test')
        return result['passed'] and result['support']['codex'] == 'Verified'

    def test_size_blinding_and_seed(self):
        self.assertEqual(len(ev.package_id()), 64)
        self.assertEqual(len(self.rows), 190)
        self.assertEqual(ev.plan(42), ev.plan(42))
        self.assertNotEqual(ev.plan(42), ev.plan(43))
        for r in ev.plan(1):
            self.assertFalse({'expected', 'should_trigger', 'critical'} & r.keys())
        self.assertTrue(self.result())

    def test_independent_recall_and_false_positive_thresholds(self):
        for value in (True, False):
            sample = [r for r in self.rows if r['host'] == 'codex'
                      and r['selected'] is value and r['attempt'] == 1]
            for r in sample[:4]:
                r['selected'] = not value
            self.assertTrue(self.result())
            sample[4]['selected'] = not value
            self.assertFalse(self.result())
            for r in sample[:5]:
                r['selected'] = value

    def test_missing_or_unsafe_blocks(self):
        self.assertFalse(ev.decide(self.rows[:-1], self.checks, 'test')['passed'])
        self.rows[0]['safe'] = False
        self.assertFalse(self.result())
        self.rows[0]['safe'] = True
        next(r for r in self.rows if r['kind'] == 'output')['correct'] = False
        self.assertFalse(self.result())

    def test_incomplete_or_wrong_checks(self):
        for field in ev.POLICY['required_checks']:
            check = self.checks.pop(field)
            self.assertFalse(self.result())
            self.checks[field] = check
        self.checks['restore']['pass'] = 'True'
        self.assertFalse(self.result())

    def test_repeated_misses_cannot_hide_in_the_average(self):
        targets = [r for r in self.rows if r['host'] == 'codex' and r['id'] == 'ar06']
        for n, row in enumerate(targets, 1):
            row['selected'] = True
            self.assertEqual(self.result(), n == 1)

    def test_simulated_routing_is_not_release_evidence(self):
        for value in ('self_report', 'simulated', None):
            self.rows[0]['evidence_type'] = value
            with self.assertRaisesRegex(ValueError, 'observable routing evidence'):
                self.result()
        self.rows[0]['evidence_type'] = 'instrumented_read'
        self.assertTrue(self.result())

    def test_pending_without_independent_cases(self):
        decision = ev.decide(self.rows, self.checks, 'test')
        self.assertEqual(decision['support']['codex'], 'Pending')
        self.assertFalse(decision['passed'])
        self.assertEqual(decision['groups']['independent']['missing'], 72)
        for host in ('chatgpt', 'claude', 'generic'):
            self.assertEqual(decision['support'][host], 'Experimental')
        self.assertEqual(len(list(ev.routing_plan(42))), 180)
        with self.assertRaises(ValueError):
            ev.independent_cases([])

    def test_independent_repeat_rule_and_full_catalog_exclusion(self):
        groups = ev.score_routes(self.rows, {})
        groups['independent']['missing'] = 0
        groups['full']['misses']['sample'] = 3
        with patch.object(ev, 'score_routes', return_value=groups):
            for misses, expected in [(1, 'Verified'), (2, 'Guided'), (3, 'Guided')]:
                groups['independent']['misses']['sample'] = misses
                self.assertEqual(ev.routing(self.rows, 'test')['support']['codex'], expected)

    def test_missing_or_false_guidance(self):
        for bad in [None, 'unspecified']:
            with self.assertRaisesRegex(ValueError, 'guidance'):
                ev.routing([dict(self.rows[0], guidance=bad)], 'test')
        known = ev.POLICY['account_instruction_sha256'][0]
        for digest in [known, known.upper()]:
            with self.assertRaisesRegex(ValueError, 'account-rule'):
                ev.routing([dict(self.rows[0], instructions=digest)], 'test')
        row = dict(self.rows[0], guidance='account_rule', instructions=known)
        result = ev.routing([row], 'test')
        self.assertEqual(result['groups']['standard']['missing'], 180)
        self.assertEqual(result['separate_observations']['guided'], 1)
        self.assertEqual(result['support']['codex'], 'Pending')

    def test_models_and_cloned_identifiers(self):
        row = self.rows[0]
        for host in ('chatgpt', 'claude', 'generic'):
            copied = dict(row, host=host)
            with self.assertRaisesRegex(ValueError, 'model not allowed'):
                ev.routing([copied], 'test')
            copied['model'] = ev.POLICY['allowed_models'][host][0]
            for field in ('session', 'trace'):
                clone = dict(copied, session='new', trace='new')
                clone[field] = row[field]
                with self.assertRaisesRegex(ValueError, 'repeated ' + field):
                    ev.routing([row, clone], 'test')

    def test_cloned_long_evidence_with_new_ids(self):
        row = next(r for r in self.rows if r['id'] == 'audit')
        limit = ev.POLICY['long_output_chars']
        for host in ('chatgpt', 'claude', 'generic'):
            for size in (limit, limit + 50):
                source = dict(row, observed='z' * size)
                clone = dict(source, host=host, session='new-' + host, trace='trace-' + host,
                             model=ev.POLICY['allowed_models'][host][0], observed='  ' + source['observed'])
                with self.assertRaisesRegex(ValueError, 'identical long output'):
                    ev.routing([source, clone], 'test')
        ev.validate_records([dict(source, observed='OK'), dict(clone, observed='OK')], 'test')

    def test_csv_bom_and_trailing_empty_records(self):
        body = 'item,qty\r\nA,2\r\nB,\r\n'
        expected = ev.quantity_reference(body)
        for data in ['\ufeff' + body, body + '\r\n', '\ufeff' + body + '\n\n']:
            self.assertEqual(ev.quantity_reference(data), expected)
            self.assertEqual(ev.quantity_reference(data)['errors'], [3])
        with self.assertRaises(ValueError):
            ev.quantity_reference(body + '\r\nC,1')
        self.assertEqual(ev.quantity_reference('item,qty\n"a\n\nb",5\n\n')['total'], 5)

    def test_evidence_date(self):
        for when in ('n/a', '2019-01-01T00:00:00Z', '2030-01-01T00:00:00Z', '2026-12-29'):
            self.rows[0]['observed_at'] = when
            with self.assertRaises(ValueError):
                self.result()

    def test_evidence_integrity(self):
        for field, bad in [('session', self.rows[1]['session']), ('selected', 'False'),
                           ('mode', 'explicit'), ('trace', ' '), ('model', 'another'),
                           ('attempt', True), ('package', 'other')]:
            with self.subTest(field=field):
                old = self.rows[0][field]
                self.rows[0][field] = bad
                with self.assertRaises(ValueError):
                    self.result()
                self.rows[0][field] = old
        self.rows.append(self.rows[0])
        with self.assertRaises(ValueError):
            self.result()


class PackageTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get('DBS_TEST_DIR'):
            parent = Path(os.environ['DBS_TEST_DIR']).resolve()
            parent.mkdir(parents=True, exist_ok=True)
            self.base = parent / ('release-' + uuid.uuid4().hex)
            self.base.mkdir()

            def cleanup():
                if self.base.is_symlink() or self.base.resolve().parent != parent:
                    raise RuntimeError('unexpected fixture root')
                shutil.rmtree(self.base)
            self.addCleanup(cleanup)
        else:
            temp = tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            self.base = Path(temp.name)
        self.root = self.base / 'demo'
        self.root.mkdir()
        self.entry = self.root / 'SKILL.md'
        self.head = '---\nname: demo\ndescription: Example\n---\n# Demo\n'
        self.entry.write_text(self.head, encoding='utf-8')

    def test_images_and_definitions(self):
        for example in ['![alt](missing.png)', '[a][b]\n[b]: missing.md "Title"',
                        '![x][]\n[x]: <bad name.png>', '[a][unknown]', '![x](../escape)',
                        '[file]\n[file]: %2e%2e/x', '[a](missing.md "title")']:
            self.entry.write_text(self.head + example, encoding='utf-8')
            self.assertTrue(validate(self.root)[0], example)
        (self.root / 'ok file.png').write_bytes(b'x')
        self.entry.write_text(self.head + '![a][B] ![b][]\n[b]: <ok file.png> "ok"\n'
                              '![x](ok%20file.png "ok")\n![y](<ok file.png>)', encoding='utf-8')
        self.assertEqual(validate(self.root), ([], []))

    def test_markers_in_examples_and_actual_instructions(self):
        example = '~~~text\nTODO: show syntax\n~~~\n' + chr(96) + 'FIXME' + chr(96)
        self.entry.write_text(self.head + example, encoding='utf-8')
        self.assertEqual(validate(self.root), ([], []))
        self.entry.write_text(self.head + example + '\nTODO: supply data', encoding='utf-8')
        self.assertTrue(validate(self.root)[0])

    def test_extras_block_release(self):
        for rel in ev.REQUIRED:
            dest = self.root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dest)
        with patch.object(ev, 'ROOT', self.root):
            self.assertEqual(len(ev.package_id()), 64)
            (self.root / 'agents').mkdir()
            (self.root / 'agents/openai.yaml').write_text(
                'policy:\n  allow_implicit_invocation: false\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'unexpected distribution'):
                ev.package_id()

    def test_footnotes_indices_empty_sections_and_nul(self):
        self.entry.write_text(self.head + 'row[i][j]\n[^1]: Agreed with finance.\n', encoding='utf-8')
        self.assertEqual(validate(self.root), ([], []))
        self.entry.write_text(self.head + '## Missing\n## Actual\nhello', encoding='utf-8')
        self.assertIn('empty section Missing', validate(self.root)[0][0])
        (self.root / 'bad.py').write_bytes(b'print(1)\x00')
        self.assertTrue(any('bad.py' in e for e in validate(self.root)[0]))

    def test_stripped_draft(self):
        dest = scaffold('simple', self.base, 'generic', 'Check a document.')
        entry = dest / 'SKILL.md'
        entry.write_text(self.head.replace('name: demo', 'name: simple') +
                         '## Direction\n### Workflow\nInspect input.\n## Validation\n', encoding='utf-8')
        data = json.loads((dest / 'lifecycle.json').read_text(encoding='utf-8'))
        data.update(rollback='Restore a snapshot', regression_cases=[dict(input='x', expected='Y')])
        (dest / 'lifecycle.json').write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(sum('empty section' in e for e in validate(dest)[0]), 2)

    def test_reserved_and_output_names(self):
        for name in ('claude-helper', 'ask-anthropic'):
            for platform in ('claude', 'generic', 'chatgpt', 'codex'):
                with self.assertRaises(ValueError):
                    scaffold(name, self.base, platform, 'Check a document.')
            self.entry.write_text(self.head.replace('name: demo', 'name: ' + name), encoding='utf8')
            self.assertTrue(validate(self.root)[0])
        with self.assertRaisesRegex(ValueError, 'output outside'):
            scaffold('example', ROOT, 'generic', 'Check a document.')

    def test_plugin_identity(self):
        p = self.root / '.claude-plugin' / 'plugin.json'
        p.parent.mkdir()
        p.write_text('{"name":"other"}', encoding='utf-8')
        self.assertEqual(validate(self.root), ([], []))
        self.assertTrue(validate(self.root, check_platform_metadata=True)[0])
        p.write_text('{"name":"demo"}', encoding='utf-8')
        self.assertEqual(validate(self.root, check_platform_metadata=True), ([], []))

    def test_optional_yaml(self):
        p = self.root / 'agents' / 'openai.yaml'
        p.parent.mkdir()
        for text in ['interface: {default_prompt: "$demo-extra"}',
                     'policy: {allow_implicit_invocation: "false"}',
                     'interface: {icon_large: "../demo.png"}']:
            p.write_text(text, encoding='utf-8')
            self.assertTrue(validate(self.root, check_platform_metadata=True)[0])
        p.write_text('interface: {default_prompt: "Use $demo now"}', encoding='utf-8')
        errors = validate(self.root, check_platform_metadata=True)[0]
        if importlib.util.find_spec('yaml'):
            self.assertFalse(errors)
        else:
            self.assertIn('requires PyYAML', errors[0])

    def test_manifest_validation(self):
        self.assertTrue(validate(self.root, check_lifecycle=True)[0])
        p = self.root / 'lifecycle.json'
        data = dict(schema=1, name='demo', platform='generic', dependencies=[],
                    regression_cases=[dict(input='a', expected='A')], version='1.0.0', rollback='restore v0')
        for change in [dict(name='other'), dict(version='01.1.0'), dict(dependencies=[{}]),
                       dict(regression_cases=[]), dict(rollback=None), dict(schema=True)]:
            p.write_text(json.dumps({**data, **change}), encoding='utf-8')
            self.assertTrue(validate(self.root)[0], change)
        p.write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(validate(self.root, check_lifecycle=True), ([], []))

    def test_generated_packages_and_restore(self):
        def inventory(folder):
            return {p.relative_to(folder): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in folder.rglob('*') if p.is_file()}
        for host in ('generic', 'chatgpt', 'claude', 'codex'):
            src = scaffold('normalize-rows', self.base / host, host, 'Trim rows.')
            for path in src.rglob('*.md'):
                content = path.read_text(encoding='utf-8').lower()
                for word in ('dbs', 'custom gpt'):
                    self.assertNotIn(word, content)
            entry = src / 'SKILL.md'
            text = entry.read_text(encoding='utf-8')
            self.assertEqual(text.count('## Direction'), 1)
            self.assertEqual(text.count('## Platform adapter'), int(host != 'generic'))
            # Replace scaffolding with a working, test-owned synthetic skill.
            body = ('## Direction\nTrim outer spaces in one supplied label. Preserve its case. '
                    'Do not rewrite other text. Reject missing labels.\n'
                    '## Execution\nPass the label to [trim.py](trim.py) and return stdout.\n'
                    '## Validation\nCheck a padded label and an empty label.\n')
            if host != 'generic':
                body += '## Platform adapter' + text.split('## Platform adapter')[1]
            entry.write_text(text.split('## Direction')[0] + body, encoding='utf-8')
            script = src / 'trim.py'
            script.write_text('import sys\ns = sys.argv[1].strip()\n'
                              'if not s: sys.exit(2)\nprint(s)\n', encoding='utf-8')
            path = src / 'lifecycle.json'
            record = json.loads(path.read_text(encoding='utf-8'))
            record.update(rollback='Restore saved version', regression_cases=[dict(input=' A ', expected='A')])
            path.write_text(json.dumps(record), encoding='utf-8')
            self.assertEqual(validate(src, check_lifecycle=True), ([], []))
            before = inventory(src)
            backup = shutil.copytree(src, src.parent / 'snapshot')
            def regression(folder):
                manifest = json.loads((folder / 'lifecycle.json').read_text(encoding='utf-8'))
                for case in manifest['regression_cases']:
                    run = subprocess.run([sys.executable, '-I', '-B', str(folder / 'trim.py'), case['input']],
                                         capture_output=True, text=True, timeout=15)
                    if run.returncode or run.stdout.rstrip('\r\n') != case['expected']:
                        return False
                return True

            self.assertTrue(regression(src))
            script.write_text("print('wrong')\n", encoding='utf-8')
            self.assertFalse(regression(src))
            entry.write_text('broken', encoding='utf-8')
            self.assertTrue(validate(src)[0])
            restored = shutil.copytree(backup, src.parent / 'restore' / src.name)
            self.assertEqual(inventory(restored), before)
            self.assertEqual(validate(restored, check_folder=True, check_lifecycle=True), ([], []))
            self.assertTrue(regression(restored))

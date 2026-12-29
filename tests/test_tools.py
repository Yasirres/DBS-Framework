"""Behavioral tests for local tooling; no model or network calls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from scaffold_skill import scaffold
from validate_skill import frontmatter, validate


class ToolTests(unittest.TestCase):
    def setUp(self):
        # Restricted Windows tokens can lose access to tempfile's private ACL.
        # An explicit workspace fixture root inherits that workspace's permissions.
        fixture_root = os.environ.get('DBS_TEST_DIR')
        if fixture_root:
            parent = Path(fixture_root).resolve()
            parent.mkdir(parents=True, exist_ok=True)
            self.base = parent / ('dbs-test-' + uuid.uuid4().hex)
            self.base.mkdir()
            def cleanup():
                if self.base.is_symlink() or self.base.resolve().parent != parent:
                    raise RuntimeError('test cleanup must stay in its fixture root')
                shutil.rmtree(self.base)
            self.addCleanup(cleanup)
        else:
            self.temp = tempfile.TemporaryDirectory()
            self.addCleanup(self.temp.cleanup)
            self.base = Path(self.temp.name)

    def minimal(self):
        root = self.base / 'sample'
        root.mkdir()
        (root / 'SKILL.md').write_text('---\nname: sample\ndescription: "Summarize supplied text when requested."\n---\n# Sample\n', encoding='utf-8')
        return root

    def test_repository_valid(self):
        self.assertEqual(validate(ROOT, repository=True), ([], []))

    def test_repository_rejects_each_missing_file(self):
        # Independent inventory: this must catch omissions from REQUIRED itself.
        expected = '''SKILL.md README.md CONTRIBUTING.md LICENSE .gitignore
ATTRIBUTION.md CHANGELOG.md .github/workflows/ci.yml
docs/VALIDATION.md tests/test_tools.py evals/routing.json
references/dbs-principles.md references/testing-guide.md references/tabular-data.md
references/platforms/claude.md references/platforms/chatgpt.md references/platforms/codex.md
scripts/validate_skill.py scripts/scaffold_skill.py
scripts/metadata_checks.py scripts/guards.py scripts/evaluate.py docs/ACCEPTANCE.md references/lifecycle.md evals/acceptance.json evals/behavior.json tests/test_release.py
templates/generic-skill-template.md templates/claude-skill-template.md
templates/chatgpt-skill-template.md templates/codex-skill-template.md'''.split()
        root = self.base / 'repository'
        for relative in expected:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        self.assertEqual(validate(root, repository=True), ([], []))
        for relative in expected:
            with self.subTest(missing=relative):
                target = root / relative
                original = target.read_bytes()
                target.unlink()
                try:
                    errors, _ = validate(root, repository=True)
                    message = ('missing exact-case SKILL.md file' if relative == 'SKILL.md'
                               else f'missing required file: {relative}')
                    self.assertIn(message, errors)
                finally:
                    target.write_bytes(original)

    def test_routing_fixtures_are_complete_and_balanced(self):
        cases = json.loads((ROOT / 'evals' / 'routing.json').read_text(encoding='utf-8'))
        self.assertEqual(len(cases), len({c['id'] for c in cases}))
        self.assertEqual(len(cases), len({c['query'].strip() for c in cases}))
        for case in cases:
            self.assertTrue(case['query'].strip())
            self.assertIsInstance(case['should_trigger'], bool)
            self.assertIn(case['split'], {'development', 'holdout'})
            self.assertIn(case['id'][:2], {'ar', 'en'})
        for lang in ('ar', 'en'):
            for split in ('development', 'holdout'):
                labels = [c['should_trigger'] for c in cases
                          if c['id'].startswith(lang) and c['split'] == split]
                self.assertGreater(len(labels), 0)
                self.assertEqual(labels.count(True), labels.count(False))

    def test_standalone_skill_does_not_require_repository_files(self):
        root = self.minimal()
        self.assertEqual(validate(root), ([], []))
        self.assertTrue(validate(root, repository=True)[0])

    def test_all_platforms_are_self_contained_drafts(self):
        for platform in ('generic', 'claude', 'chatgpt', 'codex'):
            with self.subTest(platform=platform):
                dest = scaffold('sample-skill', self.base / platform, platform, 'Summarize supplied input when requested.')
                errors, warnings = validate(dest, allow_draft=True)
                self.assertEqual(errors, [])
                self.assertTrue(warnings)
                self.assertTrue(validate(dest)[0])

    def test_generated_adapters_invoke_the_new_skill(self):
        for platform, invocation in [('codex', '$row-check'), ('claude', '/row-check'),
                                     ('chatgpt', 'row-check')]:
            with self.subTest(platform=platform):
                dest = scaffold('row-check', self.base / platform, platform, 'Check rows.')
                doc = dest / 'references' / 'platforms' / f'{platform}.md'
                self.assertTrue(doc.is_file())
                content = doc.read_text(encoding='utf-8')
                self.assertIn(invocation, content)
                for original in ('DBS', 'dbs-framework', 'Acceptance smoke test', '../../templates/'):
                    self.assertNotIn(original, content)
                self.assertEqual(validate(dest, allow_draft=True, check_folder=True)[0], [])

    def test_ambiguous_names_survive_scaffolding(self):
        for name in ('true', 'false', 'null', 'no', 'yes', 'on', 'off'):
            with self.subTest(name=name):
                dest = scaffold(name, self.base, 'generic', 'Summarize this.')
                self.assertEqual(validate(dest, allow_draft=True, check_folder=True)[0], [])
                self.assertEqual(frontmatter((dest / 'SKILL.md').read_text(encoding='utf-8'))['name'], name)

    def test_description_separators_fail_before_writes(self):
        for sep in ('\u2028', '\u2029', '\x85', '\x00', '\x0c', '\ud800'):
            with self.subTest(sep=repr(sep)), self.assertRaises(ValueError):
                scaffold('sample', self.base, 'generic', 'one' + sep + 'two')
        self.assertEqual(list(self.base.iterdir()), [])

    def test_existing_destination_unchanged(self):
        dest = scaffold('sample', self.base, 'generic', 'Create summaries.')
        original = (dest / 'SKILL.md').read_bytes()
        with self.assertRaises(FileExistsError):
            scaffold('sample', self.base, 'generic', 'Changed description.')
        self.assertEqual(original, (dest / 'SKILL.md').read_bytes())

    def test_invalid_names_cannot_escape(self):
        for name in ('../escape', '/absolute', 'C:\\escape', 'bad_name', 'Bad', '', 'con', 'a' * 65):
            with self.subTest(name=name), self.assertRaises(ValueError):
                scaffold(name, self.base, 'generic', 'Valid description.')
        self.assertEqual(list(self.base.iterdir()), [])

    def test_description_round_trip(self):
        description = 'لخّص النص "عند الطلب": Unicode and \\ paths.'
        dest = scaffold('sample', self.base, 'generic', description)
        self.assertEqual(frontmatter((dest / 'SKILL.md').read_text(encoding='utf-8'))['description'], description)

    def test_bad_descriptions_rejected_before_writes(self):
        for value in ('', ' ', 'line\nbreak', '<tag>', 'x' * 1025):
            with self.subTest(value=value[:20]), self.assertRaises(ValueError):
                scaffold('sample', self.base, 'generic', value)
        self.assertEqual(list(self.base.iterdir()), [])

    def test_missing_entrypoint(self):
        self.assertTrue(validate(self.base)[0])

    def test_frontmatter_errors(self):
        for text in ('# no header', '---\nname: sample',
                     '---\nname: sample\nname: duplicate\ndescription: hi\n---',
                     '---\nname: sample\ndescription: >\n  multiline\n---',
                     '---\nname: sample\ndescription: "unterminated\n---'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                frontmatter(text)

    def test_reject_invalid_plain_scalars_and_missing_separators(self):
        root = self.minimal()
        entry = root / 'SKILL.md'
        for line in ('description:no-space', 'description: # comment', 'description: - list',
                     'description: 123', 'description: false', 'description: .inf',
                     'description: on', 'description: 2026-01-02', 'description: end:'):
            with self.subTest(line=line):
                entry.write_text(f'---\nname: sample\n{line}\n---\nDo it.', encoding='utf-8')
                self.assertTrue(validate(root)[0])
        entry.write_text('---\nname: sample\ndescription: "# 123"\n---\nDo it.', encoding='utf-8')
        self.assertEqual(validate(root), ([], []))

    def test_empty_instructions_are_invalid_even_in_draft_mode(self):
        root = self.minimal()
        entry = root / 'SKILL.md'
        entry.write_text('---\nname: sample\ndescription: Okay\n---\n \n', encoding='utf-8')
        for draft in (False, True):
            self.assertTrue(validate(root, allow_draft=draft)[0])

    def test_installation_name_check_is_opt_in(self):
        root = self.minimal()
        self.assertEqual(validate(root, check_folder=True), ([], []))
        entry = root / 'SKILL.md'
        content = entry.read_text(encoding='utf-8').replace('name: sample', 'name: other')
        entry.write_text(content, encoding='utf-8')
        self.assertEqual(validate(root), ([], []))
        self.assertTrue(validate(root, check_folder=True)[0])

    def test_description_limit_and_angle_brackets(self):
        root = self.minimal()
        for value in ('x' * 1025, '<tag>'):
            (root / 'SKILL.md').write_text('---\nname: sample\ndescription: ' + json.dumps(value) + '\n---\n# Sample\n', encoding='utf-8')
            self.assertTrue(validate(root)[0])

    def test_link_resolution_and_escape(self):
        root = self.minimal()
        guide = root / 'guide.md'
        for link in ('missing.md', '../outside.md', '%2e%2e/outside.md'):
            guide.write_text(f'[reference]({link})\n', encoding='utf-8')
            self.assertTrue(validate(root)[0])
        guide.write_text('[core](SKILL.md)\n[web](https://example.com)\n[section](#title)\n', encoding='utf-8')
        self.assertEqual(validate(root)[0], [])

    def test_case_mismatch(self):
        root = self.minimal()
        (root / 'guide.md').write_text('[core](skill.md)\n', encoding='utf-8')
        self.assertTrue(validate(root)[0])

    def test_example_links_in_code_are_not_followed(self):
        root = self.minimal()
        (root / 'guide.md').write_text('Example: `[label](missing.md)`\n```md\n[label](missing.md)\n```\n', encoding='utf-8')
        self.assertEqual(validate(root)[0], [])

    def test_link_parentheses_and_code_fences(self):
        root = self.minimal()
        (root / 'guide(v2).md').write_text('Hello', encoding='utf-8')
        path = root / 'index.md'
        text = ('[go](guide(v2).md#hello)\n~~~md\n[demo](missing.md)\n~~~\n'
                '````md\n```\n[demo](missing.md)\n````\n')
        path.write_text(text, encoding='utf-8')
        self.assertEqual(validate(root), ([], []))
        path.write_text(text + '[broken](guide(v3).md)\n', encoding='utf-8')
        self.assertIn('guide(v3).md', validate(root)[0][0])

    def test_description_is_not_markdown_navigation(self):
        dest = scaffold('demo', self.base, 'generic', 'Explain [example](missing.md).')
        self.assertEqual(validate(dest, allow_draft=True)[0], [])

    def test_compile_rejects_top_level_return(self):
        root = self.minimal()
        script = root / 'bad.py'
        script.write_text('return 42\n', encoding='utf-8')
        self.assertTrue(validate(root)[0])
        script.write_text('raise RuntimeError("must never run")\n', encoding='utf-8')
        self.assertEqual(validate(root), ([], []))

    def test_symlinked_ignored_folder_rejected(self):
        root = self.minimal()
        target = self.base / 'sandbox'
        target.mkdir()
        (target / 'guide.md').write_text('Example', encoding='utf-8')
        try:
            (root / '.venv').symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest('directory symlink creation unavailable in this host')
        (root / 'guide.md').write_text('[guide](.venv/guide.md)', encoding='utf-8')
        self.assertTrue(validate(root)[0])

    def test_regular_ignored_folder_is_not_scanned(self):
        root = self.minimal()
        (root / '.venv').mkdir()
        (root / '.venv' / 'bad.py').write_text('def (', encoding='utf-8')
        self.assertEqual(validate(root), ([], []))

    def test_bad_python_is_not_executed(self):
        root = self.minimal()
        (root / 'broken.py').write_text('def broken(:\n', encoding='utf-8')
        self.assertTrue(validate(root)[0])

    def test_symlink_rejected(self):
        root = self.minimal()
        outside = self.base / 'outside.md'
        outside.write_text('outside', encoding='utf-8')
        try:
            (root / 'linked.md').symlink_to(outside)
        except OSError:
            self.skipTest('symlink creation unavailable in this host')
        self.assertTrue(validate(root)[0])

    def test_bom_rejected_with_diagnostic(self):
        root = self.minimal()
        entry = root / 'SKILL.md'
        entry.write_text('\ufeff' + entry.read_text(encoding='utf-8'), encoding='utf-8')
        self.assertTrue(validate(root)[0])

    def test_cli_exit_codes_and_other_working_directory(self):
        script = ROOT / 'scripts' / 'validate_skill.py'
        for args, expected in (([], 2), ([str(self.base)], 1), ([str(ROOT), '--repository'], 0)):
            result = subprocess.run([sys.executable, str(script), *args], cwd=self.base, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        result = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'scaffold_skill.py'),
                                 'cli-sample', '--output', str(self.base), '--description', 'Create summaries.'],
                                cwd=self.base, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.base / 'cli-sample' / 'SKILL.md').is_file())


if __name__ == '__main__':
    unittest.main()

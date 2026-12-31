#!/usr/bin/env python3
"""Validate the documented DBS package profile; never execute target code."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote, urlsplit

from metadata_checks import lifecycle, check_platform

NAME = re.compile(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z')
RESERVED = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)),
            *(f'lpt{i}' for i in range(1, 10))}
MARKER = re.compile(r'\bTODO\b|\bFIXME\b|\{\{[^{}]+\}\}')
LINK_START = re.compile(r'(?<!\\)\[[^\]\n]*\]\(')
DEFINITION = re.compile(r'^ {0,3}\[(?!\^)([^\]]+)\]:[ \t]*(?:<([^>]+)>|(\S+))')
REFERENCE = re.compile(r'(?<![\\\w])\[(?!\^)([^\]\n]*)\]\[([^\]\n]*)\]')
REQUIRED = ['SKILL.md', 'README.md', 'CONTRIBUTING.md', 'LICENSE', '.gitignore',
            'ATTRIBUTION.md', 'CHANGELOG.md', '.github/workflows/ci.yml',
            'docs/VALIDATION.md', 'tests/test_tools.py', 'evals/routing.json',
            'references/dbs-principles.md', 'references/testing-guide.md', 'references/tabular-data.md',
            'scripts/validate_skill.py', 'scripts/scaffold_skill.py']
REQUIRED += [f'references/platforms/{p}.md' for p in ('claude', 'chatgpt', 'codex')]
REQUIRED += [f'templates/{p}-skill-template.md' for p in ('generic', 'claude', 'chatgpt', 'codex')]
REQUIRED += ['scripts/metadata_checks.py', 'scripts/guards.py', 'scripts/evaluate.py', 'docs/ACCEPTANCE.md',
             'references/lifecycle.md', 'evals/acceptance.json', 'evals/behavior.json',
             'tests/test_release.py']
SKIP = {'.git', '__pycache__', '.venv', 'venv', '.pytest_cache'}


def valid_name(value):
    return (bool(NAME.fullmatch(value)) and len(value) <= 64 and value not in RESERVED
            and not any(token in value for token in ('claude', 'anthropic')))


def single_line(value):
    return (isinstance(value, str) and bool(value.strip())
            and value.splitlines() == [value]
            and not re.search(r'[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff]', value))


def parse_entry(text):
    lines = text.splitlines()
    if not lines or lines[0] != '---':
        raise ValueError('SKILL.md must start with --- frontmatter')
    try:
        end = lines.index('---', 1)
    except ValueError:
        raise ValueError('frontmatter closing --- is missing') from None
    result = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        match = re.fullmatch(r'(name|description): +([^\s].*)', line.rstrip(' '))
        if not match:
            raise ValueError('profile accepts only name and description on single lines')
        key, raw = match.groups()
        if key in result:
            raise ValueError(f'duplicate frontmatter field: {key}')
        if raw.startswith('"'):
            try:
                value = json.loads(raw)
            except json.JSONDecodeError:
                raise ValueError(f'{key}: use a JSON-compatible double-quoted string') from None
        else:
            # Keep ambiguous YAML indicators and typed scalars out of plain strings.
            if (raw[0] in "'|>!&*[]{}%@`#," or re.search(r'^[-?:](?:\s|$)|:(?:\s|$)|\s#', raw)
                    or raw.lower() in {'null', 'true', 'false', '~', 'yes', 'no', 'on', 'off'}
                    or re.fullmatch(r'[+-]?(?:[0-9][0-9_eE.+:-]*|\.[0-9]+(?:[eE][+-]?[0-9]+)?'
                                    r'|\.(?:inf|nan)|0(?:x[0-9a-f_]+|o[0-7_]+|b[01_]+))', raw, re.I)
                    or re.match(r'\d{4}-\d\d?-\d\d?[ Tt]', raw)):
                raise ValueError(f'{key}: unsupported scalar; use a double-quoted string')
            value = raw
        if not single_line(value):
            raise ValueError(f'{key} must be a nonempty single-line string')
        result[key] = value
    if set(result) != {'name', 'description'}:
        raise ValueError('name and description are required')
    return result, '\n'.join(lines[end + 1:])


def frontmatter(text):
    return parse_entry(text)[0]


def markdown_prose(text):
    """Skip ordinary code spans and matching backtick or tilde fences."""
    fence = None
    for line in text.splitlines():
        if fence:
            if fence.fullmatch(line):
                fence = None
            continue
        opening = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if opening:
            token = opening[1]
            fence = re.compile(r' {0,3}' + token[0] + '{' + str(len(token)) + r',}\s*')
            continue
        yield re.sub(r'(`+)(.+?)\1', '', line)


def label(value):
    return ' '.join(value.split()).casefold()


def markdown_links(text):
    """Check inline files, images and all one-line definitions, including shortcuts."""
    lines = list(markdown_prose(text))
    definitions = set()
    for line in lines:
        m = DEFINITION.match(line)
        if m:
            definitions.add(label(m[1]))
            yield m[2] or m[3]
    for line in lines:
        if DEFINITION.match(line):
            continue
        for opening in REFERENCE.finditer(line):
            key = label(opening[2] or opening[1])
            if key not in definitions:
                raise ValueError(f'undefined link reference [{key}]')
        for opening in LINK_START.finditer(line):
            rest = line[opening.end():].lstrip()
            if rest.startswith('<') and '>' in rest:
                yield rest[1:rest.index('>')]
                continue
            depth = 0
            for i, char in enumerate(rest):
                if char.isspace() or (char == ')' and not depth):
                    if i:
                        yield rest[:i]
                    break
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1


def empty_sections(text, generated):
    """Inspect real headings only. Content inside examples counts as content."""
    pending = None
    fence = None
    for line in text.splitlines():
        if fence:
            if fence.fullmatch(line):
                fence = None
            continue
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if marker:
            token = marker[1]
            fence = re.compile(r' {0,3}' + token[0] + '{' + str(len(token)) + r',}\s*')
            pending = None
            continue
        heading = re.match(r'^ {0,3}(#{1,6})\s+(.+)', line)
        if heading:
            level = len(heading[1])
            if pending and (level <= pending[0] or (generated and pending[1] == 'Direction')):
                yield pending[1]
            pending = (level, heading[2].strip()) if level > 1 else None
        elif line.strip():
            pending = None
    if pending:
        yield pending[1]


def redirected(path):
    # Check junctions without rejecting unrelated Windows cloud file attributes.
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or (os.name == 'nt' and
            getattr(info, 'st_reparse_tag', 0) == stat.IO_REPARSE_TAG_MOUNT_POINT)


def exact_file(root, relative):
    current = root
    for part in Path(relative).parts:
        if not current.is_dir() or part not in {p.name for p in current.iterdir()}:
            return False
        current = current / part
        if redirected(current):
            return False
    return current.is_file()


def validate(root, repository=False, allow_draft=False, check_folder=False,
             check_platform_metadata=False, check_lifecycle=False):
    errors, warnings = [], []
    root = Path(root)
    if not root.exists():
        return [f'not a directory: {root}'], []
    if redirected(root):
        return ['package root cannot be a symlink'], []
    root = root.resolve()
    if not root.is_dir():
        return [f'not a directory: {root}'], []
    if not exact_file(root, 'SKILL.md'):
        return ['missing exact-case SKILL.md file'], []
    # Reject symlinks before reading any package resources.
    files = []
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            if redirected(path):
                rel = path.relative_to(root).as_posix()
                errors.append(f'{rel}: symlinks and junctions are not supported')
            elif path.is_dir():
                if path.name not in SKIP:
                    pending.append(path)
            elif path.is_file():
                files.append(path)
    if errors:
        return errors, warnings
    fields = {}
    body = ''
    try:
        text = (root / 'SKILL.md').read_text(encoding='utf-8')
        fields, body = parse_entry(text)
        if not body.strip():
            errors.append('SKILL.md needs instructions after the frontmatter')
        if check_folder and fields['name'] != root.name:
            errors.append('skill name must match the installation folder exactly')
        if not valid_name(fields['name']):
            errors.append('name must be portable lowercase kebab-case, 1-64 characters, without reserved names')
        if len(fields['description']) > 1024 or any(c in fields['description'] for c in '<>'):
            errors.append('description must be <=1024 characters without angle brackets')
        if len(text.splitlines()) >= 500:
            errors.append('SKILL.md must be below 500 lines')
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(str(exc))
    name = fields.get('name', '')
    try:
        if exact_file(root, 'lifecycle.json'):
            data = json.loads((root / 'lifecycle.json').read_text(encoding='utf-8'))
            lifecycle(data, name, allow_draft, errors, warnings)
        elif check_lifecycle or (root / 'lifecycle.json').exists():
            errors.append('missing exact-case lifecycle.json')
        if check_platform_metadata:
            errors.extend(check_platform(root, name, exact_file))
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(f'metadata: {exc}')
    if repository:
        for rel in REQUIRED:
            if not exact_file(root, rel):
                errors.append(f'missing required file: {rel}')
    for path in sorted(files):
        rel = path.relative_to(root).as_posix()
        if path.suffix not in {'.md', '.py'}:
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except (OSError, UnicodeError) as exc:
            errors.append(f'{rel}: {exc}')
            continue
        if path.suffix == '.py':
            try:
                compile(text, rel, 'exec', dont_inherit=True)
            except (SyntaxError, ValueError) as exc:
                line = getattr(exc, 'lineno', None) or 1
                errors.append(f"{rel}:{line}: {getattr(exc, 'msg', exc)}")
            continue
        if rel.startswith('templates/'):
            continue
        # Draft markers are enforced in executable instructions, not prose about TODOs.
        if path.name == 'SKILL.md':
            if any(MARKER.search(line) for line in markdown_prose(text)):
                (warnings if allow_draft else errors).append(f'{rel}: unfinished draft markers')
            if rel == 'SKILL.md':
                text = body
                for title in empty_sections(body, exact_file(root, 'lifecycle.json')):
                    (warnings if allow_draft else errors).append(f'SKILL.md: empty section {title}')
        try:
            links = list(markdown_links(text))
        except ValueError as exc:
            errors.append(f'{rel}: {exc}')
            continue
        for link in links:
            try:
                if re.match(r'^[A-Za-z]:', link) or unquote(link).startswith(('/', '\\')) or '\\' in unquote(link):
                    raise ValueError('nonportable path')
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                # abspath normalizes dot segments without correcting wrong filename
                # case on Windows; resolve() would hide that portability defect.
                target = Path(os.path.abspath(path.parent / unquote(parsed.path)))
                target_rel = target.relative_to(root)
                if not exact_file(root, target_rel):
                    errors.append(f'{rel}: missing or case-mismatched link: {link}')
            except (ValueError, OSError):
                errors.append(f'{rel}: invalid or escaping link: {link}')
    return errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--repository', action='store_true', help='require the complete DBS repository layout')
    parser.add_argument('--allow-draft', action='store_true', help='warn instead of failing on starter markers')
    parser.add_argument('--check-folder', action='store_true', help='require folder name to match skill name')
    parser.add_argument('--check-platform-metadata', action='store_true',
                        help='check optional single-skill Claude JSON or Codex YAML (PyYAML)')
    parser.add_argument('--check-lifecycle', action='store_true', help='require lifecycle.json')
    args = parser.parse_args(argv)
    try:
        errors, warnings = validate(args.path, args.repository, args.allow_draft, args.check_folder,
                                    args.check_platform_metadata, args.check_lifecycle)
    except OSError as exc:
        errors, warnings = [str(exc)], []
    for warning in warnings:
        print(f'WARNING: {warning}')
    for error in errors:
        print(f'ERROR: {error}', file=sys.stderr)
    print(f'{"FAIL" if errors else "PASS"}: {len(errors)} errors, {len(warnings)} warnings')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())

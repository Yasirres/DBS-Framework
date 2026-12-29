#!/usr/bin/env python3
"""Create a new, explicitly unfinished DBS skill; never overwrite a destination."""
import argparse
import json
from pathlib import Path
import re
import sys

from validate_skill import single_line, valid_name

SOURCE = Path(__file__).resolve().parent.parent
PLATFORMS = ('generic', 'claude', 'chatgpt', 'codex')


def runtime_adapter(platform, name):
    """Copy runtime guidance only. Installation and smoke tests belong to DBS."""
    source = SOURCE / 'references' / 'platforms' / f'{platform}.md'
    text = source.read_text(encoding='utf-8')
    _, start, tail = text.partition('\n## Capability mapping\n')
    mapping, stop, _ = tail.partition('\n## Acceptance smoke test\n')
    if not start or not stop or not mapping.strip():
        raise ValueError(f'{source.name}: missing capability mapping section')
    setup = {
        'codex': f'Keep `{name}/SKILL.md` and its files together. In Codex CLI, select `${name}`.',
        'claude': f'Keep `{name}/SKILL.md` and its files together. In Claude Code, invoke `/{name}`. '
                  f'For Claude chat uploads, use a ZIP with one top-level `{name}/` folder.',
        'chatgpt': f'If Skills are enabled, check that `{name}` is installed in this workspace. '
                   'In plain chat, supply the instructions and required files directly.',
    }
    return f'# {name} on {platform}\n\n{setup[platform]}\n\n{mapping.strip()}\n'


def scaffold(name, output, platform, description):
    if not valid_name(name):
        raise ValueError('name must be portable lowercase kebab-case, 1-64 characters')
    if platform == 'claude' and any(x in name for x in ('claude', 'anthropic')):
        raise ValueError('reserved Claude skill name')
    if platform not in PLATFORMS:
        raise ValueError('unknown platform')
    if (not single_line(description) or len(description) > 1024
            or any(c in description for c in '<>')):
        raise ValueError('description must be nonempty, <=1024 characters, without newlines or angle brackets')
    templates = SOURCE / 'templates'
    template = (templates / 'generic-skill-template.md').read_text(encoding='utf-8').rstrip()
    if platform != 'generic':
        extension = (templates / f'{platform}-skill-template.md').read_text(encoding='utf-8')
        template += '\n\n' + extension.strip()
    template += '\n'
    values = {'name': name, 'title': name.replace('-', ' ').title(),
              'description_json': json.dumps(description, ensure_ascii=False)}
    def replace(match):
        if match[1] not in values:
            raise ValueError(f'unknown template marker: {match[1]}')
        return values[match[1]]
    content = re.sub(r'\{\{(\w+)\}\}', replace, template)
    adapter = runtime_adapter(platform, name) if platform != 'generic' else None
    lifecycle = {
        'schema': 1, 'name': name, 'version': '0.1.0', 'platform': platform,
        'dependencies': [], 'regression_cases': [], 'rollback': None,
    }
    output = Path(output).resolve()
    if output == SOURCE or SOURCE in output.parents:
        raise ValueError('choose an output outside the framework')
    output.mkdir(parents=True, exist_ok=True)
    destination = output / name
    destination.mkdir(exist_ok=False)
    # All reads and rendering occur before the new destination is created. If a write
    # fails, leave the partial new directory for inspection; never delete user data.
    (destination / 'SKILL.md').write_text(content, encoding='utf-8')
    (destination / 'lifecycle.json').write_text(
        json.dumps(lifecycle, indent=2) + '\n', encoding='utf-8')
    if adapter is not None:
        folder = destination / 'references' / 'platforms'
        folder.mkdir(parents=True)
        (folder / f'{platform}.md').write_text(adapter, encoding='utf-8')
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--output', type=Path, default=Path.cwd(), help='parent directory for the new skill')
    parser.add_argument('--platform', choices=PLATFORMS, default='generic')
    parser.add_argument('--description', required=True, help='what the capability does and when to use it')
    args = parser.parse_args(argv)
    try:
        destination = scaffold(args.name, args.output, args.platform, args.description)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    print(f'Created draft: {destination}')
    print('Complete TODOs and lifecycle.json, then validate without --allow-draft before use.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

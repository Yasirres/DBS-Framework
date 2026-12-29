"""Read-only checks for generated lifecycle and optional platform metadata."""
import json
import re


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def lifecycle(data, name, draft, errors, warnings):
    if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1
            or data.get('name') != name
            or data.get('platform') not in ('generic', 'codex', 'claude', 'chatgpt')
            or not isinstance(data.get('version'), str)
            or not re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}', data['version'])):
        errors.append('lifecycle.json: invalid schema, identity, platform or version')
        return
    if data['platform'] == 'claude' and any(x in name for x in ('claude', 'anthropic')):
        errors.append('lifecycle.json: reserved Claude skill name')
    for key, fields in [('dependencies', ('name', 'version', 'permission', 'fallback')),
                        ('regression_cases', ('input', 'expected'))]:
        values = data.get(key)
        if not isinstance(values, list) or any(
                not isinstance(v, dict) or not all(nonempty(v.get(k)) for k in fields)
                for v in values):
            errors.append(f'lifecycle.json: invalid {key}')
    incomplete = warnings if draft else errors
    if data.get('regression_cases') == []:
        incomplete.append('lifecycle.json: add regressions')
    if not nonempty(data.get('rollback')) or len(data['rollback'].strip()) < 2:
        incomplete.append('lifecycle.json: document rollback')


def check_platform(root, name, exact_file):
    errors = []
    for rel in ('agents/openai.yaml', '.claude-plugin/plugin.json'):
        path = root / rel
        if not path.exists():
            continue
        if not exact_file(root, rel):
            errors.append(f'{rel}: check exact path')
            continue
        text = path.read_text(encoding='utf-8')
        if rel.endswith('.json'):
            if any(x in name for x in ('claude', 'anthropic')):
                errors.append('reserved Claude skill name')
            obj = json.loads(text)
            if not isinstance(obj, dict) or obj.get('name') != name:
                errors.append(f'{rel}: plugin name must match this single-skill package')
            continue
        try:
            import yaml
        except ImportError:
            errors.append('agents/openai.yaml: optional check requires PyYAML')
            continue
        try:
            obj = yaml.safe_load(text)
        except yaml.YAMLError:
            errors.append(f'{rel}: invalid YAML')
            continue
        if not isinstance(obj, dict):
            errors.append(f'{rel}: expected mapping')
            continue
        iface, policy = obj.get('interface', {}), obj.get('policy', {})
        if not isinstance(iface, dict) or not isinstance(policy, dict):
            errors.append(f'{rel}: interface and policy must be mappings')
            continue
        for key in ('display_name', 'short_description', 'default_prompt'):
            if key in iface and not nonempty(iface[key]):
                errors.append(f'{rel}: invalid {key}')
        if 'default_prompt' in iface and not re.search(
                r'\$' + re.escape(name) + r'(?![\w-])', str(iface['default_prompt'])):
            errors.append(f'{rel}: default_prompt must mention the actual skill')
        if type(policy.get('allow_implicit_invocation', True)) is not bool:
            errors.append(f'{rel}: invalid implicit invocation flag')
        for key in ('icon_small', 'icon_large'):
            if key not in iface:
                continue
            ref = iface[key]
            if (not nonempty(ref) or not re.fullmatch(r'(?:\./)?assets/[^:\\]+', ref)
                    or '..' in ref.split('/') or not exact_file(root, ref)):
                errors.append(f'{rel}: invalid local {key}')
    return errors

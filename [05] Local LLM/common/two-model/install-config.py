#!/usr/bin/env python3
"""Preview, install or explicitly upgrade the two-model agents and local plugin."""
import argparse
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--install', action='store_true', help='Create settings only when JSON and JSONC are absent.')
mode.add_argument('--upgrade', action='store_true', help='Back up and update agent policies/plugin; retain provider, model, MCP and unrelated settings.')
parser.add_argument('--destination', type=Path, default=Path.home()/'.config/opencode/opencode.json')
args = parser.parse_args()
source = Path(__file__).resolve().parent
example = json.loads((source/'opencode-v2.example.json').read_text())
target = args.destination.expanduser()
if target.suffix != '.json':
    parser.error('--destination must be a .json file; JSONC requires a manual merge')
alternate = target.with_suffix('.jsonc')
if alternate.exists():
    raise SystemExit(f'KEEP: {alternate} exists. Merge manually; nothing changed.')
existing = json.loads(target.read_text()) if target.exists() else None
if existing is not None and args.install:
    raise SystemExit(f'KEEP: {target} exists. Preview first; use --upgrade only for the described policy changes.')
if existing is None and args.upgrade:
    raise SystemExit('No existing configuration. Use --install instead.')
settings = copy.deepcopy(example if existing is None else existing)
if existing is not None:
    agents = settings.setdefault('agents', {})
    for name, policy in example['agents'].items():
        agent = agents.setdefault(name, {})
        for key in ['description', 'system']:
            agent[key] = policy[key]
        for key in ['mode', 'model', 'steps']:
            if key in policy:
                agent.setdefault(key, policy[key])
        # Remove the direct-edit/shell restrictions installed by v1;
        # preserve other permissions and the user's model choices.
        permissions = agent.get('permissions', policy['permissions'])
        if name == 'orchestrator':
            permissions = [rule for rule in permissions if rule not in [
                {'action': 'edit', 'resource': '*', 'effect': 'deny'},
                {'action': 'shell', 'resource': '*', 'effect': 'deny'},
            ]]
        agent['permissions'] = permissions
    settings.setdefault('plugins', [])
    if './local/swift-guard' not in settings['plugins']:
        settings['plugins'].append('./local/swift-guard')

plugin = target.parent/'local/swift-guard'
print(f'Destination: {target}')
print('Update: final-step report compatibility fix, bounded delegation, two-attempt cap, direct main-model implementation.')
print('Existing providers, credentials, selected models, MCP entries and unrelated settings are retained on upgrade.')
print(f'Plugin: {plugin}')
if not (args.install or args.upgrade):
    print('Preview only. Nothing changed. Use --install for new settings or --upgrade for existing JSON settings.')
    raise SystemExit(0)

target.parent.mkdir(parents=True, exist_ok=True)
backup = target.parent/'backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
if existing is not None or plugin.exists():
    backup.mkdir(parents=True)
    if target.exists():
        shutil.copy2(target, backup/target.name)
    if plugin.exists():
        shutil.copytree(plugin, backup/'swift-guard')
    print(f'Backup: {backup}')
plugin.mkdir(parents=True, exist_ok=True)
for filename in ['package.json', 'index.js']:
    shutil.copy2(source/'swift-guard'/filename, plugin/filename)
# Remove only obsolete files installed by earlier versions, after backing up.
for filename in ['guard.mjs', 'guard.test.mjs']:
    (plugin/filename).unlink(missing_ok=True)
with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False, prefix='.opencode-', suffix='.tmp') as output:
    temporary = Path(output.name)
    json.dump(settings, output, indent=2)
    output.write('\n')
try:
    if args.install:
        # Atomic create without replacing settings that appeared meanwhile.
        os.link(temporary, target)
    else:
        if json.loads(target.read_text()) != existing:
            raise SystemExit('Settings changed during upgrade; kept them. Plugin files were updated; backup is above.')
        temporary.replace(target)
finally:
    temporary.unlink(missing_ok=True)
print('Saved. No model or application was started, stopped or restarted. OpenCode may reload watched settings.')

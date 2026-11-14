#!/usr/bin/env python3
"""Check final-step reporting with temporary files, isolated OpenCode state and local Swift only."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--opencode', type=Path, default=Path.home()/'.opencode/bin/opencode')
parser.add_argument('--base-url', default='http://127.0.0.1:18080/v1')
parser.add_argument('--steps', type=int, choices=range(3, 17), default=10)
parser.add_argument('--baseline', action='store_true', help='Disable the compatibility fix to reproduce the original failure.')
args = parser.parse_args()
base = args.base_url.rstrip('/')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(base.removesuffix('/v1')+'/health', timeout=5) as response:
    if json.load(response).get('status') != 'ok':
        raise SystemExit('Model is not ready.')
with opener.open(base.removesuffix('/v1')+'/slots', timeout=5) as response:
    if any(slot.get('is_processing') for slot in json.load(response)):
        raise SystemExit('Model is busy. Test was not started.')

source = Path(__file__).resolve().parent
fixture = Path(tempfile.mkdtemp(prefix='swift-report-check-'))
project = fixture/'project'
project.mkdir()
files = []
for number in range(1, args.steps):
    name = f'value-{number}.txt'
    (project/name).write_text(f'VALUE_{number}=verified-{number}\n')
    files.append(name)
settings = json.loads((source/'opencode-v2.example.json').read_text())
settings['model'] = 'swift-local/swift-qwen'
settings['default_agent'] = 'probe'
settings.pop('mcp', None)
settings['plugins'] = [] if args.baseline else [str(source/'swift-guard')]
settings['providers']['swift-local']['settings']['baseURL'] = base
settings['agents'] = {'probe': {
    'mode': 'primary', 'steps': args.steps,
    'system': 'Use read to read these files in order, one file per model step: '+', '.join(files)+'. Do not combine reads or use other tools. After all reads, report every VALUE exactly as observed. When tools are disabled, report the observed values and any incomplete work in text.',
    'permissions': [{'action': '*', 'resource': '*', 'effect': 'deny'},
                    {'action': 'read', 'resource': '*', 'effect': 'allow'}],
}}
config = fixture/'config/opencode'
config.mkdir(parents=True)
(config/'opencode.json').write_text(json.dumps(settings, indent=2))
env = os.environ.copy()
for key in ['OPENCODE_CONFIG', 'OPENCODE_CONFIG_DIR', 'OPENCODE_CONFIG_CONTENT']:
    env.pop(key, None)
for name in ['CONFIG', 'DATA', 'CACHE', 'STATE']:
    env[f'XDG_{name}_HOME'] = str(fixture/name.lower())
env['PWD'] = str(project)
command = [str(args.opencode), 'run', '--standalone', '--format', 'json', '--archived',
           '--agent', 'probe', '--model', 'swift-local/swift-qwen',
           'Read each numbered fixture in order, in separate calls, and report all observed values.']
print(f'Fixture and retained logs: {fixture}', flush=True)
result = subprocess.run(command, cwd=project, env=env, capture_output=True, text=True, timeout=240)
(fixture/'events.jsonl').write_text(result.stdout)
(fixture/'stderr.log').write_text(result.stderr)
events = []
for line in result.stdout.splitlines():
    try:
        events.append(json.loads(line))
    except ValueError:
        pass
reports = [event['part'].get('text', '') for event in events if event.get('type') == 'text']
finishes = [event['part'] for event in events if event.get('type') == 'step_finish']
reads = {
    str((project/Path(event['part']['state']['input']['path'])).resolve())
    for event in events if event.get('type') == 'tool_use'
    and event['part'].get('tool') == 'read'
    and event['part'].get('state', {}).get('status') == 'completed'
}
read_all = all(str((project/name).resolve()) in reads for name in files)
report = reports[-1] if reports else ''
database = fixture/'data/opencode/opencode.db'
with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as connection:
    models = [json.loads(row[0]) for row in connection.execute(
        'SELECT DISTINCT model FROM session_v2 WHERE model IS NOT NULL')]
local_only = bool(models) and all(model.get('providerID') == 'swift-local' for model in models)
passed = result.returncode == 0 and local_only and read_all and len(finishes) == args.steps and all(
    f'VALUE_{n}' in report and f'verified-{n}' in report for n in range(1, args.steps))
summary = {'passed': passed, 'baseline': args.baseline, 'steps_observed': len(finishes),
           'completed_fixture_reads': len(reads),
           'report_characters': len(report), 'last_finish': finishes[-1].get('reason') if finishes else None,
           'recorded_models': models, 'local_only': local_only, 'artifacts': str(fixture)}
(fixture/'result.json').write_text(json.dumps(summary, indent=2)+'\n')
print(json.dumps(summary, indent=2))
if not passed:
    raise SystemExit(1)

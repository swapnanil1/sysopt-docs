#!/usr/bin/env python3
"""Preview/install the example without replacing existing OpenCode settings."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--install', action='store_true', help='Create the config only if neither JSON nor JSONC exists.')
parser.add_argument('--destination', type=Path, default=Path.home()/'.config/opencode/opencode.json',
                    help='Alternative destination, for example a temporary path for checking the installer.')
args = parser.parse_args()
source = Path(__file__).resolve().with_name('opencode-v2.example.json')
content = source.read_text()
example = json.loads(content)
target = args.destination.expanduser()
alternate = target.with_suffix('.jsonc')
if alternate.exists():
    print(f'KEEP: {alternate} already exists. Merge the example manually; nothing was changed.')
    raise SystemExit(0)
if target.exists():
    try:
        same = json.loads(target.read_text()) == example
    except ValueError:
        same = False
    print(f'KEEP: {target} already exists.')
    print('It matches this example; continue to verification.' if same else
          'It differs from this example. Keep your settings and merge only the needed entries manually.')
    print('Nothing was changed.')
    raise SystemExit(0)
print(f'Source: {source}')
print(f'Destination: {target}')
if not args.install:
    print('Preview only. Run again with --install to create the configuration.')
    raise SystemExit(0)
target.parent.mkdir(parents=True, exist_ok=True)
with target.open('x') as output:
    output.write(content)
assert json.loads(target.read_text()) == example
print('Created. No model, application or service was started or restarted.')

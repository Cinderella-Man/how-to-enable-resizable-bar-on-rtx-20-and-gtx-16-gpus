#!/usr/bin/env python3
"""What this guide shares with VRAMShare and the P2P guide, which carry the same steps for the same cards:

- the geforce-bar1-resize commit README.md checks out is the one VRAMShare's docs/machine-setup.md and the P2P guide's
  docs/procedure.md check out: the three move that pin together;
- scripts/gpu-usbc-off is their copy (VRAMShare's scripts/gpu-usbc-off, the P2P guide's tools/turing/gpu-usbc-off)
  line for line, except the comment that says which page describes it.

  VRAMSHARE=DIR P2P_GUIDE=DIR tools/ci/check-versions.py [ROOT]     exit 1 on a difference
"""
import os
import re
import sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
others = {'VRAMShare': (os.environ.get('VRAMSHARE'), 'docs/machine-setup.md', 'scripts/gpu-usbc-off'),
          'the P2P guide': (os.environ.get('P2P_GUIDE'), 'docs/procedure.md', 'tools/turing/gpu-usbc-off')}
missing = [k for k, (d, _, _) in others.items() if not d]
if missing:
    sys.exit('set VRAMSHARE and P2P_GUIDE to checkouts of the two projects (missing: ' + ', '.join(missing) + ')')
BAR1 = re.compile(r'git clone https://github\.com/[\w.-]+/geforce-bar1-resize(?:\.git)?(?:[ \t][^\n]*)?\n\s*'
                  r'(?:cd [^\n]*\n\s*)?git checkout ([0-9a-f]{40})')
WHERE = re.compile(r'^# Used as ExecStartPre= of geforce-bar1-resize\.service')
problems = []


def text(*path):
    return open(os.path.join(*path), encoding='utf-8').read()


mine = set(BAR1.findall(text(root, 'README.md')))
if len(mine) != 1:
    problems.append(f'README.md: {len(mine)} geforce-bar1-resize pins, want one: {sorted(mine)}')
script = [line.rstrip() for line in text(root, 'scripts/gpu-usbc-off').split('\n') if not WHERE.match(line)]
for name, (d, page, copy) in others.items():
    theirs = set(BAR1.findall(text(d, page)))
    if theirs != mine:
        problems.append(f'geforce-bar1-resize: README.md pins {sorted(mine)}, {name}\'s {page} {sorted(theirs)}')
    other = [line.rstrip() for line in text(d, copy).split('\n') if not WHERE.match(line)]
    if other != script:
        first = next((i for i, (a, b) in enumerate(zip(script, other)) if a != b), min(len(script), len(other)))
        problems.append(f'scripts/gpu-usbc-off differs from {name}\'s {copy} (first at line {first + 1} without the '
                        f'"Used as ExecStartPre=" comment)')

print(f'geforce-bar1-resize {", ".join(c[:7] for c in sorted(mine)) or "?"}; gpu-usbc-off against '
      + ' and '.join(f"{n}'s {c}" for n, (_, _, c) in others.items()))
for p in problems:
    print('MISMATCH', p)
print(f'{len(problems)} mismatches')
sys.exit(1 if problems else 0)

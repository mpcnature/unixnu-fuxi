#!/usr/bin/env python3
"""Report where the 27-generation build scripts live and what each one needs.

The two 27 kernel recipes are ordered lists of script commands. Some of those scripts are shared in
UniXNU, some belong to the board, and a board that assumes the wrong split writes files it cannot
resolve. This prints the split and each script's input contract (environment variables and the board
sources or JSON inputs it names), so a port can copy the small board scripts and leave the shared ones
alone.

    scripts/audit-board-scripts.py --sheng ../UniXNU-sheng --unixnu ../UniXNU

Exit status is 1 when a script named in this file is missing from both trees.
"""
import argparse
import pathlib
import re
import sys

# Script commands that appear in the 27 kernel archive lists, with the owner the trees show.
SCRIPTS = {
    'build-corecrypto-14.py': 'shared',
    'build-libpthread-kernel.py': 'shared',
    'build-sheng-source-storage.py': 'shared',
    'build-fileset-release-reference.py': 'shared',
    'fetch-adreno-inputs.py': 'shared',
    'build-adreno740-accelerator.py': 'shared',
    'fetch-sheng-dts.py': 'board',
    'prepare-sheng-gmu.py': 'board',
    'prepare-sheng-gpu-smmu.py': 'board',
    'prepare-sheng-gmu-votes.py': 'board',
    'build-adreno740-kits.py': 'board',
    'build-gop-legacy-display-27.py': 'board',
}

ENV = re.compile(r"os\.environ(?:\.get)?[\[(]'([A-Z_0-9]+)'")
SOURCES = re.compile(r"'([A-Za-z0-9_]+\.(?:c|cpp|mm|S))'")
INPUTS = re.compile(r"'([A-Za-z0-9_./-]+\.(?:json|bin|dts|dtsi|toml))'")


def describe(path):
    text = path.read_text(errors='replace')
    return {
        'bytes': len(text),
        'env': sorted(set(ENV.findall(text))),
        'sources': sorted(set(SOURCES.findall(text))),
        'inputs': sorted(set(INPUTS.findall(text))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sheng', type=pathlib.Path, required=True, help='UniXNU-sheng checkout')
    parser.add_argument('--unixnu', type=pathlib.Path, required=True, help='UniXNU checkout')
    args = parser.parse_args()

    missing = []
    print('| Script | Owner | Found in | Bytes | Environment | Board sources / inputs |')
    print('| --- | --- | --- | --- | --- | --- |')
    for name, owner in SCRIPTS.items():
        hits = [d for d in (args.sheng / 'scripts', args.unixnu / 'scripts') if (d / name).is_file()]
        if not hits:
            missing.append(name)
            print(f'| `{name}` | {owner} | **missing** | | | |')
            continue
        info = describe(hits[0] / name)
        where = ', '.join('sheng' if h == args.sheng / 'scripts' else 'UniXNU' for h in hits)
        items = info['sources'] + info['inputs']
        shown = ', '.join(f'`{i}`' for i in items[:6])
        if len(items) > 6:
            shown += f' (+{len(items) - 6})'
        print(f"| `{name}` | {owner} | {where} | {info['bytes']} | "
              f"{', '.join(f'`{e}`' for e in info['env']) or '-'} | {shown or '-'} |")

    if missing:
        print(f'\n{len(missing)} script(s) not found in either tree: {", ".join(missing)}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

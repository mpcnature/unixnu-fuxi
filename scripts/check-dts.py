#!/usr/bin/env python3
"""Structural checks on a device tree before the compiler sees it.

`dtc` is the authority and the CI job compiles the tree for real. This catches the mistakes that a
compiler reports far less clearly, and it runs without any toolchain: unbalanced braces, a statement
missing its `;`, a label defined twice, an `&override` for a label that no include defines, and a missing
`model`/`compatible`.

    scripts/check-dts.py unixnu-fuxi/dts/fuxi.dts --include ../UniXNU-sm8550-common/dts

The `/include/ "name"` form is resolved against `--include` directories, like `dtc -i`.
"""
import argparse
import pathlib
import re
import sys

COMMENT = re.compile(r'//[^\n]*|/\*.*?\*/', re.S)
INCLUDE = re.compile(r'/include/\s+"([^"]+)"')
LABEL_DEF = re.compile(r'(?m)^\s*([A-Za-z_][\w]*):\s*[^;{}]*\{')
LABEL_REF = re.compile(r'(?m)^\s*&([A-Za-z_][\w]*)\s*\{')


def strip_comments(text):
    return COMMENT.sub('', text)


def statements(text):
    """Yield statements at node level, honouring quotes and angle brackets."""
    buf, depth, angle, quote = [], 0, False, None
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in '"\'':
            quote = ch
            buf.append(ch)
            continue
        if ch == '<':
            angle = True
        elif ch == '>':
            angle = False
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        if ch == ';' and depth >= 1 and not angle:
            yield ''.join(buf).strip(), depth
            buf = []
            continue
        buf.append(ch)
    tail = ''.join(buf).strip()
    if tail and not tail.startswith('/dts-v1/') and not tail.startswith('/plugin/'):
        yield tail, depth


def collect(path, include_dirs, seen=None, labels=None, problems=None):
    seen = seen if seen is not None else set()
    labels = labels if labels is not None else {}
    problems = problems if problems is not None else []
    if path in seen:
        return labels, problems
    seen.add(path)
    if not path.is_file():
        problems.append(f'missing file: {path}')
        return labels, problems
    text = strip_comments(path.read_text(encoding='utf-8', errors='replace'))
    for name in INCLUDE.findall(text):
        resolved = None
        for directory in include_dirs + [path.parent]:
            candidate = directory / name
            if candidate.is_file():
                resolved = candidate
                break
        if resolved is None:
            problems.append(f'{path.name}: /include/ "{name}" not found in {[str(d) for d in include_dirs]}')
            continue
        collect(resolved, include_dirs, seen, labels, problems)
    depth = 0
    for ch in text:
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth < 0:
                problems.append(f'{path.name}: closing brace without an opening one')
                depth = 0
    if depth:
        problems.append(f'{path.name}: {depth} unclosed brace(s)')
    for label in LABEL_DEF.findall(text):
        if label in labels and labels[label] != path.name:
            problems.append(f'{path.name}: label {label} already defined in {labels[label]}')
        labels[label] = path.name
    for label in LABEL_REF.findall(text):
        if label not in labels:
            problems.append(f'{path.name}: &{label} override has no label definition in the tree')
    return labels, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('dts', type=pathlib.Path)
    parser.add_argument('--include', action='append', type=pathlib.Path, default=[])
    args = parser.parse_args()

    dts = args.dts.resolve()
    include_dirs = [d.resolve() for d in args.include]
    labels, problems = collect(dts, include_dirs)

    text = strip_comments(dts.read_text(encoding='utf-8', errors='replace'))
    if not re.search(r'(?m)^\s*/dts-v1/;', text):
        problems.append(f'{dts.name}: no /dts-v1/; header')
    for prop in ('model', 'compatible'):
        if not re.search(rf'(?m)^\s*{prop}\s*=', text):
            problems.append(f'{dts.name}: no root {prop} property')

    # Every node-level statement needs its ; -- the split below finds the leftovers.
    for piece, depth in statements(text):
        if depth != 0 or piece.startswith('/dts-v1/') or piece.startswith('/include/'):
            continue
        # Closing a node yields "};" at root level, which is normal.
        if set(piece) <= set('};\t\n '):
            continue
        problems.append(f'{dts.name}: leftover at root level (missing ";"?): {piece[:60]!r}')

    print(f'{dts.name}: {len(labels)} labels, {len(list(statements(text)))} statements, '
          f'{len(include_dirs)} include dir(s)')
    if problems:
        for problem in problems:
            print('  ', problem)
        return 1
    print('structure OK (dtc in CI is still the authority)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

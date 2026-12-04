#!/usr/bin/env python3
"""Lint the GitHub Actions workflows without a YAML library.

GitHub's parser is the authority, but most broken workflows fail on a handful of things that are cheap
to catch locally: tabs, odd indentation, an action reference without a version, a step that has neither
`run` nor `uses`, or a job without `runs-on`. This checks those, and says plainly that it is a lint and
not a parse.

    scripts/check-workflows.py [--dir .github/workflows]
"""
import argparse
import pathlib
import re
import sys

ACTION = re.compile(r'^(?:[\w.-]+/[\w.-]+(?:/[\w.-]+)*)@[\w.\-/]+$')
JOB = re.compile(r'(?m)^  ([A-Za-z0-9_-]+):\s*$')
STEP = re.compile(r'(?m)^\s+- (?:(?:name|uses|run):)')


def lint(path):
    errors = []
    lines = path.read_text(encoding='utf-8').splitlines()
    for number, line in enumerate(lines, 1):
        if '\t' in line:
            errors.append(f'{number}: tab character')
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        indent = len(line) - len(line.lstrip(' '))
        if indent % 2:
            errors.append(f'{number}: indentation is {indent} spaces, not a multiple of 2')

    text = '\n'.join(lines)
    for key in ('name:', 'jobs:'):
        if not re.search(rf'(?m)^{re.escape(key)}', text):
            errors.append(f'missing top-level {key}')

    match = re.search(r'(?m)^jobs:\s*$', text)
    jobs_text = ''
    if match:
        jobs_text = text[match.end():]
        nxt = re.search(r'(?m)^[A-Za-z]', jobs_text)
        if nxt:
            jobs_text = jobs_text[:nxt.start()]

    jobs = JOB.findall(jobs_text)
    if not jobs:
        errors.append('no jobs found under jobs:')
    for job in jobs:
        parts = re.split(rf'(?m)^  {re.escape(job)}:\s*$', jobs_text, maxsplit=1)
        if len(parts) < 2:
            continue
        body = re.split(r'(?m)^  [A-Za-z0-9_-]+:\s*$', parts[1], maxsplit=1)[0]
        if re.search(r'(?m)^    uses:', body):
            # A job that calls a reusable workflow has no runs-on and no steps of its own.
            continue
        if not re.search(r'(?m)^\s+runs-on:', body):
            errors.append(f'job {job}: no runs-on')
        if 'steps:' not in body:
            errors.append(f'job {job}: no steps')
            continue
        starts = [m.start() for m in STEP.finditer(body)]
        if not starts:
            errors.append(f'job {job}: steps list is empty')
        for index, start in enumerate(starts):
            end = starts[index + 1] if index + 1 < len(starts) else len(body)
            chunk = body[start:end]
            head = chunk.splitlines()[0].strip()
            if 'uses:' not in chunk and 'run:' not in chunk:
                errors.append(f'job {job}: step {head!r} has neither run nor uses')

    for uses in re.findall(r'(?m)^\s+(?:- )?uses: (\S+)', text):
        if uses.startswith('./'):
            continue
        if not ACTION.match(uses):
            errors.append(f'action reference without an owner/repo@ref: {uses}')

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dir', default='.github/workflows')
    args = parser.parse_args()
    directory = pathlib.Path(args.dir)
    files = sorted(directory.glob('*.yml')) + sorted(directory.glob('*.yaml'))
    if not files:
        sys.exit(f'{directory}: no workflow files')

    failed = 0
    for path in files:
        errors = lint(path)
        if errors:
            failed += 1
            print(f'{path}: {len(errors)} problem(s)')
            for e in errors:
                print('  ', e)
        else:
            print(f'{path}: lint OK (not a YAML parse)')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Validate the evidence entries of a device porting record.

`docs/porting/records.md` defines what each completion level needs: a `source` entry needs a reference
and a result, a `host` or `device` entry also needs the command and a full 40-character revision. A
reference is an HTTPS URL or a committed file relative to the device repository. This checks those
rules mechanically, so a record cannot quietly claim more than it can show.

    scripts/check-evidence.py --device .
    scripts/check-evidence.py --device . --self-test

`--self-test` builds three temporary records (one valid, one host entry without a revision, one with a
broken reference) and asserts the validator accepts the first and rejects the other two.
"""
import argparse
import pathlib
import re
import sys
import tempfile
import tomllib

KINDS = {'source', 'host', 'device'}
REVISION = re.compile(r'^[0-9a-f]{40}$')


def check_record(device, data):
    errors = []
    for area in data.get('area', []):
        for i, ev in enumerate(area.get('evidence', [])):
            where = f"{area.get('id', '?')}[{i}]"
            kind = ev.get('kind')
            if kind not in KINDS:
                errors.append(f'{where}: kind {kind!r} is not one of {sorted(KINDS)}')
                continue
            ref = ev.get('reference') or ''
            if not ref:
                errors.append(f'{where}: no reference')
            elif ref.startswith(('http://', 'https://')):
                pass
            elif not (device / ref).exists():
                errors.append(f'{where}: reference {ref!r} is neither HTTPS nor an existing file')
            if not (ev.get('result') or '').strip():
                errors.append(f'{where}: empty result')
            if kind in ('host', 'device'):
                if not (ev.get('command') or '').strip():
                    errors.append(f'{where}: {kind} entry without a command')
                rev = ev.get('revision') or ''
                if not REVISION.match(rev):
                    errors.append(f'{where}: {kind} entry needs a 40-character revision, got {rev!r}')
    return errors


def load(device):
    path = device / 'porting.toml'
    if not path.is_file():
        sys.exit(f'{path}: not found')
    with open(path, 'rb') as f:
        return tomllib.load(f)


def self_test(device):
    valid = {'area': [{'id': 'x', 'evidence': [
        {'kind': 'source', 'reference': 'https://example.com/doc', 'result': 'r'},
        {'kind': 'host', 'reference': 'https://example.com/log', 'result': 'r',
         'command': 'make', 'revision': 'a' * 40},
    ]}]}
    no_rev = {'area': [{'id': 'x', 'evidence': [
        {'kind': 'host', 'reference': 'https://example.com/log', 'result': 'r', 'command': 'make'},
    ]}]}
    bad_ref = {'area': [{'id': 'x', 'evidence': [
        {'kind': 'source', 'reference': 'docs/missing.md', 'result': 'r'},
    ]}]}

    failures = []
    if check_record(device, valid):
        failures.append('valid record rejected: ' + '; '.join(check_record(device, valid)))
    if not check_record(device, no_rev):
        failures.append('host entry without revision accepted')
    if not check_record(device, bad_ref):
        failures.append('missing-file reference accepted')

    with tempfile.NamedTemporaryFile('w', suffix='.toml', delete=False, encoding='utf-8') as f:
        f.write('[device]\nname = "t"\n\n[[area]]\nid = "x"\nstatus = "planned"\n')
        f.write('evidence = [{ kind = "host", reference = "https://example.com", result = "r" }]\n')
        temp = pathlib.Path(f.name)
    with open(temp, 'rb') as f:
        if not check_record(device, tomllib.load(f)):
            failures.append('TOML round-trip without revision accepted')
    temp.unlink()

    if failures:
        for f in failures:
            print('SELF-TEST FAIL:', f)
        return 1
    print('self-test: valid record accepted; missing revision and bad reference rejected')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--device', type=pathlib.Path, default=pathlib.Path('.'))
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    device = args.device.resolve()

    if args.self_test:
        return self_test(device)

    data = load(device)
    errors = check_record(device, data)
    areas = len(data.get('area', []))
    entries = sum(len(a.get('evidence', [])) for a in data.get('area', []))
    if errors:
        print(f'{len(errors)} evidence problem(s) over {areas} areas / {entries} entries:')
        for e in errors:
            print('  ', e)
        return 1
    print(f'{areas} areas, {entries} evidence entries: all references and revisions valid')
    return 0


if __name__ == '__main__':
    sys.exit(main())

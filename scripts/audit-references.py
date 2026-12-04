#!/usr/bin/env python3
"""Resolve every cross-repository reference in `board.toml` before a build does.

The board names paths in five namespaces: `arch:`, `soc:`, `os:`, `device:` and `tree:`. A typo or a
stale pin is not a build finding but a four-hour CI run that stops at "no such file". This checks the
references against checkouts on disk: config fragments, patch series, the device tree and its labels, the
kernel archive commands, and the firmware description.

    scripts/audit-references.py --device . --unixnu ../UniXNU --soc ../UniXNU-sm8550-common [--uefi ../uefi-fuxi]

Exit status is 0 only when every reference resolves. The device tree label check reads the labels that
the SoC DTSI defines and the `&label` overrides the board DTS applies, so a renamed node is caught here
rather than by the device-tree compiler.
"""
import argparse
import pathlib
import re
import sys
import tomllib

LABEL_DEF = re.compile(r'(?m)^\s*([A-Za-z_][\w]*):\s*[A-Za-z_][\w-]*@?[\w,.-]*\s*\{')
LABEL_REF = re.compile(r'&([A-Za-z_][\w]*)')


def load(path):
    with open(path, 'rb') as handle:
        return tomllib.load(handle)


def profile_arch(unixnu, profile):
    path = unixnu / 'profiles/os' / profile / 'profile.toml'
    if not path.is_file():
        return None
    return load(path).get('os', {}).get('arch')


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--device', type=pathlib.Path, default=pathlib.Path('.'))
    parser.add_argument('--unixnu', type=pathlib.Path, required=True)
    parser.add_argument('--soc', type=pathlib.Path, required=True)
    parser.add_argument('--uefi', type=pathlib.Path)
    args = parser.parse_args()

    device, unixnu, soc = args.device.resolve(), args.unixnu.resolve(), args.soc.resolve()
    board = load(device / 'board.toml')
    profile = board['board']['os_profile']
    arch = profile_arch(unixnu, profile)
    roots = {
        'device': device,
        'soc': soc,
        'unixnu': unixnu,
        'arch': unixnu / 'profiles/arch' / (arch or 'unknown'),
        'os': unixnu / 'profiles/os' / profile,
    }

    problems, checked = [], 0

    def resolve(ref, where, roots_map=None):
        nonlocal checked
        roots_map = roots_map or roots
        prefix, _, rest = ref.partition(':')
        if prefix not in roots_map:
            problems.append(f'{where}: unknown namespace {prefix!r} in {ref!r}')
            return None
        path = roots_map[prefix] / rest
        checked += 1
        if not path.exists():
            problems.append(f'{where}: {ref} -> {path} does not exist')
            return None
        return path

    def check_archive(ref, where):
        nonlocal checked
        if ref.startswith('component:'):
            name = ref.split(':', 1)[1]
            catalog = load(unixnu / 'components.toml')
            ids = {c['id'] for c in catalog['component']}
            checked += 1
            if name not in ids:
                problems.append(f'{where}: component:{name} is not in the upstream catalog '
                                f'(a patch or a fork may add it)')
            return
        script = ref.split()[0]
        if not script.endswith('.py'):
            return
        candidates = [unixnu / 'scripts' / script, device / 'scripts' / script, soc / 'scripts' / script]
        checked += 1
        if not any(p.is_file() for p in candidates):
            problems.append(f'{where}: archive script {script} is in none of {[str(c) for c in candidates]}')

    # Components the board selects must be in the upstream catalog or added by a patch in this repository.
    catalog_ids = {c['id'] for c in load(unixnu / 'components.toml')['component']}
    for patch in sorted((device / 'patches/upstream').glob('*.patch')):
        catalog_ids |= set(re.findall(r'(?m)^\+id = "(\w+)"', patch.read_text(encoding='utf-8', errors='replace')))

    def check_component(name, where):
        nonlocal checked
        checked += 1
        if name not in catalog_ids:
            problems.append(f'{where}: component {name} is in neither the upstream catalog nor patches/upstream')

    for name in board.get('components', {}).get('include', []):
        check_component(name, 'components.include')
    for override_name, override in board.get('os_overrides', {}).items():
        for name in override.get('components', {}).get('include', []):
            check_component(name, f'os_overrides.{override_name}.components.include')

    kernel = board.get('kernel', {})
    for ref in kernel.get('config_fragments', []):
        resolve(ref, 'config_fragments')
    for ref in kernel.get('patch_series', []):
        resolve(ref, 'patch_series')

    for name, override in board.get('os_overrides', {}).items():
        section = override.get('kernel', {})
        # `os:` is the profile the command runs for: the override's own profile when one is selected.
        override_roots = dict(roots)
        override_roots['os'] = unixnu / 'profiles/os' / name
        for ref in section.get('config_fragments', []):
            resolve(ref, f'os_overrides.{name}.config_fragments', override_roots)
        for ref in section.get('patch_series', []):
            resolve(ref, f'os_overrides.{name}.patch_series', override_roots)
        for ref in section.get('archives', []):
            check_archive(ref, f'os_overrides.{name}.archives')

    for ref in kernel.get('archives', []):
        check_archive(ref, 'archives')

    tree = board.get('device_tree', {})
    dts_path = resolve(tree.get('source', ''), 'device_tree.source')
    for ref in tree.get('include_dirs', []):
        resolve(ref, 'device_tree.include_dirs')

    firmware = board.get('firmware', {})
    if firmware.get('dsc'):
        if args.uefi:
            checked += 1
            if not (args.uefi.resolve() / firmware['dsc']).is_file():
                problems.append(f'firmware.dsc: {firmware["dsc"]} is not in {args.uefi}')
        else:
            print('note: firmware.dsc skipped (--uefi not given)')

    if dts_path:
        text = dts_path.read_text(encoding='utf-8', errors='replace')
        includes = re.findall(r'/include/\s+"([^"]+)"', text)
        labels = set()
        for include in includes:
            candidate = soc / 'dts' / include
            if candidate.is_file():
                labels |= set(LABEL_DEF.findall(candidate.read_text(encoding='utf-8', errors='replace')))
            else:
                problems.append(f'device tree include {include} is not in {soc / "dts"}')
        for ref in sorted(set(LABEL_REF.findall(text))):
            checked += 1
            if ref not in labels:
                problems.append(f'device tree label &{ref} is not defined by the SoC includes {includes}')

    print(f'{checked} references checked against {unixnu.name} / {soc.name} / {device.name} (arch {arch}, profile {profile})')
    if problems:
        print(f'{len(problems)} unresolved:')
        for p in problems:
            print('  ', p)
        return 1
    print('all references resolve')
    return 0


if __name__ == '__main__':
    sys.exit(main())

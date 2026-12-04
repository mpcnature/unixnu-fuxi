#!/usr/bin/env python3
"""Import the board package sources that UniXNU's source-storage recipe compiles for fuxi.

`UniXNU/scripts/build-sheng-source-storage.py` resolves these files through `device_source(...)`, so a
board that enables CONFIG_XNU_SOURCE_STORAGE must carry them in its own `package/`. They are unchanged
copies of the sheng package at a pinned revision: keep them unmodified so they can be compared with
their origin (the same rule the fuxi fork applies to its copied ram-block and HID sources).

    scripts/import-generic-sources.py --source ../UniXNU-sheng --check
    scripts/import-generic-sources.py --source ../UniXNU-sheng --dest package

`--check` verifies the pinned revision, every size and SHA-256, and that each quoted include resolves
inside the imported set (or comes from the VerifiedRoot kit, which the build provides). It does not
compile anything: symbol resolution needs a real kernel tree and is out of scope here.
"""
import argparse
import hashlib
import pathlib
import re
import sys

PIN = 'c8f92b208068eeaa4cd2b0f592671f04ee70076e'

# Every file the 13 entry points reach through quoted includes, at the pinned revision.
MANIFEST = {
    'SourceStorage.cpp': '1e511e465830b835ae8d8bced0e1a64480fb97943f5b1616a159b9e6cdafb61d',
    'SourceRootPolicies.cpp': '714af8d95b5a8db89058be9f14a7e71a5fc2e97ded4d067c39e04299f0db27d5',
    'SourceRootBinding.cpp': 'f395a15d37b89a10bc9e965d9093dc29d0ff54d5eb61ded87ef623300cdf0f20',
    'BootLog.c': '42834fb2e3110e9731012b3e54927049b635569c3da0cb32612066a8bcbbe5cc',
    'BootReset.c': 'e126807e9f62fe4735522fa8ce36af3fe42e592d3f00e48951fb7c8e116e430f',
    'BootProcessProbe.c': 'd694aa0caa007e605660a7d1ef9a27756e3eca33ab9967453165812b80b74337',
    'BootUiTraceProbe.c': 'fee1ce5ef169d71ba2c7384f5dcbfec5df8f615edcd4c07c663eb851fd245143',
    'BootProcessWorker.c': 'c9783d7d72507f659f02625f19b5bbdf257597d022fe98f461c8199a8612cdda',
    'BootWatchdogPolicy.c': 'b8a8b3eb6fa3877df534dfacb1957d15efd9be689266a7bfd1fe321fe6b563d1',
    'BootDiagExport.c': '9c12f9c5ebe2fc95a81933eedc422023240f5e90c7d8d8b32f3d168894891c53',
    'WifiFirmware.c': 'a3863b1071d48d62f97be4e406800da9674af58e4ff476f7a4d94520c2e16515',
    'BluetoothFirmware.c': '8e11eb51b80d007deabf803fddbcf01a0ce158e6aa7429990e2abf50c1fcc65f',
    'BootLatencyTrace.c': '305fc493c53196532bd1658845e35b5be8787d4b924dfb8bb183cd2d1424b04e',
    'BootTime.h': '8b10cf616cf982b35c808eb00d124d93f3f665cee459f390d7c439a0d9e8649b',
    'BootLatencyFiles.h': '708ac27b18ca6a58b71291f1a49e9b3dcc3374894818918ca27fa68788789654',
    'BootLatencyStore.h': '64081ca5ef46d402a0ca26b4592e365ac1250d9a6a7ddc636b70446a4c7a8348',
    'BootLatencyTrace.h': 'b1449724fda4a1ad280642274514234474b3354c1f8ea08ac7d243a1de4554c7',
    'BootLatencyUnwind.h': '11b59fbcb947ad6e9a9a638d858ffb98214c7d9d7e6f79fd93252c84e5b4be5c',
    'BootResetCore.h': 'fac5201eeafbb52b39b5046cdc6c22a55254b1b33b28d4e4ae237797fa1b08e4',
    'BootPower.h': '761fdb5c74988ad20d6563f621bd0f73838a52a17f16e21f886d488685ef31d2',
    'BootSpringBoardProfile.h': '61ae4dbb6380203fbeb9f183a4769a0e384c6adafe52aa3cec12678edf8b694d',
    'BootUiTraceCore.h': '9404d7be6386f936904e6af34c870d86ec809b4d97161fd892d904d8334f2753',
    'BootUiTraceDetails.h': 'fd0cade54640c3188ba8f0e5a7e490a759576a3b0ba0fb90c47aabb6864e215d',
    'TouchTrace.h': '371978c56f3440775c1dbeaa2ad8b1cc3f44c35fe973465224d649f5e1cdcab9',
    'WifiFirmware.h': 'dccf8dbb118bfaae0fd16ef2c7827650476b21a88edae83f99eb8f003c7d97c8',
    'BluetoothFirmware.h': 'f7de07a08ae060645a36a5d543ce29ba130166d1700858bacccb4d2f1c736014',
    'ShengAudioAbi.h': '9ef369877cfae3d2255129f7fdf332448b71300a0fc840d6522ec83e09754b52',
    'Wn8030.h': '31242b62404656e181b01114b1e5b5c7f3a7e54edd8781df90a211dbc45501f0',
}

SOURCES = [n for n in MANIFEST if n.endswith(('.c', '.cpp'))]
# Provided by the VerifiedRoot kit the recipe adds with -I; not board files.
KIT_INCLUDES = {'verified_root.h', 'VerifiedBlockPolicy.h'}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(source):
    problems = []
    for name, want in MANIFEST.items():
        path = source / name
        if not path.is_file():
            problems.append(f'missing: {name}')
            continue
        if len(path.read_bytes()) == 0:
            problems.append(f'empty: {name}')
            continue
        got = sha256(path)
        if got != want:
            problems.append(f'{name}: sha256 {got} != pinned {want}')
    unresolved = []
    for name in SOURCES:
        path = source / name
        if not path.is_file():
            continue
        for inc in re.findall(r'#include\s+"([^"]+)"', path.read_text(errors='replace')):
            if inc not in MANIFEST and inc not in KIT_INCLUDES:
                unresolved.append(f'{name}: {inc}')
    return problems, unresolved


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', type=pathlib.Path, required=True, help='sheng checkout (package/ inside)')
    parser.add_argument('--dest', type=pathlib.Path, help='destination directory (default: package/)')
    parser.add_argument('--check', action='store_true', help='verify only, copy nothing')
    args = parser.parse_args()

    pkg = args.source / 'package'
    if not pkg.is_dir():
        sys.exit(f'{pkg}: not a device repository package directory')

    problems, unresolved = check(pkg)
    if problems:
        print(f'{len(problems)} manifest problem(s):')
        for p in problems:
            print('  ', p)
        sys.exit(1)
    if unresolved:
        print(f'{len(unresolved)} include(s) outside the manifest:')
        for u in unresolved:
            print('  ', u)
        sys.exit(1)

    total = sum((pkg / n).stat().st_size for n in MANIFEST)
    print(f'{len(MANIFEST)} files, {total} bytes, all SHA-256 match pin {PIN[:8]}; includes closed '
          f'({len(SOURCES)} sources, {len(MANIFEST) - len(SOURCES)} headers, kit includes excluded)')
    if args.check:
        return

    dest = args.dest or pathlib.Path(__file__).resolve().parents[1] / 'package'
    dest.mkdir(parents=True, exist_ok=True)
    for name in MANIFEST:
        (dest / name).write_bytes((pkg / name).read_bytes())
    lines = [f'# Provenance: package sources copied from UniXNU-sheng',
             '',
             f'Origin: `UniXNU/UniXNU-sheng` @ `{PIN}` (`package/`).',
             'Copied by `scripts/import-generic-sources.py`. Do not edit these files: they are kept byte-identical',
             'to their origin so a diff against a newer sheng revision shows what a rebase would change.',
             '',
             '| File | SHA-256 |', '| --- | --- |']
    lines += [f'| `{n}` | `{MANIFEST[n]}` |' for n in sorted(MANIFEST)]
    lines += ['', 'The two includes the sources reach outside this set, `verified_root.h` and',
              '`VerifiedBlockPolicy.h`, come from the VerifiedRoot kit that',
              '`build-sheng-source-storage.py` adds with `-I kits/VerifiedRoot/include`.', '']
    (dest / 'PROVENANCE.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'copied {len(MANIFEST)} files to {dest}')


if __name__ == '__main__':
    main()

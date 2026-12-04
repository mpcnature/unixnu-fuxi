#!/usr/bin/env python3
"""Check a host before starting the fuxi build, and say exactly what is missing.

The driver assumes macOS or Linux and fails deep inside the build when something is absent. This checks the
same things up front — host class, disk, the EDK2 clang set, dtc, the two checkouts, network — and prints
one verdict per line so a first build does not stall twenty minutes in.

    scripts/preflight-build.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device .
    scripts/preflight-build.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --min-free-gb 40

Exit status is 1 when any check fails. Nothing is written and nothing is downloaded.
"""
import argparse
import os
import pathlib
import platform
import shutil
import subprocess
import sys

EDK2_TOOLS = ['clang', 'lld-link', 'llvm-lib', 'llvm-rc']
BOOT_TOOLS = ['dtc', 'fdtput']


def find_tool(name):
    return shutil.which(name)


def check_host():
    system = platform.system()
    if system in ('Darwin', 'Linux'):
        return True, f'{system} ({platform.machine()}) — supported'
    return False, f'{system} ({platform.machine()}) — the driver supports macOS and Linux only'


def check_disk(path, minimum_gb):
    usage = shutil.disk_usage(path)
    free_gb = usage.free / 2**30
    ok = free_gb >= minimum_gb
    return ok, f'{free_gb:.1f} GiB free at {path} (need {minimum_gb:.0f} GiB)'


def check_uefi(path):
    if not path.is_dir():
        return False, f'{path}: not a checkout'
    dsc = list(path.glob('Platforms/*/*/*.dsc'))
    if not dsc:
        return False, f'{path}: no Platforms/*/*/*.dsc — is this the uefi-<device> checkout?'
    sub = path / 'Common/Mu'
    if not sub.exists():
        return False, f'{path}: submodules not initialised (Common/Mu missing) — git submodule update --init --recursive'
    return True, f'{path}: {len(dsc)} DSC(s), submodules present'


def check_unixnu(path):
    if not (path / 'unixnu').is_file():
        return False, f'{path}: not a UniXNU checkout (no unixnu entry point)'
    if not (path / 'profiles/os').is_dir():
        return False, f'{path}: no profiles/os'
    return True, f'{path}: driver and profiles present'


def check_git_https():
    git = find_tool('git')
    if not git:
        return False, 'git not found'
    env = dict(os.environ)
    result = subprocess.run([git, 'ls-remote', '--heads', 'https://github.com/UniXNU/UniXNU.git'],
                            capture_output=True, text=True, timeout=60, env=env)
    if result.returncode:
        hint = ''
        if 'schannel' in result.stderr or 'SEC_E_NO_CREDENTIALS' in result.stderr:
            hint = ' (Windows Schannel credential failure; try GIT_SSL_BACKEND=openssl)'
        return False, f'git cannot reach GitHub{hint}: {result.stderr.strip().splitlines()[-1:]}'
    return True, 'git reaches GitHub over HTTPS'


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--unixnu', type=pathlib.Path, default=pathlib.Path('../UniXNU'))
    parser.add_argument('--uefi', type=pathlib.Path, default=pathlib.Path('../uefi-fuxi'))
    parser.add_argument('--device', type=pathlib.Path, default=pathlib.Path('.'))
    parser.add_argument('--edk2', type=pathlib.Path, help='Mu_Basecore checkout, if it is not fetched automatically')
    parser.add_argument('--clang-bin', type=pathlib.Path, help='directory with the four EDK2 tools')
    parser.add_argument('--min-free-gb', type=float, default=40.0)
    parser.add_argument('--skip-network', action='store_true')
    args = parser.parse_args()

    rows = []

    ok, message = check_host()
    rows.append(('host', ok, message))

    ok, message = check_disk(pathlib.Path.cwd(), args.min_free_gb)
    rows.append(('disk', ok, message))

    ok, message = check_unixnu(args.unixnu)
    rows.append(('unixnu', ok, message))

    ok, message = check_uefi(args.uefi)
    rows.append(('uefi', ok, message))

    if args.edk2:
        rows.append(('edk2', (args.edk2 / 'BaseTools').is_dir(), f'{args.edk2}: BaseTools {"present" if (args.edk2 / "BaseTools").is_dir() else "missing"}'))
    else:
        rows.append(('edk2', True, 'not given; the driver fetches Mu_Basecore itself'))

    missing = [t for t in EDK2_TOOLS if not find_tool(t)]
    clang_dir = args.clang_bin
    if clang_dir:
        missing = [t for t in EDK2_TOOLS if not (clang_dir / f'{t}.exe').exists() and not (clang_dir / t).exists()]
        rows.append(('edk2 tools', not missing, f'{clang_dir}: ' + ('all four present' if not missing else f'missing {missing}')))
    else:
        rows.append(('edk2 tools', not missing, 'all four on PATH' if not missing else f'missing on PATH: {missing}'))

    missing = [t for t in BOOT_TOOLS if not find_tool(t)]
    rows.append(('dtc', not missing, 'dtc and fdtput on PATH' if not missing else f'missing: {missing} (needed by bootimg)'))

    if args.skip_network:
        rows.append(('network', True, 'skipped'))
    else:
        try:
            ok, message = check_git_https()
        except subprocess.TimeoutExpired:
            ok, message = False, 'git ls-remote timed out'
        rows.append(('network', ok, message))

    for name, ok, message in rows:
        print(f'{"OK  " if ok else "FAIL"}  {name:<11} {message}')

    failed = [name for name, ok, _ in rows if not ok]
    print()
    if failed:
        print(f'not ready: {", ".join(failed)}')
        return 1
    print('ready: build firmware, then the boot image')
    return 0


if __name__ == '__main__':
    sys.exit(main())

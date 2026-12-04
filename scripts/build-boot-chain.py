#!/usr/bin/env python3
"""Build and pack the fuxi boot chain: firmware, then the Android boot image.

The chain does not need a kernel: BootShim and DarwinBoot live in the firmware volume, so a first
`fastboot boot` can prove the ABL, the panel, the menu and the loader before any payload exists. That is
the point of this script — get the loader working, then argue about arm64e.

    scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --dry-run
    scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --no-payload

`--no-payload` builds the image in the "ramdisk" carrier mode, which is what a payload-less chain needs;
the board's committed `payload = "image"` requires a payload volume and is left untouched. `--dry-run`
prints the commands and the board edits without running anything.
"""
import argparse
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys

TOOLS = ['python3', 'clang', 'dtc', 'fdtput']
EDK2_TOOLS = ['llvm-lib', 'llvm-rc', 'lld-link']


def which(name):
    return shutil.which(name)


def prepare_board(device, workdir, no_payload):
    """Copy the board, lift the example guard, and optionally switch the payload carrier."""
    target = workdir / 'board'
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(device, target, ignore=shutil.ignore_patterns('.git', 'out', 'build', '.work'))
    path = target / 'board.toml'
    text = path.read_text(encoding='utf-8')
    text, n_example = re.subn(r'(?m)^example = true$', 'example = false', text)
    edits = [f'example = true -> false ({n_example} line(s))']
    if no_payload:
        text, n_payload = re.subn(r'(?m)^payload = "image"$', 'payload = "ramdisk"', text)
        edits.append(f'payload = "image" -> "ramdisk" ({n_payload} line(s))')
    path.write_text(text, encoding='utf-8', newline='\n')
    return target, edits


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--unixnu', type=pathlib.Path, required=True)
    parser.add_argument('--uefi', type=pathlib.Path, required=True)
    parser.add_argument('--device', type=pathlib.Path, default=pathlib.Path('.'))
    parser.add_argument('--os', default='27')
    parser.add_argument('--target', default='DEBUG')
    parser.add_argument('--no-payload', action='store_true')
    parser.add_argument('--workdir', type=pathlib.Path, default=pathlib.Path('.boot-chain'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    unixnu, uefi, device = args.unixnu.resolve(), args.uefi.resolve(), args.device.resolve()
    driver = unixnu / 'unixnu'
    if not driver.is_file():
        sys.exit(f'{driver}: not a UniXNU checkout (pass --unixnu)')

    board = device / 'board.toml'
    if not board.is_file():
        sys.exit(f'{board}: not a device repository (pass --device)')

    manifest = (board.read_text(encoding='utf-8').split('firmware', 1)[-1])
    dsc = re.search(r'(?m)^dsc = "([^"]+)"', board.read_text(encoding='utf-8'))
    dsc_path = uefi / dsc.group(1) if dsc else None
    if dsc_path and not dsc_path.is_file():
        message = f'{dsc_path}: firmware description missing (--uefi must be the fuxi firmware checkout)'
        if args.dry_run:
            print('warning:', message)
        else:
            sys.exit(message)

    missing = [tool for tool in TOOLS if not which(tool)]
    missing_edk2 = [tool for tool in EDK2_TOOLS if not which(tool)]
    if missing:
        print('missing host tools:', ', '.join(missing))
    if missing_edk2:
        print('missing EDK2 clang tools:', ', '.join(missing_edk2),
              '(CLANG_BIN must contain clang, lld-link, llvm-lib and llvm-rc)')

    workdir = args.workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    build_board, edits = prepare_board(device, workdir, args.no_payload)
    print(f'board copy: {build_board}')
    for edit in edits:
        print('  ', edit)

    dtb = uefi / 'Platforms/Xiaomi/fuxiPkg/FdtBlob/sm8550-xiaomi-fuxi.dtb'
    image = workdir / 'boot.img'
    commands = [
        ['./unixnu', 'defconfig', 'fuxi_ipados27_defconfig', '--device', str(build_board), '--os', args.os],
        ['./unixnu', 'build', 'firmware', '--device', str(build_board), '--os', args.os,
         '--uefi', str(uefi), '--target', args.target],
        ['./unixnu', 'bootimg', '--device', str(build_board), '--os', args.os, '--uefi', str(uefi),
         '--target', args.target, '--dtb', str(dtb), '-o', str(image)],
    ]

    for command in commands:
        printable = ' '.join(('"' + part + '"') if ' ' in part else part for part in command)
        print(f'+ (cd {unixnu}) {printable}')
        if args.dry_run:
            continue
        result = subprocess.run(command, cwd=unixnu)
        if result.returncode:
            sys.exit(f'failed with {result.returncode}: {printable}')

    if args.dry_run:
        print('\ndry run: nothing was built')
        return 0

    if not image.is_file():
        sys.exit(f'{image}: the boot image was not produced')
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    print(f'\nboot image: {image} ({image.stat().st_size} bytes, sha256 {digest})')
    report = image.parent / 'boot.json'
    if report.is_file():
        print(report.read_text(encoding='utf-8')[:2000])
    print('\nnext: fastboot boot', image, '  (RAM only; a power cycle returns to Android)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

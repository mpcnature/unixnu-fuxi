#!/usr/bin/env python3
"""Find the largest hole-free DRAM window a board can hand to XNU.

DarwinBoot receives one contiguous window ([payload.adt] owned_memory_size). The window has to sit
inside a run of RAM with no hole in it, because XNU maps it as one range and lists the holes separately
for the desktop profile. So the question "can this board run the macOS profile" starts as a question
about the board's memory map.

Input is the map itself: Android's `/proc/iomem` lines (`880000000-8b9d00000 : System RAM`), or plain
`START SIZE` pairs. Only lines naming System RAM are used unless `--all` is given.

    scripts/window-candidates.py iomem.txt --base 80000000 --align 200000 --min-gib 1
    scripts/window-candidates.py --demo

`--demo` uses only the two high rows measured on fuxi (an 8 GB and a 12 GB unit, as recorded by the
iPadOS 17 port) and says so: it is an illustration of the arithmetic, not the unit's full map, and its
windows are lower bounds because the low RAM rows are missing.
"""
import argparse
import re
import sys

MEASURED = [
    ('8 GB unit, high row', 0x880000000, 0x39D00000),
    ('12 GB unit, high row', 0x8C0000000, 0x140000000),
]

RANGE = re.compile(r'^\s*(?:0x)?([0-9a-fA-F]+)\s*-\s*(?:0x)?([0-9a-fA-F]+)\s*:?\s*(.*)$')
SIZE = re.compile(r'^\s*(?:0x)?([0-9a-fA-F]+)\s+(?:0x)?([0-9a-fA-F]+)\s*$')


def parse(lines, only_ram):
    ranges = []
    for line in lines:
        line = line.rstrip('\n')
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = RANGE.match(line)
        if m:
            start, end, label = int(m.group(1), 16), int(m.group(2), 16) + 1, m.group(3)
            if only_ram and 'System RAM' not in label:
                continue
        else:
            m = SIZE.match(line)
            if not m:
                continue
            start, end, label = int(m.group(1), 16), None, ''
            size = int(m.group(2), 16)
            end = start + size
        if end <= start:
            continue
        ranges.append((start, end))
    return sorted(ranges)


def merge(ranges):
    out = []
    for start, end in ranges:
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return [(s, e) for s, e in out]


def windows(intervals, base, align, min_bytes):
    found = []
    for start, end in intervals:
        if end <= base:
            continue
        start = max(start, base)
        aligned = (start + align - 1) // align * align
        size = (end - aligned) // align * align
        if size >= min_bytes:
            found.append((aligned, size))
    return sorted(found, key=lambda w: w[1], reverse=True)


def show(window):
    start, size = window
    return f'0x{start:X} + 0x{size:X} = {size / 2**30:.2f} GiB'


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('file', nargs='?', help='memory map (default: stdin)')
    parser.add_argument('--base', default='80000000', help='lowest allowed window start (hex)')
    parser.add_argument('--align', default='200000', help='window alignment (hex, default 2 MiB)')
    parser.add_argument('--min-gib', type=float, default=1.0)
    parser.add_argument('--all', action='store_true', help='use every range, not only System RAM')
    parser.add_argument('--expect-gib', type=float,
                        help='installed RAM, to catch a map that is not the unit (warns on >20%% difference)')
    parser.add_argument('--demo', action='store_true', help='use the two measured fuxi rows')
    args = parser.parse_args()

    if args.demo:
        print('# DEMO: only the two high rows measured on fuxi. The low RAM rows are missing, so these')
        print('# windows are lower bounds, not the unit maps. Real answer: run this on the unit iomem.')
        lines = [f'0x{s:X} 0x{n:X}' for _, s, n in MEASURED]
        names = [name for name, _, _ in MEASURED]
    else:
        if args.file:
            lines = open(args.file, encoding='utf-8', errors='replace').read().splitlines()
        else:
            lines = sys.stdin.read().splitlines()
        names = []

    intervals = merge(parse(lines, only_ram=not args.all))
    if not intervals:
        sys.exit('no RAM ranges parsed; expected "START-END : System RAM" or "START SIZE"')

    base = int(args.base, 16)
    align = int(args.align, 16)
    min_bytes = int(args.min_gib * 2**30)

    total = sum(e - s for s, e in intervals) / 2**30
    if args.expect_gib:
        if abs(total - args.expect_gib) > 0.2 * args.expect_gib:
            print(f'WARNING: parsed {total:.2f} GiB of RAM but the unit is said to have '
                  f'{args.expect_gib:.2f} GiB; check that the file is this unit\'s map and that '
                  f'non-RAM lines were not included', file=sys.stderr)

    for i, (start, end) in enumerate(intervals):
        label = names[i] if i < len(names) else 'merged interval'
        print(f'interval {i}: 0x{start:X}..0x{end:X} ({(end - start) / 2**30:.2f} GiB)  {label}')

    found = windows(intervals, base, align, min_bytes)
    print()
    if not found:
        print(f'no aligned window >= {args.min_gib} GiB above 0x{base:X}')
        return
    for start, size in found:
        print('window:', show((start, size)))


if __name__ == '__main__':
    main()

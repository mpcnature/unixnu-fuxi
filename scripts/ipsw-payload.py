#!/usr/bin/env python3
"""Extract the payload OCTET STRING from an Apple IM4P member inside an IPSW.

Apple's firmware members (`kernelcache.release.*`, `DeviceTree.*.im4p`) are DER-wrapped IM4P
containers. The payload is usually LZFSE (`bvx2`) and has to be decoded before it can be hashed or
read. This script only extracts the bytes; decoding is a separate tool:

    python3 scripts/ipsw-payload.py --ipsw iPhone18,3_27.0.1_24A446_Restore.ipsw \\
        --member kernelcache.release.v57 --out kernelcache.lzfse
    lzfse -decode -i kernelcache.lzfse -o kernelcache.bin
    sha256sum kernelcache.bin

The kernelcache pin the prelink expects is the SHA-256 of the decoded arm64 slice, not of the IM4P
member (docs/concepts/prelink.md). The member hash belongs in `[ipsw.sha256]`.
"""
import argparse
import pathlib
import sys
import zipfile


def tlv(buf, i):
    tag = buf[i]
    i += 1
    length = buf[i]
    i += 1
    if length & 0x80:
        n = length & 0x7F
        length = int.from_bytes(buf[i:i + n], 'big')
        i += n
    return tag, buf[i:i + length], i + length


def payload(data):
    tag, seq, _ = tlv(data, 0)
    if tag != 0x30:
        raise SystemExit('member is not a DER SEQUENCE')
    j = 0
    best = None
    while j < len(seq):
        t, value, j = tlv(seq, j)
        if t == 0x04 and (best is None or len(value) > len(best)):
            best = value
    if best is None:
        raise SystemExit('no OCTET STRING payload in the IM4P')
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ipsw', type=pathlib.Path, required=True)
    parser.add_argument('--member', required=True, help='member path inside the IPSW zip')
    parser.add_argument('--out', type=pathlib.Path, required=True)
    args = parser.parse_args()
    if not args.ipsw.is_file():
        parser.error(f'{args.ipsw}: not a file')
    with zipfile.ZipFile(args.ipsw) as archive:
        data = archive.read(args.member)
    out = payload(data)
    args.out.write_bytes(out)
    print(f'{args.out}: {len(out)} bytes, head {out[:4]!r}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

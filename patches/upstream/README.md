# Upstream patches for the fuxi boot image

Two patches carry the only changes the fuxi port needs from upstream `UniXNU/UniXNU`. They are written
against `UniXNU` @ `8542980` (`scripts/unixnu/bootimg.py`, `components.toml`) and were produced as unified
diffs with LF line endings, so they apply to a normal macOS or Linux checkout.

```sh
cd ../UniXNU
git am /path/to/0001-bootimg-text-offset-and-payload-in-image.patch
git am /path/to/0002-catalog-fuxi-fts-touch.patch
```

## 0001 — `text_offset` and `payload = "image"`

Two bootloader quirks of this phone, ported into upstream's structure (which gained `boot_template.py`
and the `kernel_compression`/`ramdisk_compression` options after the fuxi fork was cut, so this is a
re-implementation, not a cherry-pick):

| Change | Why fuxi needs it |
| --- | --- |
| `compile_shim(..., text_offset=None)` appends `-DTEXT_OFFSET=<n>` and expects the ARM64 header to carry it instead of the firmware base | the fuxi ABL answers `Load Error` for an image whose header asks for the firmware address |
| `[bootimg] payload = "image"` appends the payload volume after the firmware volume, rewrites the header image size at `0x10`, and substitutes the firmware checkout's placeholder ramdisk | the fuxi ABL keeps the boot image's ramdisk in `vendor_boot`, so the payload has to ride in the kernel image, where `FuxiBootMemoryDxe` publishes it |
| the template path rejects both options | a qualified template supplies its own shim and transport; mixing them would be a silent half-apply |

The shim side of `TEXT_OFFSET` lives in `uefi-fuxi`, not here. If a checkout's `BootShim.S` ignores the
define, the build now fails with `... ignores TEXT_OFFSET: the device config asks for text offset 0x0`
instead of producing an image the ABL will reject — that check is the reason the patch touches
`compile_shim` at all.

## 0002 — catalog entry for `FuxiFtsTouch`

Adds the board's touch component (`OddlyLabs/FuxiFtsTouch` @ `a9237037`, dependency `QcomGeniSpi`) after
`QcomGeniSpi` in the catalog, with `os_abi = ["ipados-17.7.11-21H461"]` and a comment that the 27 pairing
is unqualified. It does not claim 27 support; that is a measurement, not an edit.

## What was verified, and what was not

Verified on this host:

- `git apply --check` against a pristine LF checkout of both files — **OK** for both patches;
- after applying, `python -m py_compile scripts/unixnu/bootimg.py` — **OK**;
- after applying, `tomllib` parses `components.toml` and reports 29 components with `FuxiFtsTouch`
  between `QcomGeniSpi` and `GopFramebuffer`;
- the four new code paths are present in the applied file (`text_offset` pop, `carrier` read,
  `-DTEXT_OFFSET=`, `payload_carrier` report field).

Not verified, and not claimed:

- that the resulting image boots — it needs a macOS host, the firmware, and the phone;
- that upstream accepts the patches — they have not been sent, reviewed or merged;
- that the 17-generation fuxi image still builds on the patched tree. That regression is the acceptance
  test for 0001 and has to run on a host with Xcode.

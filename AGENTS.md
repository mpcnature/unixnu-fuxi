# Device agent guide

This repository owns the Xiaomi 13 (`fuxi`, SM8550 v2) board: DTS, peripheral wiring, component
selection, firmware inputs, the board recipes and packaging. Shared SM8550 resources belong to
`UniXNU-sm8550-common`; the build driver, the component catalog and the documentation belong to
`UniXNU`.

It targets the arm64e profiles `ipados-27.0.1-24A446` and `macos-27.3-26C5035r`. It is a draft:
`board.toml` keeps `example = true` until every item in `docs/GAPS.md` is closed.

## Read first

| Task | Required reading |
| --- | --- |
| Every change | [Porting](https://unixnu.com/porting/), [device repository](https://unixnu.com/porting/device-repository), [records](https://unixnu.com/porting/records), `docs/GAPS.md` |
| The 27 generation | [arm64e profiles](https://unixnu.com/porting/arm64e), [macOS profile](https://unixnu.com/porting/macos) |
| Hardware facts | `dts/fuxi.dts`, the selected SoC DTSI, and the fuxi facts the 17 port recorded in `fuxi_touch_panel_porting.md` and `facts/` |
| Drivers | [Adaptation sequence](https://unixnu.com/porting/drivers) and `docs/PORT-PLAN.md` |
| Baseband | [Baseband](https://unixnu.com/porting/baseband); never compile the Coachz IPA v4.2 adapter for this SoC |
| Images | [Prelink](https://unixnu.com/concepts/prelink), [payload](https://unixnu.com/concepts/payload), [UEFI](https://unixnu.com/porting/uefi-firmware) |

## Work

Take hardware values from the stock device tree or a measurement on the device, and write the source
beside the value. Other fuxi ports are references, not sources of truth. Do not copy GPL code (the
Android `fts_spi` driver) into this repository; the touch driver is a clean implementation from the
controller's protocol.

Run from the UniXNU fork checkout:

```sh
./unixnu defconfig fuxi_ipados27_defconfig -D ../UniXNU-fuxi --os 27
./unixnu status --json --os 27
./unixnu build kernel --os 27
python3 scripts/porting-record.py check --device ../UniXNU-fuxi
```

Never flash the device. A test image is started with `fastboot boot` only. See `docs/RUNBOOK.md`.

## Porting record

`porting.toml` is the shared record for both profiles: results for macOS go into the same areas and
name the profile and build. Move an area off `planned` only with the evidence its completion level
requires, and report host results and device observations separately, with the revision they were made
at.

# GPU and display scripts: which are shared, which are the board's

The 27 kernel archive lists hold twelve script commands besides the components. GAP G4 said "five board
recipes are sheng's"; that was wrong in both count and ownership. This page records what the two trees
actually contain and what fuxi has to write.

Reproduce with:

```sh
scripts/audit-board-scripts.py --sheng ../UniXNU-sheng --unixnu ../UniXNU
```

## The split

| Script | Owner | Found in | Bytes | Environment | Board sources / inputs |
| --- | --- | --- | --- | --- | --- |
| `build-corecrypto-14.py` | shared | UniXNU | 7775 | - | `project.json` |
| `build-libpthread-kernel.py` | shared | UniXNU | 5934 | `UNIXNU_LIBPTHREAD_COMMIT` | 4 sources + a compile record |
| `build-sheng-source-storage.py` | **shared** (despite the name) | UniXNU | 16634 | 7 `UNIXNU_*`/`XNU_*` variables | 27 board sources, all in `package/` (see [`PACKAGE-SOURCES.md`](PACKAGE-SOURCES.md)) |
| `build-fileset-release-reference.py` | shared | UniXNU | 11771 | `UNIXNU_XNU_TARGET` | 3 JSON inputs |
| `fetch-adreno-inputs.py` | shared | UniXNU | 3593 | `GH_TOKEN`, `GITHUB_TOKEN` | `scripts/data/adreno-inputs.json` |
| `build-adreno740-accelerator.py` | shared | UniXNU | 8018 | `UNIXNU_IPSW_BUILD`, `UNIXNU_XNU_TARGET` | ABI JSON + compile record |
| `fetch-sheng-dts.py` | board | sheng | 3232 | - | `sm8550-xiaomi-sheng.dts`, `sheng.preprocessed.dts`, `sources.json` |
| `prepare-sheng-gmu.py` | board | sheng | 8513 | - | `a6xx_catalog.c`, `a6xx_gmu.c`, `a6xx_gpu.c`, `gmu_gen70200.bin`, `adreno-inputs.json` |
| `prepare-sheng-gpu-smmu.py` | board | sheng | 2370 | - | `sheng-platform.json`, `adreno-inputs.json` |
| `prepare-sheng-gmu-votes.py` | board | sheng | 6062 | - | `adreno-inputs.json` |
| `build-adreno740-kits.py` | board | sheng | 5820 | - | 14 kit/board sources including `kits/sheng/ShengGmuVotes.c` |
| `build-gop-legacy-display-27.py` | board | sheng | 61452 | 6 variables | 25 board sources and inputs |

Six shared, six board. The shared ones stay shared: a fuxi port does not fork them, it supplies inputs
to them.

## What each board script is for

**`fetch-<device>-dts.py`** exists because the board's device tree is fetched as a SHA-pinned include
closure and then compiled, rather than trusting a local kernel tree. fuxi needs the same thing for its
own stock DTS (`sm8550-xiaomi-fuxi.dts` and its includes), not a copy of sheng's.

**`prepare-*-gmu.py`, `prepare-*-gmu-votes.py`, `prepare-*-gpu-smmu.py`** are generators. They read the
SHA-pinned Qualcomm Adreno source (`a6xx_gmu.c`, `a6xx_gpu.c`, `a6xx_catalog.c` — fetched by the shared
`fetch-adreno-inputs.py`) plus one board JSON, and emit generated headers: `ShengGmuSource.h`,
`ShengGmuVotesSource.h`, `ShengGmuCommandDbSource.h`, `ShengGpuSmmuSource.h`, and
`build/adreno-firmware/sheng-platform.json`.

The generator logic is board-independent; the board JSON is not. That JSON is where the GPU's OPP
table, GMU votes and SMMU stream IDs live — fuxi's values come from the stock fuxi DTS, and none of them
are in this repository yet.

**`build-adreno740-kits.py`** compiles the kit against those generated headers, and links
`kits/sheng/ShengGmuVotes.c` — a board kit file that has to become `kits/fuxi/ShengGmuVotes.c` or be
replaced by generated code.

**`build-gop-legacy-display-27.py`** is not a display script. It is the 27 board build driver: 61 KB
that compiles 16 board sources spanning display, USB (`QcomDwc3.cpp`, `UsbProbe.cpp`), Ethernet
(`ShengEthernet.cpp`), sleep (`ShengSleep.cpp`), HID (`NativeHidInput.cpp`), the keyboard cover, video,
ADSP firmware (`AdspFirmware.c`), the Bluetooth probe and `Wn8030.c`, and it takes
`ATH12K_WIFI_DIR`, `QCA_BLUETOOTH_DIR`, `QCOM_IRIS_DIR`, `UNIXNU_DEVICE`, `UNIXNU_IPSW_BUILD` and
`UNIXNU_XNU_TARGET`.

That is the important structural finding: **the display step is where the 27 recipe assembles most of
the board package.** A fuxi port cannot copy it and delete the sheng hardware references; it needs its
own board build driver whose source list is chosen per subsystem, with the same compile-record
machinery.

## What fuxi must write

| id | Task | Exit criterion |
| --- | --- | --- |
| D1 | A `fetch-fuxi-dts.py` equivalent: pin and fetch the stock fuxi DTS include closure, compile it, and record the sources JSON | the compiled DTB's model/board-id match the unit |
| D2 | A board GPU JSON: GPU OPP table, GMU votes, SMMU stream IDs from the stock DTS | `prepare-*-gmu*` and `prepare-*-gpu-smmu` run against it and emit headers |
| D3 | A `kits/fuxi/ShengGmuVotes.c` equivalent (or code generated from D2) | `build-adreno740-kits.py` links without the sheng kit |
| D4 | A board build driver for 27, with a source subset per subsystem, starting with display + USB + HID + sleep only | the display step builds and the kernel console repaints the framebuffer |
| D5 | Decide what to do about the sheng-only sources in that driver: keyboard cover, `Wn8030.c`, `ShengEthernet.cpp`, video probes | each is either absent from the fuxi list, or compiled with a recorded reason |
| D6 | GPU firmware inputs (ZAP, SQE, GMU) staged per [`proprietary-files.txt`](../proprietary-files.txt) | `gpu-metal=1` renders a known frame |

D1-D3 are host work that can be done before any 27 kernel exists, because they only need the stock DTS
and the pinned Qualcomm source. D4 needs the tree reconciliation ([`TREES.md`](TREES.md)) first: the
display driver is written against the fork's 27 profile but must live in whichever tree carries macOS.

## Unproven, and stated as such

- No script here has been run: `prepare-*` needs the fetched Qualcomm source, which needs network and
  `GH_TOKEN`; `build-*` needs Xcode compile records from a built kernel tree.
- sheng's own GPU area is `implemented`, not `device-verified`; Metal on sheng is exercised by probes,
  and the macOS GPU addon is a plugin written to `/Library/GPUBundles`.
- The fuxi GPU OPP/vote numbers are unknown to this repository. Nothing here guesses them.

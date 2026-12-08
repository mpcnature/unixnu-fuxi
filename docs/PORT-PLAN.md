# Port plan: fuxi, iPadOS 27 and macOS 27

The order is the one `docs/porting/drivers.md` prescribes, with one addition: the arm64e requirement
check comes before the first build, because it can invalidate the whole target. Each stage names the
checkpoint that proves it, and the cheapest way to read that checkpoint on this board.

Nothing here has been executed. The commands are the ones the project documents, with this board's
paths substituted.

## Stage 0 - can this board run arm64e at all (G3)

| Check | Register / operation | Where it goes |
| --- | --- | --- |
| Address and generic keys | `ID_AA64ISAR1_EL1` APA/API and GPA/GPI nonzero, or `ID_AA64ISAR2_EL1` APA3/GPA3 | this area of `porting.toml` |
| Key registers writable at EL1 | write `APIAKey`, `APIBKey`, `APDAKey`, `APDBKey`, `APGAKey` | same |
| PAC at EL1 and EL0 | `PACIA` changes a pointer, `AUTIA` restores it, no trap | same |
| Hypervisor leaves PAC usable | `HCR_EL2.APK`/`API` clear | same |
| 4 KiB stage 1 | already required by the arm64 profiles | same |

Read them from Android first (a tiny kernel module or `devmem` on the Android kernel is enough for the
ID registers; the key-register writes need EL1, so they are checked by the first UniXNU payload boot
instead). SM8550 is a v9-class SoC and sheng passes on the same silicon, so the expected answer is
"yes" - but "expected" is not a recorded result, and this is the one check that cannot be worked
around.

## Stage 1 - firmware and loader (checkpoint: DarwinBoot hand-off)

```sh
./unixnu build firmware --uefi ../uefi-fuxi --target DEBUG
./unixnu bootimg
fastboot boot out/fuxi/ipados-27.0.1-24A446/<config>/boot.img
```

Read: the DEBUG firmware log on the panel, the UniXNU entry, DarwinBoot's green band, then its hand-off
page (kernel pa, window, video base, EL1, PARange). On the iPadOS 17 port this page reported kernel pa
`0x8C007C000`, window `0x130000000`, video `0xB8000000` 1080x2400 4320-byte rows.

The window itself is a memory-map question with its own page: [`MEMORY-FUXI.md`](MEMORY-FUXI.md)
records the 2026-12-08 Android map (3 GiB + 6 GiB contiguous, an 8.663 GiB hardware usable run) and
why `uefi-fuxi`'s `ADD_BELOW SIZE_4GB` cap leaves the firmware-visible row at 5 GiB, so the DarwinBoot
hand-off page — not the Android map — is the authority for the macOS window.

If the ABL answers `Invalid Parameter` the container is v4; if it answers `Load Error` the shim
advertises a nonzero text offset. Both are settled in `board.toml` already.

## Stage 2 - kernel entry to bsd_init (checkpoint: bsd_init, then the root-device wait)

Three known traps on this board, in the order they were hit on the 17 port:

1. `ml_parse_cpu_topology` asserts because BCM2837 keeps `MAX_CPU_CLUSTERS 1` and fuxi reports two
   clusters. Needs the AMP patch ported to xnu-12377 (G3).
2. `PE_create_console` maps `PLATFORM_PANIC_LOG_PADDR 0x3c0fc000`, RAM on a Raspberry Pi 3 and nothing
   on SM8550, then reads and zeroes 16 KiB there. `CONFIG_XNU_DT_PANIC_REGION=y` avoids it.
3. AMFI waits for an `ApplePMGRNub`; either the PMGR bridge (`sheng-pmgr=2`) or an ADT virtual
   platform (`vmm-present = 1`) satisfies it. Pick one (G3).

Read: `-v` console on the panel or the panic screen. If neither appears, use the entry-probe technique:
build variants that reboot at successive calls in `arm_init` and bisect. That is how the 17 port named
the failing call without a console.

## Stage 3 - storage (checkpoint: root mounts, launchd starts)

This is where the 17 port stopped, and where the 27 profiles differ most:

- The 17 recipe used `CONFIG_XNU_NATIVE_RAM_BLOCK` plus the native UFS driver and stopped in the
  root-device wait.
- Both 27 recipes authorize the root from owner-signed windows (`CONFIG_XNU_SOURCE_STORAGE`). The
  policy headers come with the OS profile and already match its `[root]` digests; the work is the
  runtime archive's board sources plus the userdata placement. Details, numbers and the S1-S6 task list
  are in [`STORAGE-FUXI.md`](STORAGE-FUXI.md).

Until G6 is closed, an iPadOS 27 boot can at best repeat the 17 result. The published macOS recipe
depends on the same block, and no macOS boot without it has been reported for this SoC, so treat G6 as
the gate for the desktop rather than as an optimisation.

## Stage 4 - display and input (checkpoints: kernel text on the panel, a real touch)

The firmware already draws, so display work starts from a working framebuffer: the kernel console via
`vc-text=1` (macOS) or `-v` (iPadOS), then a userland frame. Input is the one subsystem with real
device evidence on this board (chip id 36 40, stage-4 contacts), but its archives and probe patch are
tied to the 17 series (G5).

## Stage 5 - userland (checkpoints: launchd, Setup, home screen or login window)

iPadOS 27 first: the profile's userdata windows, the trust caches and the payload runtime are already
defined; the board contributes the ADT identity (`chip_id 207`) and the Data layout. macOS 27 after
G6 and G8, using the Data seed made with `scripts/make-macos-data-seed.py`.

## Stage 6 - GPU, Wi-Fi, Bluetooth, USB (checkpoints: a rendered frame, an associated link, a pairing, an enumeration)

Order within the stage does not matter much, except that USB is worth doing early as a log transport
even though it appears here. All four are sheng-proven on this SoC generation and none of them is new
architecture. The GPU and display half is mostly board-script work: six of the twelve 27 script commands
are the board's, and the display step is really the board build driver — see
[`GPU-DISPLAY-FUXI.md`](GPU-DISPLAY-FUXI.md) for the split and the D1-D6 task list.

## Stage 7 - DSP, audio, power (checkpoints: a tone, a battery reading, one frequency step)

`ShengPlatformPower` and `QcomRpmh` are unchanged copies from sheng in the fuxi fork; keep them
unchanged and add fuxi's regulators beside them.

## Stage 8 - baseband (checkpoints: modem boot, QMI, SIM, CommCenter, registration, PDP)

The board contract, the exact bridge signatures and the SM8550 deltas are in
[`BASEBAND-FUXI.md`](BASEBAND-FUXI.md).

The baseband is last because none of its checkpoints can be observed before launchd runs: CommCenter is
a userland daemon, and the interesting failures (activation, PRI/GRI, PDP) only appear when it talks to
the modem.

### What already exists

`UniXNU/QcomBaseband` separates four layers, and the split is what makes an SM8550 port tractable:

| Layer | Content | Reusable on fuxi |
| --- | --- | --- |
| SoC and board | MBA/MPSS power, clocks, reserved memory, SMEM/SMP2P, GLINK/QRTR, rmtfs, EFS/NV | no - fuxi values, SM8550 resources |
| Control bridge | QMUX framing, QMI client allocation, service discovery, reply routing | yes - `baseband/coachz_bb_qmux.h` is transport-shaped, not board-shaped |
| iOS interface | `AppleBaseband`, `AppleBasebandPCIControl`, `AppleBasebandPCIInterface`, channels, Sahara boot exchange | structurally yes, ABI no - selectors and argument sizes are per OS generation (G10) |
| Data path | IPA/GSI, QMAP muxes, WDS sessions, `pdp_ip0..3` | no - the reference is IPA v4.2, SM8550 is v5.x |

### What has to be written for fuxi

1. **Modem bring-up.** Modem rails and resets (PM8550/PMK8550), MBA and MPSS firmware load into their
   reserved regions, SMP2P ready indications, then `QMI` over GLINK/QRTR. All of the addresses come
   from the stock DTS; none are in this repository yet.
2. **QRTR/GLINK transport.** The board owns QRTR ports, polling and reset recovery. The bridge calls
   `coachz_baseband_configure(send, del_client)`, `coachz_baseband_new_server`,
   `coachz_baseband_del_server`, `coachz_baseband_qrtr` and `coachz_baseband_poll`; fuxi implements the
   four transport callbacks, not the bridge.
3. **IPA v5.x/GSI adapter.** The v4.2 example configures IPA before modem startup, runs GSI/endpoint
   setup on `ipa-setup-ready`, then completes INIT_DRIVER and INIT_COMPLETE over QMI. The v5 register
   map, the GSI doorbell/channel layout and the endpoint programming differ; treat `coachz_ipa_config.c`,
   `coachz_gsi.c` and `coachz_modem.c` as a structure to rewrite, never as code to compile.
4. **Apple ABI bindings for 27.** The catalog records `QcomBaseband` for `ipados-17.7.11` (AppleBaseband
   `IOUserClient`). Re-derive the class layouts and selectors from the 27 kernelcache; a wrong
   completion shape shows up as a hung CommCenter, not as a clean failure.
5. **ADT identity.** `/chosen/<board>-baseband`, `/baseband`, `baseband-chipset` and the product
   properties that make launchd select the cellular CommCenter job. Without them CommCenter is never
   started and the modem looks dead even when QMI works.
6. **Firmware staging.** Qualcomm MBA/MPSS/FSG/EFS are board inputs; the Apple `.bbfw` and the
   trust-cache entry that lets BBUpdater accept it are a second, separate input.

### Baseband-specific risks

- **Two modems in one phone.** The Qualcomm modem keeps running its own firmware while the bridge
  presents Apple's PCIe baseband classes to iOS. Any reset of one side without the other leaves
  stale QMI clients; the reference handles this with reset recovery in the board layer.
- **PRI/GRI resets.** If BSP `0xa000`/SetConfig `0xe00d` are not acknowledged with the next expected
  segment number and followed by `0xa001`, CommCenter resets the baseband in a loop. This looks like a
  hardware fault and is not one.
- **eSIM.** The reference's ES10 cache and VINYL Tape path exist but profile provisioning was never
  verified; do not promise eSIM.
- **The 27 userland may gate cellular behind activation.** The reference works around one such gate by
  patching a hash-checked CommCenter copy into a trust cache. That is a per-build artifact, not a
  driver feature.

## Definition of done for this repository

`porting.toml` moves an area off `planned` only with the evidence the record format requires: a host
command with a full source revision and a log, or a device command with the image identity. Until then
the area stays `planned`; only `firmware` is `device-verified` today (the 2026-12-07 menu run).

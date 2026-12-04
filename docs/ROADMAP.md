# Roadmap: six gates, in the order we agreed

Target fixed: the 27 generation, `ipados-27.0.1-24A446`, arm64e. Each gate below is a checkpoint with a
pass criterion that can be photographed or logged, and each one names what it unlocks. Nothing moves to
the next gate until the current one's evidence exists.

| # | Gate | What actually has to work | Pass criterion |
| --- | --- | --- | --- |
| 1 | **Loader** | firmware volume + boot image; no kernel at all | panel shows the DEBUG firmware log, the UniXNU menu, and DarwinBoot's band and hand-off page |
| 2 | **Kernel runs** | 27 kernel enters, survives its early faults, reaches `bsd_init` | console or panic screen shows progress past `bsd_init` |
| 3 | **Screen** | the kernel owns the panel instead of the firmware | kernel text on the panel (`vc-text=1` / `-v`), then a userland frame later |
| 4 | **Storage / root** | source storage archive, policy headers, userdata windows | root mounts read-only, SystemOS unions over it, `launchd` starts |
| 5 | **Userland** | the IPSW's own userspace | Setup Assistant or the home screen, no panic |
| 6 | **Drivers, then baseband** | touch, GPU, Wi-Fi/BT, USB, audio/power; then modem | each subsystem's own checkpoint, baseband last (T1-T8) |

## Why storage sits between screen and userland

Your sequence was loader → kernel → screen → userland → drivers → baseband. That is right except for one
missing step: **the kernel cannot reach userland without a root device**. On 27 that means the source
storage archive and its owner-signed policy, not the 17-generation UFS + RAM block path. Without it the
kernel stops in the root-device wait, which looks exactly like "userland is broken" but is a storage
problem. Hence gate 4 between 3 and 5.

## Gate 1 — loader

```sh
scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --no-payload --dry-run
scripts/build-boot-chain.py --unixnu ../UniXNU --uefi ../uefi-fuxi --device . --no-payload
fastboot boot .boot-chain/boot.img
```

Inputs: `uefi-fuxi` @ `c5793bc2` with submodules, Mu_Basecore, EDK2 clang set (four binaries, same LLVM),
`dtc`/`fdtput`. Details and the failure table: [`BOOT-CHAIN.md`](BOOT-CHAIN.md).
Expected stop: after the hand-off page — there is no payload. That is success for this gate.

## Gate 2 — kernel runs

Needs, in this order: the AMP patch ported to `xnu-12377` (MAX_CPU_CLUSTERS 2), `CONFIG_XNU_DT_PANIC_REGION`,
one AMFI route, and the 27 archive list actually resolvable. Then:

```sh
./unixnu build kernel --device ../unixnu-fuxi --os 27
./unixnu build payload --device ../unixnu-fuxi --os 27 --uefi ../uefi-fuxi
./unixnu bootimg --device ../unixnu-fuxi --os 27 --uefi ../uefi-fuxi --target DEBUG \
  --dtb ../uefi-fuxi/Platforms/Xiaomi/fuxiPkg/FdtBlob/sm8550-xiaomi-fuxi.dtb -o boot.img
```

Pass: the console reaches `bsd_init`, or the panic screen prints a frame that names the last step. The
three known early faults are in [`PORT-PLAN.md`](PORT-PLAN.md) stage 2.

## Gate 3 — screen

Pass: kernel text appears on the panel through `vc-text=1` (macOS profile) or `-v` (iPadOS), drawn by the
display path, not by the firmware's last frame. This is also the log transport for gate 4, which is why it
comes before storage.

## Gate 4 — storage / root

Inputs: the source-storage archive (28 board sources already imported, [`PACKAGE-SOURCES.md`](PACKAGE-SOURCES.md)),
a policy directory for `ipados-27.0.1-24A446`, and userdata with `<window>.vroot` objects. Details:
[`STORAGE-FUXI.md`](STORAGE-FUXI.md) S1-S5.

Pass: root mounts, SystemOS unions, `launchd` starts (pid 1 log line or the first userland panic).

## Gate 5 — userland

Pass: Setup Assistant appears, or the home screen, and the device is usable enough to take a screenshot.
Everything after this gate is refinement of hardware that already enumerates.

## Gate 6 — drivers, then baseband

Order inside the gate: touch (already has fuxi evidence) → USB (cheap log transport) → Wi-Fi/BT → GPU →
audio/power → baseband. The baseband's first four checkpoints need no launchd, so they can start early if
someone is blocked on the rest: [`BASEBAND-FUXI.md`](BASEBAND-FUXI.md) T1-T4.

## Recording each gate

Every gate produces one `device` evidence entry with the image SHA-256, the 40-character source revision,
the command and a log or photograph, exactly as [`BRINGUP-CHECKLIST.md`](BRINGUP-CHECKLIST.md) describes.
`scripts/check-evidence.py` rejects anything less, so the record cannot drift ahead of the phone.

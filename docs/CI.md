# CI: building on GitHub Actions

This is the answer to "no macOS host here": the build runs on GitHub's macOS runners, which have the
Xcode, the LLVM and the disk this workspace does not.

The workflow is [`.github/workflows/build.yml`](../.github/workflows/build.yml). It has four jobs and
they are not equally ready — read the table before pressing Run.

| Job | Runs on | When | Expected result today |
| --- | --- | --- | --- |
| `checks` | ubuntu-24.04 | every push, PR and dispatch | **green**: TOML parse, the project's porting-record checker, evidence validation with self-test, the profile-scaffold self-test, the 28 package sources against their pin, the two upstream patches, the workflow lint, and the 76-reference audit of `board.toml` against the pinned trees |
| `boot-chain` | macos-26 | dispatch only | **green** (run 47344215703): installs the EDK2 tool set (`brew llvm`/`lld`), runs [`preflight-build.py`](../scripts/preflight-build.py), then [`build-boot-chain.py --no-payload`](../scripts/build-boot-chain.py) — firmware plus a kernel-less boot image. Uploads `boot.img`, `boot.json` and the board copy it built; the resulting image reached the UniXNU menu on the phone (2026-12-07) |
| `build` | macos-26 | dispatch, `run_27_build: true` | **red**, on purpose: this board's 27 profile needs `FuxiFtsTouch` in the catalog, the 27 GPU/display board scripts and a fuxi DTS fetcher (GAPS G4/G5/G7). Opt-in so a first dispatch does not fail on it. The job still uploads `status.json` and the build logs |
| `baseline` | macos-26 | dispatch, `build_baseline: true` | **green, expected**: builds the published iPadOS 17 fuxi image (`OddlyLabs/unixnu-fuxi` + `OddlyLabs/UniXNU` + `uefi-fuxi`), which is the only combination this phone is known to boot. It always uploads `boot.json`; the image itself only when `upload_image` is on |

## What you need before the first run

1. Push this directory to a GitHub repository (it must be the repository root — `board.toml` at the top).
   The repository is already a git repository with one commit:
   `gh repo create unixnu-fuxi --private --source unixnu-fuxi --push` or add a remote and push.
2. Actions enabled on the repository.
3. Optional but recommended: repository secret `UNIXNU_UNIQUE_CHIP_ID` with this phone's platform seed.
   Without it the baseline job uses the bring-up seed `0x0123456789abcdef`, which is what the published
   fork's CI uses; it only reaches the touch probe's panic report, not userland.
4. Nothing else. Both external repositories are public, so the default `GITHUB_TOKEN` is enough.

## First dispatch

```
gh workflow run build.yml -f profile=ipados27 -f build_baseline=true -f run_27_build=false
```

Expected: `checks` green, `boot-chain` green (that is gate 1 of [`ROADMAP.md`](ROADMAP.md): firmware plus a
kernel-less image, no phone involved), `baseline` green. Download the `fuxi-boot-chain-*` artifact — its
`boot.img` is what `fastboot boot` takes.

## Running it

GitHub → Actions → **Build** → *Run workflow*, then:

- `profile`: `ipados27` (default) or `macos27`;
- `unixnu_ref` / `uefi_ref`: leave the defaults unless you are testing a pin;
- `build_baseline`: keep `true` for the first run — it produces a bootable image even while the 27 job
  fails;
- `upload_image`: `false` by default. The boot image embeds the prelinked Apple kernel and the IPSW
  members, so the job never uploads it raw. It encrypts the image with a random AES-256-CBC key/IV and
  encrypts that key material with the RSA public key in `ci/boot-image-recipient.pem`; the artifact
  holds `boot.img.enc` and `aes.material.enc`. The private key stays with the owner, outside the
  repository. Decrypt after downloading both files:

  ```sh
  openssl pkeyutl -decrypt -inkey boot-image-recipient.key -in aes.material.enc -out aes.material
  openssl enc -d -aes-256-cbc -K "$(sed -n 1p aes.material)" -iv "$(sed -n 2p aes.material)" \
    -in boot.img.enc -out boot.img
  ```

  Keep the private key off shared machines. If it is lost, regenerate the pair and commit only the
  public half; old artifacts can no longer be decrypted.

## How the job handles the incomplete board

The committed `board.toml` keeps `example = true`, so nothing can build it by accident. The `build` job
copies the board to `$RUNNER_TEMP/device` and flips the flag **in the copy only**:

```sh
cp -R device "$RUNNER_TEMP/device"
sed -i '' 's/^example = true$/example = false/' "$RUNNER_TEMP/device/board.toml"
```

That way a run always reflects the committed files and never loosens the repository's own guard.

The resolve step is written to survive failure (`set +e`), so the run always produces `status.json`
before the kernel step fails. That file is the list of what does not pin, and it is the first thing to
read in the artifact.

### iOS 27 kernel inputs (measured on run 48327940618)

- `CONFIG_XNU_CRYPTO_BOOTSTRAP` must be `prelinked` for this fork. With `source`, the bootstrap
  development kernel compiles `source_corecrypto14_bootstrap()` but the corecrypto archive is linked
  only into the final kernel, so the bootstrap link fails with `_corecrypto_kext_start` undefined.
  `prelinked` keeps the original prelinked `com.apple.kec.corecrypto` as the runtime provider and
  omits only that source entry point. `CONFIG_XNU_SOURCE_CORECRYPTO14=y` still builds the archive for
  the final kernel and the ABI survey.
- The `fuxi` branch's `build-fileset-release-reference.py` is an older copy: it hardcodes the sheng
  output tree and lacks the release-link repair. This repository ships the current `UniXNU/UniXNU` main
  script (byte-for-byte, SHA-256 `a6432f24…`), invoked as `--tree . --lto`. `unixnu`'s `tree.assemble()`
  copies the device scripts into the build tree **after** the UniXNU scripts, so the board copy
  overrides the fork copy without editing a pinned source. The upstream script stubs the comparison
  kernel's weak native hooks and removes forced exports the built objects cannot provide; the older
  fork copy exited 2 at the release link (run 48349422701). The reference lands in
  `build/xnu/fileset-reference`, where the profile's `--fileset-reference` points.
- `build-libpthread-kernel.py` must run before `build-fileset-release-reference.py --lto`; the
  reference script force-loads `build/libpthread-kernel/libpthread_kernel.a`.
- `macos-15` is not usable for this build yet: its image has Xcode 26.3 / iPhoneOS 26.2, and the
  ArmDTPlatform archive build passes `-Wno-unnecessary-virtual-specifier` under `-Werror`, which that
  clang rejects (run 48344573523). Use `macos-26` with Xcode 26.6.
- The fork's `patch-xnu-entry-probe.py` parses `llvm-nm` output as `address type name` without
  checking the address. On the fileset kernel `llvm-nm` also prints a `Symbols:` header, so the payload
  step died with `ValueError: invalid literal for int() with base 16: 'Symbols'` (run 48563149718).
  `scripts/` carries the fork script with a guarded `int(parts[0], 16)`; the device copy overrides it.

## Codemagic fallback

GitHub's `macos-26` standard pool is capacity-constrained and has cancelled several dispatches before
they started ("The job was not acquired by Runner..."). [`codemagic.yaml`](../codemagic.yaml) runs the
same kernel/payload/firmware/bootimg sequence on a Codemagic Apple-silicon instance with Xcode 26.6.
Connect the repository as a Codemagic app, start the `ios27-fuxi` workflow manually, and optionally set
`UNIXNU_UNIQUE_CHIP_ID` and `GITHUB_TOKEN` in the app's environment. The workflow publishes only the
encrypted `boot.img.enc`/`aes.material.enc` and `status.json`.

## Reading a red run

1. Download `fuxi-27-build-logs-<n>`.
2. Open `status.json`: unresolved component or source pins are the work list.
3. In the job log, the kernel step stops at the first missing archive. Today that is
   `component:FuxiFtsTouch` (not in the upstream catalog) or a `build-*-27.py` script the board does not
   have.
4. Tick the matching item in [`GAPS.md`](GAPS.md), implement it, re-run.

## What this CI does not do

- It does not flash anything, and it cannot: a runner has no phone. Every image it produces is for
  `fastboot boot`, which is RAM-only.
- It does not prove the 27 image boots. A green `build` would only prove that the build completes; the
  device steps in [`BRINGUP-CHECKLIST.md`](BRINGUP-CHECKLIST.md) are the ones that produce evidence.
- Its YAML was linted by [`scripts/check-workflows.py`](../scripts/check-workflows.py), not parsed by
  GitHub. The first push is the real test of the syntax, and the `checks` job will run there.

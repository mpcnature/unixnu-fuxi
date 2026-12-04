# Provenance: package sources copied from UniXNU-sheng

Origin: `UniXNU/UniXNU-sheng` @ `c8f92b208068eeaa4cd2b0f592671f04ee70076e` (`package/`).
Copied by `scripts/import-generic-sources.py`. Do not edit these files: they are kept byte-identical
to their origin so a diff against a newer sheng revision shows what a rebase would change.

| File | SHA-256 |
| --- | --- |
| `BluetoothFirmware.c` | `8e11eb51b80d007deabf803fddbcf01a0ce158e6aa7429990e2abf50c1fcc65f` |
| `BluetoothFirmware.h` | `f7de07a08ae060645a36a5d543ce29ba130166d1700858bacccb4d2f1c736014` |
| `BootDiagExport.c` | `9c12f9c5ebe2fc95a81933eedc422023240f5e90c7d8d8b32f3d168894891c53` |
| `BootLatencyFiles.h` | `708ac27b18ca6a58b71291f1a49e9b3dcc3374894818918ca27fa68788789654` |
| `BootLatencyStore.h` | `64081ca5ef46d402a0ca26b4592e365ac1250d9a6a7ddc636b70446a4c7a8348` |
| `BootLatencyTrace.c` | `305fc493c53196532bd1658845e35b5be8787d4b924dfb8bb183cd2d1424b04e` |
| `BootLatencyTrace.h` | `b1449724fda4a1ad280642274514234474b3354c1f8ea08ac7d243a1de4554c7` |
| `BootLatencyUnwind.h` | `11b59fbcb947ad6e9a9a638d858ffb98214c7d9d7e6f79fd93252c84e5b4be5c` |
| `BootLog.c` | `42834fb2e3110e9731012b3e54927049b635569c3da0cb32612066a8bcbbe5cc` |
| `BootPower.h` | `761fdb5c74988ad20d6563f621bd0f73838a52a17f16e21f886d488685ef31d2` |
| `BootProcessProbe.c` | `d694aa0caa007e605660a7d1ef9a27756e3eca33ab9967453165812b80b74337` |
| `BootProcessWorker.c` | `c9783d7d72507f659f02625f19b5bbdf257597d022fe98f461c8199a8612cdda` |
| `BootReset.c` | `e126807e9f62fe4735522fa8ce36af3fe42e592d3f00e48951fb7c8e116e430f` |
| `BootResetCore.h` | `fac5201eeafbb52b39b5046cdc6c22a55254b1b33b28d4e4ae237797fa1b08e4` |
| `BootSpringBoardProfile.h` | `61ae4dbb6380203fbeb9f183a4769a0e384c6adafe52aa3cec12678edf8b694d` |
| `BootTime.h` | `8b10cf616cf982b35c808eb00d124d93f3f665cee459f390d7c439a0d9e8649b` |
| `BootUiTraceCore.h` | `9404d7be6386f936904e6af34c870d86ec809b4d97161fd892d904d8334f2753` |
| `BootUiTraceDetails.h` | `fd0cade54640c3188ba8f0e5a7e490a759576a3b0ba0fb90c47aabb6864e215d` |
| `BootUiTraceProbe.c` | `fee1ce5ef169d71ba2c7384f5dcbfec5df8f615edcd4c07c663eb851fd245143` |
| `BootWatchdogPolicy.c` | `b8a8b3eb6fa3877df534dfacb1957d15efd9be689266a7bfd1fe321fe6b563d1` |
| `ShengAudioAbi.h` | `9ef369877cfae3d2255129f7fdf332448b71300a0fc840d6522ec83e09754b52` |
| `SourceRootBinding.cpp` | `f395a15d37b89a10bc9e965d9093dc29d0ff54d5eb61ded87ef623300cdf0f20` |
| `SourceRootPolicies.cpp` | `714af8d95b5a8db89058be9f14a7e71a5fc2e97ded4d067c39e04299f0db27d5` |
| `SourceStorage.cpp` | `1e511e465830b835ae8d8bced0e1a64480fb97943f5b1616a159b9e6cdafb61d` |
| `TouchTrace.h` | `371978c56f3440775c1dbeaa2ad8b1cc3f44c35fe973465224d649f5e1cdcab9` |
| `WifiFirmware.c` | `a3863b1071d48d62f97be4e406800da9674af58e4ff476f7a4d94520c2e16515` |
| `WifiFirmware.h` | `dccf8dbb118bfaae0fd16ef2c7827650476b21a88edae83f99eb8f003c7d97c8` |
| `Wn8030.h` | `31242b62404656e181b01114b1e5b5c7f3a7e54edd8781df90a211dbc45501f0` |

The two includes the sources reach outside this set, `verified_root.h` and
`VerifiedBlockPolicy.h`, come from the VerifiedRoot kit that
`build-sheng-source-storage.py` adds with `-I kits/VerifiedRoot/include`.

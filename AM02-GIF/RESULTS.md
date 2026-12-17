# AYANEO AM02 · HOME LAB · 16 December 2026

## What is on the device

The AM02 panel confirmed the change from UI 2 to UI 3 and then the file reads. The panel received the original AYANEO update package and, separately, two data files. The vendor's EXE installer was not run on the computer.

| Item | Before the visual change | Read after the write |
|---|---|---|
| First clock of UI 3, dark theme | `7eda04ac` | `7eda04ac` |
| Second clock of UI 3, dark theme | `758bbbb4` | `ea24fcc7` |
| `images/xx/am02lab.gif` | `00000000` | `031829e3` |

The values in the table are CRC32. The copy of the original UI 3 layout used for recovery comes from the downloaded package. Its checksum matched the panel's reading before the change. The GIF resource has 154,558 bytes. Sending the GIF required one block to be repeated. After installation, Windows and a Linux virtual machine independently read the same checksums.

## Test results

| Environment | Scope | Result |
|---|---|---|
| Windows on the AM02, physical COM1 | Installing files, checking CRCs and selecting the second clock | Files match, 14 telemetry confirmations in the last run |
| Omarchy kernel in QEMU, virtual UART connected through Windows to the physical COM1 | Reading three checksums, selecting the first and second clock | 3 confirmations for each mode |
| Omarchy kernel in QEMU, ARM receiver in an emulator | Installing the GIF, handling a block error, switching the view and restoring the original | All steps completed correctly |
| ARM routines from the UI 3 libraries in an emulator | Decoding the GIF and reading both AWTK layouts | Pixels and timings of 12 frames match, original restored byte for byte |

The tests used the `omarchy-4.6.1-x86.iso` image with SHA-256 `9421056d1963885737e2748ccd8e4c64776a04c335588c8dd70c97b621d4a594`, the `vmlinuz-linux-omarchy` kernel 7.3.6-17-omarchy and a minimal environment in RAM with Python 3.12.16 from Alpine. The virtual machine ran without the computer's disk. Windows opened the physical port. Direct hardware access after booting from a USB drive and writing files to the physical panel from Linux were still to be checked at that point.

**Test on the device after a night.** In the morning, after leaving Modern Standby, the panel showed a large calendar and the first clock. All three file checksums were still correct. Selecting mode 2 again in Windows and going back from the stats to the clock view was enough. The owner read HOME LAB and confirmed that the green graphic moves. The test does not settle what exactly changed the mode, or whether the choice survives a complete power loss. If the clock comes back, use the [instructions for selecting the view](START.md).

## Installation history

In UI 2, checksum checks of single resources returned no reply three times. The check of the whole package did respond. With the owner's consent, the stock UI 3 package was installed on the panel only. The first attempt was stopped at an invalid block reply. The first full transfer ended with checksum `350c4384` and was rejected before installation. After changing the block size and the pauses between fragments, the panel confirmed CRC32 `f1fbe75c` for all 5,384,973 bytes twice. After installation the telemetry reply reported UI 3 and the backlight on.

The stock package was downloaded from the TINY_SCREEN entry of the [AYANEO update catalog](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/Space2DriverInfo/AYANEO%20REMAKE%20Retro%20Mini%20PC%20AM02/update.json). The catalog listed it as 0.0.0.0 at the time. Version 3 was confirmed from the device's own reply.

| Reference file | SHA-256 |
|---|---|
| Original AYANEO ZIP | `d98813428812ed2ae9a48291a75b0c51e50f23a2e984f8729e7db55e317528c5` |
| Stock release.7z | `bb9f78fe6e09c5ebc8ceac0c36751fdb55229477df68d0ad4633b3d615f97b7f` |
| Stock clock-stock.bin | `69c967b6da908d97884460da255e626a8833a3ab2112463f420eef61dc483ee7` |
| Modified clock-gif.bin | `fca0d0be17db65d0f167f5c21368d05b5402e77968dbf45c90efab91049e5c9d` |
| AM02-home-lab.gif | `d4351d474558b9ad1591f5723876ad39fca28a92a5edb786b761fdf0e4706cc5` |

The kit is meant for this AM02 with this UI 3 release. The restore shortcut brings back the layout of the second clock. We have no copy of UI 2. None of the user package's commands starts a firmware update.

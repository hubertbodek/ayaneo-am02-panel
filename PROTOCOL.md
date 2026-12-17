# AYANEO AM02 panel protocol

Results from a single AYANEO Retro Mini PC AM02, Ryzen 7 8845HS, 32 GB, BIOS 1.00. This describes observations and is not an official specification. Other firmware may respond differently.

## How to reproduce the result

On Windows 11 the port is COM1, ACPI identifier `PNP0500\1`, I/O resources `0x3F8–0x3FF`, IRQ 3. On Linux the script picks the active UART at address `0x3F8` from sysfs and checks the DMI model. It does not assume a specific IRQ. The driver uses no access to the EC, UEFI, I²C or raw processor ports.

The local AYASpace 2.0.1.7 had a generic MiniPC configuration. The module analyzed here is AYASpace 3.0.0.29 from the vendor's update channel. The [version manifest](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/AYASpace2GlobalModules/3.0.0.29/main_process.json) contains the AM02 profile and the program's MD5 checksum. The [AYASpace release history](https://ayaneo.com/article/822) mentions FPS fixes for the AM02, among others. The older PDB file from this PC has a different GUID than the local EXE. The addresses below apply only to the newer image.

| Program | SHA-256 of AYASpaceCef.exe |
|---|---|
| 2.0.1.7 | `d6711bf31b1f9d8c95ca52c3903ba7f8bae9a825b6b18488f652db89105cfd67` |
| 3.0.0.29 | `5df66d808cc2bbf059bc68148706ba2308b8352cf10eedd29c63beb80d62dc39` |

Reference points for further analysis are given as RVAs, that is, offsets from the PE image base.

| RVA | What the 3.0.0.29 code shows |
|---|---|
| `0x361D00`, `0x2B4525` | AM02 model check and start of panel support |
| `0x2AEE50`, `0x1AC9E0` | UART parameters and identification |
| `0x163DF0`–`0x16400C` | CRC-32, reversed polynomial `0xEDB88320` |
| `0x2AD950`, `0x2AE8C0` | Building the data and the CMiniPCLauncher loop |
| `0x2AE235`–`0x2AE2B3` | CRC, optional screen flags, sending |
| `0x2AED00`, `0x2AE384` | Assembling the reply, reading the event and state |
| `0x28ECCD`, `0x2AF2F0` | Screen toggle and requested state |

## Transmission format

115200 bit/s, 8 data bits, no parity, 1 stop bit, no flow control. All offsets are decimal, zero-based, counted from the first byte of the whole frame. Numbers are little-endian. The f32 type is IEEE 754. A request frame has 253 bytes, a reply on this unit has 29 bytes. Send one frame, wait for the reply, and only then send the next. The vendor application accepts other reply sizes, this prototype requires exactly 29 bytes.

1. Zero 253 bytes and write the type in byte 4.
2. Fill in the data fields. Bytes 13 and 14 are zero at this stage.
3. Compute `zlib.crc32(frame[4:253])` and store the result as u32 in bytes 0–3.
4. Only for a one-time screen wake-up, write `01 01` in bytes 13–14 after computing the CRC. AYASpace uses this order.
5. The receiver returns the CRC computed from the received bytes 4–252. For a wake-up it differs from the value in the request header. The type is verified too.

Identification is `51 8F 5A 69 01` and 248 zeros. The reply on this computer is `51 8F 5A 69 01` and 24 zeros. The screen state can only be read from the reply to telemetry.

On native Linux (Omarchy, `/dev/ttyS0`) the first reply after opening the port was 29 zeros. Four further attempts at 0.6 s intervals returned a valid identification. That is why the Linux client repeats identification once after 0.6 s, and only after exactly 29 zeros. It still requires a valid CRC and type before sending telemetry.

### Request from the computer

| Byte | Type | Meaning |
|---|---|---|
| 0 | u32 | CRC-32 |
| 4 | u8 | 1 identification, 2 data |
| 13, 14 | u8 × 2 | One-time wake-up, as above |
| 33, 37, 41, 45 | f32, f32, u32, u32 | CPU %, W, °C, MHz |
| 49, 53, 57, 61 | f32, f32, u32, u32 | GPU %, W, °C, MHz, same layout as the CPU |
| 65, 69 | u32 × 2 | Used and total memory in whole GiB |
| 81 | u32 | Presumably RPM, not independently verified on this computer |
| 85 | u32 | Network type from the vendor code, 2 for Ethernet |
| 105 | f32 | Value displayed next to TDP, in W |
| 109 | f32 | FPS |
| 117 | u32 | Probably volume, percent |
| 121, 122 | u8 × 2 | Language, 1 for English, and interface style |
| 123 | u16 | Local year |
| 125–130 | u8 × 6 | Month, day, weekday (0 is Sunday), hour, minute, second |
| 131, 132 | u8 × 2 | Clock style (0 first, 1 second) and 24-hour mode |
| 133, 149, 165, 197, 209, 221 | byte strings | Zero-terminated weather fields. Up to 15 characters at 133 and 149, 31 at 165, 11 at 197, 209 and 221. Bytes 149 and 165 start the labels confirmed at the top right of the clock |

The prototype zeroes the remaining fields. The TDP field is a number to draw. Changing it in the packet does not set the processor's power limit.

### Reply to the computer

| Byte | Interpretation |
|---|---|
| 0–3 | CRC of the received request payload |
| 4–7 | Command type as u32 |
| 16–19 | Interface version in a type 2 reply. Read as 2, and as 3 after the upgrade |
| 20–23, 24–27 | Event code and value. Code 3 with values 25 and 48 was seen, among others |
| 28 | For telemetry, 0 means the screen is off, 1 means it is on |

The program does not pass events to drivers or to Windows or Linux settings.

## Evidence and limitations

The frames.json file holds six sample TX/RX pairs in hexadecimal. The version for public tests has substitute dates and readings and recomputed checksums. The data in the markers sample reproduces a pattern seen on the physical panel. The owner confirmed CPU 34%, 12 W, 3100 MHz, 53°C, GPU 26%, TDP 18 W, RAM 13/31 and 55 FPS.

After the screen was accidentally turned off, the type 2 reply ended with zero. After a wake-up request the state changed to 1, the next three replies confirmed the change, and the user saw the English interface. One of the earlier tests returned an all-zero reply. The script rejects invalid frames and may repeat identification once.

The program was tested in Alpine Linux 6.12.115 under QEMU, with emulated DMI and a UART at 0x3F8. After a test with a simulated panel, the virtual machine's UART was connected to the real COM1 through a restricted bridge on Windows. The physical controller confirmed 2 identification requests and 10 telemetry frames. Hardware detection, permissions, sensors and the systemd service were later exercised on native Linux, as described in the [README](README.md).

The user confirmed that the label in the corner of the clock changed from "AYANEO AM02" to "HOME LAB NODE 01". On UI 3 they also confirmed that the HOME LAB animation moves. [UI 3 test results](AM02-GIF/RESULTS.md).

## Second clock and GIF in UI 3

The first clock stays as shipped. In the second layout of the dark theme, the last element of the view is an AWTK `gif` widget of 960 × 400 px. The panel plays the local file `am02lab.gif`. Ordinary telemetry with byte 131 set to 1 before computing the CRC is enough to select the view again.

On this unit UI 2 did not respond to a check of a single resource. UI 3 confirmed CRC reads and writes. The client limits writes to the HOME LAB animation, the second clock layout and the image for the views. It checks the SHA-256 of local files, the CRC32 of panel resources, the UI version and the backlight state. Verification covers the checksums of individual blocks and the final checksum of the closed file. Writing a layout starts only after the whole image is confirmed. Restoring covers the UI 3 layout. The package does not install firmware.

## Findings from static analysis of UI 3

* Every second the second clock builds the `labText` label from the pattern `%s    %s    %s%s    %s` and fields 149, 165, 209, 221 and 197, in that order. The buffer has 128 bytes, so one frame carries up to 79 characters of custom data.
* Every block of a file write (type 9) sets `flash_mode`. Within a second the clock then moves to the upgrade page and after that to the stats. Only telemetry clears it. Sending images periodically would therefore throw the user out of the clock.
* The upgrade page remembers the number of only one timer. On a panel that was already in use it can open several times during one write. The remaining timers then open the stats every second until the interface restarts. The bug occurred on the physical panel on 17 December 2026 and reproduces in a simulation. Restarting the interface removed it, which the owner confirmed. That is why `screen.py` sends command 13 after every write.
* Command 13 without parameters runs `S99runOnUi stop` and `start`. It restarts only the graphical program and writes nothing. The reply arrives only after the scripts finish.
* The set of library functions matches AWTK from around 1 November 2022. Layouts may contain fscript in `on:window_open` and `on:timer`. `widget_get_child` does not exist yet. A `var` in a branch that did not run ends in a memory violation.
* The `bg_image` style accepts an image region, for example `file#xywh(0,400,184,184)`. A malformed region aborts the whole program. A region outside the image is merely skipped.
* The text font is SourceHanSansCN. Of the Polish letters it is expected to have only ó and ń. The views send ASCII only, with `{` for ó and `}` for ń.

The Day, Signal and Shift views use these fields as a data channel. The headers of [view_day.py](view_day.py), [view_signal.py](view_signal.py) and [view_shift.py](view_shift.py) describe the frames, and the script from [build-views.py](AM02-GIF/research/build-views.py) draws them.

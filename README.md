# AYANEO AM02 Panel

[Polska instrukcja](README.pl.md) · [Mapa protokołu UART](PROTOKOL.md)

Drive the built-in screen on the AYANEO Retro Mini PC AM02 from Python, even on a headless server. Show CPU load, RAM and local time, wake a blank screen, or put two short labels in the top-right corner of the clock. The controller draws the built-in layouts.

**Experimental.** Tested on one AM02 with a Ryzen 7 8845HS. On native Omarchy Linux the client detected `/dev/ttyS0`, read CPU and GPU sensors and received 15 valid telemetry replies in a 17-second test. The [T3 Code service](am02-t3@.service) also received a valid reply with the display on.

## T3 Code clock

Run `python3 -I -B am02.py --preview --t3 "$HOME/.t3/userdata"` to preview without opening the UART. The clock shows local agent activity and cycles through CPU load, RAM and uptime every five seconds. This mode checks the loopback API and reads aggregate counts from T3 Code's SQLite database in read-only mode. Tested with 0.1.16. A schema change can cause `T3 ?`. See the [service setup and labels in Polish](README.pl.md#zegar-z-t3-code). Only run one panel service at a time.

### Agent views

`--widok FILE` draws one of three full-screen views. The file holds the view name and `widoki.py NAME` writes it, so switching takes a few seconds and writes nothing to the panel.

* `doba` charts the last six hours of agent work. Each bar is one task and its height is the duration. Claude sits above the axis, other agents below.
* `sygnal` turns the whole screen into a lamp. Dark means agents are working or idle, green means finished threads you have not opened yet, orange means an agent waits for an answer.
* `zmiana` is a pixel-art office. The fox is Claude, the frog is Codex, the owl is agy. Lamps show who works and for how long, finished threads pile up as paper, and an agent who waits for an answer walks up to the window and waves.

All need UI 3 and a one-time, persistent install of a second clock layout and one image with `AM02-GIF/ekran.py widoki`, which replaces the HOME LAB layout. The bundled `am02-t3@.service` uses these views. Remove `--widok` from it if the layout is not installed. The owner confirmed all three on a physical AM02. [Setup in Polish](README.pl.md#widoki-ekraniku).

## HOME LAB animation on UI 3

![HOME LAB animation for the secondary clock](AM02-GIF/AM02-home-lab.gif)

The [UI 3 client](AM02-GIF/START.md) selects the second dark clock layout. The animation ran on a physical AM02. Its owner confirmed motion after switching back from the stats page. The first clock remains available. The program supports the bundled animation and specific UI 3 layouts only.

If HOME LAB is already on your panel, stop any other UART client and run these commands from the repository root. The first checks local files, the second reads panel checksums and the last selects the animation and updates metrics for a minute.

```sh
python3 -I -B AM02-GIF/ekran.py test
python3 -I -B AM02-GIF/ekran.py stan
python3 -I -B AM02-GIF/ekran.py gif --sekundy 60
```

Use `zegar` to select the first clock. After sleep, select `gif` again and swipe from stats to the clock. On Windows use `AM02-GIF/Pokaz-GIF.cmd` or `AM02-GIF/Pokaz-zegar.cmd`. The original `am02.py` and its systemd service select the first clock.

**Persistent writes** occur only with `wgraj` (install the bundled GIF and second layout), `widoki` (install the layout with the agent views and its image) and `przywroc` (restore the stock UI 3 layout, leaving the GIF unused). These CLI commands run without an additional prompt. Read the [checksums and recovery notes](AM02-GIF/START.md) first. Use stable power. An interruption can damage the second layout. UI 2 did not answer the file checks. No firmware updater is included.

## Try it without hardware

Use Python 3.9 or later. The program uses only the standard library. The tests and preview leave the serial port closed. The command-line messages are in Polish.

```sh
python3 -B test_am02.py
python3 -B test_doba.py
python3 -B test_widoki.py
python3 am02.py --preview --status status-live.txt
```

## Run on your AM02

Use a single program on the UART. Close any other panel client first. If you are switching operating systems, try a Linux live USB before replacing Windows.

### Linux

```sh
python3 am02.py --check
python3 am02.py --probe
python3 am02.py --run --wake --seconds 30 --status status-live.txt
```

The first command checks DMI and looks for a UART at I/O address `0x3F8`. The probe sends one identification request. Expect a 29-byte reply starting with `51 8f 5a 69 01`. Stop if another process uses the selected port as a serial console or login terminal. Your account needs read and write access to the device.

Omit `--seconds 30` to run continuously. Press Ctrl+C to stop. After testing, review the [systemd template](am02-panel.service) and adjust its device and group to match your system. Its defaults are `/dev/ttyS0` and `uucp`. [Installation steps in Polish](README.pl.md#automatyczny-start-na-omarchy-lub-archu).

### Windows

Run `Panel-Windows.cmd` to start updates or `Wlacz-ekran.cmd` to wake the screen once. Both launchers look for `py.exe` or `python.exe`. Set `AM02_PYTHON` to the full path of a Python 3 executable if needed. This version expects the factory COM1 mapping.

## Put server status on the clock

Copy `status.example.txt` to `status.txt`. Edit the second and third lines. The first line holds the place of another weather field. For example, try the following three lines.

```text
HOMELAB
NODE 01
UP {up}
```

Use `--status status.txt` on Linux. The Windows launcher reads this path automatically. The client reloads the file on every update. Each field holds up to 15 printable ASCII characters. Supported substitutions include `{cpu}`, `{ram}`, `{os}` and `{up}`. A local service can also write its own short status to the file. Keep credentials and private project names off the display.

## What the readings mean

Both platforms report CPU usage and RAM. Linux also checks sysfs for CPU frequency, AMD temperatures, GPU usage and GPU frequency. Missing metrics show zero. The test data includes FPS and power values to verify the layout. Live FPS, fan speed and power readings have no data source in this version. Touch events can be printed with `--events`. The client does not act on them or change power limits.

## Protocol notes

The link runs at 115200 baud, 8N1. A request has a four-byte little-endian CRC-32 followed by 249 bytes of payload. Command 1 identifies the controller and command 2 updates the screen. To wake the display, the vendor client sets bytes 13 and 14 to one after calculating the request CRC. The reply contains the checksum of the payload as received, including those flags. The last byte of a telemetry reply reports the display state.

[Test vectors](frames.json) use normalized timestamps and readings. This independent project contains no AYANEO executables, firmware images or drivers. The UI 3 folder includes one original and two modified AWTK clock layouts. The panel decodes the GIF locally.

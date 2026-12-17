# HOME LAB on the AYANEO AM02 screen

**The files are already installed on the test unit.** The owner confirmed that the green graphic next to HOME LAB moves. After waking Windows, the large date view came back once. Selecting the second layout and swiping from the stats to the clock brought the animation back without writing files. [Test results and limitations](RESULTS.md)

## First run on Omarchy

In a **Just try Omarchy** session open a terminal in the `AM02-GIF` directory of the downloaded repository. Python 3.9 or later is enough, with no extra packages. Use only a copy you have verified.

```bash
python3 -I -B screen.py test
sudo python3 -I -B screen.py status
sudo python3 -I -B screen.py gif --seconds 60
```

After HOME LAB is installed, `status` should print `7eda04ac`, `ea24fcc7` and `031829e3`, in that order. The fourth checksum belongs to the image for the views and is `00000000` without it. Check the animation and the stats page on the device, then return to the clock. Metrics stop after a minute. You can repeat `gif` without installing the graphic again. A large date means the first clock layout. If access fails or the checksums do not match, keep the message and do not run `install` as an experiment.

Do not run the older `am02.py` or `am02-omarchy.py` client at the same time. Both select the first clock. `screen.py` supports CPU, RAM and the available AMD sensors. FPS and TDP stay at zero. It does not set power, fan speed or the computer's volume.

## Control from Windows

Touch the panel to wake it and swipe to the clock. If a stats script is running, stop it while switching. Only one program at a time can use COM1.

| I want to | File to run |
|---|---|
| See the HOME LAB animation | [Show-GIF.cmd](Show-GIF.cmd) |
| Return to the regular clock | [Show-clock.cmd](Show-clock.cmd) |
| Check the file checksums on the panel | [Check-panel.cmd](Check-panel.cmd) |

The first two shortcuts send the settings for English, the dark theme and a 24 h clock, plus the current time and data from Windows. They select the second or the first clock layout. Swipe to the clock if you see the stats. You may have to select the GIF again after a restart, a theme change or starting another stats program. The program exits after sending the settings. Nothing starts automatically.

The [GIF file](AM02-home-lab.gif) shows the expected look. A green animation made of squares appears next to the HOME LAB label. It is a finished 960 × 400 px image with 12 frames of 140 ms, which gives a 1.68 s loop. The bar in the GIF itself is part of the animation.

## Restoring the original UI 3 layout

To just return to the clock, **Show-clock.cmd** is enough. The two tools below write files to the panel's memory permanently. They need a working UI 3 panel and stable power. The Windows shortcuts ask you to confirm with the Y key. Do not turn the computer off until the operation finishes.

* **Restore-layout.cmd** restores the stock second clock of the dark theme from the UI 3 package. The extra GIF stays in the image directory as an unused file. The panel version stays at 3.
* **Install-HOME-LAB.cmd** installs the same animation again after the layout was restored. Then run **Show-GIF.cmd**. The script checks the checksums of both clocks and the image. If the resources are already correct, it skips the write.

If the clock is still on the panel, close its view with a gesture and return to it after a few seconds. If the view disappears or stops responding, use **Show-clock.cmd**. If problems persist, save the message from **Check-panel.cmd**. If the UART does not respond, do not try to install files blindly.

Do not replace the BIN or GIF files in this directory. The kit accepts only the specific files listed in the table. Python 3.9 or later is enough, with no extra libraries. The shortcuts use the `AM02_PYTHON` variable or the `py` and `python` commands.

## Omarchy Live and Linux

Stop the previous stats script if it is running. You need Python 3.9+ and access to the serial port. The program finds the AM02 and the port at 0x3F8 through sysfs. It refuses to open a system console. If permissions are missing in a Live session, prefix the command with `sudo` after checking where the files came from.

```bash
python3 -I -B screen.py test
python3 -I -B screen.py status
python3 -I -B screen.py gif
python3 -I -B screen.py clock
```

The last two commands select the view. Run the one you need. The `--seconds 60` option also updates the stats for a minute. The default `test` checks only the files on the computer. `status` reads the checksums from the panel. If the second clock has CRC32 `ea24fcc7` and the GIF `031829e3`, the files are already on the device.

**A persistent write on Linux** is available through `python3 -I -B screen.py install`, and `python3 -I -B screen.py restore` restores the second clock. These two commands write without another prompt. Do not use them for ordinary view switching. Keep the power connected and do not let the machine sleep during a write. Do not run other panel programs in parallel.

The commands were tested with the kernel from the Omarchy 4.6.1 ISO, in QEMU with a minimal system in RAM and Python 3.12.16 from Alpine. The simulated UI 3 receiver used the vendor's ARM functions. The test covered checking files, reading checksums, installing, selecting the GIF, selecting the clock, restoring and reading the checksums again. A deliberately corrupted block was retransmitted.

## Views layout

`python3 -I -B screen.py views` permanently installs a layout with the Day, Signal and Shift views in place of the second clock. Before it, the program sends the `shift.png` image if the panel does not have it yet. It accepts the stock layout, HOME LAB, all earlier view layouts, or its own write interrupted at a block boundary. The layout takes four blocks and the image ten. After an interrupted transfer the program restores the stock layout itself, as long as the panel still responds. `restore` returns to the stock layout at any time, and the unused image stays on the panel. An image from an earlier version of the views also stays as an unused file. After a write the program restarts the panel interface, which comes back on the stats page. Swipe to the clock then. `am02.py --t3 … --view FILE` supplies the data. Switching between views needs no further write.

If the stats slide in by themselves every second, stop the service and run `screen.py restart`. It restarts only the panel interface and writes nothing. [PROTOCOL.md](../PROTOCOL.md) describes the bug.

`python3 research/build-views.py` builds the layout from `clock-stock.bin`, and `python3 research/build-shift.py` builds `shift.png`. The letters in the image come from the Jersey 10 font under the [OFL license](research/OFL-Jersey.txt). The layout was checked in the vendor's ARM reader and in the November 2022 AWTK engine on a PC. On 17 December 2026 the owner confirmed the look of all three views on the physical panel, using the layout `5ec58a36`. The current layout differs from it only in widget names and the image name, so a panel with `5ec58a36` works with this client without another write.

## Reading the check result

| Resource in the dark theme | Expected CRC32 |
|---|---|
| First clock | `7eda04ac` |
| Second clock, stock UI 3 | `758bbbb4` |
| Second clock with GIF support | `ea24fcc7` |
| Second clock, three views | `18d959ab` |
| `images/xx/am02shift.png` | `66584d78` |
| Second clock, earlier layout with three views, still compatible | `5ec58a36` |
| Second clock, earlier layout with Day and Signal | `51dda9f5` |
| Second clock, earlier layout with Day only | `54b4ebf0` |
| AM02-home-lab.gif, am02lab.gif on the panel | `031829e3` |

`clock-stock.bin`, `clock-gif.bin` and `clock-views.bin` are AWTK layout data. The original comes from the AYANEO UI 3 package. The layout with the animation keeps all labels of the original and puts a GIF widget on top. The tools in this directory do not update the panel's software. We have no copy of the stock UI 2.

## Reproducing the offline tests

The basic tests need no hardware or extra packages. Run `python3 -I -B test_screen.py`. The optional scripts in the `research` directory need Python 3.10+, Pillow, pyelftools and Unicorn. In the commands below `FW` is the path to the unpacked AYANEO UI 3 package, which contains `launcher-comm` and the `release` directory. The kit includes neither the updater nor the vendor libraries.

```bash
python research/test-clock.py FW
python research/test-transfer.py FW
python research/test-gif-arm.py FW/release/bin/libawtk.so AM02-home-lab.gif
```

The tests run the vendor's ARM routines in an emulator. Operations on file streams, the serial port and shared memory are simulated. The tests cover assembling the layout, recovering the original bytes, comparing frames with Pillow, rejecting a corrupted block, interrupting a write and refusing to overwrite unknown resources. Within this test, a CRC confirmed by the hardware proves that the data sent to the panel matches. Judge the smoothness of the animation and touch on the physical screen.

# AYANEO AM02 built-in screen: setup guide

This program refreshes the factory panel without AYASpace. It needs Python 3.9 or later and only the standard library. It uses the built-in UART and no graphical environment, so it can run on a server without a monitor.

[Overview](README.md)

**Before changing the operating system**, copy the project to an external drive. Try the program from a Linux live USB. Keep a copy of your own data too. The bundled tools do not install Linux, change partitions or update firmware.

## HOME LAB animation on UI 3

![HOME LAB animation on the second clock](AM02-GIF/AM02-home-lab.gif)

[Instructions and clock recovery](AM02-GIF/START.md) · [Test results](AM02-GIF/RESULTS.md)

On an AM02 that already has the animation, stop any other program using the port, including the `am02-panel` service if it runs. On Omarchy, run these commands from the repository root. They check the local files, read the checksums from the device and select the second clock.

```bash
python3 -I -B AM02-GIF/screen.py test
sudo python3 -I -B AM02-GIF/screen.py status
sudo python3 -I -B AM02-GIF/screen.py gif --seconds 60
```

On Windows run [Show-GIF.cmd](AM02-GIF/Show-GIF.cmd). If you see the stats, swipe to the clock. The first clock may return after the computer wakes up. Select the GIF again in that case. Switching the view writes no files to the panel. `am02.py` and its systemd service select the first clock.

**Only for a matching UI 3.** Read the [description of the persistent write](AM02-GIF/START.md) before the first installation. The `install` and `restore` commands modify files on the panel without another prompt in the terminal. The program does not upgrade UI 2.

## Windows

* **Panel-Windows.cmd** starts live data. If the screen is off, the program turns it on once. Leave the window open. Ctrl+C stops the updates and releases COM1.
* **Wake-screen.cmd** checks the screen, turns it on if needed and exits. If the update tool is already running, stop it with Ctrl+C first.
* Both files look for py.exe or python.exe. The AM02_PYTHON variable can hold the full path to python.exe. Keep the files together in the unpacked directory.
* The program does not start by itself after a Windows restart. If a newer AYASpace drives the screen and holds COM1, close it from its tray icon. Do not run two panel programs at once.

The panel receives real CPU load, RAM and local time. Under light load the CPU reading may round to 0%. With 32 GB installed it shows 31 GiB, because the system sees slightly less memory and the value is rounded down. After the program stops, the readings may freeze or return to zero.

## First run on Linux

Boot Linux from the USB drive and open a terminal in the directory with the files. Python 3 must be available in that session. On Arch the package is called `python`. Start without touching the port.

```bash
python3 -B test_am02.py
python3 -B test_view_day.py
python3 -B test_views.py
python3 -B am02.py --preview
python3 -B am02.py --check
```

The last command should print AYANEO AM02 and a port, usually `/dev/ttyS0`. The script accepts only an active port at hardware address `0x3F8` on an AM02. It stops if it finds another model, a port used by the console or no matching UART.

Run the physical test only after that check. Skip `sudo` if your account can access the device. Stop other programs using this UART before running the commands below. Do not share the port with a serial console or an active serial-getty.

```bash
sudo python3 -I -B am02.py --probe
sudo python3 -I -B am02.py --run --wake --seconds 30 --status status.txt
```

A valid identification reply has 29 bytes and starts with `51 8f 5a 69 01`. During the test expect `panel ON`, a series of `ACK` confirmations, the current time and RAM. After a successful test you can drop `--seconds 30` and run until Ctrl+C. `sudo python3 -I -B am02.py --wake` only sends a single update and turns the screen on if needed.

On Linux the program also tries to read the average CPU frequency, the CPU temperature from k10temp, and GPU load, temperature and frequency from amdgpu. Availability depends on the sensors in sysfs. FPS, power, TDP, fan speed and other fields without a real data source stay at zero. That does not mean the fan has stopped. The program controls neither cooling nor power.

## Your own text

Copy status.example.txt to status.txt next to the script and edit your copy. Git ignores status.txt. The service uses `/etc/am02/status.txt`. The script reads the file on every update. On this AM02 the **second and third lines** appear at the top right of the clock. This was confirmed by changing "AYANEO AM02" to "HOME LAB NODE 01". No visible place was found for the first line. Keep it so that the other lines stay in position.

Each line holds up to 15 ASCII characters in the frame. The panel may shorten the text visually. Short labels without accented letters work best. The program replaces non-ASCII characters with a question mark. You can use the variables below, also mixed with text.

| Variable | Example |
|---|---|
| `{cpu}` | 34% |
| `{ram}` | 13/31G |
| `{up}` | 2d 03h |
| `{os}` | LINUX |

To see load and RAM next to the clock, copy the contents of `status-live.txt` to `status.txt`. To see uptime, put `HOME LAB` in the second line and `UP {up}` in the third. On Linux, `python3 am02.py --preview --status status.txt` shows the result without sending anything.

An external script may replace the file with a real status. Do not put keys, tokens or confidential task names in it. The program sends nothing to the internet. Touch is observed only. The `--events` option prints events and runs no commands from the panel.

## Clock with T3 Code

On the first clock the upper label shows the state of the local server. The lower one changes every 5 seconds between CPU, RAM and the computer's uptime. If you see the stats page, swipe to the clock. The preview does not open the port, so it also works while the service runs.

```bash
python3 -I -B am02.py --preview --t3 "$HOME/.t3/userdata"
```

| Label | Meaning |
|---|---|
| `T3 IDLE` | The server responds, no active tasks. |
| `T3 RUN 2` | Two agent tasks starting or running. |
| `T3 WAIT 1` | One task waits, for example for the user's answer. |
| `T3 Q 1` | One task is queued. |
| `T3 OFF` | No runtime file or no response from the server. |
| `T3 ?` | The state could not be read, for example after an SQLite schema change. |

When tasks are in different states, RUN comes first, then WAIT and Q. The count covers all projects in this T3 instance and subagents without their own thread. About every 3 seconds the script checks the local API on 127.0.0.1 and reads the counts from `statev2.sqlite` in read-only mode. It does not read conversations. Tested with T3 Code 0.1.16. Use either `--t3` or `--status`, not both.

### Screen views

* **day** charts the last six hours of agent work. A bar is a task and its height is the working time. Claude is drawn above the axis, other agents below. To the right of the red line you see who is working and since when. A red block marks an agent that waits for an answer, a green one finished tasks that nobody has opened yet.
* **signal** turns the whole screen into a lamp. A dark screen means agents are working or nothing is happening. Green means finished tasks that nobody has opened yet. Orange means an agent waits for an answer, and a darker bar fills the screen within 15 minutes.
* **shift** is a pixel-art office. The fox is Claude, the frog is Codex, the owl is agy. A lit lamp and the time below the desk show who works and for how long. Finished, unopened tasks grow on the desk as a stack of pages. An agent that waits for an answer walks up to the window and waves. It is day or night outside, depending on the time of year.

After 22:00, when nothing runs, the views dim. Thread titles and project names never reach the panel. The labels on the screen are in Polish.

The views need UI 3 and a one-time install of a second clock layout and the Shift view image. The write is persistent and replaces the HOME LAB layout if it was installed. Read the [description of the write and recovery](AM02-GIF/START.md) first. From then on the panel receives ordinary telemetry only. After an update that changes the layout, run `screen.py views` again before starting the service.

```bash
python3 -I -B views.py signal
python3 -I -B am02.py --preview --t3 "$HOME/.t3/userdata" --view "$HOME/.config/am02/view"
sudo systemctl stop "am02-t3@$USER.service"
sudo python3 -I -B AM02-GIF/screen.py status
sudo python3 -I -B AM02-GIF/screen.py views
```

Once the service is installed, the `am02-view` command changes the view. It needs neither administrator rights nor a restart.

```bash
am02-view          # list of views, an asterisk marks the chosen one
am02-view signal
am02-view day
```

The choice is stored in `~/.config/am02/view`. The directory must exist before the service starts. Without it the service shows the Day view. The header of [views.py](views.py) explains how to add another view.

The `am02-t3@.service` unit runs these views. If the layout is not installed, remove the `--view` option and its path from the unit. The service then shows the label described above on the first clock. `screen.py restore` brings back the stock second clock.

### Service

Check the port as described below, then pick one service for the UART. The T3 variant assumes the `/home/$USER/.t3/userdata` directory, the `uucp` group and the `/dev/ttyS0` port. If you already use the `am02-panel` service, disable it before switching.

```bash
mkdir -p "$HOME/.config/am02"
sudo install -Dm644 -t /usr/local/lib/am02 am02.py view_day.py view_signal.py view_shift.py
sudo install -m755 -t /usr/local/lib/am02 views.py
sudo ln -sf /usr/local/lib/am02/views.py /usr/local/bin/am02-view
sudo install -m644 am02-t3@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now "am02-t3@$USER.service"
journalctl -u "am02-t3@$USER.service" -b -n 15 --no-pager
```

After changing the script, install it again and run `sudo systemctl restart "am02-t3@$USER.service"`. Before using the UART by hand, stop the service with `sudo systemctl stop "am02-t3@$USER.service"`. `sudo systemctl disable --now "am02-t3@$USER.service"` also turns off autostart.

## Automatic start on Omarchy or Arch

This step is optional. Do it after a successful physical test on the target Linux. The service template assumes the `/dev/ttyS0` port, the `uucp` group and the `/usr/bin/python3` interpreter. Check the `--check` result and the device permissions.

```bash
stat -c '%n %G %a' /dev/ttyS0
systemctl is-active serial-getty@ttyS0.service
```

If the port number differs, use the number from `--check` in both commands and in `DeviceAllow` in the service file. If the port belongs to the `dialout` group, change `uucp` to `dialout` in `SupplementaryGroups`. The service needs group read and write access. Do not give everyone access to the port. If serial-getty is active, first find out whether that console is needed.

The commands below install files in the system and enable the service. When installing again, your own `/etc/am02/status.txt` is kept.

```bash
sudo install -Dm644 am02.py /usr/local/lib/am02/am02.py
sudo install -d -m755 /etc/am02
test -e /etc/am02/status.txt || sudo install -m644 status.example.txt /etc/am02/status.txt
sudo install -m644 am02-panel.service /etc/systemd/system/am02-panel.service
sudo systemctl daemon-reload
sudo systemctl enable --now am02-panel.service
systemctl status am02-panel.service --no-pager
journalctl -u am02-panel.service -b -n 25 --no-pager
```

The service runs as a temporary system user and needs no desktop login. After starting, it turns the screen on once if the panel reports OFF. If you turn the screen off by hand later, it stays off. To wake it while the service runs, use `sudo systemctl restart am02-panel.service`. To turn off autostart and release the port, run `sudo systemctl disable --now am02-panel.service`.

## If detection fails

Collect the information below. These commands send nothing to the port.

```bash
cat /sys/class/dmi/id/{sys_vendor,product_name,board_name}
cat /sys/class/tty/console/active
grep -H . /sys/class/tty/ttyS*/{port,type,irq,console} 2>/dev/null
sudo cat /proc/tty/driver/serial
```

Check whether the kernel found the UART at 0x3F8 and whether your user can access it. If there is no reply or the CRC is wrong, do not try other ports blindly. Go back to identification and compare the result with `frames.json`. The [protocol description](PROTOCOL.md) has a detailed field map, confirmed readings and limitations.

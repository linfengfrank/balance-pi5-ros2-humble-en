# Raspberry Pi PID interface for this WHEELTEC firmware

This client matches the source in `C:/stm32/V1/wheeltec-stm32-bare.rar`.
No STM32 modification is required **if that firmware is already flashed on the board**.
The archive alone does not establish which firmware your board currently runs.

## Connection

Use STM32 **USART1, 115200 baud, 8 data bits, no parity, 1 stop bit**, no flow control.
Do not use USART3 (the Bluetooth/app port at 9600 baud) for this client.

With a USB-to-UART adapter whose signal levels are **3.3 V TTL**:

| Adapter | STM32 |
|---|---|
| TX | PA10 / USART1_RX |
| RX | PA9 / USART1_TX |
| GND | GND |

Plug the adapter into the Pi USB port. This setup uses `/dev/ttyACM0`; some
USB-to-UART adapters may instead appear as `/dev/ttyUSB0`. Use the actual adapter
device, preferably its stable `/dev/serial/by-id/...` path.
Use the board's normal power supply; leave adapter VCC disconnected.
Check the board connector labels/schematic to locate PA9 and PA10: the source
identifies MCU pins, not physical connector positions. Do not connect RS-232 or 5 V signals.

Alternatively, with the Pi GPIO UART explicitly configured on GPIO14/15:
Pi physical pin 8 (GPIO14/TX) goes to STM32 PA10; physical pin 10 (GPIO15/RX)
goes to PA9; physical pin 6 goes to GND. Enable the serial hardware and disable
the serial login console using `sudo raspi-config`, then reboot. UART mapping
depends on Pi model, especially Pi 5: confirm the GPIO UART device before using
`--port /dev/serial0`; that alias is not universally the 40-pin-header UART.

Only this program should own the port while tuning. Stop ROS/other serial readers
and writers first. This client sends no motor-enable or movement commands.

## Install and use

Copy this folder to the Pi, then open a terminal in it. The setup script installs
the matching system venv package and Tkinter, creates the local `.venv`, and
installs the Python requirements. Run it once (as root in a container, or as a
regular user with `sudo`):

```bash
cd ~/ros2_ws/src/raspberry_pi_pid
bash setup_pid_client.sh
```

The script chooses the `python3.x-venv` package that matches the installed
Python version. Tkinter is installed as a system package because it supplies
the desktop GUI toolkit. When setup finishes, activate the environment in the
current terminal. You can then read the parameters from the command line:

```bash
source .venv/bin/activate
python wheeltec_pid.py --port /dev/ttyACM0 get
```

Use the actual serial port for your STM32 adapter. The activation command must
be run in each new terminal before using the client or GUI. If you prefer to
set up the environment manually, install both system packages:

```bash
sudo apt update
sudo apt install -y python3.10-venv python3-tk  # Ubuntu 22.04 / Python 3.10; omit sudo as root
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

If access is denied, add your user to the serial device's group (usually
`sudo usermod -aG dialout "$USER"`), then log out and back in.

Support the car securely with its wheels clear before initial communication and
parameter changes. A changed gain affects the control loop immediately. Start
from the board's existing values and change one parameter by a small amount.
The examples below demonstrate syntax; they are not tuned recommendations.

```bash
# Change RAM values, with readback verification:
python wheeltec_pid.py --port /dev/ttyACM0 set balance_kp 27000
python wheeltec_pid.py --port /dev/ttyACM0 set balance_kd 110
python wheeltec_pid.py --port /dev/ttyACM0 set velocity_kp 400
python wheeltec_pid.py --port /dev/ttyACM0 set velocity_ki 2

# Explicitly save all current parameters to flash:
python wheeltec_pid.py --port /dev/ttyACM0 save

# Reload flash values, discarding unsaved changes:
python wheeltec_pid.py --port /dev/ttyACM0 reload
```

Saving disables interrupts during flash programming in this firmware and can
interrupt balancing. Save only with the car supported/motors disabled. Avoid
repeated saves during tuning. The firmware ignores the flash-save return status
and replies with RAM values; a SAVE reply is not proof of persistence. Record
the values before saving, then use `reload` and compare them, or power-cycle
while supported and use `get` again.

On timeout, a write may already have applied. Check wiring and read with `get`
before retrying. This program deliberately does not automatically retry writes.

## Simple desktop GUI

The GUI needs a graphical Raspberry Pi desktop. If you view the Pi with TigerVNC,
open a terminal inside that remote desktop session so the window appears there.
After running the setup script and activating `.venv`, launch the GUI:

```bash
source .venv/bin/activate
python pid_gui.py
```

The setup script installs Tkinter automatically. It prepares the command-line
client and GUI dependencies, but does not open the GUI during setup. Run
`python pid_gui.py` whenever you want to start the GUI. In the GUI, select or
type the actual serial device connected to STM32 USART1. The GUI defaults to
`/dev/ttyACM0`; if your adapter uses another device, choose it from the list or
enter its path, preferably a stable path under `/dev/serial/by-id/`.

1. Select or type the serial port and click **Connect**. This reads board values.
2. Edit a **New value**, then click that row's **Apply**. The **On board** column
   updates from the firmware reply. Other edits remain available to apply later.
3. **Read board** refreshes all values and replaces unapplied edits.
4. **Save to flash** saves the on-board values, not unapplied entry fields.
5. **Reload saved** loads flash into the board and refreshes the fields.

Serial operations run in the background so the window remains responsive.
Buttons are disabled while a request is pending. If a request fails, use Read
board before retrying a write. No changes are sent merely by typing in a field.
The GUI does not enable/disable motors or provide a motor emergency stop.

GUI validation: Python compilation and a hidden-window construction check passed;
the five serial client tests also passed. Raspberry Pi display and board hardware
have not been tested.

## Parameter units

Enter integer values in the units of the named STM32 variables. The Python code
handles the extra wire scaling automatically. The balance and velocity control
equations also divide gains by 100; do not divide your input by 100.

| Python name | STM32 default | Protocol ID | Wire multiplier |
|---|---:|---:|---:|
| balance_kp | 27000 | 1 | 1 |
| balance_kd | 110 | 2 | 1 |
| velocity_kp | 400 | 3 | 10 |
| velocity_ki | 2 | 4 | 10 |
| turn_kp | 4200 | 5 | 10 |
| turn_ki | 0 | 6 | 10 |
| turn_kd | 100 | 7 | 10 |
| distance_kp | 250 | 8 | 1 |
| distance_kd | 10000 | 9 | 1 |
| middle_angle | 2 degrees | 10 | 10 |

Defaults are source defaults; saved board values may differ. `middle_angle` has
integer-degree resolution in this firmware even though the wire uses tenths.
The client limits it to -30..30 degrees as an input guard. Gains are limited to
0..65535 to fit flash storage; this numeric range does not imply stable tuning.
`turn_ki` is stored/transmitted but is not used in the inspected `Turn()` equation.
Balance is PD, velocity is PI, and turn is conditional PD; not every loop uses
all three PID terms.

## Use from another Python program

```python
from wheeltec_pid import WheeltecPID

with WheeltecPID('/dev/ttyACM0') as board:
    original = board.get()
    print(original)
    print(board.set('velocity_ki', 2))
    # board.save()  # Only after tuning and with the car supported.
```

## Source and protocol evidence

- `Src/usart.c`: USART1 configuration and PA9 TX / PA10 RX mapping.
- `MiniBalance_HARDWARE/USART3/usart3.c`: despite its filename, contains the
  USART1 byte parser, PID commands, scaling, and reply generation.
- `MiniBalance_HARDWARE/Flash/bsp_flash.c` and `.h`: defaults, integer flash
  storage, save/load behavior, and interrupt masking.
- `MiniBalance/CONTROL/control.c`: actual control equations.

Commands have no newline: GET `{P:GET}`, set velocity Kp to 400 `{P:3:4000}`,
SAVE `{P:SAVE}`, reload `{P:RESET}`. A reply is
`{P:$:27000:110:4000:20:42000:0:1000:250:10000:20}`.
The parser handles replies fragmented across reads and ignores surrounding
binary telemetry. The protocol has no checksum, request IDs, or explicit flash
status; readback checks help but cannot replace testing on the actual board.

Validation: `python -m unittest discover -s . -v` (five mocked-serial tests).
No Raspberry Pi or STM32 hardware was connected during development.

References:
- https://www.raspberrypi.com/documentation/computers/configuration.html
- https://pyserial.readthedocs.io/en/latest/pyserial_api.html

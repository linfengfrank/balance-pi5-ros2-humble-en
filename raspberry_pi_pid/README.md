# Raspberry Pi PID Tuning Interface for the WHEELTEC Balance Car

This folder contains a Python command-line client and a desktop GUI for reading and changing PID-related parameters in the WHEELTEC STM32 firmware. The client communicates over STM32 USART1. It does not issue motor-enable or movement commands.

This guide is for EE3033 tutors and lecturers. The protocol and controller notes below match the WHEELTEC source paired with this client. Check the firmware currently flashed on each car before using the instructions on another board or firmware revision.

## Safety and tuning practice

Before connecting or changing parameters:

- Secure the car on a stable stand with both wheels clear of the floor. Keep hands, cables, and loose items away from the wheels.
- Keep the car supported and motor operation disabled when saving parameters to flash. A changed gain takes effect in RAM immediately, and flash programming can interrupt balancing.
- Stop ROS nodes and other applications that use the STM32 serial port. Only one process should own the port at a time.
- Read and record the existing values before tuning. Record the car ID, firmware version, operating mode, date, parameter, old and new values, and observed response.
- Change one parameter at a time in small increments. Observe the response, read the values back, and restore the recorded baseline if behavior becomes unstable. The values in this README are examples, not universal tuning recommendations.

For initial checks, tune the balance loop first, then assess velocity behavior, then turn behavior. Tune distance parameters only after confirming the active firmware mode uses them.

## Serial connection

Use STM32 **USART1, 115200 baud, 8 data bits, no parity, 1 stop bit**, with no flow control. Do not use USART3, which is the Bluetooth/app port at 9600 baud.

With a USB-to-UART adapter using **3.3 V TTL** signals:

| Adapter | STM32 |
|---|---|
| TX | PA10 / USART1_RX |
| RX | PA9 / USART1_TX |
| GND | GND |

Connect the adapter to a Pi USB port. Leave adapter VCC disconnected and use the car's normal power supply. Check the board connector labels or schematic to locate PA9 and PA10; the firmware source identifies MCU pins, not connector positions. Do not connect RS-232 or 5 V signals.

Find the device name on the Pi or in the container:

```bash
ls -l /dev/serial/by-id/ /dev/ttyUSB* /dev/ttyACM*
```

The adapter may appear as `/dev/ttyUSB0` or `/dev/ttyACM0`. On one tested car, the client successfully read the STM32 on `/dev/ttyACM0`; other cars or adapters may use a different port. Prefer the matching `/dev/serial/by-id/...` path after identifying the correct adapter. If the device exists on the Pi host but not in Docker, recreate the container with that device mapped, for example:

```bash
docker run --device=/dev/ttyACM0:/dev/ttyACM0 ...
```

Alternatively, with the Pi GPIO UART explicitly configured on GPIO14/15, physical pin 8 (GPIO14/TX) goes to STM32 PA10, physical pin 10 (GPIO15/RX) goes to PA9, and physical pin 6 goes to GND. Enable the serial hardware and disable the serial login console using `sudo raspi-config`, then reboot. UART mapping depends on Pi model, especially Pi 5; verify the device before using `/dev/serial0` because that alias is not universally the 40-pin-header UART.

If access is denied for a normal Linux user, add that user to the serial device group, usually `dialout`, then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

## Install the Python client

On Ubuntu or Raspberry Pi OS, install the venv package matching the system Python version if `python3 -m venv` reports that `ensurepip` is unavailable. For Ubuntu 22.04 / Python 3.10:

```bash
sudo apt update
sudo apt install -y python3.10-venv
```

Inside a Docker container running as root, omit `sudo`. If another Python version is installed, use the matching `python3.x-venv` package. If an incomplete `.venv` directory was created, remove it and recreate it after installing the package.

From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python wheeltec_pid.py --port /dev/ttyACM0 get
```

Substitute the correct port for the STM32 adapter. `get` reads the values currently active in STM32 RAM and does not change them.

## Command-line operations

Read parameters:

```bash
python wheeltec_pid.py --port /dev/ttyACM0 get
```

Change one parameter in RAM. Replace `INTEGER_VALUE` with the approved integer value for that parameter:

```bash
python wheeltec_pid.py --port /dev/ttyACM0 set PARAMETER_NAME INTEGER_VALUE
```

For example, the following command writes the value `400` to `velocity_kp`; it is a syntax example, not a tuning recommendation:

```bash
python wheeltec_pid.py --port /dev/ttyACM0 set velocity_kp 400
```

The client reads back the board values after each `set` and checks the requested value. If a write times out, do not immediately repeat it because it may already have applied. Run `get` first.

Save the current RAM parameters to flash and verify that they persisted:

```bash
python wheeltec_pid.py --port /dev/ttyACM0 save
python wheeltec_pid.py --port /dev/ttyACM0 reload
python wheeltec_pid.py --port /dev/ttyACM0 get
```

`save` writes the current RAM values to flash. This firmware returns RAM values in its reply but does not confirm that flash programming succeeded. `reload` copies saved flash values into RAM and discards unsaved changes. Therefore, `save` followed by `get` only confirms the active RAM values; `save`, `reload`, then `get` checks whether the saved values can be loaded back. Save only while the car is supported and motor operation is disabled. Avoid repeated flash saves during tuning.

## Graphical interface

The GUI is `pid_gui.py` and requires a graphical desktop. A headless ROS 2 Docker container with an empty `DISPLAY` cannot show the window; run the GUI on the Ubuntu desktop or configure display forwarding to the container.

Install Tkinter if needed, activate the virtual environment, and launch:

```bash
sudo apt install -y python3-tk
source .venv/bin/activate
python pid_gui.py
```

1. Select or enter the STM32 serial port and click **Connect**. The GUI reads current board values into **On board**.
2. Enter a new integer in one row and click **Apply**. Typing a value alone does not send a change.
3. Click **Read board** to refresh all values. This replaces unapplied entries.
4. **Save to flash** writes values currently on the board, not unapplied text in the entry fields.
5. **Reload saved** loads the saved flash values into RAM and refreshes the GUI. Check the values after reloading.

Serial operations run in the background so the window remains responsive. If an operation fails, use **Read board** before retrying a write. The GUI does not enable or disable motors and does not provide a motor emergency stop.

## Parameter meanings and values

Enter values in the integer units shown by the client. It handles protocol scaling automatically; do not manually multiply or divide values by 10 before entering them. In the inspected control equations, several gain terms are divided by 100 internally. This is firmware scaling, not an instruction to scale the input again.

The following are values returned by one board during a read. They are a sample record; saved board settings may differ. Source defaults are listed separately in the next table.

| Parameter | Example board value | Meaning in the inspected firmware |
|---|---:|---|
| `balance_kp` | 27000 | Pitch-error proportional action in the balance PD controller. |
| `balance_kd` | 100 | Pitch gyro-rate damping in the balance PD controller. |
| `velocity_kp` | 400 | Proportional response to filtered wheel encoder speed error. |
| `velocity_ki` | 2 | Integral response to encoder error in the velocity PI controller. |
| `turn_kp` | 4200 | Proportional turn response. |
| `turn_ki` | 0 | Stored and transmitted, but not used in the inspected `Turn()` equation. |
| `turn_kd` | 100 | Turn damping from yaw gyro rate; the inspected code enables it when moving forward or backward. |
| `distance_kp` | 250 | Intended distance-control proportional gain. It is saved/loaded, but was not found in the inspected main balance, velocity, or turn equations. Confirm the mode/build uses it before tuning. |
| `distance_kd` | 10000 | Intended distance-control derivative gain. Confirm the mode/build uses it before tuning. |
| `middle_angle` | 2 degrees | Upright pitch reference used by the balance controller; this is not a gain. The client accepts integer degrees. |

Source defaults and protocol details:

| Python name | Source default | Protocol ID | Wire multiplier |
|---|---:|---:|---:|
| `balance_kp` | 27000 | 1 | 1 |
| `balance_kd` | 110 | 2 | 1 |
| `velocity_kp` | 400 | 3 | 10 |
| `velocity_ki` | 2 | 4 | 10 |
| `turn_kp` | 4200 | 5 | 10 |
| `turn_ki` | 0 | 6 | 10 |
| `turn_kd` | 100 | 7 | 10 |
| `distance_kp` | 250 | 8 | 1 |
| `distance_kd` | 10000 | 9 | 1 |
| `middle_angle` | 2 degrees | 10 | 10 |

Source defaults are not necessarily the saved values on a particular car. The board readback above reported `balance_kd` as 100, while the inspected source default is 110. The client limits `middle_angle` to -30 through 30 degrees and gain fields to 0 through 65535 as input/storage guards; those ranges do not imply stable tuning.

## Example use from another Python program

```python
from wheeltec_pid import WheeltecPID

with WheeltecPID('/dev/ttyACM0') as board:
    original = board.get()
    print(original)
    # Change only after recording the baseline and selecting an approved value.
    # print(board.set('velocity_ki', 2))
    # board.save()  # Save only after tuning, with the car supported.
```

## Source and protocol notes

- `Src/usart.c`: USART1 configuration and PA9 TX / PA10 RX mapping.
- `MiniBalance_HARDWARE/USART3/usart3.c`: despite its filename, contains the USART1 byte parser, PID commands, scaling, and reply generation.
- `MiniBalance_HARDWARE/Flash/bsp_flash.c` and `.h`: defaults, integer flash storage, save/load behavior, and interrupt masking.
- `MiniBalance/CONTROL/control.c`: balance, velocity, and turn control equations.

Commands have no newline: GET `{P:GET}`, set velocity Kp to 400 `{P:3:4000}`, SAVE `{P:SAVE}`, and reload `{P:RESET}`. A reply is `{P:$:27000:110:4000:20:42000:0:1000:250:10000:20}`. The parser handles replies fragmented across reads and ignores surrounding binary telemetry. The protocol has no checksum, request IDs, or explicit flash status; readback checks help but cannot replace testing on the actual board.

## Troubleshooting

- **`/dev/ttyUSB0` does not exist:** check `/dev/ttyACM*` and `/dev/serial/by-id/`; use the port that matches the STM32 adapter.
- **Port exists on the Pi but not in Docker:** pass it to the container at creation with `--device` or a Compose `devices:` entry.
- **`ensurepip` is unavailable:** install the `python3.x-venv` package matching the system Python, remove the incomplete `.venv`, and recreate it.
- **GUI does not open in the container:** check `echo "$DISPLAY"`; if empty, run the GUI on the host desktop or configure display forwarding.
- **No reply or timeout:** confirm USART1 wiring, 115200 baud, firmware compatibility, the selected port, and that no other process owns it. Use `get` before retrying a write because a timed-out write may have applied.

References:

- https://www.raspberrypi.com/documentation/computers/configuration.html
- https://pyserial.readthedocs.io/en/latest/pyserial_api.html

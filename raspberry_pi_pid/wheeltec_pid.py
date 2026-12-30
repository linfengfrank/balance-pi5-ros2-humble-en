#!/usr/bin/env python3
"""WHEELTEC USART1 PID client. Values use STM32 variable units, not wire units."""
import argparse
import json
import re
import time

NAMES = ('balance_kp', 'balance_kd', 'velocity_kp', 'velocity_ki',
         'turn_kp', 'turn_ki', 'turn_kd', 'distance_kp', 'distance_kd', 'middle_angle')
SCALES = (1, 1, 10, 10, 10, 10, 10, 1, 1, 10)
REPLY = re.compile(rb'\{P:\$:(' + rb'-?\d+:' * 9 + rb'-?\d+)\}')


def encode_value(name, value):
    if name not in NAMES:
        raise ValueError('Unknown parameter: ' + name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError('Firmware supports integer variable values only')
    low, high = (-30, 30) if name == 'middle_angle' else (0, 65535)
    if not low <= value <= high:
        raise ValueError(f'{name} must be between {low} and {high}')
    return value * SCALES[NAMES.index(name)]


def decode_reply(frame):
    match = REPLY.fullmatch(frame)
    if not match:
        raise ValueError('Invalid PID reply')
    values = [int(x) for x in match[1].split(b':')]
    if any(value % scale for value, scale in zip(values, SCALES)):
        raise ValueError('Reply has incompatible firmware scaling')
    return dict(zip(NAMES, (v // s for v, s in zip(values, SCALES))))


class WheeltecPID:
    """Single-owner synchronous client; do not share the port with ROS or another reader."""
    def __init__(self, port='/dev/ttyUSB0', timeout=2.0, transport=None):
        if timeout <= 0:
            raise ValueError('timeout must be positive')
        self.timeout = timeout
        if transport is None:
            import serial
            transport = serial.Serial(port, 115200, timeout=0.05,
                                      write_timeout=timeout, exclusive=True)
        self.serial = transport

    def close(self):
        self.serial.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _request(self, command):
        # Discard stale replies. Never automatically retry a potentially applied write.
        self.serial.reset_input_buffer()
        payload = command.encode('ascii')
        if self.serial.write(payload) != len(payload):
            raise OSError('Incomplete serial write; read parameters before retrying')
        deadline = time.monotonic() + self.timeout
        buffer = bytearray()
        while time.monotonic() < deadline:
            buffer.extend(self.serial.read(256))
            match = REPLY.search(buffer)
            if match:
                return decode_reply(match[0])
            # Ignore binary telemetry and retain enough for a fragmented PID frame.
            if len(buffer) > 4096:
                del buffer[:-512]
        raise TimeoutError('No PID reply. Check USART1 wiring/firmware and port ownership. '
                           'A write may have applied; use get before retrying.')

    def get(self):
        return self._request('{P:GET}')

    def set(self, name, value):
        wire = encode_value(name, value)
        result = self._request(f'{{P:{NAMES.index(name) + 1}:{wire}}}')
        if result[name] != value:
            raise RuntimeError(f'Readback mismatch: requested {value}, got {result[name]}')
        return result

    def save(self):
        """Request flash save. Firmware does not report flash write success."""
        return self._request('{P:SAVE}')

    def reload(self):
        """Reload saved parameters (firmware falls back to defaults if flash is invalid)."""
        return self._request('{P:RESET}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--timeout', type=float, default=2.0)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('get')
    setting = sub.add_parser('set')
    setting.add_argument('name', choices=NAMES)
    setting.add_argument('value', type=int)
    sub.add_parser('save', help='Save current RAM parameters to flash; support car first')
    sub.add_parser('reload', help='Discard RAM changes and load flash values')
    args = parser.parse_args()
    try:
        if args.action == 'set':
            encode_value(args.name, args.value)  # Validate before opening port.
        with WheeltecPID(args.port, args.timeout) as board:
            result = (board.set(args.name, args.value) if args.action == 'set'
                      else getattr(board, args.action)())
            print(json.dumps(result, indent=2))
            if args.action == 'save':
                print('Save requested; firmware returns RAM values, not flash success. '
                      'Verify with reload while the car is supported.')
    except (ValueError, OSError, RuntimeError, TimeoutError, ImportError) as error:
        parser.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()

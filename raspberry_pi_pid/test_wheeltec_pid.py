import unittest
from wheeltec_pid import WheeltecPID, encode_value, decode_reply

FRAME = b'{P:$:27000:110:4000:20:42000:0:1000:250:10000:20}'


class FakeSerial:
    def reset_input_buffer(self):
        self.parts = []

    def write(self, data):
        self.sent = data
        self.parts = [b'\x00\xfftelemetry' + FRAME[:15], FRAME[15:]]
        return len(data)

    def read(self, size):
        return self.parts.pop(0) if self.parts else b''

    def close(self):
        pass


class Tests(unittest.TestCase):
    def test_units_and_signed_angle(self):
        self.assertEqual(encode_value('velocity_ki', 2), 20)
        self.assertEqual(encode_value('balance_kp', 27000), 27000)
        self.assertEqual(encode_value('middle_angle', -2), -20)
        self.assertEqual(decode_reply(FRAME)['turn_kp'], 4200)

    def test_noise_and_fragmentation(self):
        port = FakeSerial()
        board = WheeltecPID(transport=port)
        self.assertEqual(board.set('velocity_kp', 400)['velocity_kp'], 400)
        self.assertEqual(port.sent, b'{P:3:4000}')

    def test_mismatch(self):
        with self.assertRaises(RuntimeError):
            WheeltecPID(transport=FakeSerial()).set('balance_kp', 26000)

    def test_validation(self):
        for name, value in [('balance_kp', -1), ('turn_kd', 65536),
                            ('middle_angle', 31), ('velocity_ki', 2.5)]:
            with self.assertRaises(ValueError):
                encode_value(name, value)

    def test_timeout(self):
        port = FakeSerial()
        port.read = lambda size: b''
        with self.assertRaises(TimeoutError):
            WheeltecPID(timeout=0.01, transport=port).get()


if __name__ == '__main__':
    unittest.main()

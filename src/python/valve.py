"""Controlling an external Arduino-based valve."""

import time

from serial import Serial

from .utils import get_port


class ArduinoValveBoard:
    def __init__(self, com=None):
        """Initialize the Arduino connection."""

        # SET UP SERIAL CONNECTION TO ARDUINO
        self.com = get_port(com, description="Arduino Nano Every")
        self.serial = Serial(self.com, baudrate=9600, timeout=1)
        time.sleep(5)  # Allow Arduino to initialize
        print(f"Connected to Arduino on {self.com}")

    def pwm_command(self, pin=2, is_active=True, duty_cycle=0, period=10000):
        """Format the PWM command as `PWMppp b ddd rrrrr;`
        - ppp = pin {2,3,4,5}
        - b = is_active
        - ddd = duty cycle [0, 100]
        - rrrrr = period [100, 10000]
        """

        duty_cycle = int(round(duty_cycle))  # Cast float to int safely
        cmd = f"PWM{pin:03d} {is_active:01d} {duty_cycle:03d} {period:05d};"
        return cmd

    def set_pwm(self, pin=2, is_active=True, duty_cycle=0, period=10000):
        """Send a PWM command to the Arduino."""

        cmd = self.pwm_command(pin, is_active, duty_cycle, period)
        print(f"Sending PWM: {cmd}")
        self.serial.write(cmd.encode())
        response = self.serial.readlines()
        if response:
            response = "".join([r.decode() for r in response])
            print("[Arduino Output]:\n", response)
        else:
            print("[Arduino Output]: None")


def get_pwm_command(pin, is_active, duty_cycle, period):
    """Format the PWM command as `PWMppp b ddd rrrrr;`
    - ppp = pin {2,3,4,5}
    - b = is_active
    - ddd = duty cycle [0, 100]
    - rrrrr = period [100, 10000]
    """
    duty_cycle = int(round(duty_cycle))  # Cast float to int safely
    cmd = f"PWM{pin:03d} {is_active:01d} {duty_cycle:03d} {period:05d};"
    return cmd

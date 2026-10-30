"""Controlling an external Arduino-based valve."""

import time
from datetime import datetime

from numpy import clip
from pandas import DataFrame
from pandas import concat as pdcat
from serial import Serial

from .utils import get_port


class ThreewaySolenoidValve:
    _current_request = ""
    _current_response = ""
    _autosend = False
    DUTY_MIN = 0
    DUTY_MAX = 100
    PERIOD_MIN = 0
    PERIOD_MAX = 99999  # milli seconds

    def __init__(
        self,
        addr,
        enable=False,
        duty_cycle=0,
        period=1000,
        serial=None,
        verbose=True,
        autosend=True,
    ) -> None:
        self.serial = serial
        self.addr = addr
        self.enable = enable
        self.duty_cycle = duty_cycle
        self.period = period
        self.verbose = verbose
        self.autosend = autosend
        self._autosend = self.autosend
        self.send_command()
        pass

    @property
    def serial(self):
        return self._serial

    @serial.setter
    def serial(self, com):
        self._serial = Serial(
            get_port(com, description="Arduino Nano Every"),
            9600,
            timeout=2,
        )

    @property
    def addr(self):
        return self._addr

    @addr.setter
    def addr(self, value):
        assert 1 <= value <= 4, "address must be in range 1–4"
        self._addr = int(value)

    @property
    def pin(self):
        return self.addr + 1

    @property
    def enable(self):
        return self._enable

    @enable.setter
    def enable(self, value):
        enable = bool(value)
        if self.enable == enable:
            return  # avoid uneccesary serial commands
        self._enable = enable
        if self._autosend:
            self.send_command()

    @property
    def duty_cycle(self):
        """Duty cycle of the valve

        ## Note

        - `duty_cycle = 0`: normally-open is open
        - `duty_cycle = 100`: normally-closed is open
        """
        return self._duty_cycle

    @duty_cycle.setter
    def duty_cycle(self, value):
        duty = int(clip(round(value), self.DUTY_MIN, self.DUTY_MAX))
        if self.duty_cycle == duty:
            return  # avoid uneccesary serial commands
        self._duty_cycle = duty
        if self._autosend:
            self.send_command()

    @property
    def period(self):
        return self._period

    @period.setter
    def period(self, value):
        period = int(clip(round(value), self.PERIOD_MIN, self.PERIOD_MAX))
        if self.period == period:
            return  # avoid uneccesary serial commands
        self._period = period
        if self._autosend:
            self.send_command()

    @property
    def pwm(self):
        return (self.enable, self.duty_cycle, self.period)

    @pwm.setter
    def pwm(self, value: tuple):
        """Set all PWM parameters simulataneously

        For example, to enable the valve at 90% duty cycle with period 5 sec:

            valve.pwm = (True, 90, 5000)
        """
        if len(value) not in {3, 4}:
            print(f"Warning: ignoring unknown request `valve.pwm = {value!r}`")
            return

        self._autosend = False

        if len(value) == 3:
            self.enable, self.duty_cycle, self.period = value
        elif len(value) == 4:
            self.addr, self.enable, self.duty_cycle, self.period = value

        self._autosend = self.autosend
        if self._autosend:
            self.send_command()

    @property
    def pwm_command(self):
        """Returned formatted PWM command: `"PWMppp b ddd rrrrr;"`

        - ppp = pin {2,3,4,5}
        - b = enable
        - ddd = duty cycle [0, 100]
        - rrrrr = period [100, 10000]
        """
        addr = self.addr
        enable = self.enable
        duty = self.duty_cycle
        period = self.period
        return f"PWM{addr:03d} {enable:01d} {duty:03d} {period:05d};"

    def send_command(self):
        """Send a PWM command to the Arduino."""

        cmd = self.pwm_command
        self.current_request = cmd
        cmd_encoded = cmd.encode()
        print(f"[Sending PWM]: {cmd!r}")

        bytes_written = self.serial.write(cmd_encoded)
        if bytes_written != len(cmd_encoded):
            raise RuntimeError("Command was not fully written")
        self.serial.flush()  # wait to finish transmission
        # self.log_datetime()

        response = self.serial.read_all().decode()
        print(f"[Arduino Response]:{"\n" + response if response else None}")
        self.current_response = response
        return self.current_response

    @classmethod
    def now(cls):
        return datetime.now().astimezone()

    @property
    def datetime(self):
        return self._datetime

    @datetime.setter
    def datetime(self, value):
        self._datetime = value

    def log_datetime(self):
        self.datetime = self.now()
        return self.datetime

    @property
    def current_request(self):
        return self._current_request

    @current_request.setter
    def current_request(self, value: str):
        # self.update_log(value)
        self._current_request = value

    @property
    def current_response(self):
        return self._current_response

    @current_response.setter
    def current_response(self, value: str):
        self._current_response = value

    @property
    def log(self):
        return self._log

    def update_log(self, request):
        row_new = dict(
            datetime=[self.now()],
            request_desc=[repr(request)],
            request=[request],
        )
        self._log = pdcat([self._log, DataFrame(row_new)], ignore_index=True)
        if self.verbose:
            print(self.log.iloc[-1:])
        return self.log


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

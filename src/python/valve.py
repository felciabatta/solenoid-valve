"""Controlling an external Arduino-based valve."""

from datetime import datetime
from pathlib import Path
from time import sleep

from numpy import clip
from pandas import DataFrame
from pandas import concat as pdcat
from serial import Serial

from .logging import CSVLogger
from .timer import Timer
from .utils import get_port


class ThreewaySolenoidValve:
    _verb = False
    _enable = None
    _duty_cycle = None
    _period = None
    timer = None

    _recent_request = ""
    _recent_response = ""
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
        outdir: Path | str = "./output",
        timer: Timer | None = None,
    ) -> None:
        self.timer = timer
        self.logger = CSVLogger(
            Path(outdir) / "valve.csv",
            [
                "elapsed",
                "datetime",
                "address",
                "enabled",
                "duty_cycle",
                "period",
                "serial_request",
                "serial_response",
            ],
        )
        self._log = DataFrame(columns=["datetime", "request"])
        self.verbose = verbose
        self.serial = serial

        self.addr = addr
        self.enable = enable
        self.duty_cycle = duty_cycle
        self.period = period

        self.autosend = autosend
        self._autosend = self.autosend
        self._written = False
        self.send_request()

    def __str__(self) -> str:
        return self.pwm_command

    def __enter__(self):
        self.logger.__enter__()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logger.__exit__(exc_type, exc_val, exc_tb)

    @property
    def serial(self):
        return self._serial

    @serial.setter
    def serial(self, com):
        self._serial = Serial(
            get_port(com, description="Arduino Nano Every"),
            9600,
            timeout=3,
        )
        sleep(0.1)
        self.read()  # read any initialisation messages

    @property
    def addr(self) -> int:
        return self._addr

    @addr.setter
    def addr(self, value):
        """Simple valve address, starting from 1."""
        assert 1 <= value <= 4, "address must be in range 1–4"
        self._addr = int(value)

    @property
    def pin(self) -> int:
        """Valve pin number on the Arduino Nano Every board."""
        return self.addr + 1

    @property
    def verb(self) -> bool | None:
        """Whether the valve reponse is verbose."""
        return self._verb

    @verb.setter
    def verb(self, value):
        self._written = False
        verb = bool(value)
        if self.verb == verb:
            return  # avoid uneccesary serial commands
        self._verb = verb
        if self._autosend:
            self.send_request()

    @property
    def enable(self) -> bool | None:
        """Whether the valve is enabled or not."""
        return self._enable

    @enable.setter
    def enable(self, value):
        self._written = False
        enable = bool(value)
        if self.enable == enable:
            return  # avoid uneccesary serial commands
        self._enable = enable
        if self._autosend:
            self.send_request()

    @property
    def duty_cycle(self) -> int | None:
        """Duty-cycle of the PWM routine.

        ## Note

        - `duty_cycle = 0`: normally-open is open
        - `duty_cycle = 100`: normally-closed is open
        """
        return self._duty_cycle

    @duty_cycle.setter
    def duty_cycle(self, value):
        self._written = False

        duty = int(clip(round(value), self.DUTY_MIN, self.DUTY_MAX))
        if self.duty_cycle == duty:
            return  # avoid uneccesary serial commands
        self._duty_cycle = duty
        if self._autosend:
            self.send_request()

    @property
    def period(self) -> int | None:
        """Time period of a full duty-cycle."""
        return self._period

    @period.setter
    def period(self, value):
        self._written = False

        period = int(clip(round(value), self.PERIOD_MIN, self.PERIOD_MAX))
        if self.period == period:
            return  # avoid uneccesary serial commands
        self._period = period
        if self._autosend:
            self.send_request()

    @property
    def pwm(self) -> tuple:
        """Tuple of all PWM parameters."""
        return (self.enable, self.duty_cycle, self.period)

    @pwm.setter
    def pwm(self, value: tuple):
        """Set all PWM parameters simulataneously

        For example, to enable the valve at 90% duty cycle with period 5 sec:

            valve.pwm = (True, 90, 5000)
        """
        self._written = False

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
            self.send_request()

    @property
    def pwm_command(self) -> str:
        """Returned formatted PWM command: `"PWMp b ddd rrrrr;"`

        - i = id {1,2,3,4}
        - b = enable
        - ddd = duty cycle [0, 100]
        - rrrrr = period [100, 10000]
        """
        verb = self.verb
        addr = self.addr
        enable = self.enable
        duty = self.duty_cycle
        period = self.period
        return (
            f"PWM{addr:01d} {verb:01d} {enable:01d} {duty:03d} {period:05d};"
        )

    @property
    def encoded(self):
        return self.encode()

    @property
    def recent_request(self):
        """Request string most recently written to serial buffer."""
        return self._recent_request

    @recent_request.setter
    def recent_request(self, value: str):
        self._recent_request = value

    @property
    def recent_response(self):
        """Response string most recently read from serial buffer."""
        return self._recent_response

    @recent_response.setter
    def recent_response(self, value: str):
        self._recent_response = value

    @property
    def log(self):
        """Log of serial requests as a DataFrame."""
        return self._log

    @property
    def datetime(self):
        """Clock-time at the point recent command was executed."""
        return self._datetime

    @property
    def elapsed(self):
        """Time elapsed at the point recent command was executed."""
        return self._elapsed

    @classmethod
    def now(cls):
        return datetime.now().astimezone()

    def send_request(self):
        """Send a PWM request to the Arduino board."""
        response = self.write()  # log_time automatically
        self.recent_response = response
        self.recent_request = str(self)
        self.update_log()
        return response

    def write(self):
        """Write PWM serial command and any response."""
        if self.verbose:
            print(f"[Sending PWM]: {self!s}")

        bytes_written = self.serial.write(self.encoded)
        if bytes_written != len(self.encoded):
            raise RuntimeError("Command was not fully written")
        self.log_time()
        self.serial.flush()  # wait to finish transmission
        self._written = True
        sleep(0.2)
        return self.read()

    def read(self):
        """Read response from serial buffer."""
        response = self.serial.read_all().decode()
        if self.verbose:
            print(
                f"[Arduino Response]: {"\n" + response if response else None}"
            )
        self._response = response
        return response

    def encode(self):
        return str(self).encode()

    def update_log(self):
        # PANDAS LOG
        row_new = dict(datetime=[self.now()], request=[self.pwm_command])
        self._log = pdcat([self._log, DataFrame(row_new)], ignore_index=True)
        if self.verbose:
            print(self.log.iloc[-1:])

        # CSV WRITER LOG
        if self.logger.writer_active:
            self.logger.write(
                elapsed=self.elapsed if self.timer else None,
                datetime=self.datetime,
                address=self.addr,
                enabled=self.enable,
                duty_cycle=self.duty_cycle,
                period=self.period,
                serial_request=repr(self.pwm_command),
                serial_response=repr(self.recent_response),
            )

        return self.log

    def log_time(self):
        self._datetime = self.now()
        tim = self.timer
        self._elapsed = None if tim is None else tim.elapsed


class ArduinoValveBoard:
    def __init__(self, com=None):
        """Initialize the Arduino connection."""

        # SET UP SERIAL CONNECTION TO ARDUINO
        self.com = get_port(com, description="Arduino Nano Every")
        self.serial = Serial(self.com, baudrate=9600, timeout=1)
        sleep(5)  # Allow Arduino to initialize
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

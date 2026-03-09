"""Controlling an external Arduino-based valve."""


def get_pwm_command(pin, ison, duty_cycle, period):
    """
    Format the PWM command as 'PWMpppsbsdddsrrr;'
    ppp = pin (2,3,4),
    b = ison,
    ddd = duty cycle (0-100),
    rrrrr = period (100-10000)
    """
    duty_cycle = int(round(duty_cycle))  # Cast float to int safely
    cmd = f"PWM{pin:03d} {ison:01d} {duty_cycle:03d} {period:05d};"
    return cmd

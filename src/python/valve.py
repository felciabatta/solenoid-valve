"""Controlling an external Arduino-based valve."""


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

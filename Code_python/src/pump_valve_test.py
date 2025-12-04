"""Pump and Valve Test Script"""

import time
from datetime import datetime

import numpy as np
import serial

from src.pump import RegloICC


def velocity_converter_mu(speed, time="hour"):
    """
    Convert flow rate in μL/min to pump-compatible mmmmse format.
    Returns (mmmm, '-', exponent).
    """
    # Convert time to minutes if needed
    time_factors = {"min": 1, "hour": 60}

    if time not in time_factors:
        raise ValueError("Invalid time unit. Use 'min' or 'hour'.")

    flow_uL_min = speed / time_factors[time]

    for exponent in range(1, 4):
        scaled = flow_uL_min * 10**exponent
        if abs(scaled - round(scaled)) < 1e-6:
            return int(round(scaled)), "-", exponent

    # Default to exponent 3
    return int(round(flow_uL_min * 1000)), "-", 3


def apply_pwm(pin, ison, duty_cycle, period):
    """
    Format the PWM command as 'PWMpppsbsdddsrrr;'
    ppp = pin (2,3,4),
    b = ison,
    ddd = duty cycle (0-100),
    rrrrr = period (100-10000)
    """
    # Ensure proper spacing
    cmd = f"PWM{pin:03d} {ison:01d} {duty_cycle:03d} {period:05d};"
    return cmd


def main():
    # PWM = 50  # Initial duty cycle
    exp_done = True
    pin = 2  # Pin to control (must be 2,3, or 4)
    period = 5000  # PWM period - its in ms (arduino reads ms)
    tot_time = 0

    # Set up serial connection Arduino
    arduino = serial.Serial(port="COM4", baudrate=9600, timeout=1)
    time.sleep(5)  # Allow Arduino to initialize

    print("Setup complete.")
    # Optional: Read response from Arduino (for debugging)
    response = arduino.readline().decode().strip()
    if response:
        print(f"Arduino: {response}")

    # Set up serial connection Pumps

    pump = RegloICC("COM3")  # Replace 'COM5' with your actual COM port

    # Start channel 1
    channels = [1]  # ,2]
    # flow_rate=80 #muL/min
    # speeds ={1:flow_rate,2:flow_rate}
    PWM_values = [0, 25, 50, 75, 100]
    durate = [5, 3, 3, 3, 8]
    index = 0
    index_time = 0

    last_pwm = None
    last_flow_rate = None
    data_log = []  # Lista per accumulare i dati

    try:
        while exp_done:
            tot_time += 1
            print(f"Iteration: {tot_time}, PWM: {PWM_values[index]}%")
            duty_cycle = PWM_values[index]

            # if tot_time%20 == 0:
            #     flow_rate= 500
            # else:
            #     flow_rate = 150
            flow_rate = 180

            # Only send PWM command if it changed
            if duty_cycle != last_pwm:
                cmd = apply_pwm(pin, 1, duty_cycle, period)
                print(f"Sending PWM: {cmd}")
                arduino.write(cmd.encode())
                last_pwm = duty_cycle  # update tracker

                response = arduino.readline().decode().strip()
                if response:
                    print(f"Arduino: {response}")
                else:
                    print("no answer")

            # Only update pump if flow rate changed
            if flow_rate != last_flow_rate:
                flow_rate_conv_1, s, e = velocity_converter_mu(
                    flow_rate, time="min"
                )
                for channel in channels:
                    pump.set_direction(channel, 1)
                    pump.set_mode(channel, 1)
                    pump.set_speed_volume_time(channel, flow_rate_conv_1, s, e)
                    pump.start_channel(channel)
                    print(f"Updated pump flow rate to {flow_rate} µL/min")
                last_flow_rate = flow_rate  # update tracker
            # Hour
            time.sleep(60)
            # MIN
            # time.sleep(60*durate[index])  # Wait for the next cycle
            # index +=1
            # Stop when PWM reaches 0 or after 10 iterations
            index_time += 1

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            data_log.append([timestamp, tot_time, duty_cycle, flow_rate])
            if index_time >= durate[index] * 60:
                index += 1
                index_time = 0
                if index >= len(PWM_values):
                    exp_done = False
    except KeyboardInterrupt:
        print("\nManual stop triggered by user.")
    finally:
        print("Cleaning up...")

        arduino.close()
        for channel in channels:
            pump.stop_channel(channel)
        del pump
        # SALVA DATI NUMPY
        np.save("experiment_log.npy", np.array(data_log))
        print("Dati salvati in experiment_log.npy")


if __name__ == "__main__":
    main()

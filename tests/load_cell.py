#!/usr/bin/env python3
"""
Simple Load Cell Weight Script
Based on original structure with weight calculation
"""

import RPi.GPIO as GPIO
from hx711 import HX711

# Calibration values (adjust these for your setup)
CALIBRATION_FACTOR = 2280  # Adjust this number to get correct weight
TARE_OFFSET = 50000  # Zero point (measure with empty scale)


def calculate_weight(measures):
    """Convert raw measurements to weight in grams"""
    if measures and len(measures) >= 1:
        # Use first value from the 4-value array
        raw_value = measures[0]
        weight = (raw_value - TARE_OFFSET) / CALIBRATION_FACTOR
        return weight
    return 0


try:
    hx711 = HX711(dout_pin=16, pd_sck_pin=20, channel="A", gain=64)

    hx711.reset()

    print("Reading weights... (Ctrl+C to stop)")
    print("Adjust CALIBRATION_FACTOR and TARE_OFFSET in code for accurate readings")
    print()

    for i in range(100):
        measures = hx711.get_raw_data()

        if measures:
            weight = calculate_weight(measures)
            print(f"Reading {i + 1}: Raw={measures[0]}, Weight={weight:.1f}g")
        else:
            print(f"Reading {i + 1}: No data")

except KeyboardInterrupt:
    print("\nStopped by user")
finally:
    GPIO.cleanup()

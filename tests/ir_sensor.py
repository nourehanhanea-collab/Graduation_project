import RPi.GPIO as GPIO
import time
import signal
import sys
from datetime import datetime

# GPIO pin configuration
IR_SENSOR_PIN = 21

# Sensor configuration
DEBOUNCE_TIME = 0.1  # 100ms debounce
SENSOR_TYPE = "obstacle"  # Change to "motion" for PIR sensor

# Detection tracking
last_state = None
detection_count = 0
motion_start_time = None


def setup_gpio():
    """Initialize GPIO settings"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(IR_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
    print("GPIO setup complete.")
    print(f"IR sensor connected to GPIO{IR_SENSOR_PIN}")


def cleanup_and_exit(signal, frame):
    """Clean up GPIO on exit"""
    print("\nCleaning up GPIO...")
    GPIO.cleanup()
    sys.exit(0)


def get_timestamp():
    """Get current timestamp for logging"""
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def read_sensor():
    """Read the IR sensor state"""
    return GPIO.input(IR_SENSOR_PIN)


def test_sensor():
    """Test function to check sensor connectivity"""
    print("=== Sensor Test Mode ===")

    try:
        for i in range(10):
            state = read_sensor()
            voltage = "HIGH (3.3V)" if state else "LOW (0V)"
            print(f"Test {i + 1}/10 - Sensor: {voltage}")
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def main():
    """Main IR sensor program"""
    # Set up signal handler for clean exit
    signal.signal(signal.SIGINT, cleanup_and_exit)

    try:
        setup_gpio()
        test_sensor()
    except Exception as e:
        print(f"Error: {e}")
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()

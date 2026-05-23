import RPi.GPIO as GPIO
import time
import signal
import sys
from datetime import datetime

# GPIO pin configuration
GAS_SENSOR_PIN = 21

# Sensor configuration
DEBOUNCE_TIME = 0.2  # 200ms debounce for gas detection
PREHEAT_TIME = 20  # Preheat time in seconds (MQ sensors need warm-up)

# Detection tracking
last_state = None
detection_count = 0
gas_start_time = None


def setup_gpio():
    """Initialize GPIO settings"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(GAS_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
    print("GPIO setup complete.")
    print(f"Gas sensor connected to GPIO{GAS_SENSOR_PIN}")


def cleanup_and_exit(signal, frame):
    """Clean up GPIO on exit"""
    print("\nCleaning up GPIO...")
    GPIO.cleanup()
    sys.exit(0)


def get_timestamp():
    """Get current timestamp for logging"""
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def read_sensor():
    """Read the gas sensor digital state"""
    return GPIO.input(GAS_SENSOR_PIN)


def preheat_sensor():
    """Preheat the gas sensor (MQ sensors need warm-up time)"""
    for remaining in range(PREHEAT_TIME, 0, -1):
        print(f"   Heating... {remaining}s remaining", end="\r")
        time.sleep(1)

    print("\nPreheat complete. Sensor ready for detection.")
    time.sleep(1)


def test_sensor():
    """Test function to check sensor connectivity"""
    print("=== Gas Sensor Test Mode ===")
    print("Note: Sensor should read LOW in clean air")
    print()

    try:
        for i in range(10):
            state = read_sensor()
            voltage = "HIGH (3.3V)" if state else "LOW (0V)"
            status = "🚨 GAS DETECTED" if state else "💨 AIR CLEAN"
            print(f"Test {i + 1}/10 - Sensor: {voltage} - Status: {status}")
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def main():
    """Main gas sensor program"""
    print("=== Gas Sensor Monitor ===")

    # Set up signal handler for clean exit
    signal.signal(signal.SIGINT, cleanup_and_exit)

    try:
        setup_gpio()
        preheat_sensor()
        test_sensor()

    except Exception as e:
        print(f"Error: {e}")
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()

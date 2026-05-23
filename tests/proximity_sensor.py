import RPi.GPIO as GPIO
import time
import signal
import sys
from datetime import datetime

# GPIO pin configuration
SENSOR_PIN = 18  # GPIO18 - Connect to sensor output signal

# Sensor configuration
DEBOUNCE_TIME = 0.05  # 50ms debounce to avoid false triggers

# Detection state tracking
last_state = None
detection_count = 0


def setup_gpio():
    """Initialize GPIO settings"""
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
    print("GPIO setup complete.")
    print(f"Sensor connected to GPIO{SENSOR_PIN}")


def cleanup_and_exit(signal, frame):
    """Clean up GPIO on exit"""
    print("\nCleaning up GPIO...")
    GPIO.cleanup()
    sys.exit(0)


def get_timestamp():
    """Get current timestamp for logging"""
    return datetime.now().strftime("%H:%M:%S")


def read_sensor():
    """
    Read the inductive proximity sensor state
    Returns True if metal object detected, False otherwise
    """
    return GPIO.input(SENSOR_PIN)


def main():
    """Main proximity sensor monitoring loop"""
    global last_state, detection_count

    print("=== Inductive Proximity Sensor Monitor ===")
    print("Sensor: PR18-8DN (8mm sensing distance)")
    print("Detects: Metallic objects only")
    print("Press Ctrl+C to exit\n")

    # Set up signal handler for clean exit
    signal.signal(signal.SIGINT, cleanup_and_exit)

    try:
        setup_gpio()

        print("Monitoring started...")
        print("Place a metallic object near the sensor to test\n")

        while True:
            current_state = read_sensor()

            # Check for state change with debouncing
            if current_state != last_state:
                time.sleep(DEBOUNCE_TIME)  # Debounce delay
                current_state = read_sensor()  # Re-read after debounce

                if current_state != last_state:  # State change confirmed
                    timestamp = get_timestamp()

                    if current_state:
                        detection_count += 1
                        print(
                            f"[{timestamp}] 🔍 METAL DETECTED! (Detection #{detection_count})"
                        )
                    else:
                        print(f"[{timestamp}] ❌ Object removed")

                    last_state = current_state

            time.sleep(0.1)  # Main loop delay

    except Exception as e:
        print(f"Error: {e}")
    finally:
        GPIO.cleanup()


def test_sensor():
    """Test function to check sensor connectivity"""
    print("=== Sensor Test Mode ===")
    setup_gpio()

    try:
        for i in range(10):
            state = read_sensor()
            print(f"Test {i + 1}/10 - Sensor state: {'HIGH' if state else 'LOW'}")
            time.sleep(1)
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    # Uncomment the line below to run sensor test instead
    # test_sensor()

    main()

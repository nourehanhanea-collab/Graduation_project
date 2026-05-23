import time
import RPi.GPIO as GPIO
from loguru import logger


MOTOR1_PUL = 16
MOTOR1_DIR = 20
MOTOR1_ENA = 21
MOTOR2_PUL = 13
MOTOR2_DIR = 19
MOTOR2_ENA = 26
MOTOR3_PUL = 18
MOTOR3_DIR = 23
MOTOR3_ENA = 24


class StepperMotor:
    def __init__(self, step_pin=18, dir_pin=19, enable_pin=20, steps_per_rev=1600):
        """
        Initialize stepper motor controller

        Args:
            step_pin: GPIO pin for step signal (PUL+)
            dir_pin: GPIO pin for direction signal (DIR+)
            enable_pin: GPIO pin for enable signal (ENA+)
            steps_per_rev: Steps per full revolution (set by driver switches)
        """
        self.step_pin = step_pin
        self.dir_pin = dir_pin
        self.enable_pin = enable_pin
        self.steps_per_rev = steps_per_rev

        # Initialize pins
        GPIO.output(self.step_pin, GPIO.LOW)
        GPIO.output(self.dir_pin, GPIO.LOW)
        GPIO.output(self.enable_pin, GPIO.LOW)  # LOW = enabled

        logger.info(f"Stepper motor initialized - {steps_per_rev} steps/revolution")

    def enable(self):
        """Enable the motor (allows movement)"""
        GPIO.output(self.enable_pin, GPIO.LOW)
        logger.debug("Motor enabled")

    def disable(self):
        """Disable the motor (saves power, motor can free-spin)"""
        GPIO.output(self.enable_pin, GPIO.HIGH)
        logger.debug("Motor disabled")

    def set_direction(self, clockwise=True):
        """
        Set rotation direction

        Args:
            clockwise: True for clockwise, False for counter-clockwise
        """
        GPIO.output(self.dir_pin, GPIO.HIGH if clockwise else GPIO.LOW)

    def step_once(self, delay=0.0001):
        """
        Execute one step

        Args:
            delay: Time between step pulses (controls speed)
        """
        GPIO.output(self.step_pin, GPIO.HIGH)
        time.sleep(delay)
        GPIO.output(self.step_pin, GPIO.LOW)
        time.sleep(delay)

    def rotate_steps(self, steps, clockwise=True, delay=0.0001):
        """
        Rotate specified number of steps

        Args:
            steps: Number of steps to move
            clockwise: Direction of rotation
            delay: Speed control (smaller = faster)
        """
        self.enable()
        self.set_direction(clockwise)

        logger.debug(
            f"Moving {steps} steps {'clockwise' if clockwise else 'counter-clockwise'}"
        )

        for i in range(abs(steps)):
            self.step_once(delay)

            # Progress indicator for long moves
            if steps > 100 and i % (steps // 10) == 0:
                logger.debug(f"Progress: {(i / steps) * 100:.0f}%")

    def rotate_degrees(self, degrees, clockwise=True):
        """
        Rotate specified degrees

        Args:
            degrees: Degrees to rotate
            clockwise: Direction of rotation
        """
        steps = int((abs(degrees) / 360) * self.steps_per_rev)
        delay = 0.0001
        logger.debug(f"Rotating {degrees}°, ({steps} steps)")
        self.rotate_steps(steps, clockwise, delay)

    def rotate_continuous(self, clockwise=True, duration=5):
        """
        Rotate continuously for specified duration

        Args:
            clockwise: Direction of rotation
            duration: Time to run in seconds
        """
        self.enable()
        self.set_direction(clockwise)
        delay = 0.0001
        end_time = time.time() + duration

        logger.debug(f"Rotating continuously for {duration}s")

        try:
            while time.time() < end_time:
                self.step_once(delay)
        except KeyboardInterrupt:
            logger.info("\nStopped by user")


def main():
    """Main function with example usage"""

    GPIO.cleanup()
    GPIO.setmode(GPIO.BCM)

    GPIO.setup(MOTOR1_PUL, GPIO.OUT)
    GPIO.setup(MOTOR1_DIR, GPIO.OUT)
    GPIO.setup(MOTOR1_ENA, GPIO.OUT)
    GPIO.setup(MOTOR2_PUL, GPIO.OUT)
    GPIO.setup(MOTOR2_DIR, GPIO.OUT)
    GPIO.setup(MOTOR2_ENA, GPIO.OUT)
    GPIO.setup(MOTOR3_PUL, GPIO.OUT)
    GPIO.setup(MOTOR3_DIR, GPIO.OUT)
    GPIO.setup(MOTOR3_ENA, GPIO.OUT)

    # Create motor objects
    motor1 = StepperMotor(
        step_pin=MOTOR1_PUL,
        dir_pin=MOTOR1_DIR,
        enable_pin=MOTOR1_ENA,
        steps_per_rev=1600,
    )
    motor2 = StepperMotor(
        step_pin=MOTOR2_PUL,
        dir_pin=MOTOR2_DIR,
        enable_pin=MOTOR2_ENA,
        steps_per_rev=400,
    )
    motor3 = StepperMotor(
        step_pin=MOTOR3_PUL,
        dir_pin=MOTOR3_DIR,
        enable_pin=MOTOR3_ENA,
        steps_per_rev=1600,
    )

    motors = [motor2,]

    try:
        print("=== Stepper Motor Test ===")

        for i, motor in enumerate(motors):
            print(f"\n{'=' * 50}")
            print(f"{'=' * 50}")

            # Test 1: Basic rotation
            print("\n1. Testing basic rotation...")
            motor.rotate_degrees(90, clockwise=True)
            time.sleep(5)

            motor.rotate_degrees(90, clockwise=False)
            time.sleep(5)

            # # Test 3: Full rotations
            # print("\n3. Testing full rotations...")
            motor.rotate_degrees(360, clockwise=True)
            time.sleep(1)
            # motor.rotate_degrees(360, clockwise=False)


            time.sleep(2)  # Pause between motors


    except KeyboardInterrupt:
        print("\nProgram interrupted by user")

    except Exception as e:
        print(f"Error: {e}")

    finally:
        # Clean up both motors
        for motor in motors:
            motor.cleanup()


if __name__ == "__main__":
    main()

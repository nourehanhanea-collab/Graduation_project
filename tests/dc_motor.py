import time
import RPi.GPIO as GPIO

# GPIO pins
IN1 = 4
IN2 = 17


def setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(IN1, GPIO.OUT)
    GPIO.setup(IN2, GPIO.OUT)


def forward():
    GPIO.output(IN1, GPIO.HIGH)
    GPIO.output(IN2, GPIO.LOW)


def backward():
    GPIO.output(IN1, GPIO.LOW)
    GPIO.output(IN2, GPIO.HIGH)


def stop():
    GPIO.output(IN1, GPIO.LOW)
    GPIO.output(IN2, GPIO.LOW)


try:
    setup()

    # Test motor
    print("Forward ...")
    forward()
    time.sleep(2)

    print("Stop...")
    stop()
    time.sleep(1)

    print("Backward ...")
    backward()
    time.sleep(2)

    print("Stop...")
    stop()

except KeyboardInterrupt:
    print("Stopped")
finally:
    stop()
    GPIO.cleanup()

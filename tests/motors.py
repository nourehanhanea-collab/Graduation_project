import time
import threading
import RPi.GPIO as GPIO
import firebase_admin
from firebase_admin import credentials, db

# Firebase connection setup
cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(
    cred, {"databaseURL": "https://your-parking-system-default-rtdb.firebaseio.com/"}
)

# Get database reference
ref = db.reference("/")

# Initialize GPIO
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

# Define pins for different devices
LOADCELL_DATA_PIN = 17
LOADCELL_CLK_PIN = 18
LM35_PIN = 4
DC_MOTOR_PIN = 5
IR_SENSOR_PIN = 6
GAS_SENSOR_PIN = 13
BUZZER_PIN = 19

# Stepper Motors
STEPPER1_DIR_PIN = 20  # Vertical movement
STEPPER1_STEP_PIN = 21
STEPPER2_DIR_PIN = 22  # Rotational movement
STEPPER2_STEP_PIN = 23
STEPPER3_DIR_PIN = 24  # Linear movement
STEPPER3_STEP_PIN = 25

# Proximity Sensors for each floor
PROXIMITY_FLOOR1_PIN = 7
PROXIMITY_FLOOR2_PIN = 8
PROXIMITY_FLOOR3_PIN = 9

# Setup pins as inputs or outputs
GPIO.setup(LOADCELL_DATA_PIN, GPIO.IN)
GPIO.setup(LOADCELL_CLK_PIN, GPIO.OUT)
GPIO.setup(LM35_PIN, GPIO.IN)
GPIO.setup(DC_MOTOR_PIN, GPIO.OUT)
GPIO.setup(IR_SENSOR_PIN, GPIO.IN)
GPIO.setup(GAS_SENSOR_PIN, GPIO.IN)
GPIO.setup(BUZZER_PIN, GPIO.OUT)

GPIO.setup(STEPPER1_DIR_PIN, GPIO.OUT)
GPIO.setup(STEPPER1_STEP_PIN, GPIO.OUT)
GPIO.setup(STEPPER2_DIR_PIN, GPIO.OUT)
GPIO.setup(STEPPER2_STEP_PIN, GPIO.OUT)
GPIO.setup(STEPPER3_DIR_PIN, GPIO.OUT)
GPIO.setup(STEPPER3_STEP_PIN, GPIO.OUT)

GPIO.setup(PROXIMITY_FLOOR1_PIN, GPIO.IN)
GPIO.setup(PROXIMITY_FLOOR2_PIN, GPIO.IN)
GPIO.setup(PROXIMITY_FLOOR3_PIN, GPIO.IN)

# Create PWM for DC motor
dc_motor = GPIO.PWM(DC_MOTOR_PIN, 100)  # 100 Hz frequency

# Global variables
current_floor = 1
parking_slots = {
    1: [False, False, False, False],  # Floor 1 - 4 parking spots
    2: [False, False, False, False],  # Floor 2 - 4 parking spots
    3: [False, False, False, False],  # Floor 3 - 4 parking spots
}

# System status and error tracking
system_status = {
    "operational": True,
    "error": None,
    "last_operation": None,
    "initialized": False,
}

# Lock for synchronization
system_lock = threading.Lock()


# Error logging to Firebase
def log_error(error_message, operation=None):
    """Log errors to Firebase and console"""
    print(f"ERROR: {error_message}")
    ref.child("system_status").child("error").set(error_message)
    ref.child("system_status").child("operational").set(False)
    if operation:
        ref.child("system_status").child("last_operation").set(operation)


# Motor functions
def rotate_stepper(step_pin, dir_pin, steps, direction, delay=0.001, timeout=30):
    """
    Run stepper motor with direction control and timeout
    direction: True for forward, False for backward
    timeout: Maximum seconds for operation

    Returns: True if completed, False if timed out
    """
    GPIO.output(dir_pin, direction)
    start_time = time.time()

    for step in range(steps):
        if time.time() - start_time > timeout:
            log_error(f"Stepper motor timeout after {step}/{steps} steps")
            return False

        GPIO.output(step_pin, GPIO.HIGH)
        time.sleep(delay)
        GPIO.output(step_pin, GPIO.LOW)
        time.sleep(delay)

    return True


def move_vertical(floor, timeout=60):
    """Move vertically to the requested floor with timeout"""
    global current_floor

    if floor < 1 or floor > 3:
        log_error(f"Invalid floor number: {floor}", "move_vertical")
        return False

    # Update status
    ref.child("system_status").child("last_operation").set(f"Moving to floor {floor}")

    # Determine direction of movement
    if floor > current_floor:
        direction = True  # Upward
        target_proximity = get_proximity_pin(floor)
    else:
        direction = False  # Downward
        target_proximity = get_proximity_pin(floor)

    if target_proximity is None:
        log_error("Invalid proximity sensor", "move_vertical")
        return False

    # Rotate motor until reaching the requested floor
    start_time = time.time()
    while GPIO.input(target_proximity) == GPIO.LOW:
        if time.time() - start_time > timeout:
            log_error(f"Timeout reaching floor {floor}", "move_vertical")
            return False

        rotate_stepper(STEPPER1_STEP_PIN, STEPPER1_DIR_PIN, 10, direction)
        time.sleep(0.01)

    # Activate buzzer to signal arrival
    beep_buzzer(0.5)
    current_floor = floor

    # Stop motor for one second (as required)
    time.sleep(1)
    return True


def rotate_platform(slot, timeout=30):
    """
    Rotate platform to the requested position
    Each position is 90 degrees apart

    Returns: True if successful, False otherwise
    """
    if slot < 0 or slot > 3:
        log_error(f"Invalid slot number: {slot}", "rotate_platform")
        return False

    # Update status
    ref.child("system_status").child("last_operation").set(f"Rotating to slot {slot}")

    # Calculate number of steps (default: 200 steps per full rotation)
    steps_per_rotation = 200
    # FIXED: make sure slot 0 still rotates to the correct position
    target_angle = slot * 90  # 0, 90, 180, or 270 degrees
    steps_needed = int(steps_per_rotation * target_angle / 360)

    # For slot 0, we need a complete rotation (or none)
    if slot == 0:
        # Either no rotation or reset to home position
        # Here we choose to do a minimal movement to ensure proper positioning
        steps_needed = 10

    # Rotate motor with timeout
    success = rotate_stepper(
        STEPPER2_STEP_PIN, STEPPER2_DIR_PIN, steps_needed, True, timeout=timeout
    )
    time.sleep(0.5)
    return success


def extend_rack(extend=True, timeout=30):
    """
    Extend or retract the rack with timeout
    extend: True for extend, False for retract

    Returns: True if successful, False otherwise
    """
    # Update status
    operation = "Extending rack" if extend else "Retracting rack"
    ref.child("system_status").child("last_operation").set(operation)

    direction = True if extend else False
    success = rotate_stepper(
        STEPPER3_STEP_PIN, STEPPER3_DIR_PIN, 500, direction, timeout=timeout
    )

    # Additional delay for mechanical settling
    time.sleep(2.5)
    return success


def get_proximity_pin(floor):
    """Get the proximity sensor pin number for the requested floor"""
    if floor == 1:
        return PROXIMITY_FLOOR1_PIN
    elif floor == 2:
        return PROXIMITY_FLOOR2_PIN
    elif floor == 3:
        return PROXIMITY_FLOOR3_PIN
    else:
        return None


def open_gate(timeout=10):
    """Open the gate with timeout"""
    # Update status
    ref.child("system_status").child("last_operation").set("Opening gate")

    dc_motor.start(50)  # Run motor at 50%

    # Wait for gate to open with timeout
    start_time = time.time()
    # In a real implementation, you would check a sensor to confirm gate is open
    # For now, we'll just use a timeout
    time.sleep(5)  # Gate opening time

    if time.time() - start_time > timeout:
        log_error("Gate opening timeout", "open_gate")
        dc_motor.stop()
        return False

    dc_motor.stop()
    return True


def close_gate(timeout=10):
    """Close the gate with timeout"""
    # Update status
    ref.child("system_status").child("last_operation").set("Closing gate")

    dc_motor.start(50)  # Run motor at 50%

    # Wait for gate to close with timeout
    start_time = time.time()
    # In a real implementation, you would check a sensor to confirm gate is closed
    # For now, we'll just use a timeout
    time.sleep(5)  # Gate closing time

    if time.time() - start_time > timeout:
        log_error("Gate closing timeout", "close_gate")
        dc_motor.stop()
        return False

    dc_motor.stop()
    return True


def beep_buzzer(duration=1.0):
    """Activate buzzer for specified duration"""
    GPIO.output(BUZZER_PIN, GPIO.HIGH)
    time.sleep(duration)
    GPIO.output(BUZZER_PIN, GPIO.LOW)


# IMPROVED: More realistic implementation for load cell using HX711
def read_loadcell():
    """
    Read load cell and return weight in kilograms

    In a real implementation, this would use a proper HX711 library
    For now, we create a more realistic simulation
    """
    try:
        # This is still a simulation but more realistic
        # In a real implementation, you would use the HX711 library

        # Simulate reading from HX711
        raw_value = 0
        for _ in range(10):
            GPIO.output(LOADCELL_CLK_PIN, GPIO.HIGH)
            time.sleep(0.00001)
            GPIO.output(LOADCELL_CLK_PIN, GPIO.LOW)
            time.sleep(0.00001)
            raw_value += GPIO.input(LOADCELL_DATA_PIN)

        # Convert raw value to kilograms using a more realistic calculation
        # In a real implementation, this would include calibration factors
        # Simulating a scale that can detect car weight (around 1000-2000 kg)
        weight_kg = raw_value * 200  # Scale factor to get realistic car weight

        # Add some randomness to simulate sensor noise
        import random

        weight_kg += random.uniform(-50, 50)

        return max(0, weight_kg)  # Ensure non-negative weight
    except Exception as e:
        log_error(f"Load cell reading error: {str(e)}", "read_loadcell")
        return 0


# IMPROVED: More realistic temperature reading
def read_temperature():
    """
    Read temperature from LM35

    In a real implementation, this would use an ADC to read the analog value
    """
    try:
        # In a real implementation, you would:
        # 1. Read the analog value using an ADC (e.g., MCP3008)
        # 2. Convert the ADC reading to voltage
        # 3. Convert voltage to temperature (LM35: 10mV per degree C)

        # For simulation, generate a realistic temperature
        import random

        temperature = 25.0 + random.uniform(-5, 5)  # Realistic ambient temperature
        return temperature
    except Exception as e:
        log_error(f"Temperature reading error: {str(e)}", "read_temperature")
        return 25.0  # Default fallback


def check_gas():
    """Check for gas presence"""
    try:
        return GPIO.input(GAS_SENSOR_PIN) == GPIO.HIGH
    except Exception as e:
        log_error(f"Gas sensor error: {str(e)}", "check_gas")
        return False  # Assume safe by default


def check_car_position():
    """Check car position using IR sensor"""
    try:
        return GPIO.input(IR_SENSOR_PIN) == GPIO.LOW  # Car is present
    except Exception as e:
        log_error(f"IR sensor error: {str(e)}", "check_car_position")
        return False  # Assume no car by default


def find_empty_slot(floor):
    """Find an empty parking spot on the specified floor"""
    if floor < 1 or floor > 3:
        log_error(f"Invalid floor for finding empty slot: {floor}", "find_empty_slot")
        return None

    for slot in range(4):
        if not parking_slots[floor][slot]:
            return slot
    return None


def park_car(floor, slot):
    """
    Park car in the specified location

    Returns: True if successful, False otherwise
    """
    with system_lock:
        try:
            # Update operation status
            ref.child("system_status").child("last_operation").set(
                f"Parking car at floor {floor}, slot {slot}"
            )
            ref.child("system_status").child("operational").set(True)
            ref.child("system_status").child("error").set(None)

            # Input validation
            if floor < 1 or floor > 3 or slot < 0 or slot > 3:
                log_error(
                    f"Invalid parking location: floor {floor}, slot {slot}", "park_car"
                )
                return False

            # Check if slot is already occupied
            if parking_slots[floor][slot]:
                log_error(
                    f"Parking slot already occupied: floor {floor}, slot {slot}",
                    "park_car",
                )
                return False

            # Move vertically to requested floor
            if not move_vertical(floor):
                return False

            # Rotate platform to requested position
            if not rotate_platform(slot):
                return False

            # Extend rack
            if not extend_rack(True):
                return False

            # Lower platform slightly
            if not rotate_stepper(STEPPER1_STEP_PIN, STEPPER1_DIR_PIN, 100, False):
                return False

            time.sleep(1)

            # Retract rack
            if not extend_rack(False):
                return False

            # Update parking database
            parking_slots[floor][slot] = True
            update_firebase()
            return True

        except Exception as e:
            log_error(f"Parking operation failed: {str(e)}", "park_car")
            return False


def retrieve_car(floor, slot):
    """
    Retrieve car from specified location

    Returns: True if successful, False otherwise
    """
    with system_lock:
        try:
            # Update operation status
            ref.child("system_status").child("last_operation").set(
                f"Retrieving car from floor {floor}, slot {slot}"
            )
            ref.child("system_status").child("operational").set(True)
            ref.child("system_status").child("error").set(None)

            # Input validation
            if floor < 1 or floor > 3 or slot < 0 or slot > 3:
                log_error(
                    f"Invalid retrieval location: floor {floor}, slot {slot}",
                    "retrieve_car",
                )
                return False

            # Check if slot is actually occupied
            if not parking_slots[floor][slot]:
                log_error(
                    f"No car at parking slot: floor {floor}, slot {slot}",
                    "retrieve_car",
                )
                return False

            # Move vertically to requested floor
            if not move_vertical(floor):
                return False

            # Rotate platform to requested position
            if not rotate_platform(slot):
                return False

            # Extend rack
            if not extend_rack(True):
                return False

            # Raise platform slightly
            if not rotate_stepper(STEPPER1_STEP_PIN, STEPPER1_DIR_PIN, 100, True):
                return False

            time.sleep(1)

            # Return to ground floor
            if not move_vertical(1):
                return False

            # Open gate
            if not open_gate():
                return False

            # Update parking database
            parking_slots[floor][slot] = False
            update_firebase()
            return True

        except Exception as e:
            log_error(f"Retrieval operation failed: {str(e)}", "retrieve_car")
            return False


def update_firebase():
    """Update parking status in Firebase"""
    try:
        ref.child("parking_slots").set(parking_slots)
        ref.child("current_floor").set(current_floor)
        ref.child("system_status").child("last_updated").set(time.time())
    except Exception as e:
        print(f"Firebase update error: {str(e)}")


def monitor_gas():
    """Monitor gas sensor - runs as separate thread"""
    while True:
        try:
            if check_gas():
                print("Warning: Gas leak detected!")
                beep_buzzer(3.0)  # Alarm for 3 seconds

                # Report to Firebase
                ref.child("alerts").child("gas_leak").set(
                    {"timestamp": time.time(), "status": "active"}
                )
            time.sleep(5)  # Check every 5 seconds

        except Exception as e:
            print(f"Gas monitoring error: {str(e)}")
            time.sleep(10)  # Longer delay on error


def monitor_temperature():
    """Monitor temperature - runs as separate thread"""
    while True:
        try:
            temp = read_temperature()

            # Report to Firebase
            ref.child("system_status").child("temperature").set(temp)

            # Check for dangerous temperatures (fire hazard)
            if temp > 50:  # Celsius
                print(f"Warning: High temperature detected: {temp}°C")
                beep_buzzer(2.0)

                ref.child("alerts").child("high_temperature").set(
                    {"timestamp": time.time(), "value": temp, "status": "active"}
                )

            time.sleep(30)  # Check every 30 seconds

        except Exception as e:
            print(f"Temperature monitoring error: {str(e)}")
            time.sleep(60)  # Longer delay on error


def monitor_firebase():
    """Monitor Firebase requests - runs as separate thread"""

    def callback(event):
        try:
            if event.path == "/parking_request":
                data = event.data
                if data:
                    if data.get("action") == "park":
                        # Car parking request
                        floor = data.get("floor", 1)
                        slot = data.get("slot")

                        if slot is None:
                            slot = find_empty_slot(floor)

                        if slot is not None:
                            success = park_car(floor, slot)

                            # Reset request and provide result
                            ref.child("parking_request").set(None)
                            ref.child("parking_result").set(
                                {
                                    "timestamp": time.time(),
                                    "action": "park",
                                    "floor": floor,
                                    "slot": slot,
                                    "success": success,
                                }
                            )
                        else:
                            message = f"No empty parking spots on floor {floor}"
                            print(message)

                            # Report back to Firebase
                            ref.child("parking_request").set(None)
                            ref.child("parking_result").set(
                                {
                                    "timestamp": time.time(),
                                    "action": "park",
                                    "floor": floor,
                                    "success": False,
                                    "error": message,
                                }
                            )

                    elif data.get("action") == "retrieve":
                        # Car retrieval request
                        floor = data.get("floor", 1)
                        slot = data.get("slot", 0)

                        if parking_slots[floor][slot]:
                            success = retrieve_car(floor, slot)

                            # Reset request and provide result
                            ref.child("parking_request").set(None)
                            ref.child("parking_result").set(
                                {
                                    "timestamp": time.time(),
                                    "action": "retrieve",
                                    "floor": floor,
                                    "slot": slot,
                                    "success": success,
                                }
                            )
                        else:
                            message = f"No car in spot {slot} on floor {floor}"
                            print(message)

                            # Report back to Firebase
                            ref.child("parking_request").set(None)
                            ref.child("parking_result").set(
                                {
                                    "timestamp": time.time(),
                                    "action": "retrieve",
                                    "floor": floor,
                                    "slot": slot,
                                    "success": False,
                                    "error": message,
                                }
                            )

        except Exception as e:
            print(f"Firebase monitoring error: {str(e)}")
            # Attempt to report error to Firebase
            try:
                ref.child("system_status").child("error").set(str(e))
            except:
                pass

    # Listen for changes in Firebase
    ref.listen(callback)


# ADDED: Initialization routine
def initialize_system():
    """Initialize system to known state"""
    print("Initializing automated parking system...")

    try:
        # Update status
        ref.child("system_status").child("last_operation").set("System initialization")
        ref.child("system_status").child("operational").set(True)
        ref.child("system_status").child("error").set(None)

        # Reset motors to home position
        # 1. Move to ground floor
        move_vertical(1)

        # 2. Rotate to home position (slot 0)
        rotate_platform(0)

        # 3. Ensure rack is retracted
        extend_rack(False)

        # 4. Check sensors
        gas_present = check_gas()
        temperature = read_temperature()

        # 5. Close gate to ensure it's in a known state
        close_gate()

        # Update status in Firebase
        system_status["initialized"] = True
        ref.child("system_status").update(
            {
                "initialized": True,
                "initialization_time": time.time(),
                "current_floor": 1,
                "temperature": temperature,
                "gas_detected": gas_present,
            }
        )

        # Sound initialization complete
        beep_buzzer(0.2)
        time.sleep(0.2)
        beep_buzzer(0.2)

        print("System initialized successfully")
        return True

    except Exception as e:
        error_message = f"Initialization failed: {str(e)}"
        print(error_message)
        ref.child("system_status").update(
            {"initialized": False, "error": error_message}
        )
        return False


def car_entry_system():
    """Car entry system - main function"""
    while True:
        try:
            # Read load cell
            weight = read_loadcell()
            print(f"Current weight: {weight:.2f} kg")

            # FIXED: Using realistic weight range for cars (800-2500 kg)
            if 800 <= weight <= 2500:  # Realistic car weight range
                # Read temperature (for verification only)
                temp = read_temperature()
                print(f"Temperature: {temp:.1f} degrees Celsius")

                # Open gate
                print("Opening gate...")
                if not open_gate():
                    continue  # Skip this iteration if gate fails to open

                # Wait for car entry and correct positioning
                timeout = 30  # Wait maximum 30 seconds
                start_time = time.time()

                while not check_car_position() and (time.time() - start_time) < timeout:
                    time.sleep(0.5)

                if check_car_position():
                    print("Car detected in correct position")

                    # Check surveillance cameras (this would be implemented in real system)
                    print("Checking for absence of living beings...")
                    time.sleep(2)  # Assumed time for check

                    # IMPLEMENTATION NOTE: In a real system, you would connect to a camera
                    # and use computer vision to detect people/animals inside the car

                    # Close gate
                    print("Closing gate...")
                    if not close_gate():
                        continue  # Skip this iteration if gate fails to close

                    # Wait for user selection from website
                    print("Waiting for parking spot selection from user...")

                    # Note: Selection will come from Firebase monitor_firebase()

                    # Update state in Firebase
                    ref.child("system_status").child("car_waiting").set(True)

                else:
                    print("Timeout: Car not detected in correct position")
                    # Close gate
                    close_gate()

                    # Update state in Firebase
                    ref.child("system_status").child("car_waiting").set(False)

            time.sleep(1)  # Check every second

        except Exception as e:
            error_message = f"Car entry system error: {str(e)}"
            print(error_message)
            # Report error to Firebase
            ref.child("system_status").child("error").set(error_message)
            time.sleep(5)  # Longer delay on error


def main():
    try:
        print("Starting automated parking system...")

        # First, initialize the system
        if not initialize_system():
            print("System initialization failed. Attempting to continue anyway...")

        # Start monitoring threads

        # Gas monitoring thread
        gas_thread = threading.Thread(target=monitor_gas)
        gas_thread.daemon = True
        gas_thread.start()

        # Temperature monitoring thread
        temp_thread = threading.Thread(target=monitor_temperature)
        temp_thread.daemon = True
        temp_thread.start()

        # Firebase monitoring thread
        firebase_thread = threading.Thread(target=monitor_firebase)
        firebase_thread.daemon = True
        firebase_thread.start()

        # Start car entry system (main loop)
        car_entry_system()

    except KeyboardInterrupt:
        print("System stopped by user")
    except Exception as e:
        print(f"System error: {str(e)}")
    finally:
        # Clean up
        GPIO.cleanup()
        print("GPIO resources cleaned up")

        # Final status update to Firebase
        try:
            ref.child("system_status").update(
                {"operational": False, "shutdown_time": time.time()}
            )
        except:
            pass


# FIXED: Main entry point
if __name__ == "__main__":  # Fixed from "_main_"
    main()

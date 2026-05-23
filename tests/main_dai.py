import time
import cv2 as cv
import depthai as dai
from pathlib import Path
from ultralytics import YOLO

# Load a model
model = YOLO("yolo11n.pt")
WAIT_TIME = 50  # seconds


def create_pipeline():
    """Create DepthAI pipeline for OAK-1 camera"""
    # Create pipeline
    pipeline = dai.Pipeline()

    # Define source and output
    camRgb = pipeline.create(dai.node.ColorCamera)
    xout = pipeline.create(dai.node.XLinkOut)

    xout.setStreamName("rgb")

    # Properties
    camRgb.setPreviewSize(640, 480)
    camRgb.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
    camRgb.setInterleaved(False)
    camRgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
    camRgb.setFps(30)

    # Linking
    camRgb.preview.link(xout.input)

    return pipeline


def main():
    # Camera directory
    cam_dir = Path(__file__).parent / "camera"
    cam_dir.mkdir(exist_ok=True)
    cam_dir = str(cam_dir)

    # Create pipeline
    pipeline = create_pipeline()

    # Connect to device and start pipeline
    with dai.Device(pipeline) as device:
        print(f"Connected to OAK-1 camera: {device.getDeviceName()}")

        # Get output queue
        q = device.getOutputQueue(name="rgb", maxSize=4, blocking=False)

        i = 0
        last_person_time = time.time()  # Track last detection time
        prev_time = time.time()  # For FPS calculation
        fps = 0
        while True:
            # Get the latest frame
            inRgb = q.get()  # blocking call, will wait until a new data has arrived

            if inRgb is None:
                print("Failed to capture image")
                break

            # Convert to opencv format
            frame = inRgb.getCvFrame()

            if frame is None:
                continue

            # Flip the frame horizontally (mirror effect)
            frame = cv.flip(frame, 1)

            # FPS calculation
            current_time = time.time()
            fps = 1.0 / (current_time - prev_time)
            prev_time = current_time

            # Draw FPS on frame
            cv.putText(
                frame,
                f"FPS: {fps:.2f}",
                (10, 30),
                cv.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 255, 0),
                2,
            )

            # Display original frame
            cv.imshow("Camera", frame)
            i += 1

            # Run YOLO detection
            results = model(frame, conf=0.5, classes=[0], verbose=False)
            result = results[0]
            img_result = result.plot()

            # Display YOLO results
            cv.imshow("YOLO", img_result)

            boxes = result.boxes.data
            if boxes.shape[0] > 0:
                last_person_time = time.time()  # Reset timer if person detected

            if time.time() - last_person_time > WAIT_TIME:
                print(f"No persons detected for {WAIT_TIME} seconds, exiting...")
                break

            # Save images every 30 frames
            if i % 30 == 0:
                cv.imwrite(f"{cam_dir}/image.jpg", frame)
                cv.imwrite(f"{cam_dir}/yolo.jpg", img_result)

            # Wait for 1 ms and check if 'q' is pressed
            if cv.waitKey(1) & 0xFF == ord("q"):
                break

    # Cleanup
    cv.destroyAllWindows()
    print("Camera released and windows closed")


if __name__ == "__main__":
    main()

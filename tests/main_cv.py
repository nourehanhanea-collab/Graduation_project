import time
import cv2 as cv
from pathlib import Path
from ultralytics import YOLO

# Load a model
model = YOLO("yolo11n.pt")

WAIT_TIME = 50  # seconds

# Try different pipeline configurations
gst_pipelines = [
    # Simple pipeline
    "libcamerasrc ! videoconvert ! appsink",
    # With specific caps
    "libcamerasrc ! video/x-raw,width=640,height=480,framerate=30/1 ! videoconvert ! appsink",
    # With BGR format
    "libcamerasrc ! video/x-raw,width=640,height=480,framerate=30/1,format=BGR ! appsink drop=1 max-buffers=1",
    # With buffering options
    "libcamerasrc ! video/x-raw,width=640,height=480,framerate=30/1 ! videoconvert ! appsink drop=true max-buffers=1",
]

# # Test that libcamerasrc is now available
# gst-inspect-1.0 libcamerasrc
# # Test the basic pipeline
# gst-launch-1.0 libcamerasrc ! videoconvert ! autovideosink

# # Install and setup v4l2loopback
# sudo apt install v4l2loopback-dkms
# sudo modprobe v4l2loopback video_nr=10 card_label="VirtualCam" exclusive_caps=1
# In another terminal, stream camera to virtual device
# libcamera-vid -t 0 --inline --width 640 --height 480 --framerate 30 --output /dev/video10


# sudo apt install gstreamer1.0-libcamera gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good
# gst-launch-1.0 libcamerasrc ! videoconvert ! autovideosink
# python main_cv.py
def test_camera_sources():
    """Test different camera sources to find what works"""

    print("Testing GStreamer pipelines...")
    for i, pipeline in enumerate(gst_pipelines):
        print(f"\nTrying pipeline {i + 1}: {pipeline}")
        cam = cv.VideoCapture(pipeline, cv.CAP_GSTREAMER)
        if cam.isOpened():
            ret, frame = cam.read()
            if ret and frame is not None:
                print(f"✓ Pipeline {i + 1} works! Frame shape: {frame.shape}")
                cam.release()
                return pipeline
            else:
                print(f"✗ Pipeline {i + 1} opened but can't read frames")
        else:
            print(f"✗ Pipeline {i + 1} failed to open")
        cam.release()

    print("\nTesting V4L2 devices...")
    for device_id in [0, 10]:  # 0 is default, 10 is your v4l2loopback
        print(f"Trying device /dev/video{device_id}")
        cam = cv.VideoCapture(device_id)
        if cam.isOpened():
            ret, frame = cam.read()
            if ret and frame is not None:
                print(f"✓ Device {device_id} works! Frame shape: {frame.shape}")
                cam.release()
                return device_id
            else:
                print(f"✗ Device {device_id} opened but can't read frames")
        else:
            print(f"✗ Device {device_id} failed to open")
        cam.release()

    return None


def main():
    # Check OpenCV GStreamer support
    build_info = cv.getBuildInformation()
    if "GStreamer" in build_info:
        print("✓ OpenCV has GStreamer support")
    else:
        print("✗ OpenCV doesn't have GStreamer support")
        print("You may need to install opencv-python with GStreamer support")

    # Find working camera source
    camera_source = test_camera_sources()

    if camera_source is None:
        print("\n❌ No working camera source found!")
        print("\nTry these steps:")
        print(
            "1. Check if libcamerasrc works: gst-launch-1.0 libcamerasrc ! videoconvert ! autovideosink"
        )
        print("2. Set up v4l2loopback:")
        print(
            "   sudo modprobe v4l2loopback video_nr=10 card_label='VirtualCam' exclusive_caps=1"
        )
        print(
            "   libcamera-vid -t 0 --inline --width 640 --height 480 --framerate 30 --output /dev/video10"
        )
        return

    print(f"\n✓ Using camera source: {camera_source}")

    # Camera directory
    cam_dir = Path(__file__).parent / "camera"
    cam_dir.mkdir(exist_ok=True)
    cam_dir = str(cam_dir)

    # Open the camera with working source
    if isinstance(camera_source, str):
        cam = cv.VideoCapture(camera_source, cv.CAP_GSTREAMER)
    else:
        cam = cv.VideoCapture(camera_source)

    if not cam.isOpened():
        print("❌ Camera not found")
        exit(0)

    print("✓ Camera opened successfully!")
    print("Press 'q' to quit")

    i = 0
    last_person_time = time.time()  # Track last detection time
    prev_time = time.time()  # For FPS calculation
    fps = 0

    while True:
        ret, frame = cam.read()
        if not ret:
            print("Failed to capture image")
            break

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

        cv.imshow("Camera", frame)
        i += 1

        # YOLO detection
        results = model(frame, conf=0.5, classes=[0], verbose=False)
        result = results[0]
        img_result = result.plot()

        boxes = result.boxes.data
        if boxes.shape[0] > 0:
            last_person_time = time.time()  # Reset timer if person detected

        if time.time() - last_person_time > WAIT_TIME:
            print(f"No persons detected for {WAIT_TIME} seconds, exiting...")
            break

        cv.imshow("YOLO", img_result)

        if i % 30 == 0:
            cv.imwrite(f"{cam_dir}/image.jpg", frame)
            cv.imwrite(f"{cam_dir}/yolo.jpg", img_result)

        # Wait for 1 ms and check if 'q' is pressed
        if cv.waitKey(1) & 0xFF == ord("q"):
            break

    cv.destroyAllWindows()
    cam.release()
    print("Camera released and windows closed")


if __name__ == "__main__":
    main()

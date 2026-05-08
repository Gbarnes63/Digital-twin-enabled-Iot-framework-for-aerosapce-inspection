import cv2

# Initialize the webcam (0 is usually the default camera)
cam = cv2.VideoCapture(0)

# Read a frame from the webcam
ret, frame = cam.read()

if ret:
    # Save the captured image
    cv2.imwrite('webcam_capture.jpg', frame)
    print("Picture taken successfully! Saved as 'webcam_capture.jpg'")
else:
    print("Failed to capture image from webcam.")

# Release the camera
cam.release()   
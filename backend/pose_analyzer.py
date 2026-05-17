import mediapipe as mp
import numpy as np
import cv2
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from mediapipe import Image, ImageFormat
import urllib.request
import os

# Download the pose model file if not present
MODEL_PATH = "pose_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"

if not os.path.exists(MODEL_PATH):
    print("Downloading pose model... please wait...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    print("Model downloaded!")

# Set up the pose landmarker
base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
options = vision.PoseLandmarkerOptions(
    base_options=base_options,
    output_segmentation_masks=False
)
detector = vision.PoseLandmarker.create_from_options(options)


def calculate_angle(a, b, c):
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - \
              np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180:
        angle = 360 - angle
    return round(angle, 1)


def get_lm(landmarks, index):
    lm = landmarks[index]
    return [lm.x, lm.y]


# Landmark indexes
LEFT_HIP = 23
LEFT_KNEE = 25
LEFT_ANKLE = 27
LEFT_SHOULDER = 11
LEFT_ELBOW = 13
LEFT_WRIST = 15


def analyze_squat(landmarks):
    hip   = get_lm(landmarks, LEFT_HIP)
    knee  = get_lm(landmarks, LEFT_KNEE)
    ankle = get_lm(landmarks, LEFT_ANKLE)
    angle = calculate_angle(hip, knee, ankle)
    if 80 <= angle <= 100:
        accuracy, status = 100, "correct"
    elif 60 <= angle < 80 or 100 < angle <= 120:
        accuracy, status = round(70 + (10 - abs(angle - 90)) * 2, 1), "incorrect"
    else:
        accuracy, status = max(0, round(50 - abs(angle - 90) * 0.5, 1)), "incorrect"
    return {"angle": angle, "accuracy": accuracy, "status": status, "joint": "knee"}


def analyze_bicep_curl(landmarks):
    shoulder = get_lm(landmarks, LEFT_SHOULDER)
    elbow    = get_lm(landmarks, LEFT_ELBOW)
    wrist    = get_lm(landmarks, LEFT_WRIST)
    angle = calculate_angle(shoulder, elbow, wrist)
    if angle < 50 or angle > 150:
        accuracy, status = 100, "correct"
    elif 50 <= angle <= 100:
        accuracy, status = round(100 - (angle - 50) * 1.2, 1), "incorrect"
    else:
        accuracy, status = round(100 - (170 - angle) * 1.5, 1), "incorrect"
    return {"angle": angle, "accuracy": max(0, accuracy), "status": status, "joint": "elbow"}


def analyze_shoulder_press(landmarks):
    shoulder = get_lm(landmarks, LEFT_SHOULDER)
    elbow    = get_lm(landmarks, LEFT_ELBOW)
    wrist    = get_lm(landmarks, LEFT_WRIST)
    angle = calculate_angle(shoulder, elbow, wrist)
    if angle > 160:
        accuracy, status = 100, "correct"
    elif 130 <= angle <= 160:
        accuracy, status = round(60 + (angle - 130) * 1.3, 1), "incorrect"
    else:
        accuracy, status = round(max(0, 40 + angle * 0.3), 1), "incorrect"
    return {"angle": angle, "accuracy": accuracy, "status": status, "joint": "elbow"}


EXERCISE_MAP = {
    "squat":          analyze_squat,
    "bicep_curl":     analyze_bicep_curl,
    "shoulder_press": analyze_shoulder_press,
}

EXERCISE_NAMES = {
    "squat":          "Squat",
    "bicep_curl":     "Bicep Curl",
    "shoulder_press": "Shoulder Press",
}


def analyze_pose(frame, exercise="squat"):
    # Convert frame to MediaPipe Image
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = Image(image_format=ImageFormat.SRGB, data=rgb)

    detection_result = detector.detect(mp_image)

    if not detection_result.pose_landmarks or len(detection_result.pose_landmarks) == 0:
        return {
            "exercise": EXERCISE_NAMES.get(exercise, exercise),
            "accuracy": 0,
            "angle": 0,
            "status": "no_person_detected",
            "joint": "-",
            "message": "Stand in front of the camera"
        }

    landmarks = detection_result.pose_landmarks[0]
    analyzer = EXERCISE_MAP.get(exercise, analyze_squat)
    result = analyzer(landmarks)
    result["exercise"] = EXERCISE_NAMES.get(exercise, exercise)
    result["message"] = "Great form!" if result["status"] == "correct" else "Adjust your posture"
    return result
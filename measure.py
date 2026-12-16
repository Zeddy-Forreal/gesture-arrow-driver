"""Turns MediaPipe landmarks into a few simple numbers."""
import math
from collections import namedtuple

import cv2
import numpy as np

# What we measure on the face each frame
#   ear   = how open the eyes are (small = closed)
#   mar   = how open the mouth is (big = wide open)
#   yaw   = head TURN in degrees (+ = face turned to the right, - = to the left)
#   pitch = head TILT UP in degrees (+ = face looking up, - = looking down)
#   gaze  = where the eyes look (0.5 is about the middle, bigger = looking right)
FaceInfo = namedtuple("FaceInfo", "ear mar yaw pitch gaze")

# What we measure on the hand each frame
#   is_open = True when the hand is open
#   tilt    = how much the hand leans, in degrees (0 = fingers straight up, + = fingers lean right)
HandInfo = namedtuple("HandInfo", "is_open tilt")

RIGHT_EYE = [33, 160, 158, 133, 153, 144]
LEFT_EYE = [362, 385, 387, 263, 373, 380]
MOUTH = [13, 14, 78, 308]

# points we draw on the small camera picture
FACE_DOTS = RIGHT_EYE + LEFT_EYE + MOUTH + [1, 152, 61, 291, 468, 473]

# A simple 3D face (units do not matter). x = right, y = down, z = away from the camera.
# Order: nose tip, chin, eye corner (image left), eye corner (image right),
#        mouth corner (image left), mouth corner (image right)
FACE_3D = np.array([
    (0.0, 0.0, 0.0),
    (0.0, 330.0, 65.0),
    (-225.0, -170.0, 135.0),
    (225.0, -170.0, 135.0),
    (-150.0, 150.0, 125.0),
    (150.0, 150.0, 125.0),
], dtype=np.float64)


class HeadPose:
    """Finds how much the head is TURNED (yaw) and TILTED UP (pitch), in degrees.
    It fits a 3D face to the face points on the picture, so moving the head sideways,
    tilting it to the shoulder, or leaning closer does not count as a turn."""

    def __init__(self, smooth=0.5):
        self.smooth = smooth
        self.reset()

    def reset(self):
        self.rvec = None
        self.tvec = None
        self.yaw = 0.0
        self.pitch = 0.0
        self.has_value = False

    def update(self, lm, w, h):
        # left/right pairs are chosen by where they are on the picture (it is mirrored)
        eye_l, eye_r = (33, 263) if lm[33].x < lm[263].x else (263, 33)
        mouth_l, mouth_r = (61, 291) if lm[61].x < lm[291].x else (291, 61)
        ids = (1, 152, eye_l, eye_r, mouth_l, mouth_r)
        points = np.array([(lm[i].x * w, lm[i].y * h) for i in ids], dtype=np.float64)
        camera = np.array([[w, 0, w / 2], [0, w, h / 2], [0, 0, 1]], dtype=np.float64)

        if self.rvec is None:
            ok, rvec, tvec = cv2.solvePnP(FACE_3D, points, camera, None, flags=cv2.SOLVEPNP_ITERATIVE)
        else:
            ok, rvec, tvec = cv2.solvePnP(FACE_3D, points, camera, None,
                                          self.rvec.copy(), self.tvec.copy(), True,
                                          cv2.SOLVEPNP_ITERATIVE)
        if not ok or tvec[2][0] <= 0:      # bad fit: forget it and keep the old numbers
            self.rvec = None
            return self.yaw, self.pitch
        self.rvec, self.tvec = rvec, tvec

        rot, _ = cv2.Rodrigues(rvec)
        yaw = math.degrees(math.atan2(-rot[0, 2], rot[2, 2]))
        pitch = math.degrees(math.atan2(rot[1, 2], rot[2, 2]))

        if self.has_value:
            yaw = self.yaw + (yaw - self.yaw) * self.smooth
            pitch = self.pitch + (pitch - self.pitch) * self.smooth
        self.yaw, self.pitch, self.has_value = yaw, pitch, True
        return yaw, pitch


def _eye_ratio(lm, idx, w, h):
    p = [(lm[i].x * w, lm[i].y * h) for i in idx]
    up_down = math.dist(p[1], p[5]) + math.dist(p[2], p[4])
    left_right = math.dist(p[0], p[3])
    return up_down / (2 * left_right)


def _iris_ratio(lm, iris, corner_a, corner_b):
    left = min(lm[corner_a].x, lm[corner_b].x)
    right = max(lm[corner_a].x, lm[corner_b].x)
    return (lm[iris].x - left) / (right - left)


def measure_face(lm, w, h, head):
    ear = (_eye_ratio(lm, RIGHT_EYE, w, h) + _eye_ratio(lm, LEFT_EYE, w, h)) / 2

    mouth_h = math.dist((lm[13].x * w, lm[13].y * h), (lm[14].x * w, lm[14].y * h))
    mouth_w = math.dist((lm[78].x * w, lm[78].y * h), (lm[308].x * w, lm[308].y * h))
    mar = mouth_h / mouth_w

    yaw, pitch = head.update(lm, w, h)

    gaze = (_iris_ratio(lm, 468, 33, 133) + _iris_ratio(lm, 473, 362, 263)) / 2

    return FaceInfo(ear, mar, yaw, pitch, gaze)


def measure_hand(lm, w, h):
    def dist(a, b):
        return math.hypot((lm[a].x - lm[b].x) * w, (lm[a].y - lm[b].y) * h)

    # a finger is stretched when its tip is clearly farther from the wrist than its middle joint
    stretched = 0
    for tip, joint in ((8, 6), (12, 10), (16, 14), (20, 18)):
        if dist(0, tip) > dist(0, joint) * 1.1:
            stretched += 1

    # which way the hand leans: line from the wrist to the middle of the 4 finger bases
    base_x = sum(lm[i].x for i in (5, 9, 13, 17)) / 4
    base_y = sum(lm[i].y for i in (5, 9, 13, 17)) / 4
    dx = (base_x - lm[0].x) * w
    dy = (base_y - lm[0].y) * h
    tilt = math.degrees(math.atan2(dx, -dy))      # 0 = fingers up, + = leaning right

    return HandInfo(stretched >= 3, tilt)

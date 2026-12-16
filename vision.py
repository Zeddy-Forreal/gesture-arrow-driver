"""Finds road signs (3 arrows + STOP) and traffic lights (red / yellow / green) in a camera picture.
Only OpenCV and numpy are used, so there is nothing new to install."""
import math
from collections import namedtuple

import cv2
import numpy as np

import config

# sign  = "LEFT", "FORWARD", "RIGHT", "STOP" or None
# light = "RED", "YELLOW", "GREEN" or None
# boxes = what was found, to draw on the picture: list of (text, (x, y, w, h))
Scene = namedtuple("Scene", "sign light boxes")

CANVAS = 64          # size of the small pictures used to compare shapes


# ---------------------------------------------------------------- arrow shapes
def _normalized_mask(points):
    """Draws a shape on a small canvas, always the same size and in the middle."""
    (cx, cy), radius = cv2.minEnclosingCircle(points.astype(np.float32))
    scale = (CANVAS / 2 - 3) / max(radius, 1e-6)
    shifted = ((points - (cx, cy)) * scale + CANVAS / 2).astype(np.int32)
    mask = np.zeros((CANVAS, CANVAS), np.uint8)
    cv2.fillPoly(mask, [shifted], 1)
    return mask.astype(bool)


def _arrow_polygon(shaft, head_half_width, head_length):
    """An arrow pointing right, length 1. Numbers: how thick the shaft is, how wide and long the head is."""
    base = 1.0 - head_length
    return np.array([(0, shaft), (base, shaft), (base, head_half_width), (1.0, 0),
                     (base, -head_half_width), (base, -shaft), (0, -shaft)], float)


def _make_templates():
    """Arrow pictures in a few thicknesses, turned every 5 degrees. angle 0 = right, 90 = up, 180 = left."""
    shapes = [(0.12, 0.30, 0.45), (0.18, 0.32, 0.40), (0.08, 0.25, 0.35), (0.22, 0.38, 0.50), (0.15, 0.40, 0.50)]
    masks, angles = [], []
    for shaft, head_w, head_len in shapes:
        poly = _arrow_polygon(shaft, head_w, head_len)
        for angle in range(0, 360, 5):
            a = math.radians(angle)
            x = poly[:, 0] * math.cos(a) - poly[:, 1] * math.sin(a)
            y = poly[:, 0] * math.sin(a) + poly[:, 1] * math.cos(a)
            masks.append(_normalized_mask(np.column_stack((x, -y))))   # picture y goes down
            angles.append(angle)
    return np.array(masks), np.array(angles)


TEMPLATES, TEMPLATE_ANGLES = _make_templates()
TEMPLATE_SIZES = TEMPLATES.sum(axis=(1, 2))


def arrow_heading(contour):
    """Looks at a shape and gives back three numbers:
    how much it looks like an arrow (0 to 1), which way it points (degrees, 0 = right, 90 = up),
    and how mirror-symmetric it is along that direction (0 to 1, a real arrow is symmetric)."""
    mask = _normalized_mask(contour.reshape(-1, 2).astype(np.float32))
    both = (TEMPLATES & mask).sum(axis=(1, 2))
    either = TEMPLATE_SIZES + mask.sum() - both
    score = both / np.maximum(either, 1)
    best = int(score.argmax())
    heading = int(TEMPLATE_ANGLES[best])

    # mirror the shape across a line through its centre of mass, along the arrow direction.
    # A few nearby angles are tried, because the sign is never held perfectly flat.
    pts = contour.reshape(-1, 2).astype(np.float32)
    m = cv2.moments(pts)
    centre = np.array([m["m10"], m["m01"]]) / max(m["m00"], 1e-6)
    radius = max(float(np.linalg.norm(pts - centre, axis=1).max()), 1e-6)
    pts = (pts - centre) * ((CANVAS / 2 - 3) / radius)
    symmetry = 0.0
    for offset in (-8, -4, 0, 4, 8):
        a = math.radians(heading + offset)
        x = pts[:, 0] * math.cos(a) - pts[:, 1] * math.sin(a)
        y = pts[:, 0] * math.sin(a) + pts[:, 1] * math.cos(a)
        masks = []
        for side in (y, -y):
            canvas = np.zeros((CANVAS, CANVAS), np.uint8)
            cv2.fillPoly(canvas, [(np.column_stack((x, side)) + CANVAS / 2).astype(np.int32)], 1)
            masks.append(canvas)
        both = (masks[0] & masks[1]).sum()
        either = (masks[0] | masks[1]).sum()
        symmetry = max(symmetry, float(both / max(either, 1)))
    return float(score[best]), heading, symmetry


def heading_to_label(heading):
    for name, target in (("RIGHT", 0), ("FORWARD", 90), ("LEFT", 180)):
        if abs((heading - target + 180) % 360 - 180) <= config.ARROW_ANGLE_TOLERANCE:
            return name
    return None          # pointing down or sideways-ish: not one of our signs


def _has_dark_surroundings(val, rect):
    """A real traffic light lamp sits in a dark box. Looks at the ring just around the blob."""
    x, y, w, h = rect
    cx, cy, r = x + w / 2, y + h / 2, (w + h) / 4
    x0, y0 = int(max(cx - 2 * r, 0)), int(max(cy - 2 * r, 0))
    x1, y1 = int(min(cx + 2 * r, val.shape[1])), int(min(cy + 2 * r, val.shape[0]))
    if x1 <= x0 or y1 <= y0:
        return False
    yy, xx = np.ogrid[y0:y1, x0:x1]
    dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
    ring = (dist2 >= (1.2 * r) ** 2) & (dist2 <= (1.5 * r) ** 2)
    if ring.sum() < 20:
        return False
    return float(np.median(val[y0:y1, x0:x1][ring])) < 100


# ---------------------------------------------------------------- the detector
def box_from_landmarks(lm, w, h, grow=0.15):
    """A box around the face, so the face is not mistaken for a sign or a light."""
    xs = [p.x * w for p in lm]
    ys = [p.y * h for p in lm]
    pad_x = (max(xs) - min(xs)) * grow
    pad_y = (max(ys) - min(ys)) * grow
    return (int(min(xs) - pad_x), int(min(ys) - pad_y), int(max(xs) + pad_x), int(max(ys) + pad_y))


def _blank_box(mask, box):
    if box is not None:
        x0, y0, x1, y1 = box
        mask[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = 0


def _inside(small, big):
    """True if the middle of box `small` is inside box `big` (both are x, y, w, h)."""
    cx, cy = small[0] + small[2] / 2, small[1] + small[3] / 2
    return big[0] <= cx <= big[0] + big[2] and big[1] <= cy <= big[1] + big[3]


class SignDetector:
    def detect(self, frame, ignore_box=None):
        """frame = normal (not mirrored) camera picture. ignore_box = (x0, y0, x1, y1) to skip (the face)."""
        h, w = frame.shape[:2]
        blur = cv2.GaussianBlur(frame, (5, 5), 0)
        boxes = []

        arrows = self._find_arrows(blur, h * w, ignore_box)
        stop, light = self._find_colors(blur, h * w, ignore_box)

        sign = None
        if stop is not None:
            sign = "STOP"
            boxes.append(("STOP", stop))
        elif arrows:
            area, label, rect = max(arrows)
            sign = label
            boxes.append((label, rect))

        light_name = None
        if light is not None and not (stop is not None and _inside(light[2], stop)):
            _, light_name, rect = light
            boxes.append((light_name, rect))

        return Scene(sign, light_name, boxes)

    # ---- arrows: a white arrow inside a blue sign
    def _find_arrows(self, blur, frame_area, ignore_box):
        hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
        blue = cv2.inRange(hsv, (100, config.BLUE_MIN_SATURATION, config.BLUE_MIN_BRIGHTNESS), (140, 255, 255))
        _blank_box(blue, ignore_box)
        contours, hier = cv2.findContours(blue, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        found = []
        if hier is None:
            return found
        for i, c in enumerate(contours):
            parent = hier[0][i][3]
            if parent == -1:                      # we want the holes inside blue blobs
                continue
            area = cv2.contourArea(c)
            sign_area = cv2.contourArea(contours[parent])
            if area < config.ARROW_MIN_AREA or not (0.08 <= area / max(sign_area, 1) <= 0.50):
                continue
            score, heading, symmetry = arrow_heading(c)
            if score < config.ARROW_MATCH or symmetry < config.ARROW_SYMMETRY:
                continue
            label = heading_to_label(heading)
            if label:
                found.append((area, label, cv2.boundingRect(c)))
        return found

    # ---- STOP sign and traffic lights: found by colour
    def _find_colors(self, blur, frame_area, ignore_box):
        hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
        sat, val = config.COLOR_MIN_SATURATION, config.COLOR_MIN_BRIGHTNESS
        masks = {
            "RED": cv2.inRange(hsv, (0, sat, val), (8, 255, 255)) | cv2.inRange(hsv, (172, sat, val), (179, 255, 255)),
            "YELLOW": cv2.inRange(hsv, (20, sat, val), (34, 255, 255)),
            "GREEN": cv2.inRange(hsv, (40, sat, val), (90, 255, 255)),
        }
        kernel = np.ones((3, 3), np.uint8)
        stop = None
        lights = []

        for name, mask in masks.items():
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            _blank_box(mask, ignore_box)
            contours, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
            if hier is None:
                continue
            hier = hier[0]
            for i, c in enumerate(contours):
                if hier[i][3] != -1:                  # this is a hole, not a blob
                    continue
                area = cv2.contourArea(c)
                if area < config.LIGHT_MIN_AREA or area > frame_area * 0.5:
                    continue
                perimeter = cv2.arcLength(c, True)
                (_, _), radius = cv2.minEnclosingCircle(c)
                circularity = 4 * math.pi * area / (perimeter * perimeter + 1e-6)
                fill = area / (math.pi * radius * radius + 1e-6)
                x, y, bw_, bh_ = cv2.boundingRect(c)
                if fill < 0.72 or circularity < 0.72 or not (0.7 <= bw_ / bh_ <= 1.4):
                    continue                          # not round / not a compact shape

                # white letters inside a red blob = STOP sign
                holes = sum(cv2.contourArea(contours[j]) for j in range(len(contours)) if hier[j][3] == i)
                if name == "RED" and area >= config.STOP_MIN_AREA and holes / area >= config.STOP_TEXT_FRACTION:
                    if stop is None or area > stop[2] * stop[3]:
                        stop = (x, y, bw_, bh_)
                elif area <= config.LIGHT_MAX_AREA:
                    rect = (x, y, bw_, bh_)
                    lights.append((_has_dark_surroundings(hsv[:, :, 2], rect), area, name, rect))

        # a lamp in a dark box wins over a plain coloured circle; then the biggest one wins
        light = None
        if lights:
            _, area, name, rect = max(lights)
            light = (area, name, rect)
        return stop, light

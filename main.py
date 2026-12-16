import os
import statistics
import sys
import time

import cv2
import mediapipe as mp
import pygame

import config
from alarm import Alarm
from controllers import make_controller
from game import Game
from safety import Safety
from vision import SignDetector, box_from_landmarks
from measure import FACE_DOTS, FaceInfo, HeadPose, measure_face, measure_hand

HERE = os.path.dirname(os.path.abspath(__file__))

HELP = {
    "face": "Head UP = start / stop    TURN head right (or left) and back to middle = turn 90 degrees",
    "hand": "OPEN hand = start    CLOSE hand = stop    TILT open hand right (or left) like waving, then back = turn",
    "eye": "Double blink = start    Eyes closed 2 s = stop    Look right (or left) = turn 90 degrees",
    "auto": "Arrow signs turn, STOP sign stops.  Red light = stop, green = go, yellow = half speed",
}


def pick_mode():
    names = {"1": "face", "2": "hand", "3": "eye", "4": "auto",
             "face": "face", "hand": "hand", "eye": "eye", "auto": "auto"}

    if len(sys.argv) > 1:
        mode = names.get(sys.argv[1].lower())
        if mode is None:
            print("Unknown mode. Use: python main.py face   (or hand, eye, auto)")
            sys.exit(1)
        return mode

    print("Pick a mode:")
    print("  1 = face")
    print("  2 = hand")
    print("  3 = eye")
    print("  4 = auto")
    while True:
        mode = names.get(input("Type 1, 2, 3 or 4 and press Enter: ").strip().lower())
        if mode:
            return mode
        print("Please type 1, 2, 3 or 4.")


def open_camera():
    if sys.platform.startswith("win"):
        cap = cv2.VideoCapture(config.CAMERA_INDEX, cv2.CAP_DSHOW)
    else:
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("Cannot open the camera. Close other programs that use it, or change CAMERA_INDEX in config.py.")
        sys.exit(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def average_face(samples):
    values = [statistics.median(getattr(s, name) for s in samples) for name in FaceInfo._fields]
    return FaceInfo(*values)


def draw_dots(frame, landmarks, indexes, color):
    h, w = frame.shape[:2]
    for i in indexes:
        cv2.circle(frame, (int(landmarks[i].x * w), int(landmarks[i].y * h)), 2, color, -1)


def main():
    mode = pick_mode()
    cap = open_camera()

    pygame.mixer.pre_init(44100, -16, 1)
    pygame.init()
    screen = pygame.display.set_mode((config.WINDOW_W, config.WINDOW_H))
    pygame.display.set_caption(f"Arrow game - {mode} mode")
    font = pygame.font.SysFont(None, 26)
    big_font = pygame.font.SysFont(None, 52)
    clock = pygame.time.Clock()

    alarm = Alarm(HERE)
    game = Game(config.WINDOW_W, config.WINDOW_H)

    face_mesh = mp.solutions.face_mesh.FaceMesh(
        max_num_faces=1, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5)
    head = HeadPose()
    detector = SignDetector() if mode == "auto" else None
    hands = None
    if mode == "hand":
        hands = mp.solutions.hands.Hands(
            max_num_hands=1, min_detection_confidence=0.6, min_tracking_confidence=0.5)

    safety = None          # created after calibration
    controller = None      # created after calibration
    samples = []
    calib_start = None

    running = True
    while running:
        clock.tick(30)
        dt = 1 / 30
        now = time.time()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_c:          # calibrate again
                    safety = None
                    controller = None
                    samples = []
                    calib_start = None
                    game.command("STOP")

        ok, frame = cap.read()
        if not ok:
            print("Lost the camera.")
            break
        if mode != "auto":
            frame = cv2.flip(frame, 1)           # mirror, so right is right (not in auto mode: signs must read normally)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        clean_frame = frame.copy() if detector is not None else None     # without our drawings

        # ---- find face (always) and hand (hand mode only) ----
        face = None
        lm_face = None
        result = face_mesh.process(rgb)
        if result.multi_face_landmarks:
            lm = result.multi_face_landmarks[0].landmark
            lm_face = lm
            face = measure_face(lm, w, h, head)
            draw_dots(frame, lm, FACE_DOTS, (0, 255, 255))
        else:
            head.reset()

        hand = None
        if hands is not None:
            hand_result = hands.process(rgb)
            if hand_result.multi_hand_landmarks:
                lm = hand_result.multi_hand_landmarks[0].landmark
                hand = measure_hand(lm, w, h)
                draw_dots(frame, lm, range(21), (0, 255, 0))

        # ---- auto mode: look for signs and lights (the face is skipped so it is not mistaken for one) ----
        scene = None
        if detector is not None:
            face_box = box_from_landmarks(lm_face, w, h) if lm_face is not None else None
            scene = detector.detect(clean_frame, face_box)
            for text, (bx, by, bw, bh) in scene.boxes:
                cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (0, 0, 255), 2)
                cv2.putText(frame, text, (bx, max(by - 6, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        # ---- calibration, then safety + control run together on every frame ----
        alerts = []
        status = ""
        if safety is None:
            if face is not None:
                if calib_start is None:
                    calib_start = now
                samples.append(face)
                left = config.CALIBRATION_SECONDS - (now - calib_start)
                status = f"Calibrating... look straight at the camera, eyes open, mouth closed  ({max(left, 0):.0f})"
                if left <= 0 and len(samples) >= 10:
                    base = average_face(samples)
                    safety = Safety(base)
                    controller = make_controller(mode, base)
            else:
                calib_start = None
                samples = []
                status = "Calibrating... I cannot see your face"
        else:
            alerts = safety.update(now, face)
            for command in controller.update(now, face, hand, scene):
                game.command(command)

        alarm.set(bool(alerts))
        game.update(dt)

        # ---- draw ----
        screen.fill((20, 22, 30))
        game.draw(screen)

        preview = pygame.image.frombuffer(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB).tobytes(), (w, h), "RGB")
        preview_w = 380 if mode == "auto" else 240          # bigger in auto mode, to see what it detects
        preview = pygame.transform.smoothscale(preview, (preview_w, int(preview_w * h / w)))
        screen.blit(preview, (config.WINDOW_W - preview_w - 10, 10))

        if alerts:
            if int(now * 3) % 2 == 0:
                pygame.draw.rect(screen, (200, 0, 0), (0, 0, config.WINDOW_W - preview_w - 20, 70))
            text = big_font.render(alerts[0], True, (255, 255, 255))
            screen.blit(text, (15, 15))

        lines = [
            f"Mode: {mode}   |   {'MOVING' if game.moving else 'stopped'}" + ("   (half speed)" if game.speed < 1 else ""),
            controller.info if controller else status,
        ]
        if safety:
            lines.append(f"Safety ON   eyes closed {safety.eyes_closed_for:.1f}s   mouth open {safety.mouth_open_for:.1f}s")
        lines.append(HELP[mode])
        lines.append("[C] calibrate again   [Esc] quit")
        y = config.WINDOW_H - 28 * len(lines) - 10
        for line in lines:
            screen.blit(font.render(line, True, (230, 230, 230)), (15, y))
            y += 28

        pygame.display.flip()

    alarm.set(False)
    cap.release()
    pygame.quit()


if __name__ == "__main__":
    main()

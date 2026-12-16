"""One controller per mode. Each one reads the face/hand numbers and gives back commands:
START, STOP, TOGGLE (start if stopped, stop if moving), LEFT, RIGHT."""
import config
from gestures import HoldGesture, SideGesture, Stable


class FaceController:
    """Head up = start/stop. Turn the head right/left (like looking that way) and back to neutral = turn."""

    def __init__(self, base):
        self.base = base
        self.side = SideGesture(config.FACE_TURN_ENTER, config.FACE_TURN_EXIT)
        self.up = HoldGesture(config.FACE_UP_ENTER, config.FACE_UP_EXIT, config.FACE_UP_HOLD)
        self.info = ""

    def update(self, now, face, hand, scene=None):
        if face is None:
            self.info = "no face"
            return []

        yaw = face.yaw - self.base.yaw          # degrees, + = head turned to the right
        up = face.pitch - self.base.pitch       # degrees, + = head tilted up
        self.info = f"head turn {yaw:+.0f} deg   head up {up:+.0f} deg"
        commands = []

        # head up (ignored while the head is turned to a side)
        up_value = up if abs(yaw) < config.FACE_TURN_ENTER else 0
        if self.up.update(up_value, now) == 1:
            commands.append("TOGGLE")

        # head turn (ignored while the head is up)
        if up < config.FACE_UP_ENTER * 0.6:
            turn = self.side.update(yaw, now)
            if turn:
                commands.append(turn)
        return commands


def _wrap(angle):
    """Keeps an angle between -180 and 180."""
    return (angle + 180) % 360 - 180


class HandController:
    """Closed hand = stopped. Open hand = start. Tilt the open hand right/left (like waving) and back = turn."""

    def __init__(self, base):
        self.is_open = False
        self.change_since = None
        self.last_seen = 0.0
        self.neutral = 0.0        # the hand angle that counts as "neutral"
        self.tilt = 0.0           # smoothed lean away from neutral, in degrees
        self.side = SideGesture(config.HAND_TILT_ENTER, config.HAND_TILT_EXIT)
        self.info = "show your hand (closed)"

    def update(self, now, face, hand, scene=None):
        if hand is None:
            self.info = "no hand seen"
            return []

        self.last_seen = now

        # open <-> closed (must last a little while so one bad frame does not count)
        if hand.is_open != self.is_open:
            if self.change_since is None:
                self.change_since = now
            elif now - self.change_since >= config.HAND_CHANGE_HOLD:
                self.is_open = hand.is_open
                self.change_since = None
                self.side = SideGesture(config.HAND_TILT_ENTER, config.HAND_TILT_EXIT)
                self.neutral = hand.tilt         # the way the hand leans now = neutral
                self.tilt = 0.0
                self.info = "hand " + ("OPEN" if self.is_open else "closed")
                return ["START"] if self.is_open else ["STOP"]
        else:
            self.change_since = None

        commands = []
        if self.is_open:
            lean = _wrap(hand.tilt - self.neutral)
            self.tilt += (lean - self.tilt) * config.HAND_SMOOTHING
            turn = self.side.update(self.tilt, now)
            if turn:
                commands.append(turn)
            if self.side.side == 0 and abs(self.tilt) < config.HAND_TILT_EXIT:
                self.neutral = _wrap(self.neutral + self.tilt * 0.03)   # neutral slowly follows if the hand drifts

        self.info = f"hand {'OPEN' if self.is_open else 'closed'}   tilt {self.tilt:+.0f} deg"
        return commands


class EyeController:
    """Double blink = start. Eyes closed 2 seconds = stop. Look right/left = turn."""

    def __init__(self, base):
        self.base = base
        self.closed_below = base.ear * config.EYE_CLOSED_RATIO
        self.closed_since = None
        self.stop_sent = False
        self.blink_times = []
        self.look = HoldGesture(config.GAZE_ENTER, config.GAZE_EXIT, config.GAZE_HOLD)
        self.info = ""

    def update(self, now, face, hand, scene=None):
        if face is None:
            self.info = "no face"
            return []

        commands = []
        closed = face.ear < self.closed_below

        if closed:
            if self.closed_since is None:
                self.closed_since = now
                self.stop_sent = False
            elif not self.stop_sent and now - self.closed_since >= config.EYE_STOP_SECONDS:
                self.stop_sent = True
                self.blink_times.clear()
                commands.append("STOP")
        elif self.closed_since is not None:
            # eyes just opened: was it a quick blink?
            length = now - self.closed_since
            self.closed_since = None
            if config.BLINK_MIN <= length <= config.BLINK_MAX:
                self.blink_times = [t for t in self.blink_times if now - t <= config.DOUBLE_BLINK_WINDOW]
                self.blink_times.append(now)
                if len(self.blink_times) >= 2:
                    self.blink_times.clear()
                    commands.append("START")

        # where the eyes look (only when the eyes are clearly open)
        gaze = face.gaze - self.base.gaze        # + = looking right
        if face.ear > self.closed_below * 1.15:
            direction = self.look.update(gaze, now)
            if direction == 1:
                commands.append("RIGHT")
            elif direction == -1:
                commands.append("LEFT")

        self.info = f"eye {face.ear:.2f} (closed below {self.closed_below:.2f})   gaze {gaze:+.2f}"
        return commands


class AutoController:
    """The arrow drives itself. It reads road signs and traffic lights from the camera.
    Arrow sign: LEFT / RIGHT turn 90 degrees, FORWARD keeps the direction.  STOP sign: stop.
    Red light: stop (and stay stopped while it is shown).  Green: go.  Yellow: half speed.
    Nothing seen: keep going the same way."""

    def __init__(self, base):
        self.started = False
        self.sign = Stable(config.AUTO_CONFIRM_FRAMES, config.AUTO_GONE_FRAMES)
        self.light = Stable(config.AUTO_CONFIRM_FRAMES, config.AUTO_GONE_FRAMES)
        self.last_sign = None
        self.last_light = None
        self.slow = False
        self.info = "driving"

    def update(self, now, face, hand, scene=None):
        commands = []
        if not self.started:                 # the arrow starts driving by itself
            self.started = True
            commands.append("START")
        if scene is None:
            return commands

        sign = self.sign.update(scene.sign)
        light = self.light.update(scene.light)

        # a sign counts once, when it first appears (it must go away before it can count again)
        if sign != self.last_sign:
            self.last_sign = sign
            if sign == "STOP":
                commands.append("STOP")
            elif sign in ("LEFT", "RIGHT", "FORWARD"):
                if sign != "FORWARD":
                    commands.append(sign)
                if config.ARROW_SIGNS_START_MOVING:
                    commands.append("START")

        # a light counts once, when it first appears
        if light != self.last_light:
            self.last_light = light
            if light == "RED":
                commands.append("STOP")
            elif light == "GREEN":
                commands.append("START")

        # yellow = slow down while it is shown
        slow_now = light == "YELLOW"
        if slow_now != self.slow:
            self.slow = slow_now
            commands.append("SLOW" if slow_now else "NORMAL")

        # a red light is a wall: nothing can start the arrow while it is shown
        if light == "RED":
            commands = [c for c in commands if c != "START"] + ["STOP"]

        self.info = (f"sees: sign {scene.sign or '-'}  light {scene.light or '-'}   "
                     f"confirmed: sign {sign or '-'}  light {light or '-'}")
        return commands


def make_controller(mode, base):
    return {"face": FaceController, "hand": HandController, "eye": EyeController, "auto": AutoController}[mode](base)

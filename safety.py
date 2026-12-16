import config


class Safety:
    """Watches the driver. Always on, in every mode."""

    def __init__(self, base):
        # base = the face numbers measured when you looked at the camera normally
        self.eye_closed_below = base.ear * config.EYE_CLOSED_RATIO
        self.eyes_closed_since = None
        self.mouth_open_since = None
        self.no_face_since = None
        self.eyes_closed_for = 0.0
        self.mouth_open_for = 0.0

    def update(self, now, face):
        """Returns a list of alert messages. Empty list = everything is fine."""
        alerts = []

        if face is None:
            if self.no_face_since is None:
                self.no_face_since = now
            if now - self.no_face_since > config.NO_FACE_LIMIT:
                alerts.append("NO FACE FOUND - is the driver there?")
            return alerts
        self.no_face_since = None

        # eyes
        if face.ear < self.eye_closed_below:
            if self.eyes_closed_since is None:
                self.eyes_closed_since = now
            self.eyes_closed_for = now - self.eyes_closed_since
        else:
            self.eyes_closed_since = None
            self.eyes_closed_for = 0.0
        if self.eyes_closed_for > config.EYES_CLOSED_LIMIT:
            alerts.append("EYES CLOSED - WAKE UP!")

        # mouth
        if face.mar > config.MOUTH_OPEN_RATIO:
            if self.mouth_open_since is None:
                self.mouth_open_since = now
            self.mouth_open_for = now - self.mouth_open_since
        else:
            self.mouth_open_since = None
            self.mouth_open_for = 0.0
        if self.mouth_open_for > config.MOUTH_OPEN_LIMIT:
            alerts.append("MOUTH TOO OPEN - DRIVER IS SLEEPY!")

        return alerts

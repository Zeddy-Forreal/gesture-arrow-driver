class SideGesture:
    """Goes out to one side, then comes back to neutral -> gives "LEFT" or "RIGHT".
    value > 0 means right, value < 0 means left."""

    def __init__(self, enter, exit_, min_time=0.1):
        self.enter = enter
        self.exit = exit_
        self.min_time = min_time
        self.side = 0          # 0 = neutral, 1 = out on the right, -1 = out on the left
        self.since = 0.0

    def update(self, value, now):
        if self.side == 0:
            if value > self.enter:
                self.side = 1
                self.since = now
            elif value < -self.enter:
                self.side = -1
                self.since = now
            return None

        if abs(value) < self.exit:           # back to neutral
            side = self.side
            self.side = 0
            if now - self.since >= self.min_time:
                return "RIGHT" if side == 1 else "LEFT"
        return None


class HoldGesture:
    """Value stays out on one side for `hold` seconds -> gives +1 or -1 (once).
    It must go back to neutral before it can fire again. Gives 0 the rest of the time."""

    def __init__(self, enter, exit_, hold):
        self.enter = enter
        self.exit = exit_
        self.hold = hold
        self.armed = True
        self.side = 0
        self.since = 0.0

    def update(self, value, now):
        if value > self.enter:
            side = 1
        elif value < -self.enter:
            side = -1
        else:
            side = 0

        if side == 0:
            self.side = 0
            if abs(value) < self.exit:
                self.armed = True
            return 0

        if side != self.side:
            self.side = side
            self.since = now
        if self.armed and now - self.since >= self.hold:
            self.armed = False
            return side
        return 0


class Stable:
    """Keeps a detection steady. A label counts only after it was seen `need` frames in a row,
    and it is forgotten only after it was missing `gone` frames in a row."""

    def __init__(self, need, gone):
        self.need = need
        self.gone = gone
        self.value = None       # the label that is confirmed now
        self.candidate = None
        self.count = 0
        self.missing = 0

    def update(self, label):
        if label is None:
            self.missing += 1
            self.candidate = None
            self.count = 0
            if self.missing >= self.gone:
                self.value = None
        else:
            self.missing = 0
            if label == self.candidate:
                self.count += 1
            else:
                self.candidate = label
                self.count = 1
            if self.count >= self.need:
                self.value = label
        return self.value

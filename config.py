# Every number you may want to change is in this file.

CAMERA_INDEX = 0           # 0 = first webcam. If the camera does not open, try 1.
CALIBRATION_SECONDS = 3    # at the start you look at the camera so the program learns your "neutral"

# ---------------- SAFETY ----------------
EYES_CLOSED_LIMIT = 4.0    # seconds. Eyes closed longer than this -> alarm
EYE_CLOSED_RATIO = 0.6     # an eye counts as "closed" when it is smaller than 60% of your normal open size
MOUTH_OPEN_RATIO = 0.6     # mouth height / mouth width. Above this = mouth very open (yawn)
MOUTH_OPEN_LIMIT = 1.5     # seconds the mouth must stay that open (so talking does not trigger it)
NO_FACE_LIMIT = 4.0        # seconds without seeing the face -> alarm

# ---------------- FACE MODE ----------------
# All numbers are DEGREES away from your neutral head position (the window shows the live values).
FACE_TURN_ENTER = 18       # head turned this many degrees = counts as "right" or "left"
FACE_TURN_EXIT = 8         # head must come back inside this = counts as "neutral"
FACE_UP_ENTER = 15         # head tilted up this many degrees = "up"
FACE_UP_EXIT = 7
FACE_UP_HOLD = 0.15        # seconds the head must stay up

# ---------------- HAND MODE ----------------
# Turning = tilting the hand like waving (fingers lean right or left). Moving the hand does nothing.
HAND_TILT_ENTER = 25       # degrees of lean = counts as "right" or "left"
HAND_TILT_EXIT = 10        # hand must come back inside this = "neutral"
HAND_SMOOTHING = 0.5       # 1 = no smoothing, smaller = smoother but slower
HAND_CHANGE_HOLD = 0.2     # seconds. Open or closed must last this long to count

# ---------------- EYE MODE ----------------
BLINK_MIN = 0.02           # seconds. Shorter than this = camera noise, not a blink
BLINK_MAX = 0.5            # seconds. Longer than this is not a quick blink
DOUBLE_BLINK_WINDOW = 1.0  # two blinks inside this time = double blink
EYE_STOP_SECONDS = 2.0     # eyes closed this long = stop
GAZE_ENTER = 0.07          # eyes looking this far to a side = "right" or "left"
GAZE_EXIT = 0.03
GAZE_HOLD = 0.3            # seconds you must keep looking to the side

# ---------------- GAME ----------------
WINDOW_W = 960
WINDOW_H = 600
ARROW_SPEED = 220          # pixels per second
TURN_SPEED = 400           # degrees per second (how fast the arrow rotates)

# ---------------- AUTO MODE ----------------
AUTO_CONFIRM_FRAMES = 5          # a sign or light must be seen this many frames in a row (30 frames = 1 second)
AUTO_GONE_FRAMES = 10            # it must be missing this many frames in a row to count as "gone"
ARROW_SIGNS_START_MOVING = True  # an arrow sign also makes a stopped arrow go (False = only a green light does)
YELLOW_SPEED = 0.5               # speed while a yellow light is seen (0.5 = half speed)

ARROW_MIN_AREA = 600             # smallest white arrow, in pixels. Bigger number = ignores small things
ARROW_MATCH = 0.60               # how much a shape must look like an arrow (0 to 1). Higher = stricter
ARROW_SYMMETRY = 0.75            # an arrow must be the same on both sides (0 to 1). Higher = stricter
BLUE_MIN_SATURATION = 90         # how strong the blue of an arrow sign must be (0-255)
BLUE_MIN_BRIGHTNESS = 50         # how bright that blue must be (0-255)
ARROW_ANGLE_TOLERANCE = 30       # degrees. An arrow leaning more than this is not counted as left/forward/right
STOP_MIN_AREA = 2500             # smallest STOP sign, in pixels (it needs to be big enough to see the letters)
STOP_TEXT_FRACTION = 0.05        # how much of the red sign must be white letters
LIGHT_MIN_AREA = 250             # smallest traffic light circle, in pixels
LIGHT_MAX_AREA = 40000           # biggest traffic light circle, in pixels
COLOR_MIN_SATURATION = 110       # colours must be this strong (0-255). Lower = finds paler colours
COLOR_MIN_BRIGHTNESS = 110       # colours must be this bright (0-255)

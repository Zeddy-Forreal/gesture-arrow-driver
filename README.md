# Gesture Arrow Driver

Drive an on-screen arrow with your **face**, your **hand** or your **eyes**, or let it drive itself by reading **road signs and traffic lights** shown to the webcam. A drowsiness watcher runs in every mode and sounds an alarm if the driver looks asleep.

Built with Python, OpenCV, MediaPipe and pygame. Everything runs locally on a normal webcam.

## Modes

Start with `python main.py <mode>` (or run `python main.py` and pick from a menu).

| Mode | Start | Stop | Turn 90° |
|------|-------|------|----------|
| `face` | Head up | Head up again (toggle) | Turn head right or left, then back to the middle |
| `hand` | Open hand | Close hand | Tilt the open hand right or left (like waving), then back |
| `eye`  | Double blink | Keep eyes closed for 2 s | Look right or left |
| `auto` | Drives by itself | STOP sign or red light | Arrow signs |

### Auto mode

The arrow starts moving on its own and reacts to what the camera sees:

| Camera sees | Arrow does |
|-------------|------------|
| Arrow sign pointing **forward** | Keeps its direction |
| Arrow sign pointing **left** / **right** | Turns -90° / +90° |
| **STOP** sign | Stops |
| Traffic light, **red** lamp lit | Stops, and stays stopped while red is shown |
| Traffic light, **green** lamp lit | Goes |
| Traffic light, **yellow** lamp lit | Half speed while yellow is shown (nothing happens if already stopped) |
| Nothing | Keeps going the same way |

How detection works (OpenCV only, no trained model):

- **Arrow signs**: a blue sign with a white arrow. The arrow shape is compared with rotated arrow templates, and must be symmetric.
- **STOP sign**: a red circle with white letters across the middle.
- **Traffic lights**: a coloured ball alone is *not* enough. The program needs the whole light: one lit lamp, the other two faintly visible in their own colours, in the order red, yellow, green from top to bottom, inside a dark housing.
- A sign or light must be seen for 5 frames in a row before it counts, so one bad frame does nothing.

Printable test images (3 arrows, STOP, red/yellow/green light) are in `assets/`. Show them on a phone screen or print them in colour. Medium phone brightness and no glare work best.

> The camera picture is not mirrored in auto mode, so signs read the right way round.

## Driver safety (always on)

After a 3-second calibration, the driver is watched in every mode:

- Eyes closed for more than 4 s: **alarm**
- Mouth wide open (yawn) for more than 1.5 s: **alarm**
- No face seen for more than 4 s: **alarm**

The alarm plays `alarm.wav` / `alarm.mp3` / `alarm.ogg` if you put one next to `main.py`. Otherwise it makes a beep.

## Install

Python **3.9 – 3.12** is needed (MediaPipe's older `solutions` API, used here, is not in newer releases).

```bash
git clone https://github.com/Zeddy-Forreal/gesture-arrow-driver.git
cd gesture-arrow-driver
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python main.py auto
```

## Controls

| Key | Action |
|-----|--------|
| `C` | Calibrate again |
| `Esc` | Quit |

During calibration, look straight at the camera with eyes open and mouth closed.

## Settings

Every number you may want to change is in [`config.py`](config.py): camera index, alarm limits, gesture angles, game speed and the auto-mode detection thresholds. Each line has a comment.

Common fixes:

| Problem | Try |
|---------|-----|
| Camera does not open | Close other apps using it, or set `CAMERA_INDEX = 1` |
| Left and right are swapped in `auto` | Your webcam mirrors the image. If the word "STOP" looks backwards in the preview, un-mirror it in your camera settings |
| Traffic light not detected | Lower phone brightness or glare, show all three lamps, or lower `UNLIT_MIN_SATURATION` (60 → 40) |
| Arrow sign not detected | Show it bigger and flat to the camera, or lower `ARROW_MIN_AREA` |
| Alarm goes off when holding a phone | The phone covers your face. Hold it to the side so your face stays visible |

## Project layout

```
main.py          window, camera loop, calibration, drawing
controllers.py   face / hand / eye / auto logic -> START, STOP, LEFT, RIGHT, SLOW ...
vision.py        finds arrow signs, STOP signs and traffic lights
measure.py       turns face and hand landmarks into simple numbers
gestures.py      small helpers: side gesture, hold gesture, stable detection
safety.py        drowsiness checks
alarm.py         alarm sound
game.py          the arrow
config.py        all settings
assets/          printable signs and traffic lights
```

## Limitations

- Only the signs in `assets/` are supported: blue arrow signs, a red STOP sign, and a vertical red/yellow/green light with dim unlit lamps.
- Detection was tuned on simulated camera frames (tilt, blur, clutter, lighting changes). Real rooms and cameras differ, so expect to adjust `config.py`.
- Meant as a learning and demo project. **Not a real driver-assistance or safety system.**

## License

Pick one before publishing (MIT is a common choice) and add a `LICENSE` file.

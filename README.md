# Project Steer

Project Steer is a Windows-first, webcam-only driving controller. The player holds
their hands as a virtual steering wheel; the application turns those gestures into
an emulated Xbox 360 controller. No physical keyboard, mouse, steering wheel, or
gamepad is required during gameplay.

Version 0.3 provides two-hand calibration, analog steering and throttle,
forward-open-palm braking,
nitro, pause/resume, gesture-driven game menus, per-game profiles, a live HUD,
virtual-controller output, and fail-safe neutralization.

## Gesture controls

1. Hold two closed hands in front of the webcam as though gripping a wheel.
2. Keep them level and steady while the calibration bar fills.
3. Rotate the virtual wheel to steer.
4. Move both hands upward to accelerate.
5. Keep the wheel position and open both palms toward the webcam to brake or reverse.
6. Raise either thumb while keeping the four fingers closed to activate nitro.
7. Hold one palm open and show a V sign with the other hand for 0.7 seconds to pause.
8. Show two V signs for 1 second to recalibrate, or keep holding for 3 seconds to exit.

The OpenCV event loop ignores keyboard input. Normal driving and shutdown can be
performed with gestures only.

## How it works

```text
Webcam frame
    -> MediaPipe Hand Landmarker (21 points per hand)
    -> palm geometry and grip classification
    -> neutral calibration
    -> smoothed steering/throttle/brake values
    -> virtual Xbox 360 controller
    -> racing game
```

Hands are ordered by their horizontal screen position rather than their predicted
handedness. This makes steering stable with a mirrored selfie camera and avoids the
left/right-label angle error present in the reference prototype.

## Requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.12, 64-bit
- Webcam
- A game supporting an Xbox/XInput controller

`vgamepad` uses the ViGEmBus virtual-controller driver on Windows. Its installer may
request administrator approval during setup.

## Setup

Open PowerShell in this folder and run:

```powershell
.\setup.ps1
```

The setup script creates an isolated `.venv`, installs pinned dependencies, and
downloads Google's MediaPipe Hand Landmarker model into `models/`.

No setup or dependency installation is performed merely by opening this project.

## Safe first run

Start with preview-only mode. It performs tracking and calibration but creates no
virtual controller and sends no input to a game:

```powershell
.\run-preview.ps1
```

Use another camera index if necessary:

```powershell
.\run-preview.ps1 --camera 1
```

## Game-controller mode

After preview calibration behaves correctly:

```powershell
.\run.ps1
```

For Asphalt Legends, use the included profile and launcher:

```powershell
.\run-asphalt.ps1
```

Rehearse every Asphalt gesture without sending any controller input:

```powershell
.\run-asphalt-preview.ps1
```

Validate the installed model and temporary virtual controller at any time:

```powershell
.\doctor.ps1
```

Add `--camera 0` to the doctor command if you also want it to open the camera long
enough to capture and validate one frame.

Open the game's controller settings and confirm that an Xbox 360 controller is
detected. The default mapping is:

| Webcam gesture | Virtual controller input |
|---|---|
| Wheel rotation | Left stick X axis |
| Move both hands up | Right trigger |
| Open both palms toward the webcam | Left trigger (full brake) |
| Raise either thumb with other fingers closed | Nitro button (A in the Asphalt profile) |
| One open palm + one V sign held briefly | Start/Pause and enter menu mode |
| Hand missing or unrecognized mixed pose | All controls neutral |

### Gesture menu mode

After holding one open palm plus one V sign for 0.7 seconds, Project Steer sends
Start/Pause and switches to menu mode. Controller axes and triggers remain neutral
in this mode.

| Menu gesture | Virtual controller input |
|---|---|
| Move both open palms up/down/left/right | D-pad navigation |
| Close the screen-left hand; keep screen-right open | A / Confirm |
| Keep screen-left open; close the screen-right hand | B / Back |
| Hold both hands closed for 0.8 seconds | Start and resume Drive mode |

"Screen-left" and "screen-right" refer to their positions in the mirrored Project
Steer preview. The HUD displays the same instructions while menu mode is active.

Sensitivity and calibration constants are kept in `src/project_steer/config.py`.
Game-specific button, response-curve, and scaling values are JSON files in `profiles/`.
The Asphalt profile uses a 4-degree steering dead zone, reaches full steering at 22
degrees, and uses faster steering/pedal smoothing for a strong low-latency response.

## Safety behavior

The virtual controller is reset when:

- fewer or more than two hands are detected;
- either hand is no longer in a recognized drive or two-palm brake pose;
- the camera stops returning frames;
- the preview window is closed;
- tracking or rendering raises an exception; or
- the program exits normally.

Camera read failures neutralize the controller before any retry. This prevents a
steering direction or trigger from remaining held after webcam disconnection.

## Tests

The control tests do not open the webcam or create a virtual controller:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

They cover mirrored-hand ordering, steering direction, dead zones, calibration,
pedals, grip release, and lost-hand neutralization.

## Current scope and next milestones

Version 0.3 focuses on complete webcam interaction for driving and controller menus.
The next milestones are an in-app settings editor, more game profiles, trained custom
gesture recognition, recording-based calibration tests, and packaged Windows
distribution.

Direct phone and console control are not part of the current Windows/XInput build.
Online games may restrict synthetic or virtual controller input; their rules should
be checked before use.

# Control design

## Human-input contract

The webcam is the sole gameplay input. Project Steer does not read keyboard commands
and does not require a physical controller. OpenCV's event pump is called only to
keep the preview responsive; returned key values are deliberately ignored.

## State progression

```text
WAITING
  | exactly two grip poses
  v
CALIBRATING -- grip lost --> WAITING + neutral output
  | enough stable samples
  v
ACTIVE -- hand/camera lost --> RELEASED + neutral output
  | two grip poses return
  +------------------------------> ACTIVE

ACTIVE -- both palms open --------> BRAKE (left trigger)
ACTIVE -- open palm + V sign 0.7s -> MENU + Start pulse
MENU -- both fists held 0.8s ----> ACTIVE + Start pulse
```

Two V signs reset calibration after 1 second. Continuing to hold them for 3 seconds
requests a clean exit. Menu entry uses the asymmetric open-palm-plus-V pose, so the
two-palm brake and open-palm menu navigation can each continue for any length of time.

## Steering geometry

Project Steer calculates palm centers from wrist and metacarpophalangeal landmarks.
It orders the centers by screen X coordinate, then calculates the line angle from
the screen-left palm to the screen-right palm. MediaPipe's predicted Left/Right label
is retained for diagnostics but never controls steering geometry.

The calibrated angle is subtracted with wrapped-angle arithmetic. A configurable
dead zone removes neutral jitter, the remaining range is normalized to `[-1, 1]`,
and an exponential moving average controls noise without a long frame history.

## Pedals

The average palm Y coordinate is recorded during calibration. Moving the virtual
wheel above that position produces throttle; lowering it below neutral now coasts.
Opening all four non-thumb fingers on both hands applies full brake immediately while
preserving wheel-angle steering. Returning both hands to a closed wheel grip releases
the brake immediately. A short release grace bridges a one-frame classification
flicker without delaying an intentional closed-grip release. Throttle and brake are
mutually exclusive by design.

## Grip gate

The first version counts the four non-thumb fingers by comparing fingertip and PIP
joint distances from the wrist. Zero extended fingers is a closed grip; one is
tolerated as a drive pose without activating an action; four is an open palm. The
thumb is classified separately and must be extended distinctly upward for nitro,
which prevents a normal sideways steering-wheel thumb from triggering it.

This lightweight classifier is deliberately isolated so it can later be replaced
by a trained gesture model without changing the driving controller.

## Interaction layer

The driving controller only calculates steering and pedals. A separate gesture
interaction engine adds stateful controller commands:

- a deliberate upward extended thumb held briefly while the other fingers stay
  closed holds nitro;
- two forward-open palms apply full brake and suppress throttle and nitro;
- one open palm plus one V sign enters menu mode and pulses Start;
- open-palm midpoint movement generates repeated D-pad pulses;
- one fist plus one open palm generates edge-triggered confirm/back pulses;
- two fists held in menu mode pulse Start and return to Drive mode; and
- two V signs perform recalibration or a clean application exit.

Button pulses last 120 ms by default so games reliably detect them. The virtual
gamepad output diffs pressed-button state between frames and releases every previous
button before shutdown.

## Calibration quality

Calibration collects a window of neutral angle and vertical-position samples. It
accepts them only when angular and vertical standard deviation remain under configured
limits. If the hands move too much, it keeps a small tail of samples and asks the user
to hold steadier instead of committing a noisy neutral point.

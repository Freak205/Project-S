# Game profiles

Profiles customize Xbox button mappings and output scaling without changing Python
code. Launch one with:

```powershell
.\run.ps1 --profile ".\profiles\asphalt_legends.json"
```

Supported Xbox button names are `A`, `B`, `X`, `Y`, `START`, `BACK`, `DPAD_UP`,
`DPAD_DOWN`, `DPAD_LEFT`, and `DPAD_RIGHT`.

Scaling values multiply normalized steering, throttle, and brake output and are
clamped to the Xbox controller's valid ranges. A `control` section can also override
dead zones, full-scale travel, smoothing, and adaptive response boosts for a
game-specific response curve. Response boosts increase smoothing alpha only during
larger input changes, improving turn-in and acceleration speed without amplifying
small neutral-position jitter.

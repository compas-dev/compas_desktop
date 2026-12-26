# Capture Animation

Run the example to orbit the camera around a height-colored box and capture the viewport, including the color scale. The `@viewer.on()` decorator runs `update_frame()` on a timer after the window opens and writes `captured-orbit.mp4` in the current folder. It captures 120 frames at 24 fps for five seconds of playback.

```sh {.example-code}
uv run python docs/examples/capture_animation.py
```

The script needs FFmpeg with `libx264` available on your `PATH` or alongside Python. Replace `update_frame()` with your own camera or scene updates to capture a different animation. Omit `capture` to run the timer without recording. Omit `frames` to keep running until the Viewer closes. Use `fps` to set the playback rate independently of the timer interval.

```{.python .example-code}
--8<-- "docs/examples/capture_animation.py"
```

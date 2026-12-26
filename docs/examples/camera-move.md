# Camera Move

Run the example to open a scene with two saved perspective views.

```sh {.example-code}
uv run python docs/examples/camera_move.py
```

Choose **View → Camera Move…**. Select **Start** in **From** and **End** in **To**. Press **Play** to preview or drag **Position** to scrub. Close the dialog to return to the camera you had before previewing.

Choose **Export PNG Sequence…** and enter a new folder name to render numbered frames. At the default settings of 2 seconds and 24 frames per second, the export writes 49 images, including both endpoints.

Choose **Export MP4…** to save those frames as a playable H.264 video. This option needs FFmpeg with `libx264` available on your `PATH` or alongside Python.

```{.python .example-code}
--8<-- "docs/examples/camera_move.py"
```

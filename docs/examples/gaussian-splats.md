# Gaussian Splats

The Scene tree and viewport select a whole `GaussianSplats` occurrence. Use Object Settings to adjust its placement and opacity.

## Build a ring from Gaussian kernels

Orbit a synthetic ring to compare the appearance of its oriented Gaussians from different directions.

```sh {.example-code}
uv run python docs/examples/gaussian_splats.py
```

```{.python .example-code}
--8<-- "docs/examples/gaussian_splats.py"
```

## Import a scan

Open the bundled cat-figurine SPZ. The sample is already Z-up, and the example runs offline. The sample comes from [SharedTestModels](https://github.com/raymondyfei/SharedTestModels/blob/0c0abd545ca23834d9156bdff936ba6fc8e7f40b/a_cute_cat_float32.spz) and is available under [CC0](https://github.com/raymondyfei/SharedTestModels/blob/0c0abd545ca23834d9156bdff936ba6fc8e7f40b/LICENSE).

```sh {.example-code}
uv run python docs/examples/gaussian_splats_scan.py
```

```{.python .example-code}
--8<-- "docs/examples/gaussian_splats_scan.py"
```

Choose **Data → Import…**, select the **Gaussian Splats** file type, and open a Gaussian splat PLY or SPZ. Select the imported item in the **Data** tab and choose **Data → Add to Scene**. Use **View → Fit Scene** to frame it. SPZ version 4 needs Python 3.14 or the `zstandard` package in the Viewer environment. Use `GaussianSplats.from_ply(path)` or `GaussianSplats.from_spz(path)` to load a scan in a script.

## Compare a survey with nominal geometry

The grey arc and piers are editable COMPAS geometry. The simulated survey uses blue splats for inward deviations and orange for outward deviations. Toggle **Simulated survey** or **Nominal model** in the Scene tree to inspect each independently. Orbit to see the offset between the survey and the nominal arch.

```sh {.example-code}
uv run python docs/examples/gaussian_splats_comparison.py
```

```{.python .example-code}
--8<-- "docs/examples/gaussian_splats_comparison.py"
```

## Display and storage

Desktop projects the splat scales and orientations into elliptical footprints and blends them by camera depth using their base colors and opacities. The document retains the full spherical harmonic coefficients, including the higher-order terms for view-dependent color. Save as a `.compasscene` document or export Scene JSON to preserve the original splat data. A clip plane keeps splats by their center, and section drawings use the intersecting surfaces in the scene.

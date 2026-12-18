# Viewport performance plan

Run the native Qt workloads described in the [development guide](../docs/background/documentation.md#benchmark-viewport-performance). Match the scene, viewport and framebuffer dimensions, multisampling, Core revision, and sample counts. Record the Desktop revision with each result. Compare p50 and p95 for interactions, draw calls, bytes uploaded, and peak process memory. Orbit timings measure CPU submission. Measure GPU completion and display latency separately if either becomes the focus.

1. **Establish the baseline.** [Apple M1 Max results](baselines/macos-m1-max-948c066.json) cover a 500,000-triangle mesh, 5,000 shared boxes with faces alone, and 5,000 shared or unique boxes with edges. The edged cases needed 5,001 draws per frame. Rectangle selection took 703 ms at p95 in the shared edged case.
2. **Batch opaque strokes.** Draw compatible strokes together while preserving individual picking and highlights and the depth order in Ghosted mode. Keep the face-only workload as a control.
3. **Limit placement updates to affected geometry.** Reuse local mesh and box data and update the moved occurrences' ranges. Verify group moves, undo and redo, and agreement among display, selection, snapping, and cut previews.
4. **Reduce selection latency.** Rerun the four workloads after the rendering checkpoints. Use the query and full-interaction timings to identify how much time goes into spatial queries and how much goes into selection and the sidebar. Target the largest measured cost first. Verify click, enclosing and crossing selection, clipped geometry, and highlights against the existing behavior.
5. **Evaluate indexed geometry and instancing.** Compare cold load, memory, and edit costs for shared and unique items before changing the drawing representation. Retain independent occurrence placement and styling and check extensions, visibility, cuts, and snapping.
6. **Evaluate a second backend using the same workloads.** Compare rendering and interaction after the drawing and selection costs are understood. Include clipping, export, selection, and Gaussian splats in the parity checks.

The opaque stroke batching and placement update paths are implemented. The first follow-up is to measure the combined checkpoint, which also includes depth-correct strokes for indexed meshes, boxes, and volumetric meshes.

# Viewport performance plan

Run the native Qt workloads described in the [development guide](../docs/background/documentation.md#benchmark-viewport-performance). Match the scene, viewport and framebuffer dimensions, multisampling, Core revision, and sample counts. Record the Desktop revision with each result. Compare p50 and p95 for interactions, draw calls, bytes uploaded, and peak process memory. Orbit timings measure CPU submission. Measure GPU completion and display latency separately if either becomes the focus.

1. **Establish the baseline.** [Apple M1 Max results](baselines/macos-m1-max-948c066.json) cover a 500,000-triangle mesh, 5,000 shared boxes with faces alone, and 5,000 shared or unique boxes with edges. The edged cases needed 5,001 draws per frame. Rectangle selection took 703 ms at p95 in the shared edged case.
2. **Batch opaque strokes.** Draw compatible strokes together while preserving individual picking and highlights and the depth order in Ghosted mode. Keep the face-only workload as a control.
3. **Limit placement updates to affected geometry.** Reuse local mesh and box data and update the moved occurrences' ranges. Verify group moves, undo and redo, and agreement among display, selection, snapping, and cut previews.
4. **Reduce selection latency.** Rerun the four workloads after the rendering checkpoints. Use the query and full-interaction timings to identify how much time goes into spatial queries and how much goes into selection and the sidebar. Target the largest measured cost first. Verify click, enclosing and crossing selection, clipped geometry, and highlights against the existing behavior.
5. **Evaluate indexed geometry and instancing.** Compare cold load, memory, and edit costs for shared and unique items before changing the drawing representation. Retain independent occurrence placement and styling and check extensions, visibility, cuts, and snapping.
6. **Evaluate a second backend using the same workloads.** Compare rendering and interaction after the drawing and selection costs are understood. Include clipping, export, selection, and Gaussian splats in the parity checks.

## Rendering checkpoint

The [native rerun at `8d456ea`](baselines/macos-m1-max-8d456ea.json) used Core `677a3958`, the same 1658 × 1546 framebuffer, and 4× multisampling. It covers opaque stroke batching, placement updates, and depth-correct strokes for indexed meshes, boxes, and volumetric meshes.

| Workload | Draw calls | Orbit CPU p95 (ms) | Placement p95 (ms) | Rectangle release p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 500,000 triangles | 1 → 1 | 0.23 → 0.23 | 3085 → 315 | 222 → 211 |
| 5,000 shared boxes, faces only | 1 → 1 | 0.90 → 0.89 | 4183 → 107 | 443 → 454 |
| 5,000 shared boxes with edges | 5001 → 2 | 367.07 → 1.21 | 4154 → 115 | 703 → 721 |
| 5,000 unique boxes with edges | 5001 → 2 | 371.99 → 1.27 | 4409 → 123 | 719 → 719 |

A move uploaded 864 bytes for a faces-only box, 1824 bytes for an edged box, or 36 MB for the single large mesh. Placement edits on the large mesh still update all its vertex and normal rows.

In the shared edged workload, the rectangle query took 505 ms at p95 within a 721 ms p95 release. A separate profile of one release found 10,000 calls to the exact window matcher. Object Settings, including transformation summaries, and updates to the Scene tree accounted for almost all of the time after the query. Edged click picking also took about 400 ms in the geometry query at p95.

## Rectangle selection follow-up

The bounds filter projects each batch's world-space bounding box, with padding for marker and stroke widths. It runs the exact selection tests for every batch of each candidate occurrence. Geometry crossing the camera plane still goes through the exact tests.

The bounds filter was measured against `8d456ea` with 20 rectangle releases per workload.

| Workload | Rectangle query p95 (ms) | Rectangle release p95 (ms) |
| --- | ---: | ---: |
| 500,000 triangles | 193 → 194 | 211 → 213 |
| 5,000 shared boxes, faces only | 240 → 66 | 454 → 308 |
| 5,000 shared boxes with edges | 505 → 178 | 721 → 400 |
| 5,000 unique boxes with edges | 478 → 144 | 719 → 396 |

## Sidebar selection

The Scene tree submits the selected rows to Qt together. Object Settings reads editable field declarations once per selected class and computes the unit scale and zero rotation directly for pure translations.

The native `shared-edges` workload used 12 releases per rectangle size and Core `677a3958`. The time after querying is measured by subtracting the query duration from its corresponding release sample. Each before-and-after pair used the same framebuffer size.

| Selected objects | Rectangle release p95 (ms) | After the query p95 (ms) |
| ---: | ---: | ---: |
| 49 | 93 → 82 | 21 → 7 |
| 3717 | 3164 → 682 | 2666 → 177 |

## Click picking

Click picking uses the same projected bounds as rectangle selection to skip distant component batches. The filter allows for the marker or stroke width and the four-pixel fallback distance around thin lines. The exact depth tests still decide which occurrence wins.

On the shared edged scene, 12 matched clicks at an 829 × 773 framebuffer gave a query p95 of 415 → 28 ms and a full click p95 of 421 → 34 ms after the sidebar checkpoint. The four standard workloads also ran at this framebuffer size with 20 clicks each.

| Workload | Click query p95 (ms) | Full click p95 (ms) |
| --- | ---: | ---: |
| 500,000 triangles | 66 | 85 |
| 5,000 shared boxes, faces only | 8 | 13 |
| 5,000 shared boxes with edges | 29 | 34 |
| 5,000 unique boxes with edges | 29 | 34 |

At this checkpoint, the exact rectangle query was the largest cost for the window that selected 3717 of the 5000 boxes.

## Wide rectangle selection

The picker accepts a batch from its bounds when the padded projection lies fully inside the window, the batch lies inside the camera's depth range, and a projected primitive is drawable. It uses the exact tests for other candidates and combines all batch results in drawing order.

The native comparison against `621dadd` used Core `677a3958`, an 829 × 773 framebuffer, and 12 releases per workload. The selected object counts matched in each pair.

| Workload | Selected objects | Rectangle query p95 (ms) | Rectangle release p95 (ms) |
| --- | ---: | ---: | ---: |
| Shared boxes, small window | 49 | 69 → 63 | 76 → 70 |
| Shared boxes, wide window | 3717 | 514 → 104 | 666 → 262 |
| Unique boxes, wide window | 3717 | 542 → 134 | 675 → 269 |
| 500,000 triangles | 1 | 212 → 215 | 231 → 233 |

The next milestone is to compare indexed geometry and instancing on the dense mesh and on the shared and unique box scenes using cold-load time, peak memory, and placement upload size.

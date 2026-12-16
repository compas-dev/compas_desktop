---
name: create-compas-viewer-theme
description: Create or update a COMPAS Desktop Viewer theme. Use for appearance presets, Qt widget colors, native icon contrast, or viewport palette overrides.
---

# Create or update a COMPAS Desktop theme

Read the [agent guide](../../../AGENTS.md), the [theme architecture](../../../docs/background/architecture.md#viewport-guides-theme-and-selection), and the [palette overview](../../../docs/getting-started/display-settings.md#theme-colors).

## Choose the scope

- For colors in one viewport, use `Viewer.set_viewport_colors(ViewportColors(...))`. A `None` role inherits from the active theme. Keep explicit overrides in effect when the base theme changes, and check that **Use Theme** restores inheritance for that role.
- For a built-in palette, edit the shared `Theme` roles and presets in [theme.py](../../../src/compas_desktop/theme.py). Widget colors use hex strings. Viewport background, grid, axes, and selection use normalized RGB triples.
- To add a selectable preset, update `Appearance`, [Qt theme resolution](../../../src/compas_desktop/desktop/theme.py), and the **View → Theme…** choices in [viewport_actions.py](../../../src/compas_desktop/standard/viewport_actions.py) together. `ViewerConfig.appearance` sets the initial choice and `viewer.set_appearance()` changes it at runtime. Keep explicit choices local to the Viewer and let `system` follow Qt's color scheme.

## Apply the palette

- Keep colors in shared roles and apply them through the existing [Viewer window theme path](../../../src/compas_desktop/desktop/viewer_window.py). Match text and icons to their surface, including `accent_text` on selected rows. Use the theme's explicit divider and accent colors for sidebar separators and hover states.
- Use `currentColor` for symbolic SVGs and keep the tinting and mask behavior in [svg_icon()](../../../src/compas_desktop/desktop/icons.py). Native menus can tint symbolic icons for the system appearance. Fixed-color icons keep their authored colors.
- Use theme roles for the viewport guides, selection, and temporary measurement feedback. Face, edge, vertex, and annotation colors belong to the Core scene and stay intact when the appearance changes.

## Verify and document

- Check preset selection and override inheritance, including switching themes with an active override and resetting it. Use [the desktop theme and settings tests](../../../tests/test_desktop.py) as starting points.
- Follow [verify-compas-viewer](../verify-compas-viewer/SKILL.md) for the affected native surfaces. Switch themes in the same window and inspect the toolbar and native menus separately. Check the affected parts of the sidebar and viewport, including selected text, icons, dividers, guides, and overlays.
- Update the [Display Settings guide](../../../docs/getting-started/display-settings.md) when built-in colors or choices change. Refresh affected swatches and capture comparable previews with the same scene, view, and selection.

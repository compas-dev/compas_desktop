# Viewer architecture diagrams

[Startup](#startup) · [State ownership](#state-ownership) · [Editing](#editing-object-settings) · [Drawing preparation](#preparing-a-scene-drawing) · [Frame rendering](#rendering-a-frame) · [Picking](#picking-and-selection) · [Open and save](#opening-and-saving-documents)

Read the sequence diagrams from top to bottom. Solid arrows show calls. Dashed arrows show returns or notifications.

## Startup

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 136, wrap: true}
---
sequenceDiagram
    participant App as Python application
    participant V as Viewer
    participant Ext as Extensions
    participant Reg as Registry
    participant Win as ViewerWindow

    App->>V: Viewer(document, config,<br/>store, extensions)
    V->>Reg: Create registry with a SceneRenderer
    loop Each extension
        V->>Ext: register(registry)
        Ext->>Reg: Register actions, panels,<br/>renderers, and layout
    end
    V->>Reg: resolve_layout()
    Reg-->>V: Validated WindowLayout
    V->>V: Create editor and presenter<br/>for the same SceneDocument
    V->>V: Reuse or create QApplication
    V->>V: Seed Viewport with the<br/>presenter's initial SceneDrawing
    V->>Win: Host viewport and<br/>build layout controls
    V-->>App: Configured Viewer
    App->>V: show()
    V->>Win: Show the window
    V->>V: Focus viewport and<br/>start Qt loop if needed
```

Omit `extensions` for the stock UI, pass `extensions=()` for a bare viewport, or supply application extensions. Layouts place registered action and panel IDs. Menus, toolbars, and scripts use the same `viewer.run_action(id)` entry point. [Viewer setup](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/viewer.py) · [Extension registry](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/extensions/extension_registry.py)

## State ownership

```mermaid
flowchart TB
    Doc["<b>SceneDocument</b><br/>Owns the working Core Scene and item store"] --> Scene
    Scene["<b>Core Scene</b><br/>Owns hierarchy and item bindings"]
    Scene --> A["<b>Occurrence A</b><br/>Own GUID, parent, placement,<br/>visibility, and style"]
    Scene --> B["<b>Occurrence B</b><br/>Own GUID, parent, placement,<br/>visibility, and style"]
    A -->|item_guid| Item["<b>Shared geometry</b><br/>Stored once in the document item store"]
    Doc --> Item
    B -->|same item_guid| Item
```

Core scene objects own authored visualization settings such as mesh channel visibility, component sets, and colors. The Scene tree, selection, and drawing batches use **occurrence GUIDs**, so two occurrences of the same geometry can be selected and styled independently. [Scene document](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/editor/scene_document.py) · [Core scene and context boundary](architecture.md#core-scene-and-visualization-contexts)

| Runtime state | Owner |
| --- | --- |
| Working document, edit timeline, current position, and saved position | `DocumentEditor` |
| Document path and ordered selection of occurrence GUIDs | `Viewer` |
| Isolation, wireframe flag, and current CPU drawing | `ScenePresenter` |
| Camera, grid, render mode, and the drawing used for picking and upload | `Viewport` |
| Window appearance and mounted controls | `ViewerWindow` |
| Shaders and GPU buffers | `OpenGLRenderer`, managed by the viewport |

## Editing object settings

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 136, wrap: true}
---
sequenceDiagram
    participant Panel as Object Settings
    participant Core as Core scene objects
    participant Editor as DocumentEditor
    participant V as Viewer

    Panel->>V: Read selected occurrence GUIDs
    Panel->>Core: Read editable attributes,<br/>declared types, and values
    Panel->>Panel: Build shared controls<br/>and show mixed values
    Panel->>Editor: execute(SetObjectAttribute)<br/>with values by GUID
    Editor->>Core: Apply edit to the<br/>working Core Scene
    Editor->>Editor: Record the inverse as one undo step
    Editor-->>V: Send DocumentChange<br/>after commit
    V->>V: Refresh presentation as needed
    V-->>Panel: scene_refreshed
    Panel->>Core: Read updated values
```

The scene-tree rename uses `RenameObject`. Both commands put previous values in their inverse commands, and Core validates editable attributes when they are updated. Undo and redo use the same notification path. Scripts that edit Core directly can call `viewer.refresh_scene()` to rebuild presentation and clear command history. [Object Settings](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/standard/object_settings.py) · [Editor](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/editor/document_editor.py) · [Commands](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/editor/commands.py)

**Document History** calls `DocumentEditor.seek(position)` to move across several edits. The editor runs the same commands used by Undo and Redo and emits one change for the final position. View state is outside the timeline.

## Preparing a scene drawing

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 136, wrap: true}
---
sequenceDiagram
    participant V as Viewer
    participant P as ScenePresenter
    participant R as SceneRenderer
    participant VP as Viewport

    V->>P: refresh(DocumentChange)
    alt Scene data changed
        P->>R: draw(Core Scene,<br/>isolation filter, wireframe)
        R->>R: Check object and<br/>ancestor visibility
        R->>R: Dispatch by scene-object type<br/>and combine ObjectDrawings
        R-->>P: SceneDrawing with vertices,<br/>batches, and occurrence IDs
        P->>P: Cache SceneDrawing in self._drawing
        P-->>V: True (new drawing)
        V->>P: Read presenter.drawing
        P-->>V: Cached SceneDrawing
        V->>VP: set_drawing(SceneDrawing)
        VP->>VP: Store drawing, update clip bounds,<br/>and queue upload and repaint
    else Name changed
        P-->>V: False (reuse cached drawing)
    end
    V->>V: Emit scene_refreshed
```

The same renderer prepares the initial drawing and rebuilds it when isolation changes or the Viewer enters or leaves Wireframe. The presenter expands isolated groups to their descendants. In Wireframe, the mesh renderer supplies original face edges. The drawing is CPU data. It includes packed XYZ/RGB face rows, styled point and line batches, and the occurrence IDs needed for picking and highlighting. [Scene presenter](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/rendering/scene_presenter.py) · [Scene renderer](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/rendering/scene_renderer.py) · [Scene drawing](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/rendering/scene_drawing.py)

## Rendering a frame

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 160, wrap: true}
---
sequenceDiagram
    participant Qt as Qt
    participant VP as Viewport
    participant GL as OpenGLRenderer

    Qt->>VP: paintGL() with the<br/>OpenGL context current
    opt Renderer has not been created
        VP->>GL: Create shaders and buffers
    end
    opt Upload pending
        VP->>GL: upload(face vertices, guides,<br/>and component batches)
        VP->>VP: Clear the upload flag
    end
    VP->>VP: Compute camera matrix,<br/>pixel size, and highlight spans
    VP->>GL: draw(matrix, colors,<br/>selection, lighting, opacity)
    GL->>GL: Draw scene and guides<br/>from GPU buffers
    GL-->>VP: Frame drawn
    VP-->>Qt: Return from paintGL()
```

Qt schedules paints. Camera moves and highlight changes can reuse the existing GPU buffers. Scene drawing and grid changes can queue a fresh upload. Lit and Flat Color share the same geometry. Ghosted draws the guides and blends translucent scene primitives in depth order. The viewport releases GPU resources with its context current when the window closes or Qt destroys the context. [Viewport](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/desktop/viewport.py) · [OpenGL renderer](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/rendering/opengl_renderer.py)

## Picking and selection

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 136, wrap: true}
---
sequenceDiagram
    participant VP as Viewport
    participant D as SceneDrawing
    participant V as Viewer
    participant P as ScenePresenter
    participant UI as Scene tree and Object Settings

    alt Viewport click
        VP->>D: pick(camera matrix,<br/>cursor, viewport size)
        D-->>VP: Hit occurrence GUID or None
        VP->>V: object_picked(guid, extend)
    else Viewport drag
        VP->>VP: Show dashed rectangle
        VP->>D: pick_window(matrix,<br/>start, end, viewport size)
        D-->>VP: Contained or crossing GUIDs
        VP->>V: objects_picked(guids, extend)
    else Tree selection
        UI->>V: select_objects(occurrence GUIDs)
    end
    V->>P: Resolve drawable highlights<br/>for the selection
    P-->>V: Highlight GUIDs including<br/>drawable group descendants
    V->>VP: set_selected(highlight GUIDs)
    V->>V: Store the ordered selection
    V-->>UI: selection_changed<br/>if the selection changed
```

Picking uses the current CPU drawing, including the component batches shown in Wireframe. A left-to-right drag selects fully enclosed occurrences and a right-to-left drag also selects overlaps. The Viewer keeps the group selected as an occurrence while its drawable descendants receive the highlight. [Scene drawing](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/rendering/scene_drawing.py) · [Viewer selection](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/viewer.py) · [Scene panel](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/standard/scene_panel.py)

## Opening and saving documents

```mermaid
---
config:
  sequence: {actorMargin: 42, messageMargin: 27, mirrorActors: false, width: 136, wrap: true}
---
sequenceDiagram
    participant Caller as File action or Python
    participant V as Viewer
    participant E as DocumentEditor
    participant S as SceneFileStore
    participant F as .compasscene archive

    alt Save
        Caller->>V: save_document(path)
        V->>E: Read editor.document
        E-->>V: Current SceneDocument
        V->>S: save(the same SceneDocument, path)
        S->>S: Validate all referenced items
        S->>F: Atomically replace archive<br/>with scene.json and items.json
        S-->>V: Save succeeded
        V->>E: mark_saved()
    else Open
        Caller->>V: open_document(path)
        V->>S: load(path)
        S->>F: Read scene.json and items.json
        S->>S: Bind items by GUID<br/>and validate references
        S-->>V: Loaded SceneDocument
        V->>V: Prepare new presenter<br/>and drawing before replacing
        V->>V: Install editor and presenter<br/>for the loaded document
        V->>V: Clear selection, fit scene,<br/>and notify controls
    end
```

The default file adapter saves the Core scene and item store in one archive. Edit history, camera, selection, and other view state live in the running Viewer. The stock File actions check for unsaved edits before replacing the document. The `DocumentStore` interface allows applications to supply their own storage. [Document operations](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/viewer.py) · [File actions](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/standard/file_actions.py) · [Default file store](https://github.com/tomvanmele/compas_viewer_prototype/blob/main/src/compas_viewer_prototype/persistence/scene_file_store.py)

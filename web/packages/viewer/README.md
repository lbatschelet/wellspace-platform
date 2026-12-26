# 3D view

`src/types.ts` is the border to the apps. Two views stand behind it and work the same way:

- `@wellspace/viewer/scene` (`createSceneViewer`): the real 3D view, drawn with three.js.
- `@wellspace/viewer` (`createPlanViewer`): a flat plan without a model, for devices that cannot draw 3D and for tests.

Load the 3D view only when it is needed, so that the first page stays small:

```ts
const { createSceneViewer } = await import('@wellspace/viewer/scene')
const viewer = createSceneViewer(element, { onPlace, onOutside, onMarker })
await viewer.load('/places/12/place.json')
```

## How it is put together

| File          | What it does                                                                         |
| ------------- | ------------------------------------------------------------------------------------ |
| `scene.ts`    | Joins the parts below, and draws only when something has changed.                    |
| `model.ts`    | Loads the pieces the camera needs, coarse first, and finds the point under a finger. |
| `uploads.ts`  | Hands images to the graphics chip one at a time, so that phones do not stall.        |
| `rig.ts`      | The camera. It leans back by a fixed angle and never leaves the place.               |
| `glide.ts`    | Takes the camera gently to a spot.                                                   |
| `gestures.ts` | Fingers, mouse and keyboard.                                                         |
| `look.ts`     | Fades what is outside the boundary, and hides the floors above the chosen one.       |
| `paint.ts`    | The colours of ground, trees, buildings and sky.                                     |
| `pins.ts`     | Markers as ordinary buttons, merged where they would cover each other.               |

The files of a place come from the [worker](../../../worker/README.md). `testdata/house` is a small one that the
worker wrote. To write it again: `uv run python -m tests.viewer_place` in `worker/`, then `pnpm run format` here.

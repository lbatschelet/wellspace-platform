# Design

The look of Wellspace and every control the apps are made of. The apps use only the names in `tokens.css`
and the components exported from `src/index.ts`.

## Sun and shade

- **Shade** (`--accent`, indigo) does the work: buttons and what is chosen.
- **Sun** (`--mark`, yellow) is a small mark on top of shade: a tick, a plus, the spot you just placed.
- **The strong colours belong to the answers.** The seven scales in `scales.ts` come from the running
  surveys. Nothing else on a map screen may compete with them.
- **Round and calm.** The larger the thing, the rounder its corners. Motion only shows where something comes
  from, and stops for people who ask their device for less of it.
- **Made for a phone in the sun.** Dark text on white, controls 48 px high (40 px for small ones), questions
  in a sheet from below. No blur, which is slow on older phones.

A project may set its own `--accent`, `--on-accent` and `--mark` on the page's root. The tints follow.

## Which control

| For                      | Use                                                                                       |
| ------------------------ | ----------------------------------------------------------------------------------------- |
| Slider question          | `Field size="large"` with `Slider`; `scale` where the answer colours the map              |
| Multiple choice question | `ChoiceList` of `Choice`; for "Other", a `TextInput` below                                |
| Influence question       | one `RatedChoice` per item                                                                |
| Text question            | `TextArea`, with the note about names as the field's `help`                               |
| Above the 3D place       | `Wordmark`, `Tray`, `LanguagePicker`, `Segments` for floors, `Scale` as legend            |
| Answering                | `Dialog position="beside"` with `Progress` and the buttons in `footer`                    |
| Before something is lost | `ConfirmDialog`                                                                           |
| Studio                   | `Card`, `Navigation`, `Table` with `SortHead`, `Badge`, `SortableList`, `Switch`, `Empty` |

Components hold no texts of their own: every word, also for screen readers, comes in as a prop so that it
can be translated.

## See and check it

`pnpm --filter @wellspace/design gallery` opens every control in the browser.
`pnpm --filter @wellspace/design gallery:test` uses the gallery on a phone and a desktop screen, checks
accessibility with axe and leaves screenshots in `dist/screens/`. Set `CHROMIUM_PATH` to use an installed
browser.

The font is [Figtree](https://github.com/erikdkennedy/figtree) under the SIL Open Font License, served by
us (19 KB). Nothing is loaded from a font service.

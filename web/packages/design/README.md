# Design

The look of Wellspace and every control the apps are made of. The apps use only the names in `tokens.css`
and the components exported from `src/index.ts`.

## The colour field

- **One field of colour per project.** The question sheet is filled with it, and everything on the sheet uses
  only the two colours of the scheme: what is chosen becomes the reverse of the sheet.
- **The place looks like a light map**, with pale streets, roofs and trees, and the page around it is black and
  white. The strong colours belong to the answers, whose dots have a white ring and a thin black line.
- **The sheet never changes colour with an answer.** That could influence what people say.
- **One typeface, very different widths.** Special Gothic is very wide for questions and figures and normal to
  read and press. The wide cut has one weight, so never set it bold.
- **A project's name stays small.** It is often just the name of the place. Its first part is light and
  slanted, the rest bold: `<ProjectName slanted="wohl">Opti</ProjectName>`.
- **Every action has a picture.** Solid for things, strokes for directions and signs, always with words or a
  label. An arrow that leads on stands at the end of its button. Answers written by researchers get none.
- **Large, round, flat.** No shadows, no lines around things, no blur, which is slow on older phones.
- **Made for a phone in the sun.** Controls are 52 px high, and what people answer with is larger still.

## Colour schemes

A project has a scheme: `field`, the colour of the sheet, and `onField`, the colour of what stands on it.
`SCHEMES` holds eight ready pairs, `schemeFrom(colour)` makes a readable one from any colour, and
`schemeStyle(scheme)` gives what to set on the page's root. Tests check that text can be read in all of them.

`scalesFor(field)` sorts the seven answer scales from the running surveys, the one that is hardest to mistake
for the project's colour first. Propose the first one; the owner may choose another.

## Which control

| For                            | Use                                                                                       |
| ------------------------------ | ----------------------------------------------------------------------------------------- |
| Slider question                | `Field size="large"` with `Slider`: one colour, no mark, no handle before the first tap   |
| Multiple choice question       | `ChoiceList` of `Choice`; for "Other", a `TextInput` below                                |
| Labelled scale question        | `ChoiceList inOrder` of `Choice`; "don't know" in a `ChoiceList` of its own below         |
| Influence question             | one `RatedChoice` per item                                                                |
| Ranking question               | `ChoiceList inOrder` of `RankedChoice`: tapped one after the other, not dragged           |
| Picture question               | `PictureList` of two to four `PictureChoice`; the caption only if it leads nobody         |
| Pointing at spots              | a `PointedSpot` with a `TextArea` for each; the `Dialog` is `away` meanwhile              |
| Text question                  | `TextArea`, with the note about names as the field's `help`                               |
| Photo or voice question        | `PhotoInput` or `VoiceInput`, with a `TextArea` below for words                           |
| Above the 3D place             | `ProjectName`, `Tray`, `LanguagePicker`, `Segments` for floors, `Scale` as legend         |
| Waiting for the place          | `LoadingBar` on the project's colour                                                      |
| Answering                      | `Dialog position="beside"` with `Progress` and the buttons in `footer`                    |
| Showing questions as a preview | `Sheet` with the project's scheme                                                         |
| Before something is lost       | `ConfirmDialog`                                                                           |
| Studio                         | `Card`, `Navigation`, `Table` with `SortHead`, `Badge`, `SortableList`, `Switch`, `Empty` |

Components hold no texts of their own: every word, also for screen readers, comes in as a prop so that it
can be translated.

## See and check it

`pnpm --filter @wellspace/design gallery` opens every control in the browser.
`pnpm --filter @wellspace/design gallery:test` uses the gallery on a phone and a desktop screen, checks
accessibility with axe and leaves screenshots in `dist/screens/`. Set `CHROMIUM_PATH` to use an installed
browser.

[Special Gothic](https://github.com/AlistairMcCready/Special-Gothic) is under the SIL Open Font License and
served by us: 54 KB. Nothing is loaded from a font service. The icons are from
[Phosphor](https://phosphoricons.com) (MIT). To add one, copy its path into `src/icons.ts`.

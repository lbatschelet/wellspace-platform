# Example: Optingenstrasse in Bern

Two surveys for trying out the platform. Not a study: answers have to be made up. The questions come from two
earlier studies on wellbeing.

| Survey | Questions | Shown |
| --- | --- | --- |
| `survey.json` | 9, from wohlOpti | one per page, with two stations |
| `short.json` | 4, from feelvonRoll | all on one page |

    python3 examples/optingenstrasse/create.py https://test.example.org you@example.org

It asks for the password of that account, which has to be allowed to create projects. It creates a project,
cuts the street out of the map of swisstopo, and publishes both surveys. It goes through the same interface as
the studio, so the studio shows everything it did.

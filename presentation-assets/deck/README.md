# Pitch deck

The competition deck: 20 slides at 1920 x 1080, written as one HTML file. Every number on a slide has its source
file in the slide footer and is labelled Simulation, Design or Estimate.

## Files

| File | What it is |
|---|---|
| `deck.html` | The deck source: one `<section>` per slide, speaker notes in the `<aside>` of each section (about 60 to 80 words per slide, about 10 minutes in total) |
| `assets/step4_view.jpg`, `assets/step6_view.jpg` | Crops of the 3D view from `../showcase/showcase_walkthrough_step4_1920x1080.png` and `..._step6_...png`, box (272, 366, 1118, 975) |
| `export/` | PDF, PPTX and contact sheet, rebuilt from `deck.html`; kept out of git. `export/v01_blue/` holds the first, royal-blue version |

All other images are read from the folders next to this one: `../renders/` (CAD renders of the project's own
FreeCAD model), `../figures/` (plots from `results/`), `../screenshots/` (the replay page `docs/agent.html`).

## Fonts

Oswald (titles), Inter (text) and JetBrains Mono (commands), all SIL Open Font License 1.1, loaded from Google
Fonts when the page opens. Without a network connection the browser falls back to Arial and Consolas, and the
layout check below no longer holds.

Sizes on the 1920 x 1080 slide: lead line 31 px, body text 26 to 28 px, lists and tables 26 px (23 px on
slide 19, 25 px on slide 18, where four or three columns share the width), notes and sources 22 px, large numbers
52 and 78 px. Smallest text on any slide: 20 px (the chapter strip and the footer).

## Colours

Black (#111111) for titles, dark blocks, table heads and the agent's bars in the drawn comparison; orange
(#ea5b0c) for accents, large numbers and borders; a darker orange (#c2410c) for small orange text; grey (#6b6b6b) for
the baseline; red (#b42318) only for a fault or a pause. The plots in `../figures/` keep their MATLAB colours
(baseline orange-red, agent blue), and each one has its own legend. Measured text contrast: 0 failures.

## Story flow

The order follows the flow of a slide template the author picked (cover, contents, a hub, a cycle, a stack, a
timeline, a staircase, a roadmap, three columns), with the project's own content. No image, logo or text of the
template is used.

| Chapter | Slides |
|---|---|
| Problem | 1 cover, 2 contents, 3 one surprise stops the tool, 4 who pays |
| Solution | 5 the agent loop, 6 the tool, 7 truth / tracking / sensors, 8 one decision, 9 the guardrail |
| Demo | 10 S3 timeline, 11 S3 agent vs baseline |
| Proof | 12 method, 13 results, 14 per scenario, 15 faults handled, 16 four runs |
| Limits | 17 where the agent was wrong, 18 AI tools, decisions and safeguards |
| Next | 19 roadmap, 20 try it without logging in |

## To fill in before submission

- `[University]`, `[University · study programme]`, `[One line: why wafer handling]` and `[Photo]` on slides 1
  and 20, and the same gaps in the speaker notes of slide 20. The name comes from the author credits in the
  repository.
- Speaker notes of slide 4: one industry number on tool downtime or operator load, with its source, if wanted.
  None is in the project files, so the slide has none.

## Check and export

The scripts belong to the `pitch-deck-builder` Claude Code skill (not in this repository). They need Node with
`@playwright/test` and Google Chrome, and Python with `python-pptx`.

```
node check_slides.mjs <abs path>/deck.html <png dir> .ft 1856
node export_pdf.mjs <abs path>/deck.html export/Wafer_Robot_AI_Agent_Deck.pdf
python make_pptx.py deck.html <png dir> export/Wafer_Robot_AI_Agent_Deck.pptx --title "An AI agent that runs the wafer robot" --author "<name>"
```

Result on 2026-12-21, after the fill pass (larger text, boxes filled to their height): all 20 slides `ok`
(nothing past the right margin, into the footer or off the slide), smallest text 20 px, the lowest text of 18
slides within 42 px of the content area's bottom edge (slide 16, the staircase, 78 px); PDF 20 pages at 1440 x 810 pt; PPTX 20 slides, each with its notes. The PPTX holds one picture
per slide, so its text cannot be edited in PowerPoint; edit `deck.html` and export again.

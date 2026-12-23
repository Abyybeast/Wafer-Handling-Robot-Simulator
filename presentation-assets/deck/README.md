# Pitch deck

The competition deck: 20 slides at 1920 x 1080, written as one HTML file. Every number on a slide has its source
file in the slide footer and is labelled Simulation, Design or Estimate.

## Files

| File | What it is |
|---|---|
| `deck.html` | The deck source: one `<section>` per slide, speaker notes in the `<aside>` of each section (about 90 words per slide, about 12 to 13 minutes in total) |
| `export/` | PDF, PPTX and contact sheet, rebuilt from `deck.html`; kept out of git. `export/v01_blue/` holds the first, royal-blue version |

The images are read from the folders next to this one: `../renders/` (CAD renders of the project's own FreeCAD
model), `../figures/` (plots from `results/v4/`, made by `tools/presentation/note_figures.py`) and `../screenshots/`
(the start page and the replay page, made by `tools/presentation/capture_deck.js`).

## Fonts

Oswald (titles), Inter (text) and JetBrains Mono (commands), all SIL Open Font License 1.1, loaded from Google
Fonts when the page opens. Without a network connection the browser falls back to Arial and Consolas, and the
layout check below no longer holds.

Sizes on the 1920 x 1080 slide: lead line 31 px, body text 26 to 28 px, tables and lists 23 to 28 px, notes and
sources 22 px, large numbers 52 to 78 px. Smallest text on any slide: 20 px (the chapter strip and the footer).

## Colours

Black (#111111) for titles, dark blocks and table heads; orange (#ea5b0c) for accents, large numbers and borders; a
darker orange (#c2410c) for small orange text; red (#b42318) only for a fault, a pause or a broken order. The plots in
`../figures/` keep their MATLAB colours (rule blue, keyword reader green, agent purple), and each one has its own
legend.

## Story flow

The order follows the flow of a slide template the author picked (cover, contents, a hub, a cycle, a stack, a
timeline, a staircase, a roadmap, three columns), with the project's own content. No image, logo or text of the
template is used.

| Chapter | Slides |
|---|---|
| Problem | 1 cover, 2 contents, 3 a machine cannot read a shift note, 4 who is hit |
| Solution | 5 the rule drives and the AI reads, 6 the tool, 7 machine faults, 8 one decision, 9 the guardrail |
| Demo | 10 the W2 timeline, 11 the same note with two readers, 12 unsafe notes |
| Proof | 13 method, 14 results, 15 the seven notes only the AI read right, 16 the versions that lost to a better rule |
| Limits | 17 cost and what is not proven, 18 AI tools, decisions and safeguards |
| Next | 19 roadmap, 20 try it without logging in |

## To fill in before submission

- `[University]`, `[University · study programme]`, `[One line: why wafer handling]` and `[Photo]` on slides 1
  and 20, and the same gaps in the speaker notes of slide 20. The name comes from the author credits in the
  repository.
- Slide 4: one industry number on tool downtime or operator load, with its source, if wanted. None is in the project
  files, so the slide has none.
- The speaker notes are drafts written by Claude Code; say them in your own words.

## Check and export

The scripts belong to the `pitch-deck-builder` Claude Code skill (not in this repository). They need Node with
`@playwright/test` and Google Chrome, and Python with `python-pptx`.

```
node check_slides.mjs <abs path>/deck.html <png dir> .ft 1856
node export_pdf.mjs <abs path>/deck.html export/Wafer_Robot_AI_Agent_Deck.pdf
python make_pptx.py deck.html <png dir> export/Wafer_Robot_AI_Agent_Deck.pptx --title "Wafer Robot + AI Agent" --author "<name>"
```

Result on 2026-12-23: all 20 slides `ok` (nothing past the right margin, into the footer or off the slide), smallest
text 20 px; PDF 20 pages at 1440 x 810 pt; PPTX 20 slides, each with its notes. The PPTX holds one picture per slide,
so its text cannot be edited in PowerPoint; edit `deck.html` and export again.

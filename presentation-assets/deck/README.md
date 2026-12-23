# Pitch deck

The competition deck: 20 slides at 1920 x 1080, written as one HTML file. Every number on a slide has its source
file in the slide footer and is labelled Simulation, Design or Estimate.

## Files

| File | What it is |
|---|---|
| `deck.html` | The deck source: one `<section>` per slide, speaker notes in the `<aside>` of each section (about 90 words per slide, about 12 to 13 minutes in total) |
| `export/` | PDF, PPTX and contact sheet, rebuilt from `deck.html`; kept out of git. `export/v01_blue/` holds the first, royal-blue version |

The images are read from the folders next to this one: `../renders/` (CAD renders of the project's own FreeCAD
model), `../figures/` (plots from `results/v4/`, made by `tools/presentation/note_figures.py`; `fig_v7_all` is the chart of version 7 on slide 16) and `../screenshots/`
(the start page and the replay page, `v6_*.png`, made by `tools/presentation/capture_deck.js`).

## Fonts

Oswald (titles), Inter (text) and JetBrains Mono (commands), all SIL Open Font License 1.1, loaded from Google
Fonts when the page opens. Without a network connection the browser falls back to Arial and Consolas, and the
layout check below no longer holds.

Sizes on the 1920 x 1080 slide: lead line 31 px, body text 26 to 28 px, tables and lists 23 to 28 px, notes and
sources 22 px, large numbers 52 to 78 px. Smallest text on any slide: 20 px (the chapter strip and the footer).

## Colours

Black (#111111) for titles, dark blocks and table heads; orange (#ea5b0c) for accents, large numbers and borders; a
darker orange (#c2410c) for small orange text; red (#b42318) only for a fault, a pause or a broken order. The plots in
`../figures/` keep their MATLAB colours (rule blue, keyword reader green, agent version 6 orange, earlier versions purple), and each one has its own
legend. In the chart of version 7 the agent of version 7 is orange, version 6 purple and the keyword reader on an English translation light blue.

## Story flow

The order follows the flow of a slide template the author picked (cover, contents, a hub, a cycle, a stack, a
timeline, a staircase, a roadmap, three columns), with the project's own content. No image, logo or text of the
template is used.

| Chapter | Slides |
|---|---|
| Problem | 1 cover, 2 contents, 3 a machine cannot read a shift note, 4 who is hit |
| Solution | 5 the AI reads and the planner drives, 6 the tool, 7 machine faults and the light beams, 8 one reading, 9 the guardrail |
| Demo | 10 the K29 timeline (a note and its correction), 11 the same notes with two readers, 12 unsafe notes |
| Proof | 13 method, 14 results, 15 the thirteen notes only the AI read right, 16 the six versions, and version 7 in four languages |
| Limits | 17 cost and what is not proven, 18 AI tools, decisions and safeguards |
| Next | 19 roadmap, 20 try it without logging in |

## To fill in before submission

- Nothing on the slides. University, study programme and a photo can be added to slide 20 if wanted.
- The speaker notes are drafts written by Claude Code; say them in your own words.

## Check and export

The scripts belong to the `pitch-deck-builder` Claude Code skill (not in this repository). They need Node with
`@playwright/test` and Google Chrome, and Python with `python-pptx`.

```
node check_slides.mjs <abs path>/deck.html <png dir> .ft 1856
node export_pdf.mjs <abs path>/deck.html export/Wafer_Robot_AI_Agent_Deck.pdf
python make_pptx.py deck.html <png dir> export/Wafer_Robot_AI_Agent_Deck.pptx --title "Wafer Robot + AI Agent" --author "<name>"
```

Result on 2026-12-24: all 20 slides `ok` (nothing past the right margin, into the footer or off the slide), smallest
text 20 px; PDF 20 pages at 1440 x 810 pt; PPTX 20 slides, each with its notes. The checker measures text, not boxes: after a
text change, also look at the slide pictures, because a card that grew can reach the footer while the checker says `ok`
(slide 18 did on 2026-12-24 and was shortened).

Slides 1 to 15 tell agent version 6, the version in the online demo. Version 7 (tested 2026-12-24) is on slides 16, 17, 19 and
20, with its sources in the footers: `results/v4/compare7.md`, `results/gem_link/link.md`, `results/v4/beam_layout.md`. The PPTX holds one picture per slide,
so its text cannot be edited in PowerPoint; edit `deck.html` and export again.

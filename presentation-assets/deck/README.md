# Pitch deck

The competition deck: 20 slides at 1920 x 1080, written as one HTML file. Every number on a slide has its source
file in the slide footer and is labelled Simulation, Design or Estimate.

## Files

| File | What it is |
|---|---|
| `deck.html` | The deck source: one `<section>` per slide, speaker notes in the `<aside>` of each section (about 117 words per slide, 2,342 words in total: about 16 minutes at 140 words a minute) |
| `export/` | PDF, PPTX and contact sheet, rebuilt from `deck.html`; kept out of git. `export/v01_blue/` holds the first, royal-blue version |

The images are read from the folders next to this one: `../renders/` (CAD renders of the project's own FreeCAD
model), `../figures/` (plots from `results/v4/`, made by `tools/presentation/note_figures.py --v7`: `fig_v7_all` on slides 14 and 19, `fig_v7_known` on slide 16,
`fig_note_timeline_K29` on slide 11) and `../screenshots/` (the start page and the replay page with the recordings of agent version 7, `v7_*.png`, made by
`tools/presentation/capture_deck.js`).

## Fonts

Oswald (titles), Inter (text) and JetBrains Mono (commands), all SIL Open Font License 1.1, loaded from Google
Fonts when the page opens. Without a network connection the browser falls back to Arial and Consolas, and the
layout check below no longer holds.

Sizes on the 1920 x 1080 slide: lead line 31 px, body text 26 to 28 px, tables and lists 23 to 28 px, notes and
sources 22 px, large numbers 52 to 78 px. Smallest text on any slide: 20 px (the chapter strip and the footer).

## Colours

Black (#111111) for titles, dark blocks and table heads; orange (#ea5b0c) for accents, large numbers and borders; a
darker orange (#c2410c) for small orange text; red (#b42318) only for a fault, a pause or a broken order. The plots in
`../figures/` keep their MATLAB colours, and each one has its own legend: planner alone blue, keyword reader green, the keyword reader on an English
translation light blue, agent version 6 purple, agent version 7 orange.

## Story flow

The order follows the flow of a slide template the author picked (cover, contents, a hub, a cycle, a stack, a
timeline, a staircase, a roadmap, three columns), with the project's own content. No image, logo or text of the
template is used.

| Chapter | Slides |
|---|---|
| Problem | 1 cover, 2 contents, 3 a machine cannot read a shift note, 4 who is hit |
| Solution | 5 the AI reads and the planner drives, 6 the tool, 7 machine faults and the sensors at the ports, 8 one reading, 9 the guardrail |
| Demo | 10 the K29 timeline (a note and its correction), 11 the same notes with two readers, 12 unsafe notes |
| Proof | 13 method, 14 results in four languages, 15 the twelve notes only the AI read right, 16 the versions and the rule that made version 7 the demo version |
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

Result on 2026-12-24, after the deck was rewritten for agent version 7: all 20 slides `ok` (nothing past the right margin, into the footer or off the
slide), smallest text 19 px (the language names in the table of slide 15); PDF 20 pages at 1440 x 810 pt, rendered back to pictures to see that the Mandarin
and Tamil text is embedded; PPTX 20 slides, each with its notes.

The checker measures text, not boxes. `tools/presentation/check_deck_boxes.js` does the second half: content that spills out of a card, panel, figure or
table cell, blocks that overlap, blocks past the working area of the slide, on every slide (`NODE_PATH=<folder with playwright>/node_modules node
tools/presentation/check_deck_boxes.js`). On 2026-12-24 it found five slides that the text checker had passed (4, 8, 12, 15 and 18); they were shortened, and
it now reports 0 findings. Look at the slide pictures after every change all the same.

On 2026-12-26 slides 1, 2, 3 and 9 got more exact wording (a program finds only the wordings it was given; the 5 wafers put onto a missed piece), the page pictures
were taken again, and all checks ran again: 20 slides `ok`, 0 findings. A shorter talk for the finals is in `../talk-10-minutes.md` (10 of the 20 slides).

All 20 slides tell agent version 7, the version in the online demo since 2026-12-24. The numbers come from `results/v4/compare7.md`, `results/v4/beam_layout.md`,
`results/stress/hard.md`, `results/gem_link/link.md` and the recorded runs in `results/v4/*_v7_r1/`; version 6 appears where it is the comparison (slides 7, 13
and 16). Slides 3, 12, 13 and 15 quote notes in Mandarin, Malay and Tamil with the translation that a second AI session made
(`wafer_agent/notes7_english.json`); the browser falls back to a system font for these scripts. The PPTX holds one picture per slide, so its text cannot be
edited in PowerPoint; edit `deck.html` and export again.

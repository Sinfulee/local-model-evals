# Applied trial 3: reading screenshots with a local vision model (4 December 2026)

The Round 3 and 4 vision tests used invented images. This trial uses real screenshots from a private document library on
my PC. **The images, their file names, their text and the notes made from them stay on my PC and are
not in this repository.** Only the method and aggregate numbers are here. Times are America/New_York.

Data note: the images never left the PC. The figures below come from the run tallies reported to me; the
underlying records are on the PC and were not re-checked when this file was written.

## Starting point

About 300 screenshots, every one already with OCR text, none ever read as an image. An audit of the OCR files (no GPU)
flagged 10 unusually short outputs and 7 containing "damaged" or "illegible" markers, so those were read first.

## Method

- **Reader:** Gemma 4 26B reads each image (the interim image reader) and writes a short summary and notes.
- **Gate 1, a script:** detect cut-off edges (scroll slices cut at the top or bottom), a mechanical keyword and title
  check, and a rule teaching the Reader to keep hedges ("most likely") as hedges.
- **Gate 2, the marker check:** each summary is compared against the image's OCR text. Because the images stay on the PC,
  the marker compared against the OCR text, **not the image itself**, so an OCR error could pass this check. I look at the few spots the marker cannot settle.
- **Recapture list:** every packet ends with a list of weak images (too small, blurry, cut off, unreadable text), the
  section each belongs to, and what is wrong, so I can take fresh screenshots of only those. My rule:
  recapture a weak image rather than let the model guess.
- Packets are small (5, then 8 images) so the marker's read-through stays thorough. A 22 GB memory stop was active; no tools.

## Results

| Packet | Images | Bad summaries | Embellished (invented detail) | Notes |
|---|---|---|---|---|
| Pilot (flagged images included) | 5 | **3** | **2** | Dropped hedges; an invented visual detail; failed to notice that 3 of the 5 images were scroll slices cut at an edge. None of the 5 pages had diagrams, so image reading added little over OCR except fixing OCR spacing glitches (joined words) |
| Next two packets, with the fixes above | 16 | **0** | **0** | Nothing needed recapturing; one duplicate capture of the same page was found |

- **Speed and memory (pilot):** about 7 to 12 seconds per image; peak dedicated GPU memory 19.3 GB.
- **The 5-image pilot and the 16-image packets are different samples,** and the fixes were chosen after the pilot's
  failures. Read "3 and 2 of 5, then 0 and 0 of 16" as "the fixes helped on this folder", not as a measured error rate.
- All 21 images in that folder are now read. A footnote marker the OCR and the model read differently is waiting for me to look at it.

## In progress

A second, larger folder (65 pages) is being read in packets of 13, every page with the same gates, and the run stops early
if quality slips. No results yet.

## Limits

One small folder (21 images) of plain-text pages; no diagrams or figures were tested, so the main value of a vision model
here (layout, diagrams) is untested. One marker (an AI partner). The OCR text is used as ground truth and has its own errors.

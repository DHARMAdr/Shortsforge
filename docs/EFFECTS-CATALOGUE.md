# Effects and transitions catalogue (v0.27)

One row per effect the **export** can render (`editor.py` `EFFECTS`, `TRANSITIONS`).
"Preview" says what you see in the editor window before exporting. The preview is always an
**approximation**; "Quick preview" / Export show the real result. Nothing here is faked: where the
window only shows a stand-in, the table says so.

How to read the columns: **Params** = what you can change (today every effect has fixed values, so "fixed").
**Works on** = what it is applied to (a video piece, or an effect clip placed on a Library row over a range).
**Cost** = how heavy it is to export (low / medium / high, rough, CPU encode).

## Effects

| Name | Icon | Params | Default | Works on | Preview in the window | Export | Cost |
|---|---|---|---|---|---|---|---|
| none | sparkles | - | - | piece, effect clip | - | no change | none |
| shake | sparkles | fixed | 8% bigger, wobbles a few percent | piece, effect clip | CSS move + 4% zoom (close) | scale + moving crop | low |
| zoom in | sparkles | fixed | 25% push over the clip | piece, effect clip | CSS scale (preview pushes at a fixed pace; export spreads it over the clip length) | scale (per frame) + crop | low |
| zoom out | sparkles | fixed | 25% pull over the clip | piece, effect clip | CSS scale (same note as zoom in) | scale (per frame) + crop | low |
| zoom punch | sparkles | fixed | quick pop at the start (22% in the export) | piece, effect clip | CSS pop (12%, repeats every second: **differs** from export) | scale expression, first 0.45 s | low |
| glitch | sparkles | fixed | red/blue shift + noise | piece, effect clip | CSS colour shift + jump (stand-in) | rgbashift + noise | medium |
| vhs | sparkles | fixed | colour shift + noise | piece, effect clip | CSS blur/colour + line overlay (stand-in) | rgbashift + noise + eq | medium |
| vignette | sparkles | fixed | dark rim | piece, effect clip | CSS overlay (close) | vignette filter | low |
| blur | sparkles | fixed | soft | piece, effect clip | CSS blur 4px (export is stronger: sigma 10) | gblur | low |
| sharpen | sparkles | fixed | crisper | piece, effect clip | CSS contrast only (stand-in, not true sharpening) | unsharp 5x5 | low |
| flash | sparkles | fixed | white flash at the start | piece, effect clip | CSS brightness, repeats every 2 s (**differs**: export flashes once) | eq brightness expression | low |
| pixelate | sparkles | fixed | blocks of about 14 px (export: about 12 px) | piece, effect clip | **canvas** blocks (v0.27; close, ignores zoom/pan keyframes) | scale down then up (neighbour) | low |
| film grain | sparkles | fixed | fine noise | piece, effect clip | CSS dot overlay (stand-in) | noise + eq | medium |
| mirror split | sparkles | fixed | left half mirrored to the right | piece, effect clip | **canvas** mirror (v0.27; close, ignores zoom/pan keyframes) | crop + hflip + hstack | medium |
| edge glow | sparkles | fixed | bright edges | piece, effect clip | CSS glow (stand-in) | edgedetect + blend | high |
| pulse | sparkles | fixed | gentle 3-6% beat | piece, effect clip | CSS scale 5% (close) | scale expression | low |
| spin in | sparkles | fixed | one full turn-in over 0.5 s in the export | piece, effect clip | CSS rotate from 90 degrees (**differs**: export spins a full turn) | rotate expression | medium |

## Transitions (between two pieces on the main row)

In the window (v0.27) the **new** piece is revealed in the same style during the overlap, because the
preview has one video player and cannot show two pieces at once (**stand-in, not a true blend**).
The export blends both pieces with ffmpeg `xfade`. Params: length (the "Transition length" box, seconds) and
type. Works on: the main row, from the second piece on. Cost: low-medium (the overlap is rendered twice).

| Name | Preview in the window | Export (xfade) |
|---|---|---|
| none | hard cut | cut |
| fade | new piece fades in | fade |
| dissolve | new piece fades in (same as fade in the window) | dissolve |
| fadeblack | new piece comes up from black | fadeblack |
| fadewhite | new piece comes down from white | fadewhite |
| slideleft | new piece slides in from the right | slideleft |
| slideright | new piece slides in from the left | slideright |
| slideup | new piece slides in from below | slideup |
| wipeleft | new piece is wiped in from the right | wipeleft |
| circleopen | new piece opens as a circle | circleopen |
| pixelize | blur + fade stand-in | pixelize |
| zoomin | new piece zooms in while fading | zoomin |

## Planned (not built, so nothing pretends to exist)

- Adjustable strength / speed for each effect, saved in undo/redo.
- A true two-piece cross-fade in the preview (keep the last frame of the old piece on a canvas).
- Real sharpen, grain and glow previews (canvas / WebGL).
- Effects on still images and on audio.

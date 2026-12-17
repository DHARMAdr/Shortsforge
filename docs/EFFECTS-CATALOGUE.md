# Effects and transitions catalogue (v0.28)

One row per effect the **export** can render (`editor.py` `EFFECTS`, `TRANSITIONS`).
"Preview" says what you see in the editor window before exporting. The preview is always an
**approximation**; "Quick preview" / Export show the real result. Nothing here is faked: where the
window only shows a stand-in, the table says so.

How to read the columns: **Params** = what you can change (v0.28: **Strength**, 0.25 to 2, 1 = normal; set it in the Inspector for a piece, or for a Library effect clip).
**Works on** = what it is applied to (a video piece, or an effect clip placed on a Library row over a range).
**Cost** = how heavy it is to export (low / medium / high, rough, CPU encode).

## Effects

| Name | Icon | Params | Default | Works on | Preview in the window | Export | Cost |
|---|---|---|---|---|---|---|---|
| none | sparkles | - | - | piece, effect clip | - | no change | none |
| shake | sparkles | strength | 8% bigger, wobbles a few percent | piece, effect clip | CSS move + zoom, same numbers as the export | scale + moving crop | low |
| zoom in | sparkles | strength | 25% push over the clip | piece, effect clip | CSS scale over the clip length (matches export) | scale (per frame) + crop | low |
| zoom out | sparkles | strength | 25% pull over the clip | piece, effect clip | CSS scale over the clip length (matches export) | scale (per frame) + crop | low |
| zoom punch | sparkles | strength | quick pop at the start (22%) | piece, effect clip | CSS pop, first 0.45 s only (matches export) | scale expression | low |
| glitch | sparkles | strength | red/blue shift + noise | piece, effect clip | **real red/blue shift** (SVG filter, v0.28); no noise | rgbashift + noise | medium |
| vhs | sparkles | strength | colour shift + noise | piece, effect clip | red/blue shift (SVG) + scan lines; no noise | rgbashift + noise + eq | medium |
| vignette | sparkles | strength | dark rim | piece, effect clip | CSS overlay, size follows strength | vignette filter | low |
| blur | sparkles | strength | soft | piece, effect clip | CSS blur scaled to the preview size (matches export) | gblur | low |
| sharpen | sparkles | strength | crisper | piece, effect clip | **real sharpening** (SVG convolution, v0.28) | unsharp 5x5 | low |
| flash | sparkles | strength (clips) | white flash at the start | piece, effect clip | CSS brightness, once at the start (matches export) | piece: white fade-in 0.35 s; clip: eq brightness | low |
| pixelate | sparkles | strength | blocks of about 12 px at 1080 wide | piece, effect clip | **canvas** with the same number of blocks as the export | scale down then up (neighbour) | low |
| film grain | sparkles | strength | fine noise | piece, effect clip | real noise picture (SVG turbulence) that changes every frame | noise + eq | medium |
| mirror split | sparkles | none | left half mirrored to the right | piece, effect clip | **canvas** mirror (close, ignores zoom/pan keyframes) | crop + hflip + hstack | medium |
| edge glow | sparkles | strength | bright edges | piece, effect clip | **edge detect + blur + screen** (SVG, v0.28; close, not identical) | edgedetect + blend | high |
| pulse | sparkles | strength | gentle 3-6% beat | piece, effect clip | CSS scale (matches export) | scale expression | low |
| spin in | sparkles | none | one full turn-in over 0.5 s | piece, effect clip | CSS full turn over 0.5 s (matches export) | rotate expression | medium |
| rgb split | sparkles | strength | red and blue channels slide apart (v0.29.2) | piece, effect clip | SVG red/blue shift (matches export) | rgbashift | low |

## Transitions (between two pieces on the main row)

In the window (v0.28) a second silent player shows the **old** piece underneath while the **new** piece is revealed on top
in the transition's style, so fade / dissolve are a true cross-fade and slides / wipes / circle show both pieces.
Only the old piece's filter and zoom are copied (not its effects or keyframes), and the slides move only the new piece.
The export blends both pieces with ffmpeg `xfade`. Params: length (the "Transition length" box, seconds) and
type. Works on: the main row, from the second piece on. Cost: low-medium (the overlap is rendered twice).

| Name | Preview in the window | Export (xfade) |
|---|---|---|
| none | hard cut | cut |
| fade | true cross-fade | fade |
| dissolve | true cross-fade (same as fade in the window) | dissolve |
| fadeblack | old piece goes dark, then new piece comes up | fadeblack |
| fadewhite | old piece goes white, then new piece comes down | fadewhite |
| light leak | a warm light sweeps diagonally across while the two pieces dissolve, burning toward white at the middle (own recipe, not copied code) | light leak |
| slideleft | new piece slides in from the right | slideleft |
| slideright | new piece slides in from the left | slideright |
| slideup | new piece slides in from below | slideup |
| wipeleft | new piece is wiped in from the right | wipeleft |
| circleopen | new piece opens as a circle | circleopen |
| pixelize | blur + fade stand-in | pixelize |
| zoomin | new piece zooms in while fading | zoomin |

## Planned (not built, so nothing pretends to exist)

- Noise for glitch / vhs in the preview.
- Copy the old piece's effects and keyframes into the cross-fade.
- Strength saved as a keyframe over time.
- Effects on still images and on audio.

## v0.29.2 filters (colour grades, own recipes)
bleach bypass, teal orange, cyberpunk, golden hour, noir, moody, winter cool, vaporwave, high contrast mono, mint haze, retro 70s, dusk. Export: an ffmpeg chain in `editor.py FILTERS`; preview: a CSS stand-in in `editor.js CSS`.

/* The Room (the start screen): where each object sits in the painting (scene/room.webp, 941x1672), as rects in the
   painting's own 0..1 units: x, y = the top-left corner, w, h = the size. One per station; they never overlap
   (tests/test_chamber_room.py). On a 360x780 phone the painting covers the screen and shows x .09 to .91 of it.
   grow: [x0, x1] = when the top bar hides most of the object (the dome), its tap area hangs below the bar in this column,
   which is free of the other objects. */
export const HOTSPOTS = [
  { id: "horo", x: .22, y: .02, w: .56, h: .095, grow: [.40, .60] },   // the star dome
  { id: "moon", x: .16, y: .125, w: .22, h: .16 },     // the moon window
  { id: "num", x: .61, y: .145, w: .30, h: .19 },      // the armillary sphere
  { id: "aura", x: .07, y: .29, w: .21, h: .275 },     // the mirror
  { id: "sphere", x: .40, y: .355, w: .21, h: .145 },  // the crystal ball
  { id: "dream", x: .65, y: .365, w: .31, h: .23 },    // the book on its lectern
  { id: "tarot", x: .02, y: .59, w: .36, h: .19 },     // the tarot table
  { id: "advisor", x: .40, y: .615, w: .21, h: .18 },  // the tall candle
  { id: "coffee", x: .66, y: .61, w: .32, h: .17 },    // the coffee cup
  { id: "chart", x: .02, y: .80, w: .44, h: .155 },    // the star-chart scroll
  { id: "gift", x: .63, y: .79, w: .35, h: .165 },     // the chest
];

/* the idle life, in the same units: candle flames (s = size), soft glows (c = colour) */
export const FLAMES = [
  { x: .505, y: .621, s: 1.4 }, { x: .258, y: .588, s: 1 }, { x: .421, y: .754, s: .8 }, { x: .452, y: .741, s: .8 }, { x: .557, y: .750, s: .8 },
  { x: .404, y: .322, s: .6 }, { x: .574, y: .278, s: .6 }, { x: .315, y: .456, s: .6 }, { x: .356, y: .463, s: .6 }, { x: .917, y: .323, s: .6 },
];
export const GLOWS = [
  { x: .507, y: .413, s: 1.6, c: "violet" },   // the crystal ball
  { x: .757, y: .227, s: 1, c: "gold" },       // the armillary's heart
  { x: .81, y: .86, s: 1.2, c: "gold" },       // the chest's seam
];
export const SKY = { x: .14, y: .004, w: .72, h: .095 };   // where the dome's stars twinkle

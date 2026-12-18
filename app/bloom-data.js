// Bloom: style library, colour schemes, planter shapes, and the making
// knowledge base (print technology, plastics, real parts). House-agnostic.
// Styles are parameter sets; new bouquet references add new entries here.

// Dec 16 2026 trend research (Rebecca Louise Law, Jeff Leatham, Thierry Boutemy, Met Gala 2025/2026 florals, Native Poppy,
// DRIFT, Azuma Makoto, Tiffany pond lily, Kim Da-jung). Each style builds its SILHOUETTE first (form), then places
// species-true flowers on it, with buds and half-open heads mixed in and only a share of heads lit.
export const STYLES = {
  plume: {label: 'Orchid plume (Boutemy, Bottega Veneta)', mass: .42, massMix: {orchid: .4, peony: .3, ruffle: .3}, form: 'plume', mix: {orchid: .85, blossom: .15}, density: 1, leaves: 0, lean: 0, palette: 'blush', lightShare: .14, wood: '#4a3a30'},
  branch: {label: 'Ink-wash branch (Seoul, ikebana line)', mass: .42, massMix: {blossom: .45, peony: .35, ruffle: .2}, form: 'branch', mix: {blossom: .9, cosmos: .1}, density: 1.4, leaves: 0, lean: 0, palette: 'ink', lightShare: .12, wood: '#2b2421'},
  wisteria: {label: 'Wisteria canopy (Met Gala 2026)', mass: .42, massMix: {hydrangea: .45, peony: .3, blossom: .25}, form: 'wisteria', mix: {raceme: 1}, density: 1, leaves: 0, lean: 0, palette: 'wisteria', lightShare: .12, wood: '#4b3b31'},
  cascade: {label: 'Monochrome cascade (Jeff Leatham)', mass: .42, massMix: {peony: .5, orchid: .3, ruffle: .2}, form: 'cascade', mix: {orchid: .7, peony: .3}, density: 1, leaves: 0, lean: 0, palette: 'amethyst', lightShare: .16, wood: '#3a2a35'},
  rise: {label: 'Narcissus constellation (Met Gala 2025)', mass: .68, massMix: {narcissus: .45, tulip: .3, ruffle: .25}, form: 'rise', mix: {narcissus: .85, tulip: .15}, density: 1.1, leaves: .35, lean: 0, palette: 'narcissus', lightShare: .15},
  giant: {label: 'Giant blooms (Grand Palais, Loewe)', mass: .55, massMix: {peony: .4, ruffle: .3, poppy: .3}, form: 'giant', oversize: 2.2, mix: {tulip: .4, peony: .35, poppy: .25}, density: 1, leaves: .6, lean: 0, palette: 'calyx', lightShare: .5},
  drift: {label: 'Meadow drift (Native Poppy)', mass: .55, massMix: {cosmos: .3, ruffle: .3, peony: .2, allium: .2}, form: 'drift', mix: {cosmos: .35, allium: .15, ruffle: .2, lace: .18, tulip: .12}, crest: 'allium', density: 1, leaves: .5, lean: 0, palette: 'meadow', lightShare: .12},
  peony: {label: 'Old-master peonies', form: 'bouquet', low: .6, tall: ['lace'], massMix: {low: {peony: .4, ruffle: .4, hydrangea: .2}, mid: {peony: .65, ruffle: .35}, top: {peony: .8, ruffle: .2}}, mix: {peony: .7, ruffle: .18, lace: .12}, density: 1, leaves: .7, lean: 0, palette: 'dutch', lightShare: .2},
  tulips: {label: 'Massed tulips, one colour', form: 'bouquet', low: .62, mix: {tulip: 1}, density: 1.2, leaves: .9, lean: .15, palette: 'tulip', lightShare: .2},
  // From Julianna's reference photo (Dec 14 2026): a low lush mound of hydrangea, poppies and ruffled roses,
  // airy lace flowers on tall thin stems above, bare curling twigs, ivy vines spilling over the edge.
  garden: {label: 'Lush garden (your photo)', form: 'bouquet', massMix: {low: {hydrangea: .4, ruffle: .3, poppy: .15, spray: .15}, mid: {poppy: .35, ruffle: .35, hydrangea: .15, spray: .15}, top: {poppy: .45, ruffle: .4, spray: .15}}, mix: {hydrangea: .3, poppy: .2, ruffle: .22, lace: .16, spray: .12}, density: 1.7, leaves: 1, lean: .2,
    low: .58, tall: ['lace'], twigs: 5, vines: 4, palette: 'studio', lightShare: .2},
};
export const STYLE_ORDER = ['garden', ...Object.keys(STYLES).filter(k => k !== 'garden')];

export const PALETTES = {
  blush: {label: 'Blush orchid', petals: ['#e3adc4', '#c97a9e', '#f0c9d6', '#9b597d'], centers: '#fff1d6', leaves: '#65705a'},
  ink: {label: 'Ink and blush', petals: ['#e58fa3', '#f2b8c4', '#d8708a', '#f7d3da'], centers: '#fff4dc', leaves: '#6a6156'},
  wisteria: {label: 'Wisteria lilac', petals: ['#b49ad6', '#9479c4', '#d6c3ea', '#8463b8'], centers: '#fbf3ff', leaves: '#78866e'},
  amethyst: {label: 'Monochrome amethyst', petals: ['#f2d8ee', '#daa7dc', '#ac6bb0', '#6f3c77'], centers: '#ffe3f6', leaves: '#441f49'},
  narcissus: {label: 'Narcissus gold', petals: ['#f3c443', '#f7d678', '#e9a92a', '#fbf1d8'], centers: '#e0701f', leaves: '#4f5a3c'},
  calyx: {label: 'Coral calyx', petals: ['#efdcc7', '#f0aa97', '#da7688', '#9166a1'], centers: '#fff0c8', leaves: '#747e66'},
  meadow: {label: 'Soft meadow', petals: ['#ede4ce', '#d9a5ad', '#d8bc76', '#8d8aab'], centers: '#f7e7a8', leaves: '#727b58'},
  dutch: {label: 'Dutch old master', petals: ['#f3ccd5', '#cc718b', '#f1af82', '#aa4f53', '#f6efe4'], centers: '#ffe3a8', leaves: '#748768'},
  tulip: {label: 'Parrot tulip coral', petals: ['#f08155', '#f6b49a', '#d9573a', '#fbe1d3'], centers: '#ffd27a', leaves: '#6f8a5a'},
  studio: {label: 'Studio garden (your photo)', petals: ['#ff8a6b', '#ffb733', '#f4ecd6', '#ff5b3a', '#e9a6c9'], byType: {hydrangea: '#cfe0a4', lace: '#f5f1e2'}, centers: '#ffe9a8', leaves: '#55803f'},
  moon: {label: 'Moonlit white', petals: ['#f4f1ea', '#e8eef5', '#fdf6e9'], centers: '#ffe9b8', leaves: '#d9e7dd'},
  seaglass: {label: 'Sea glass', petals: ['#33c4b8', '#4f9fe0', '#7fdcc0'], centers: '#e8fbff', leaves: '#2fa88f'},
  quartz: {label: 'Rose quartz and amber', petals: ['#ee7f9e', '#f5a77a', '#d95c86'], centers: '#ffb347', leaves: '#a5d6b6'},
};

export const PLANTERS = {
  urn: {label: 'Urn', profile: t => .62 + .42 * Math.sin(t * Math.PI * .9) - .12 * t},
  cylinder: {label: 'Cylinder', profile: () => 1},
  bowl: {label: 'Low bowl', profile: t => .55 + .45 * Math.sin(t * Math.PI * .5)},
  taper: {label: 'Tapered', profile: t => .72 + .28 * t},
};
export const PLANTER_COLORS = {bone: '#ece5d8', sand: '#d8c3a0', clay: '#b9714f', moss: '#6f7d5c', ink: '#2f3134', mist: '#dfe6ea'};

// Largest single printed piece. 240 mm fits a common 256 mm desktop bed with
// margin; print-service trays are larger, so this is the conservative limit.
export const BED_MM = 240;
export const FT_MM = 304.8;
export const SPINE_BORE_MM = 6.9; // 1/4 in (6.35 mm) aluminium spine + slide clearance
export const PETAL_MM = 1.6;

// Real parts, checked on the sellers' pages Dec 2026.
export const PARTS = {
  pixel: {name: 'NeoPixel RGBW Mini Button PCB, pack of 10 (Adafruit 4776)', url: 'https://www.adafruit.com/product/4776', each: 4.95,
    why: 'One per light. 9.1 mm round, so it hides inside a flower centre. Each is addressed on its own, so every flower can have its own colour. 5 V, about 75 mA at full white.'},
  wire: {name: 'Silicone 4-wire ribbon, 28 AWG, 1 m (Adafruit 3891)', url: 'https://www.adafruit.com/product/3891', each: 1.95,
    why: 'Runs inside each stem spine: power, ground, signal up, signal back down. Very flexible, 1.2 mm per wire.'},
  spine: {name: 'Aluminium tube 1/4 in, 36 in long, pack of 5 (K&S 1113)', url: 'https://ksmetals.com/products/alt01436-1-4', each: 19.99,
    why: 'The hidden backbone of every stem. Soft enough to bend into the stem curve by hand; wires run inside it (5.6 mm inside).'},
  plug: {name: '4-pin JST SM plug and socket pair (Adafruit 578)', url: 'https://www.adafruit.com/products/578', each: 1.5,
    why: 'One per lit stem, inside the base, so each stem unplugs on its own for moving or repair.'},
  driver: {name: 'Mini Sparkle Motion Wi-Fi light controller (Adafruit 6160)', url: 'https://www.adafruit.com/product/6160', each: 18.95,
    why: 'Runs the free WLED app, so the sculpture dims and changes colour from a phone. Sits in the steel base.'},
  supplySmall: {name: 'Raspberry Pi 27 W USB-C power supply, 5.1 V 5 A (Adafruit 5814)', url: 'https://www.adafruit.com/product/5814', each: 14.04,
    why: 'Plugs straight into the controller. Enough for up to about 40 lights at full white.'},
  supplyBig: {name: '5 V 10 A power supply (Adafruit 658)', url: 'https://www.adafruit.com/product/658', each: 29.95,
    why: 'For more than about 40 lights. Power goes straight to the light chain, not through the controller. One per 110 lights.'},
};

export const MAKING = {
  print: [
    'Best: PolyJet printing (Stratasys J850 class), ordered from a print service. It blends clear and white resin drop by drop, so one piece can fade from milky to clear colour. That is the fade in this tool. Its "matte" setting gives every surface the soft finish of a petal.',
    'Budget: a desktop printer with translucent matte PETG. Each piece prints in one plastic, so the fade becomes steps from cloudy to clear, piece by piece.',
    'Resin printers make crisp clear parts, but in one material per print, and they yellow in sunlight. Not the first choice here.',
  ],
  plastic: 'Matte, not glossy, like a flower. Clear parts are tinted; milky parts are the same colour blended with white, so the light glows instead of showing the bulb.',
  assembly: [
    'Each stem has a 1/4 in aluminium spine, bent to the stem curve. Printed stem pieces (numbered, none longer than 240 mm) slide onto it in order.',
    'The flower head presses onto the top of the spine, and its light sits inside the flower centre. Leaves clip around the stem.',
    'The wires stay one unbroken run inside the spine down to a plug in the base. The plastic pieces come apart; the wiring has no contacts at each joint, so there is nothing at the joints to fail.',
    'The base is a black steel box the size of the bloom box, made by a metal fabricator. Its top plate has a hole for each stem. The controller and power supply go inside by hand, then each stem plugs in.',
  ],
  repair: 'A broken petal, leaf or stem piece is reprinted from its numbered file and slid or clipped back on. To pull a whole stem, unplug it in the base.',
  transport: 'Unplug each stem in the base, lift it out, and pack stems and heads in foam. The base travels with the electronics inside.',
  click: 'Your click-together idea, made safer: the plastic pieces still come apart for repair, sliding and pressing together on the spine. What usually fails is passing power through every joint, so the power runs on one unbroken wire instead.',
  risk: 'Test one full-length stem first. Adafruit rates these lights for about 6 in of wire between lights, and here each light sits several feet up its stem. If a stem flickers, the fix is a small signal booster at each stem plug.',
};

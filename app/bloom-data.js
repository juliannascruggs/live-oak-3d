// Bloom: style library, colour schemes, planter shapes, and the making
// knowledge base (print technology, plastics, real parts). House-agnostic.
// Styles are parameter sets; new bouquet references add new entries here.

export const STYLES = {
  // From Julianna's reference photo (Dec 14 2026): a low lush mound of hydrangea, poppies and ruffled roses,
  // airy lace flowers on tall thin stems above, bare curling twigs, ivy vines spilling over the edge.
  garden: {label: 'Lush garden (your photo)', mix: {hydrangea: .3, poppy: .2, ruffle: .22, lace: .16, spray: .12}, density: 1.7, leaves: 1, lean: .2,
    low: .55, tall: ['lace'], twigs: 5, vines: 4, palette: 'studio'},
  abundant: {label: 'Abundant, old-master', mix: {cup: .45, star: .15, orb: .15, spray: .25}, density: 1.2, leaves: .6, lean: .25},
  ikebana: {label: 'Ikebana line', mix: {cup: .25, star: .4, calla: .35}, density: .55, leaves: .35, lean: .85},
  meadow: {label: 'Wild meadow', mix: {spray: .45, star: .25, orb: .3}, density: 1.05, leaves: .5, lean: .45},
  mass: {label: 'One bloom, massed', mix: {cup: 1}, density: 1.3, leaves: .2, lean: .15},
  tropical: {label: 'Tropical', mix: {calla: .4, star: .35, orb: .1, spray: .15}, density: .8, leaves: 1, lean: .5},
};
export const STYLE_ORDER = Object.keys(STYLES);

export const PALETTES = {
  studio: {label: 'Studio garden (your photo)', petals: ['#ff8a6b', '#ffb733', '#f4ecd6', '#ff5b3a', '#e9a6c9'], byType: {hydrangea: '#cfe0a4', lace: '#f5f1e2'}, centers: '#ffe9a8', leaves: '#55803f'},
  quartz: {label: 'Rose quartz and amber', petals: ['#ee7f9e', '#f5a77a', '#d95c86'], centers: '#ffb347', leaves: '#a5d6b6'},
  seaglass: {label: 'Sea glass', petals: ['#33c4b8', '#4f9fe0', '#7fdcc0'], centers: '#e8fbff', leaves: '#2fa88f'},
  orchid: {label: 'Ultraviolet orchid', petals: ['#b48cf2', '#e08ff0', '#8d86f5'], centers: '#ffd1f7', leaves: '#a9c8e8'},
  ember: {label: 'Ember', petals: ['#ff7a3d', '#ffb03b', '#e8483b'], centers: '#ffe6a3', leaves: '#c9d98f'},
  moon: {label: 'Moonlit white', petals: ['#f4f1ea', '#e8eef5', '#fdf6e9'], centers: '#ffe9b8', leaves: '#d9e7dd'},
  garden: {label: 'Botanical brights', petals: ['#ff6f91', '#ffc75f', '#c34a8f'], centers: '#fff1a8', leaves: '#5fbf77'},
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

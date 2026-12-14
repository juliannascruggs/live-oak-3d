// Anthesis: style library, colour schemes and the lighting knowledge base.
// House-agnostic. Styles are parameter sets distilled from reference
// arrangements; new references add new entries here.

export const STYLES = {
  abundant: {label: 'Abundant, old-master', mix: {cup: .45, star: .15, orb: .15, spray: .25}, density: 1.2, leaves: .6, lean: .25},
  ikebana: {label: 'Ikebana line', mix: {cup: .25, star: .4, calla: .35}, density: .55, leaves: .35, lean: .85},
  meadow: {label: 'Wild meadow', mix: {spray: .45, star: .25, orb: .3}, density: 1.05, leaves: .5, lean: .45},
  mass: {label: 'One bloom, massed', mix: {cup: 1}, density: 1.3, leaves: .2, lean: .15},
  tropical: {label: 'Tropical', mix: {calla: .4, star: .35, orb: .1, spray: .15}, density: .8, leaves: 1, lean: .5},
};

export const PALETTES = {
  quartz: {label: 'Rose quartz and amber', petals: ['#ee7f9e', '#f5a77a', '#d95c86'], centers: '#ffb347', stems: '#d7e8cf', leaves: '#a5d6b6'},
  seaglass: {label: 'Sea glass', petals: ['#33c4b8', '#4f9fe0', '#7fdcc0'], centers: '#e8fbff', stems: '#bfe8dc', leaves: '#2fa88f'},
  orchid: {label: 'Ultraviolet orchid', petals: ['#b48cf2', '#e08ff0', '#8d86f5'], centers: '#ffd1f7', stems: '#d9d2f2', leaves: '#a9c8e8'},
  ember: {label: 'Ember', petals: ['#ff7a3d', '#ffb03b', '#e8483b'], centers: '#ffe6a3', stems: '#f2dcc0', leaves: '#c9d98f'},
  moon: {label: 'Moonlit white', petals: ['#f4f1ea', '#e8eef5', '#fdf6e9'], centers: '#ffe9b8', stems: '#eef3ef', leaves: '#d9e7dd'},
  garden: {label: 'Botanical brights', petals: ['#ff6f91', '#ffc75f', '#c34a8f'], centers: '#fff1a8', stems: '#a9d6a0', leaves: '#5fbf77'},
};

// Largest single printed piece, in inches (common 256 mm printer bed).
export const PRINT_BED_IN = 10;

export const LIGHT_SYSTEMS = {
  click: {
    label: 'Click-together lit pieces',
    short: 'Every stem piece carries power through magnetic contacts at its joints, and each flower head has its own small LED sealed behind cloudy plastic. Pieces click in place and pop out for repair.',
    ledWatts: .3,
    parts: [
      'Magnetic pogo-pin connectors, 3 or 4 contacts, one pair per joint (for example Adafruit 5358): power, ground and a data line. They only connect the right way round.',
      'Addressable RGB LEDs (WS2812B or SK6812 class) on a small round board inside each flower head, up to about 0.3 W each at full white.',
      'A printed twist-lock collar at every joint carries the weight; the magnets only make the electrical contact.',
      'One 5 V power supply and a small Wi-Fi controller (ESP32 running WLED) hidden in the base for dimming and colour scenes.',
    ],
    repair: 'A broken flower head or stem piece unclips and a reprint clicks in. No rewiring.',
    transport: 'Ships as labelled modules in foam. Nothing is glued, so it can be unpacked and reassembled on site.',
  },
  threaded: {
    label: 'Wire threaded through the stems',
    short: 'Each stem is printed hollow. One flexible LED filament or thin LED strand runs up the centre tube, with a light at each flower head.',
    ledWatts: .3,
    parts: [
      'Hollow stem pieces with an 8 to 10 mm centre tube, keyed so they slide over the wire in order.',
      'Flexible LED filament (Adafruit "nOOds", 3 V, 130 mm to 1.2 m lengths) or a thin addressable LED strand.',
      'A 5 V power supply and controller in the base.',
    ],
    repair: 'To replace a broken piece, slide that stem off its wire and rethread it. Slower than click-together, but cheaper to build.',
    transport: 'Stems stay strung on their wires, so move each stem as one unit.',
  },
  piped: {
    label: 'Light carried up from the base',
    short: 'All the electronics stay in the base. Side-glow fibre optic or clear printed light rods carry the light up the stems and into the flowers.',
    ledWatts: 1,
    parts: [
      'Side-glow fibre optic strands (1.5 to 2.5 mm) or clear resin light rods inside each stem.',
      'One LED per stem bundle in the base, up to about 1 W each, with the power supply and controller.',
    ],
    repair: 'Flowers and stems contain no electronics, so any broken piece is just a reprint.',
    transport: 'The safest to move. Note that fibre glow reads best in a dim room.',
  },
};

export const PLASTICS = {
  clear: {label: 'Clear colour', note: 'Tinted translucent PETG or resin, printed smooth'},
  cloudy: {label: 'Cloudy', note: 'Frosted natural PETG or matte resin, diffuses the LEDs'},
  mixed: {label: 'Mix', note: 'Outer petals clear, inner petals cloudy'},
};

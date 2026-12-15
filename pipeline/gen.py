"""Generator for the 8K Wallpapers Hub nightly batch.

Rebuilt 2026-12-15 after a workspace reset wiped the original gen1210.py.
Behaviour it reproduces:
  - reads the live manifest, works out the next free w number per category
  - allocates a nightly cap (default 100) smallest-first across the 12 categories
  - writes one prompt per image as <id>\t<cat>\t<w>\t<prompt> lines to the output tsv

Usage:
  python3 gen.py --manifest /tmp/mlive.json --out /tmp/g<DATE>/p.tsv [--cap 100]
"""
import argparse
import csv
import json
import random

CAP_DEFAULT = 100

PREFIX = 'Ultra detailed premium phone wallpaper, vertical 9:16, no text, no watermark. '

SUBJECTS = {
    'abstract': [
        'fluid marble swirls in midnight blue and gold leaf veins, glossy ultra detailed',
        'geometric low poly crystal landscape glowing in cyan and magenta, dark background',
        'ferrofluid spikes rising in a black pool with rainbow reflections, macro',
        'overlapping translucent color gradient circles in sunset orange and pink, soft grain, minimal',
        'electric lightning fractal branches in blue on pure black, long exposure',
        'liquid mercury droplets bouncing on a matte lavender surface, soft studio light',
        'holographic foil crumpled texture in pink, silver and teal, close up',
        'flowing aurora ribbons of green and purple light drawn on black, smooth gradients',
        'sand dune patterns carved in layered paper, deep red and burgundy, soft shadows',
        'glowing neon grid tunnel receding to a vanishing point, synthwave purple and cyan',
        'golden smoke ribbons curling on a black background, lit from one side, high contrast',
        'polished chrome liquid sphere resting on a mirror floor, studio reflections',
    ],
    'anime': [
        'breathtaking anime illustration of a girl with an umbrella in a flooded train station, soft blue reflections, calm mood',
        'breathtaking anime illustration of a wizard boy casting a spell in an ancient library, floating golden runes',
        'breathtaking anime illustration of a fox spirit girl in a lantern festival at night, warm orange glow',
        'breathtaking anime illustration of two friends on bicycles down a coastal road at summer noon, blue sky, huge clouds',
        'breathtaking anime illustration of a lone swordsman on a cliff above a sea of clouds at sunrise',
        'breathtaking anime illustration of a rooftop garden above a neon city at dusk, rain in the air',
        'breathtaking anime illustration of a samurai standing before a torii gate in falling cherry blossom',
        'breathtaking anime illustration of a small ramen shop in a snowy alley, warm light spilling out',
        'breathtaking anime illustration of a giant dragon circling a floating island with waterfalls',
        'breathtaking anime illustration of a night train crossing a bridge under a full moon',
    ],
    'cars': [
        'a vintage convertible in a tunnel at golden hour, photorealistic cinematic',
        'a matte black supercar parked in a wet neon city street at night, reflections',
        'a rally car sliding through a snowy forest corner, motion blur, headlights on',
        'a classic muscle car on a desert highway at sunset, long shadows',
        'a hypercar on a mountain pass road above the clouds, dawn light',
        'a tuned drift car with tyre smoke under floodlights, night, dramatic',
        'a vintage grand tourer on an alpine road in autumn, warm light',
        'a race car in a pit lane at dusk, mechanics silhouetted, cinematic',
        'a low pickup truck on a beach at sunset, sand spray, backlit',
        'a chrome sports car reflected in a mirror-wet salt flat at sunrise',
    ],
    'nature': [
        'a mountain valley at sunrise with low fog between pine ridges',
        'a turquoise glacial lake reflecting snow peaks, still water, dawn',
        'a redwood forest floor with shafts of morning light through mist',
        'a wildflower meadow on a hillside above the sea, golden hour',
        'a waterfall dropping into a mossy basalt gorge, long exposure',
        'a lavender field under a storm sky with a break of sunlight',
        'a coral reef seen from just under the surface, sunbeams, clear water',
        'an autumn birch forest with a misty path, warm fallen leaves',
        'a rocky coastline with big waves at sunset, spray backlit',
        'a frozen lake with cracked ice patterns and distant peaks at dusk',
    ],
    'space': [
        'an astronaut floating above the earth limb, sunrise rim light, deep black space',
        'a ringed planet rising over a rocky moon horizon, distant star field',
        'a nebula in teal and orange with dark dust lanes, deep field',
        'a comet streaking over a mountain lake at night, milky way overhead',
        'a black hole with a bright accretion disc bending light around it',
        'two moons over an alien desert plain, long shadows, dusk',
        'a space station silhouette against the sun, lens flare, orbital view',
        'a spiral galaxy seen from a frozen planet surface, aurora above',
        'an asteroid field with a distant blue star, volumetric dust',
        'a lunar base dome under an earthrise, crisp shadows, cinematic',
    ],
    'motorcycle': [
        'a cafe racer motorcycle on a wet city street at night, neon reflections',
        'a scrambler motorcycle on a gravel mountain road at sunrise',
        'a sport bike leaning into a mountain corner, motion blur, golden hour',
        'a touring motorcycle loaded with luggage on a desert highway at dusk',
        'a dirt bike mid jump over a dusty ridge, backlit dust cloud',
        'a classic motorcycle parked by a wooden pier at sunset, calm water',
        'a futuristic electric motorcycle in a lit tunnel, long exposure light trails',
        'a motorcycle rider silhouette on a ridge above the clouds at dawn',
        'a vintage motorcycle with sidecar on a snowy alpine pass',
        'a cruiser motorcycle on a coastal road with ocean spray, low sun',
    ],
    'bicycle': [
        'a road bicycle leaning against a stone wall on a mountain pass at sunrise',
        'a gravel bicycle on a forest track with morning mist between trees',
        'a vintage bicycle with a wicker basket on a cobbled European street at dusk',
        'a mountain bike on a rocky ridge trail above a valley, golden hour',
        'a city bicycle parked by a canal with reflections and warm lamps',
        'a bicycle wheel close up with water droplets on the spokes, backlit',
        'a cyclist silhouette climbing a switchback road at dawn, long shadows',
        'a bicycle on a wooden bridge over a mountain stream in autumn',
        'a touring bicycle loaded with panniers on a desert road at sunset',
        'a bicycle in a snowy village lane with warm window light',
    ],
    'fire': [
        'a burning sword planted in cracked volcanic rock during a storm',
        'a single flame on a candle in a dark cave, warm glow on wet stone',
        'molten metal being poured in a foundry, sparks flying, dark background',
        'a fire dancer spinning flames on a beach at night, long exposure',
        'a campfire in a snowy forest clearing at night, embers rising',
        'a burning rose with embers drifting, black background, macro',
        'a wildfire ridge line at dusk with smoke layers lit orange',
        'a forge with glowing coals and a hammer resting on the anvil',
        'lava flowing into the sea at night, steam and glow',
        'a lantern festival release at night, hundreds of warm lights rising',
    ],
    'sports': [
        'a basketball player dunking at sunset on an outdoor court, backlit dust',
        'a surfer carving a big wave at golden hour, spray backlit',
        'a boxer wrapping hands in a dark gym, single hard light',
        'a sprinter exploding off the blocks in a stadium at night',
        'a climber on an overhanging rock face above the sea, morning light',
        'a weightlifter mid deadlift in a dark gym with chalk dust in the air',
        'a martial artist mid kick on a rooftop at dusk, city behind',
        'a rugby player running through rain under floodlights',
        'a cyclist climbing a steep alpine road in the fog, effort visible',
        'a swimmer diving into a dark pool, splash frozen, overhead light',
    ],
    'animals': [
        'a wolf standing on a mossy rock in a misty forest at dawn',
        'a great white shark gliding through a sunlit kelp forest',
        'a red fox in autumn leaves with warm low sunlight',
        'an elephant walking across a dusty plain at sunset, backlit',
        'a peacock displaying on a misty hillside at sunrise',
        'a snow leopard on a rocky ledge above a valley, cold light',
        'a horse running through shallow water at golden hour, spray',
        'a moose standing in a still lake at dawn with mist',
        'a lynx sitting in tall grass with a soft rim light',
        'an eagle banking over a mountain ridge, feathers lit from behind',
    ],
    'cities': [
        'a neon city street in the rain at night with reflections and umbrellas',
        'a skyline at sunset seen from a rooftop, warm haze between towers',
        'a narrow old town street with warm lamps and wet cobbles at dusk',
        'a harbour bridge at blue hour with city lights reflecting in the water',
        'a European cathedral square at sunrise, long shadows, empty',
        'a rooftop view of a dense city at night, lights to the horizon',
        'a canal city at dusk with boats and warm window light',
        'a modern metro station interior with light streaks from a passing train',
        'a hilltop town above the clouds at sunrise, warm stone',
        'a desert city skyline at dusk with mountains behind',
    ],
    'minimal': [
        'a single smooth stone on still water with soft concentric ripples',
        'a large soft gradient sphere on a plain surface, studio light, minimal',
        'a thin line of sunlight across a dark plaster wall',
        'a lone tree silhouette on a plain white snow field, minimal',
        'an arch and a sphere in a pastel room, soft shadows, minimal',
        'a single wave crest against a clear sky, minimal composition',
        'a small figure walking through a huge empty concrete hall',
        'a paper plane on a plain background with a long shadow',
        'a single drop falling into still water, macro, dark background',
        'a monochrome dune ridge line against a pale sky, minimal',
    ],
}

STYLE_TAIL = ', photorealistic cinematic'
NO_TAIL = {'anime'}

# Brand safety: vehicles must render as generic, unbranded silhouettes.
NO_BRAND = {
    'cars': ', generic unbranded car with plain bodywork, no badges, no emblem, no logo, no sponsor livery, no racing decals, no readable lettering, no recognisable model-specific design',
    'motorcycle': ', generic unbranded motorcycle with plain bodywork and plain tank, no badges, no emblem, no logo, no tank graphics, no readable lettering, no recognisable model-specific design',
    'bicycle': ', this is a pedal bicycle not a motorcycle and not a scooter, visible pedals chain and thin frame tubes, no engine, generic unbranded frame, no badges, no emblem, no logo, no readable lettering',
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--cap', type=int, default=CAP_DEFAULT)
    ap.add_argument('--seed', type=int, default=None)
    args = ap.parse_args()

    m = json.load(open(args.manifest))
    cats = m['categories']
    next_w = {}
    counts = {}
    labels = {}
    for c in cats:
        cid = c['id']
        labels[cid] = c.get('label') or c.get('catLabel') or cid.title()
        walls = c.get('walls', [])
        counts[cid] = len(walls)
        top = 0
        for w in walls:
            n = str(w.get('name', '')).lstrip('w')
            if n.isdigit():
                top = max(top, int(n))
        next_w[cid] = top + 1

    # smallest-first round robin
    order = sorted(counts, key=lambda k: (counts[k], k))
    alloc = {k: 0 for k in counts}
    i = 0
    while sum(alloc.values()) < args.cap:
        alloc[order[i % len(order)]] += 1
        i += 1

    rnd = random.Random(args.seed)
    out = []
    for cid in order:
        n = alloc[cid]
        bank = SUBJECTS[cid]
        picks = []
        while len(picks) < n:
            picks.extend(rnd.sample(bank, min(len(bank), n - len(picks))))
        for j, subj in enumerate(picks[:n]):
            w = next_w[cid] + j
            prompt = PREFIX + subj + NO_BRAND.get(cid, '') + ('' if cid in NO_TAIL else STYLE_TAIL)
            out.append((f'{cid}_{w}', cid, str(w), prompt))
    out.sort(key=lambda r: (r[1], int(r[2])))

    with open(args.out, 'w') as f:
        for r in out:
            f.write('\t'.join(r) + '\n')
    print('total', len(out), dict(sorted(alloc.items())))
    print('next', dict(sorted(next_w.items())))


if __name__ == '__main__':
    main()

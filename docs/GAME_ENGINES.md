# Game engines mining (Lane H) — what earned, what was rejected

Original stdlib implementation in `gamefx.py` (Orb Drop physics arcade:
server-authoritative deterministic sim, canvas playback, pooled
particles, synthesized SFX, home glow post layer). Nothing vendored,
no heavy deps — the Sprite serves one Python file; a WebGL engine
bundle cannot earn its weight here. Licence recorded as fact per
owner law, never a port blocker. HEADs at mining, 2026-12-29.

| Repo | HEAD | Verdict |
|---|---|---|
| Donchitos/Claude-Code-Game-Studios | abc0de79d6ce | USED shape: game-studio discipline — core loop first (aim→drop→bounce→bin→payout), failing-first tests, honest odds measured not asserted. REJECTED: agent-studio scaffolding; Devon has her own runtime |
| mrdoob/three.js | 6b5476eac1df | REJECTED as dep (~600KB+ WebGL engine for a 2D peg board; home already has raw WebGL). USED shape: scene = data, render loop separate from simulation |
| pmndrs/react-three-fiber | d23a8b4b6415 | REJECTED: React reconciler for three; no React in Canary, declarative scene buys nothing for one canvas |
| BabylonJS/Babylon.js | 73cc47d2dfc3 | REJECTED as dep (multi-MB engine, physics plugins). USED shape: fixed-step physics + render interpolation split |
| pixijs/pixijs | faa85b9db465 | USED shape: sprite batching mindset → pooled particles, additive glow sprite, one canvas. REJECTED as dep (WebGL renderer weight for 2D shapes we draw directly) |
| phaserjs/phaser | f23171b8caf4 | USED shape: scene lifecycle (aim/play/settle states), arcade-physics feel (restitution/friction constants tuned by measurement). REJECTED as dep (full framework + asset pipeline) |
| dimforge/rapier | 475caa3ff464 | USED shape: fixed timestep, sleeping bodies (settle detection ends the run), deterministic seeded sim. REJECTED as dep (WASM physics for one circle vs static pegs) |
| liabru/matter-js | b8ee71cd7f9b | USED shape: restitution + friction impulse model, depenetration. REJECTED as dep (our solver is ~40 lines, server-side in Python so payout is authoritative) |
| pmndrs/cannon-es | dd971c4a604a | USED shape: linear damping so terminal velocity stays sane. REJECTED: 3D rigid-body engine, no 3D bodies here |
| kripken/ammo.js | c8779e60159d | REJECTED: Bullet WASM port, megabytes for a peg board; nothing earned |
| nirholas/three-ws-retarget (Mixamo rig retarget) | 98a93b0b223d | USED shape: pose/animation as data mapped onto a canonical rig, crossfade between states — already landed for Devon Home avatar pose in motion.py; this lane adds the post layer over it. REJECTED as dep: no GLB/VRM asset pipeline on the Sprite, no Mixamo clips shipped |
| pixiv/three-vrm | d381848d37a6 | REJECTED as dep: VRM avatar loading needs three + model assets; home avatar is procedural WebGL with mood pose. Shape noted for a future asset rung |
| pmndrs/postprocessing | a1f103559d15 | USED shape: bloom + vignette read, reimplemented as additive radial-gradient glow sprite + CSS vignette overlay (`#home-post-glow`), no framebuffer chain |
| Tonejs/Tone.js | a67dd61b604d | USED shape: musical scale for feedback — peg hits climb a pentatonic scale with combo. REJECTED as dep (synth framework for 8 oscillator notes) |
| vitejs/vite | 744c1c3c6a98 | REJECTED: build tool; Canary is one Python file served as-is, no bundling step to speed up |
| electron/electron | 54b8578b4db6 | REJECTED: desktop shell; Canary is a PWA on the phone, Electron earns nothing |
| tauri-apps/tauri | c85537e4a1bb | REJECTED: same — native shell for a web product already installable as PWA |
| goldfire/howler.js | 1d3053576a86 | USED shape: audio unlock on first gesture, single shared context, persisted master mute. REJECTED as dep + audio assets: SFX are synthesized, zero files to ship |
| donmccurdy/glTF-Transform | c5cfdeb0d571 | REJECTED: glTF asset pipeline; no model assets in Canary to transform. Noted if a VRM/GLB rung opens |

## Measured, not asserted

- Orb Drop paytable `[3.5, 1.4, 0.9, 0.5, 0.2, 0.5, 0.9, 1.4, 3.5]`
  over 9 bins, 8 peg rows. Empirical RTP 0.84 (uniform aim, n=400),
  0.92–0.94 at fixed aim extremes/centre (n=300 each) — aim picks a
  side, it cannot beat the house. First cut measured RTP 3.18 (side
  channels into the edge bins); peg field widened to the walls, aim
  band narrowed to the centre, restitution/friction retuned until the
  bin distribution went binomial. Tests pin RTP in (0.70, 1.0).
- Determinism: same seed + aim → byte-identical trajectory, so the
  server payout and the client animation are the same run.
- Cost: ~9ms per simulation in Python; trajectory ~270 points at
  60fps. Client JS/CSS/HTML splice is a few KB, no assets.

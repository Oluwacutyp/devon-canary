# Motion/video mining — lane-motion-video (20 repos)

Original stdlib implementation in `motion.py`; no code/assets copied,
no heavy deps. License was not a blocker per owner order; shapes were
adapted, implementations are ours. SHAs are upstream HEAD at mining.

| Repo | HEAD | Verdict |
|---|---|---|
| greensock/gsap-skills | aed9cfd32777 | USED shape: easing names, stagger origins, timeline defaults, matchMedia reduced-motion, transform-only perf |
| remotion-dev/skills | f5a5c35113cc | USED shape: composition/scenes, captions, frame-based timing |
| LottieFiles/motion-design-skill | d77a9fc8cb37 | USED: timing/easing/choreography intent before code; micro-interaction durations |
| NiazMorshed2007/reanimate | 3f7a55a2986a | USED idea: reverse-engineer a liked animation into own parameters (spring/stagger values), not assets |
| Vincentwei1021/video-shotcraft | ab34074c46f7 | USED shape: named shots -> camera moves, shot list |
| Vincentwei1021/mg-styles-15 | e57d80ae94a0 | USED: 15 style families as original palettes; `renderAt(t)` frame-at-time renderer |
| Leonxlnx/cinetic | 07e41b240ad4 | USED: kinetic captions, word-by-word highlight, VTT captions |
| magicuidesign/magicui | d5042d92418b | USED shape: shine/lift micro-interactions, animated gradient surfaces (CSS only) |
| Tejashmakwana/motionmaxxing | 8c8ec0f2a6f6 | USED: measure the ease — no linear/default motion; spring overshoot tested numerically |
| motiondivision/motion | 84cf060860b5 | USED shape: analytic spring (stiffness/damping), layout/page transitions |
| latent-spaces/brag | 51a7c5adb8d8 | USED shape: project -> short launch video scenes + music + share export |
| img2threejs/img2threejs | 1f038f8865c7 | REJECTED as dep: image->Three.js conversion too heavy for Sprite; home pose/glow overlay instead |
| ahujasid/mcp-for-blender | ed60f22a78d1 | REJECTED: needs Blender + MCP server, cannot run on Sprite/phone |
| EL4CTEO/blender-skills | d26a1324ab74 | REJECTED: same Blender wall; 3D home stays WebGL/2D-fallback |
| wheresryan22/anatomy | 1482e8469b0a | USED shape: precise layered isometric parts -> home room glow/pose layers |
| academa-labs/manimgx | 1fb4dd7327bf | REJECTED: Manim render pipeline heavy; scene sequencing covered by timeline compiler |
| storytold/effectcraft | b0a7678f6e51 | REJECTED: Rust desktop editor, not embeddable in stdlib Sprite app |
| Tonejs/Tone.js | a67dd61b604d | USED shape: transport (bpm/bars) scheduling kick/hat/bass/chord via raw WebAudio |
| heygen-com/hyperframes | b503ec1da2a7 | USED shape: HTML/canvas frame-at-time programmatic video |
| remotion-dev/remotion | dbbe0def7cdf | REJECTED as dep: React+ffmpeg server render; honest browser WebM (captureStream+MediaRecorder) + SRT/VTT/JSON/PNG instead, no fake MP4 |

## What shipped
- UI motion: easing/spring tokens, page transitions, card stagger,
  door tilt, press/hover micro-interactions, focus ring, reduced-motion
  (media query + persisted toggle).
- Devon Home: pose model per live `avatar_state` (breathing/blink/
  typing/celebrate/sleep/blocked) + glow overlay on the 3D home,
  reduced-motion safe.
- Media/video studio: scene timeline compiler (Python + JS mirror),
  15 styles, kinetic captions, shot list, Tone-style beat, scrub/play,
  honest WebM/SRT/JSON/PNG export. Chat: `make a video timeline: A | B`,
  `motion styles`.
- Merge shape: new `motion.py` + 4 one-line `motion-v1` markers in
  `app.py` (import, media-command hook, health key, HTML splice).

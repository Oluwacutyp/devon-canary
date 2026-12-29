"""Devon Arcade physics + game-feel (lane H game engines).

Original stdlib implementation; shapes mined from 19 game/media repos
(see docs/GAME_ENGINES.md for per-repo used/rejected + HEAD SHAs).
No engine is vendored: a heavy WebGL/physics dep cannot earn its weight
on the Sprite, so the earning shapes are reimplemented small:

- Matter/Rapier/cannon shape: fixed-timestep accumulator, gravity,
  circle-vs-static-circle impulse with restitution + tangential
  friction, wall bounces, sleeping/settle detection. The simulation is
  deterministic (seeded) and runs SERVER-side, so the payout is
  authoritative and the client only animates the returned trajectory —
  a tampered client cannot mint coins (Phaser/Pixi scene shape, but
  the scene graph is one canvas and a pooled particle list).
- Audio-unlock shape: audio unlocks on first user gesture, one shared
  context, master mute persisted. Scale shape: peg hits climb a
  pentatonic scale with the combo instead of one flat beep. All SFX
  are synthesized oscillators — zero audio assets to ship.
- postprocessing shape: additive glow sprite + vignette overlay
  instead of a bloom pass; same read, no framebuffer chain.
- three-vrm / Mixamo-retarget shape: pose is data (named joint
  targets crossfaded), already landed for Devon Home in motion.py;
  this lane adds the glow/vignette post layer over her home canvas.

Orb Drop: aim the drop point, the orb falls through a peg field into
one of 9 multiplier bins. Paytable is symmetric and the empirical RTP
is measured in tests (honest house edge, like Slots/Mines).
"""
import json
import math
import random

# ------------------------------------------------------------ board spec
W, H = 360, 480            # logical board units (canvas scales to fit)
BINS = 9
BIN_MULTS = [3.5, 1.4, 0.9, 0.5, 0.2, 0.5, 0.9, 1.4, 3.5]  # measured ~0.92 RTP
ORB_R, PEG_R = 9.0, 4.0
BIN_TOP = H - 64           # dividers start here
GRAVITY = 980.0            # units/s^2
RESTITUTION = 0.30         # peg bounce (Matter restitution shape)
WALL_RESTITUTION = 0.55
FRICTION = 0.80            # tangential velocity kept per peg hit
DT = 1.0 / 240.0           # fixed physics step (Rapier shape)
SAMPLE_EVERY = 4           # trajectory point every 1/60s
MAX_STEPS = 240 * 14       # hard cap: a run always terminates


def pegs():
    """Staggered peg field: 8 rows, offset every other row."""
    out = []
    rows, top, row_h = 8, 92, 40
    for r in range(rows):
        # pegs reach both walls: no side channel into the 5x bins
        xs = range(20, W, 40) if r % 2 == 0 else range(40, W - 20, 40)
        for x in xs:
            out.append((float(x), top + r * row_h))
    return out


PEGS = pegs()
_PEG_ROWS = {}
for _i, (_px, _py) in enumerate(PEGS):
    _PEG_ROWS.setdefault(int(_py), []).append((_i, _px, _py))


def board_spec():
    return {"w": W, "h": H, "bins": BINS, "mults": list(BIN_MULTS),
            "pegs": [[int(x), int(y)] for x, y in PEGS],
            "orb_r": ORB_R, "peg_r": PEG_R, "bin_top": BIN_TOP}


# ------------------------------------------------------------ simulation
def simulate_orb(seed, drop_x=0.5):
    """Deterministic Orb Drop run.

    seed: int (server-chosen). drop_x: 0..1 aim point (clamped).
    Returns {bin, mult, trajectory[[x,y]...] at 60fps, hits[[frame,peg]...],
    drop_x}. Same inputs -> identical run, on any machine (pure float
    math, seeded RNG only for the initial nudge).
    """
    rng = random.Random(int(seed))
    # aim band is the centre third: choose a side, never snipe an edge bin
    x = W * (0.40 + 0.20 * max(0.0, min(1.0, float(drop_x))))
    y = 34.0
    vx = rng.uniform(-30, 30)          # seeded nudge: aim matters, fate varies
    vy = 0.0
    traj, hits = [], []
    bin_w = W / BINS
    settled = 0
    for step in range(MAX_STEPS):
        vy += GRAVITY * DT
        # mild air drag keeps terminal velocity sane (cannon linearDamping)
        vx *= (1 - 0.06 * DT)
        vy *= (1 - 0.02 * DT)
        x += vx * DT
        y += vy * DT
        # side walls
        if x < ORB_R:
            x = ORB_R; vx = abs(vx) * WALL_RESTITUTION
        elif x > W - ORB_R:
            x = W - ORB_R; vx = -abs(vx) * WALL_RESTITUTION
        # peg collisions: circle vs static circle, impulse along normal
        for pi, px, py in _PEG_ROWS.get(int(round((y - 92) / 40)) * 40 + 92, ()):
            if abs(y - py) > ORB_R + PEG_R:
                continue
            dx, dy = x - px, y - py
            rr = ORB_R + PEG_R
            d2 = dx * dx + dy * dy
            if d2 >= rr * rr or d2 == 0:
                continue
            d = math.sqrt(d2)
            nx, ny = dx / d, dy / d
            x, y = px + nx * rr, py + ny * rr     # depenetrate
            vn = vx * nx + vy * ny
            if vn < 0:
                tx, ty = -ny, nx                   # tangent
                vt = (vx * tx + vy * ty) * FRICTION
                vn = -vn * RESTITUTION
                vx, vy = nx * vn + tx * vt, ny * vn + ty * vt
                if step % SAMPLE_EVERY == 0 or not hits or hits[-1][1] != pi:
                    hits.append([len(traj), pi])
        # bin dividers: thin vertical walls below BIN_TOP
        if y > BIN_TOP - ORB_R:
            for k in range(1, BINS):
                dx = x - k * bin_w
                if abs(dx) < ORB_R and y > BIN_TOP:
                    x = k * bin_w + (ORB_R if dx >= 0 else -ORB_R)
                    vx = (abs(vx) if dx >= 0 else -abs(vx)) * WALL_RESTITUTION
        # floor
        if y > H - ORB_R - 6:
            y = H - ORB_R - 6
            vy = -abs(vy) * 0.32
            vx *= 0.86
            if abs(vy) < 26:
                settled += 1
            else:
                settled = 0
        if step % SAMPLE_EVERY == 0:
            traj.append([round(x, 1), round(y, 1)])
        if settled >= 10:                          # sleeping body (Rapier)
            break
    if not traj or traj[-1] != [round(x, 1), round(y, 1)]:
        traj.append([round(x, 1), round(y, 1)])
    b = max(0, min(BINS - 1, int(x // bin_w)))
    # keep the final point honestly inside the claimed bin
    traj[-1][0] = round(max(b * bin_w + 1, min((b + 1) * bin_w - 1, x)), 1)
    return {"bin": b, "mult": BIN_MULTS[b], "trajectory": traj,
            "hits": hits[:80], "drop_x": round(float(drop_x), 3)}


def empirical_rtp(samples=400):
    """Measured return-to-player over uniform aim + seeds (honest odds)."""
    total = 0.0
    for i in range(samples):
        total += simulate_orb(seed=1000 + i,
                              drop_x=(i % 20) / 19)["mult"]
    return total / samples


def gamefx_status():
    return "gamefx-v1-orb-drop-physics-particles-synth-sfx-home-glow"


# ------------------------------------------------------------ surface
GAMEFX_CSS = """
/* gamefx-v1: Orb Drop canvas, glow sprite, vignette post layer */
.orb-wrap{margin:10px 0;padding:12px;border-radius:18px;
 background:linear-gradient(160deg,rgba(76,29,149,.92),rgba(124,58,237,.75) 55%,rgba(236,72,153,.55));
 border:1.5px solid rgba(196,181,253,.65);color:#fff}
.orb-head{display:flex;flex-wrap:wrap;gap:6px;align-items:center;
 justify-content:space-between;font-weight:800;margin-bottom:8px}
#orb-canvas{display:block;width:min(420px,100%);height:auto;margin:0 auto;
 border-radius:14px;background:radial-gradient(120% 90% at 50% 0%,#3b1470,#1e0a45 70%);
 touch-action:none;cursor:crosshair}
.orb-ctl{display:flex;flex-wrap:wrap;gap:7px;align-items:flex-end;margin-top:10px}
.orb-ctl label{display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:800}
.orb-ctl input{min-height:48px;width:104px;border-radius:12px;padding:8px 10px}
#home-post-glow{position:absolute;inset:0;pointer-events:none;border-radius:20px;
 background:radial-gradient(90% 70% at 50% 42%,rgba(255,214,255,.20),transparent 55%),
 radial-gradient(120% 120% at 50% 50%,transparent 62%,rgba(76,29,149,.28));
 mix-blend-mode:screen}
@media(prefers-reduced-motion:reduce){#home-post-glow{mix-blend-mode:normal}}
"""

GAMEFX_HTML = """
<h3>🔮 Orb Drop — physics arcade</h3>
<div class="orb-wrap"><div class="orb-head"><span>🔮 Aim, drop, bounce the pegs — land a fat bin</span>
<span class="pill" id="orb-last">edge bins pay 3.5x</span></div>
<canvas id="orb-canvas" width="360" height="480" aria-label="Orb Drop physics board: move to aim, press Drop orb"></canvas>
<div class="orb-ctl"><label>Bet 🪙<input id="orb-bet" type="number" min="10" step="10" value="50" inputmode="numeric"></label>
<button class="cashbtn" id="orb-drop" type="button">🔮 Drop orb</button>
<button class="mini" id="orb-mute" type="button" aria-pressed="false">🔊 Sound on</button>
<span class="muted" id="orb-out" role="status"></span></div></div>
"""

# Client: one canvas, pooled particles (pooled-emitter shape),
# synthesized SFX (Howler unlock + Tone pentatonic combo), additive
# glow sprite (bloom read without a framebuffer chain).
# The server simulated the run; this only plays the trajectory back.
GAMEFX_JS = """
/* gamefx-v1: Orb Drop playback, particles, synth SFX, home glow post */
(function(){
 const SPEC=__SPEC__;
 const cv=document.getElementById("orb-canvas");if(!cv)return;
 const g=cv.getContext("2d");
 const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
 let aim=.5,anim=null,lastOrb=null;
 const pool=[];for(let i=0;i<240;i++)pool.push({on:false,x:0,y:0,vx:0,vy:0,life:0,c:"#fff",r:2});
 function burst(x,y,n,color,speed){if(reduced)return;let made=0;
  for(const p of pool){if(p.on)continue;const a=Math.random()*6.283,s=speed*(.3+Math.random());
   p.on=true;p.x=x;p.y=y;p.vx=Math.cos(a)*s;p.vy=Math.sin(a)*s-40;
   p.life=.5+Math.random()*.6;p.c=color;p.r=1.5+Math.random()*2.5;
   if(++made>=n)break}}
 /* Audio-unlock shape: unlock on gesture, shared ctx, persisted master mute.
    Scale shape: hits climb a pentatonic scale with the combo. */
 let actx=null,muted=localStorage.getItem("devon-orb-mute")==="1";
 const muteBtn=document.getElementById("orb-mute");
 const paintMute=()=>{muteBtn.textContent=muted?"🔇 Sound off":"🔊 Sound on";
  muteBtn.setAttribute("aria-pressed",muted?"true":"false")};
 paintMute();
 muteBtn.onclick=()=>{muted=!muted;
  localStorage.setItem("devon-orb-mute",muted?"1":"0");paintMute()};
 const SCALE=[523.25,587.33,659.25,783.99,880,1046.5,1174.7,1318.5];
 function tone(freq,dur,type,vol){if(muted)return;
  try{const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
   actx=actx||new AC();if(actx.state==="suspended")actx.resume();
   const t=actx.currentTime,o=actx.createOscillator(),gn=actx.createGain();
   o.type=type||"sine";o.frequency.value=freq;
   gn.gain.setValueAtTime(vol||.1,t);
   gn.gain.exponentialRampToValueAtTime(.001,t+dur);
   o.connect(gn);gn.connect(actx.destination);o.start(t);o.stop(t+dur+.02)}catch(e){}}
 function draw(orb,hotPeg,winBin){
  g.clearRect(0,0,SPEC.w,SPEC.h);
  const bw=SPEC.w/SPEC.bins;
  for(let i=0;i<SPEC.bins;i++){const m=SPEC.mults[i];
   g.fillStyle=winBin===i?"rgba(52,211,153,.85)":
    m>=2?"rgba(236,72,153,.45)":m>=1?"rgba(167,139,250,.40)":"rgba(255,255,255,.14)";
   g.fillRect(i*bw+2,SPEC.bin_top,bw-4,SPEC.h-SPEC.bin_top-4);
   g.fillStyle="#fff";g.font="800 13px system-ui";g.textAlign="center";
   g.fillText(m+"x",i*bw+bw/2,SPEC.h-12)}
  g.strokeStyle="rgba(255,255,255,.5)";g.lineWidth=3;
  for(let i=1;i<SPEC.bins;i++){g.beginPath();
   g.moveTo(i*bw,SPEC.bin_top);g.lineTo(i*bw,SPEC.h-4);g.stroke()}
  SPEC.pegs.forEach((p,i)=>{g.beginPath();
   g.fillStyle=i===hotPeg?"#fde68a":"#c4b5fd";
   if(i===hotPeg){g.shadowColor="#f59e0b";g.shadowBlur=16}else g.shadowBlur=0;
   g.arc(p[0],p[1],SPEC.peg_r,0,7);g.fill()});
  g.shadowBlur=0;
  for(const p of pool){if(!p.on)continue;g.globalAlpha=Math.max(0,p.life);
   g.fillStyle=p.c;g.beginPath();g.arc(p.x,p.y,p.r,0,7);g.fill()}
  g.globalAlpha=1;
  if(orb){const[x,y]=orb;
   const glow=g.createRadialGradient(x,y,2,x,y,34);
   glow.addColorStop(0,"rgba(255,255,255,.95)");
   glow.addColorStop(.35,"rgba(196,181,253,.75)");
   glow.addColorStop(1,"rgba(124,58,237,0)");
   g.globalCompositeOperation="lighter";g.fillStyle=glow;
   g.beginPath();g.arc(x,y,34,0,7);g.fill();
   g.globalCompositeOperation="source-over";
   const body=g.createRadialGradient(x-3,y-3,1,x,y,SPEC.orb_r);
   body.addColorStop(0,"#fff");body.addColorStop(.6,"#a78bfa");
   body.addColorStop(1,"#6d28d9");g.fillStyle=body;
   g.beginPath();g.arc(x,y,SPEC.orb_r,0,7);g.fill()}
  else{g.fillStyle="rgba(255,255,255,.85)";g.beginPath();
   g.arc(aim*SPEC.w,34,SPEC.orb_r,0,7);g.fill();
   g.strokeStyle="rgba(255,255,255,.35)";g.setLineDash([4,6]);
   g.beginPath();g.moveTo(aim*SPEC.w,46);g.lineTo(aim*SPEC.w,84);g.stroke();
   g.setLineDash([])}}
 function stepParticles(dt){for(const p of pool){if(!p.on)continue;
   p.life-=dt;p.x+=p.vx*dt;p.y+=p.vy*dt;p.vy+=520*dt;
   if(p.life<=0)p.on=false}}
 function play(orb){
  lastOrb=orb;const out=document.getElementById("orb-out");
  const head=document.getElementById("orb-last");
  const finish=()=>{draw(orb.trajectory[orb.trajectory.length-1],-1,orb.bin);
   if(head)head.textContent="bin "+(orb.bin+1)+" · "+orb.mult+"x · won 🪙"+orb.win;
   if(out)out.textContent=orb.mult>1?"🎉 "+orb.mult+"x — +🪙"+orb.win:
    orb.mult===1?"Bet back — 🪙"+orb.win:"Landed "+orb.mult+"x — 🪙"+orb.win+" back"};
  if(reduced||!orb.trajectory.length){finish();return}
  if(anim)cancelAnimationFrame(anim);
  const hits=new Map();orb.hits.forEach(h=>hits.set(h[0],h[1]));
  let frame=0,combo=0,last=performance.now();
  const tick=now=>{const dt=Math.min(.05,(now-last)/1000);last=now;
   stepParticles(dt);
   const adv=Math.max(1,Math.round(dt*60));
   for(let s=0;s<adv&&frame<orb.trajectory.length;s++,frame++){
    if(hits.has(frame)){const peg=SPEC.pegs[hits.get(frame)];
     burst(peg[0],peg[1],7,"#fde68a",90);
     tone(SCALE[Math.min(SCALE.length-1,combo++)],.16,"sine",.09);
     draw(orb.trajectory[frame],hits.get(frame),-1)}}
   if(frame>=orb.trajectory.length){
    const end=orb.trajectory[orb.trajectory.length-1];
    burst(end[0],end[1]-8,orb.mult>1?70:26,orb.mult>1?"#34d399":"#c4b5fd",190);
    tone(orb.mult>1?1046.5:392,.4,"triangle",.13);
    if(orb.mult>1)setTimeout(()=>tone(1568,.5,"sine",.1),110);
    try{if(navigator.vibrate)navigator.vibrate(orb.mult>1?[30,40,60]:18)}catch(e){}
    let tail=0;const fade=()=>{stepParticles(1/60);
     draw(end,-1,orb.bin);if(++tail<40)requestAnimationFrame(fade);else finish()};
    requestAnimationFrame(fade);return}
   draw(orb.trajectory[frame],-1,-1);
   anim=requestAnimationFrame(tick)};
  anim=requestAnimationFrame(tick)}
 cv.addEventListener("pointermove",e=>{const r=cv.getBoundingClientRect();
  aim=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width));
  if(!anim)draw(null,-1,-1)});
 cv.addEventListener("pointerdown",e=>{const r=cv.getBoundingClientRect();
  aim=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width));draw(null,-1,-1)});
 document.getElementById("orb-drop").onclick=async()=>{
  const bet=+document.getElementById("orb-bet").value||50;
  tone(440,.12,"sine",.07); /* gesture unlocks audio (audio unlock) */
  try{const d=await apiPost("/api/game",
    {action:"orb_drop",bet,num:Math.round(aim*100)});
   render(d.state);
   const msg=document.getElementById("game-msg");
   if(msg)msg.textContent=d.reply||"";
   const orb=d.state&&d.state.game&&d.state.game.orb;
   if(orb&&orb.trajectory&&orb.trajectory.length)play(orb);
   else{const out=document.getElementById("orb-out");
    if(out)out.textContent=(d.reply||"").split("\\n")[0]}
  }catch(e){toast(e.message)}};
 draw(null,-1,-1);
 /* home post layer: bloom-read glow + vignette over Devon Home */
 const wrap=document.getElementById("office-wrap");
 if(wrap&&!document.getElementById("home-post-glow")){
  const post=document.createElement("div");post.id="home-post-glow";
  wrap.appendChild(post)}
})();
""".replace("__SPEC__", json.dumps(board_spec()))

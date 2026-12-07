#!/usr/bin/env python3
"""Astral Age — The Hooded Traveller.

Procedural generator for a 48-second vertical (720x1280) 80s New Age space
magic fantasy video. Every pixel and every sound is synthesized here: nebula
skies, a hooded traveller, a crystal field, a chrome gate and a starlit sea,
plus a synth-pad score. No borrowed footage, art, music or characters.

Run:  python3 make_video.py
Writes video.mp4 (H.264 + AAC) next to this file and prints its path.
Audio is rendered to /tmp/astral-audio.wav first; frames are piped to ffmpeg
as raw video, so no frame files touch the disk.
"""

import math
import os
import random
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DUR = 48  # seconds
N_FRAMES = DUR * FPS
HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO_WAV = "/tmp/astral-audio.wav"

# ---------------------------------------------------------------- palettes
# (sky top, horizon, nebula blob colours, ground, rim light)
SCENES = [
    dict(name="The Call", top=(10, 6, 28), hor=(48, 20, 72),
         blobs=[(120, 60, 180), (200, 80, 140), (60, 120, 220),
                (90, 200, 230)],
         ground=(14, 8, 26), rim=(220, 120, 255)),
    dict(name="Crystal Field", top=(4, 18, 30), hor=(16, 60, 66),
         blobs=[(40, 180, 160), (120, 80, 200), (20, 120, 140),
                (200, 140, 90)],
         ground=(6, 20, 26), rim=(120, 255, 220)),
    dict(name="Chrome Gate", top=(4, 8, 24), hor=(10, 30, 60),
         blobs=[(30, 120, 200), (140, 60, 200), (20, 60, 120),
                (90, 220, 160)],
         ground=(5, 10, 24), rim=(120, 220, 255)),
    dict(name="The Return", top=(8, 8, 26), hor=(40, 24, 60),
         blobs=[(200, 140, 60), (120, 80, 220), (60, 100, 220),
                (220, 90, 140)],
         ground=(10, 10, 28), rim=(255, 210, 120)),
]

GROUND_Y = 1010
TRAV_H = 300  # traveller sprite height in px


# ---------------------------------------------------------------- helpers
def _gauss(xx, yy, cx, cy, sx, sy):
    return np.exp(-(((xx - cx) ** 2) / (2 * sx * sx)
                    + ((yy - cy) ** 2) / (2 * sy * sy)))


def make_background(pal, seed):
    """Nebula sky + stars + dark ground silhouette, 720x1400 (taller, so the
    frame can drift vertically for a slow push-in)."""
    rng = np.random.default_rng(seed)
    BH = H + 120
    yy, xx = np.mgrid[0:BH, 0:W].astype(np.float32)
    top = np.array(pal["top"], dtype=np.float32)
    hor = np.array(pal["hor"], dtype=np.float32)
    mix = (yy / BH)[..., None]
    img = top[None, None, :] * (1 - mix) + hor[None, None, :] * mix
    for (r, g, b), (cx, cy, sx, sy, amp) in zip(
            pal["blobs"],
            [(200, 260, 260, 200, 0.9), (520, 480, 300, 240, 0.8),
             (360, 760, 340, 260, 0.7), (560, 120, 220, 160, 0.55)]):
        blob = _gauss(xx, yy, cx, cy, sx, sy) * amp
        img += blob[..., None] * np.array([r, g, b], dtype=np.float32) / 255.0 * 110
    # fine grain so gradients do not band
    img += rng.normal(0, 3.0, (BH, W, 1)).astype(np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8)
    pic = Image.fromarray(img, "RGB")
    d = ImageDraw.Draw(pic)
    # stars
    sr = random.Random(seed + 7)
    for _ in range(260):
        x = sr.uniform(0, W)
        y = sr.uniform(0, BH - 260)
        b = sr.uniform(90, 255)
        r = 1 if sr.random() < 0.85 else 2
        c = (int(b), int(b), int(min(255, b * 1.05)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        if sr.random() < 0.08:  # sparkle cross
            d.line([x - 5, y, x + 5, y], fill=c, width=1)
            d.line([x, y - 5, x, y + 5], fill=c, width=1)
    # ground hills
    gy = GROUND_Y + 60
    pts = [(0, BH), (0, gy + 40)]
    x = 0
    while x < W:
        pts.append((x, gy + sr.uniform(-46, 30)))
        x += 90
    pts += [(W, gy + 20), (W, BH)]
    d.polygon(pts, fill=pal["ground"])
    return pic


_GLOW_CACHE = {}


def glow_sprite(rgb, size=240):
    """Radial glow: white-hot centre fading through rgb to transparent."""
    key = (rgb, size)
    if key in _GLOW_CACHE:
        return _GLOW_CACHE[key]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dist = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / (size / 2)
    a = np.clip(1 - dist, 0, 1) ** 2.2
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    for i, c in enumerate(rgb):
        arr[..., i] = np.clip(c + (255 - c) * (1 - dist), 0, 255)
    arr[..., 3] = (a * 255).astype(np.uint8)
    spr = Image.fromarray(arr, "RGBA")
    _GLOW_CACHE[key] = spr
    return spr


def paste_glow(base, rgb, cx, cy, size, alpha):
    spr = glow_sprite(rgb, 240).resize((size, size), Image.LANCZOS)
    if alpha < 255:
        a = spr.split()[3].point(lambda v: v * alpha // 255)
        spr.putalpha(a)
    base.paste(spr, (int(cx - size / 2), int(cy - size / 2)), spr)


_TRAV_CACHE = {}


def traveller_sprite(rim):
    """Hooded traveller with a staff, dark silhouette with a rim of light."""
    if rim in _TRAV_CACHE:
        return _TRAV_CACHE[rim]
    S = 2  # supersample
    w, h = 220 * S, 420 * S
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    dark = (8, 8, 18, 255)
    # cloak: wide hem, narrow shoulders, pointed hood
    cloak = [(55 * S, h - 6), (70 * S, 200 * S), (88 * S, 120 * S),
             (100 * S, 96 * S), (110 * S, 60 * S), (120 * S, 96 * S),
             (132 * S, 120 * S), (150 * S, 200 * S), (165 * S, h - 6)]
    # rim light: same shape shifted, blurred, behind
    rim_lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim_lay)
    rim_poly = [(x + 4 * S, y) for (x, y) in cloak]
    rd.polygon(rim_poly, fill=rim + (255,))
    rim_lay = rim_lay.filter(ImageFilter.GaussianBlur(3 * S))
    lay = Image.alpha_composite(lay, rim_lay)
    d = ImageDraw.Draw(lay)
    d.polygon(cloak, fill=dark)
    # hood + shadowed face
    d.ellipse([92 * S, 62 * S, 128 * S, 104 * S], fill=dark)
    d.ellipse([102 * S, 76 * S, 118 * S, 96 * S], fill=(2, 2, 8, 255))
    # staff in the right hand, glowing orb on top
    d.line([158 * S, 120 * S, 158 * S, h - 40], fill=dark, width=6 * S)
    # orb sits at the staff top: paste a small glow centred there
    orb = glow_sprite((255, 240, 200), 240).resize((54 * S, 54 * S),
                                                   Image.LANCZOS)
    lay.paste(orb, (158 * S - 27 * S, 120 * S - 27 * S), orb)
    lay = lay.resize((220, 420), Image.LANCZOS)
    _TRAV_CACHE[rim] = lay
    return lay


def draw_sigil(d, cx, cy, r, col, phase):
    """Concentric rings, radial ticks and rune dots, slowly turning."""
    for rr, wd in ((r, 3), (int(r * 0.72), 2), (int(r * 0.45), 2)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=wd)
    for k in range(12):
        a = phase + k * math.pi / 6
        x0 = cx + int(math.cos(a) * r * 0.78)
        y0 = cy + int(math.sin(a) * r * 0.78)
        x1 = cx + int(math.cos(a) * r * 0.94)
        y1 = cy + int(math.sin(a) * r * 0.94)
        d.line([x0, y0, x1, y1], fill=col, width=2)
    for k in range(6):
        a = phase * 1.7 + k * math.pi / 3
        x = cx + int(math.cos(a) * r * 0.45)
        y = cy + int(math.sin(a) * r * 0.45)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=col)


def draw_crystal(d, base, x, by, h, wdt, col, glow):
    paste_glow(base, col, x, by - h * 0.6, int(h * 1.1), 90)
    pts = [(x - wdt / 2, by), (x, by - h), (x + wdt / 2, by)]
    d = ImageDraw.Draw(base)
    d.polygon(pts, fill=tuple(int(c * 0.55) for c in col) + (255,))
    left = [(x - wdt / 2, by), (x, by - h), (x, by)]
    d.polygon(left, fill=tuple(min(255, int(c * 1.15)) for c in col) + (255,))
    d.line([x - wdt / 2, by, x, by - h], fill=(255, 255, 255), width=2)
    d.line([x, by - h, x + wdt / 2, by], fill=tuple(col) + (255,), width=2)


# ---------------------------------------------------------------- scenes
def scene_frame(idx, t, t_global, bgs):
    """One frame of scene idx at local time t (seconds)."""
    pal = SCENES[idx]
    bg = bgs[idx]
    # slow vertical drift: the 1400-tall background slides down 60px over the scene
    y0 = int(60 + 60 * (t / 12.0))
    frame = bg.crop((0, y0, W, y0 + H)).convert("RGB")
    base = frame.convert("RGBA")
    d = ImageDraw.Draw(base)
    trav = traveller_sprite(pal["rim"])
    bob = 4 * math.sin(t * 2 * math.pi * 0.8)

    if idx == 0:
        # big sigil in the sky, traveller walks left -> centre, leaving a
        # glowing sigil trail behind so the shot keeps changing
        cx = 360 + int(40 * math.sin(t * 0.25))
        paste_glow(base, (200, 120, 255), cx, 330, 420, 110)
        draw_sigil(d, cx, 330, 150, (235, 190, 255, 220), t * 0.35)
        tx = 150 + t * 22
        for k in range(6):
            trail_x = tx - 40 - k * 34
            trail_a = max(0, 150 - k * 24)
            paste_glow(base, (200, 120, 255), trail_x,
                       GROUND_Y - 6 - k * 2, 34, trail_a)
        base.paste(trav, (int(tx - 110), int(GROUND_Y - TRAV_H + bob)), trav)
        # shooting star, one pass mid-scene
        if 5.5 <= t <= 7.0:
            p = (t - 5.5) / 1.5
            x0, y0s = 120 + p * 420, 180 - p * 60
            d.line([x0, y0s, x0 - 90, y0s + 34], fill=(255, 255, 255, 230),
                   width=3)
            paste_glow(base, (255, 255, 255), x0, y0s, 60, 200)
    elif idx == 1:
        # crystal field, motes drifting up, traveller keeps walking
        crystals = [(90, 195, 70), (180, 270, 90), (300, 155, 60),
                    (430, 310, 100), (560, 220, 80), (650, 145, 55)]
        for (x, h, wd) in crystals:
            pulse = 0.75 + 0.25 * math.sin(t * 1.4 + x)
            col = tuple(int(c * pulse) for c in (90, 230, 210))
            draw_crystal(d, base, x, GROUND_Y + 30, h, wd, col, True)
        sr = random.Random(11)
        for k in range(14):
            mx = sr.uniform(40, 680)
            my = (GROUND_Y - ((t * 26 + k * 67) % 700))
            paste_glow(base, (140, 255, 220), mx, my, 26, 120)
        tx = 360 + t * 13
        base.paste(trav, (int(tx - 110), int(GROUND_Y - TRAV_H + bob)), trav)
        draw_sigil(d, 600, 300, 70, (160, 255, 225, 160), t * 0.2)
    elif idx == 2:
        # chrome gate: rotating rings, traveller approaches and passes through
        cx, cy = 360, 620
        rot = t * 0.35
        paste_glow(base, (120, 200, 255), cx, cy, 520, 100)
        for rr, wd in ((230, 8), (180, 6), (130, 5)):
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                      outline=(200, 225, 255, 200), width=wd)
        for start in (rot, rot + math.pi):
            d.arc([cx - 180, cy - 180, cx + 180, cy + 180],
                  math.degrees(start), math.degrees(start + 2.1),
                  fill=(255, 255, 255, 255), width=10)
        # gate pillars
        for px in (150, 570):
            d.rectangle([px - 14, 380, px + 14, GROUND_Y + 40],
                        fill=(16, 22, 40, 255))
            d.line([px - 14, 380, px - 14, GROUND_Y + 40],
                   fill=(190, 220, 255, 220), width=3)
        tx = 300 + t * 10
        # light burst as the traveller passes the gate
        if 8.0 <= t <= 10.0:
            p = math.sin((t - 8.0) / 2.0 * math.pi)
            paste_glow(base, (255, 255, 255), cx, cy, int(300 + 500 * p),
                       int(200 * p))
        base.paste(trav, (int(tx - 110), int(GROUND_Y - TRAV_H + bob)), trav)
    else:
        # starlit sea: horizon glow, shimmering water, floating island,
        # traveller raises the staff and a ring of light answers
        paste_glow(base, (255, 200, 110), 360, 300, 500, 130)
        d.ellipse([330, 270, 390, 330], fill=(255, 240, 200, 255))
        # water shimmer
        sr = random.Random(23)
        for k in range(46):
            wx = sr.uniform(20, 700)
            wy = 1060 + sr.uniform(0, 190)
            ln = sr.uniform(20, 70)
            al = int(40 + 90 * abs(math.sin(t * 1.1 + k)))
            d.line([wx, wy, wx + ln, wy],
                   fill=(150, 180, 255, al), width=2)
        # floating island with a crystal, rim-lit so it reads against the sea
        d.ellipse([210, 930, 510, 1010], fill=(12, 12, 30, 255))
        d.ellipse([210, 930, 510, 1010], outline=(90, 90, 150, 220), width=3)
        d.polygon([(210, 970), (510, 970), (360, 1080)], fill=(10, 10, 24, 255))
        draw_crystal(d, base, 470, 950, 130, 58, (255, 200, 110), True)
        # traveller stands on the island, staff raised near the end
        lift = 0
        if t >= 6.0:
            lift = min(1.0, (t - 6.0) / 2.0)
        paste_glow(base, (255, 220, 140), 360, 640, int(180 + 260 * lift), 150)
        base.paste(trav, (360 - 110, int(960 - TRAV_H + bob - lift * 14)), trav)
        if t >= 7.0:
            p = (t - 7.0) / 5.0
            rr = int(60 + p * 420)
            al = max(0, int(200 * (1 - p)))
            d.ellipse([360 - rr, 800 - rr // 3, 360 + rr, 800 + rr // 3],
                      outline=(255, 230, 160, al), width=5)
            draw_sigil(d, 360, 330, int(60 + p * 60), (255, 230, 170, al),
                       t * 0.15)
    return base.convert("RGB")


def render_video():
    bgs = [make_background(p, 100 + i) for i, p in enumerate(SCENES)]
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", AUDIO_WAV,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-shortest",
           os.path.join(HERE, "video.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(N_FRAMES):
            t = f / FPS
            idx = min(3, int(t // 12))
            lt = t - idx * 12
            frame = scene_frame(idx, lt, t, bgs)
            # 1-second crossfade across scene boundaries
            if idx < 3 and lt >= 11.0:
                a = (lt - 11.0)
                nxt = scene_frame(idx + 1, lt - 11.0, t, bgs)
                frame = Image.blend(frame, nxt, a)
            proc.stdin.write(frame.tobytes())
            if f % 240 == 0:
                print(f"frame {f}/{N_FRAMES} ({t:.1f}s)", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed with code {proc.returncode}")
    print("wrote", os.path.join(HERE, "video.mp4"), flush=True)


# ---------------------------------------------------------------- audio
CHORDS = [
    [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
    [87.31, 110.00, 130.81, 164.81],           # Fmaj7
    [130.81, 164.81, 196.00, 246.94],          # Cmaj7
    [98.00, 123.47, 146.83, 220.00],           # Gadd9
]
BELLS = [(0.5, 880.0), (6.0, 659.25), (12.5, 523.25), (18.0, 783.99),
         (24.5, 587.33), (30.0, 880.0), (36.5, 659.25), (42.0, 783.99),
         (46.0, 1046.5)]


def render_audio():
    sr = 44100
    n = DUR * sr
    t = np.arange(n, dtype=np.float64) / sr
    mix = np.zeros(n)
    # synth pad: one chord per scene, 2s crossfades at the joins
    for i, chord in enumerate(CHORDS):
        start, end = i * 12.0, (i + 1) * 12.0
        w = np.zeros(n)
        seg = (t >= start) & (t < end + 2.0)
        w[seg] = 1.0
        fade_in = np.clip((t - start) / 2.0, 0, 1)
        fade_out = np.clip((end + 2.0 - t) / 2.0, 0, 1)
        w *= fade_in * fade_out
        lfo = 0.85 + 0.15 * np.sin(2 * np.pi * 0.1 * t + i)
        for f in chord:
            mix += w * lfo * (np.sin(2 * np.pi * f * t)
                              + 0.5 * np.sin(2 * np.pi * f * 1.003 * t)
                              + 0.30 * np.sin(2 * np.pi * f * 2 * t)
                              + 0.12 * np.sin(2 * np.pi * f * 3 * t))
    mix *= 0.05
    # bell arpeggio, alternating pan
    bells = np.zeros(n)
    for j, (bt, f) in enumerate(BELLS):
        m = t >= bt
        dt = np.where(m, t - bt, 0.0)
        env = np.exp(-dt * 2.5) * m
        bells += env * (np.sin(2 * np.pi * f * dt)
                        + 0.10 * np.sin(2 * np.pi * f * 2 * dt))
    bells *= 0.16
    # soft wind: lowpassed noise, very quiet
    rng = np.random.default_rng(5)
    noise = rng.standard_normal(n)
    kernel = np.ones(4000) / 4000
    wind = np.convolve(noise, kernel, mode="same") * 0.5
    left = mix + bells + wind * 0.06
    right = mix * 0.98 + bells * 0.9 + wind * 0.06
    # master fades + normalise
    left *= np.clip(t / 1.0, 0, 1) * np.clip((DUR - t) / 2.5, 0, 1)
    right *= np.clip(t / 1.0, 0, 1) * np.clip((DUR - t) / 2.5, 0, 1)
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)), 1e-6)
    left = (left / peak * 0.8 * 32767).astype(np.int16)
    right = (right / peak * 0.8 * 32767).astype(np.int16)
    with wave.open(AUDIO_WAV, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        inter = np.empty(2 * n, dtype=np.int16)
        inter[0::2] = left
        inter[1::2] = right
        wf.writeframes(inter.tobytes())
    print("wrote", AUDIO_WAV, flush=True)


def main():
    render_audio()
    render_video()


if __name__ == "__main__":
    main()

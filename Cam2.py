import os, time, math, random, cv2, numpy as np, mediapipe as mp
from PIL import Image, ImageDraw, ImageFont
from mediapipe.tasks.python import vision
import pygame

WIN_NAME = "Peak!"
cv2.namedWindow(WIN_NAME, cv2.WINDOW_AUTOSIZE)
cv2.moveWindow(WIN_NAME, 80, 60)

pygame.mixer.init()
FILES = {
    "blackflash": "black-flash-gojo-satoru-jk.mp3",
    "purple": "hollow-purple.mp3",
    "cinema": "absolute-cinema-meme.mp3",
    "diavolo": "diavolo-loop.mp3",
}
SFX = {}
SEARCH_DIRS = [
    ".",
    os.path.dirname(os.path.abspath(__file__)),
    os.path.join(os.path.expanduser("~"), "Downloads"),
]
for key, fname in FILES.items():
    stem = os.path.splitext(fname)[0]
    found = False
    for folder in SEARCH_DIRS:
        if not os.path.isdir(folder):
            continue
        for f_name in os.listdir(folder):
            if f_name == fname or f_name.startswith(stem):
                path = os.path.join(folder, f_name)
                try:
                    SFX[key] = pygame.mixer.Sound(path)
                    print(f"[OK] Loaded {key}: {path}")
                    found = True
                    break
                except Exception as e:
                    print(f"[ERROR] Could not decode {path}: {e}")
        if found:
            break
    if not found:
        print(f"[MISSING] Could not find {fname}")

DIA_DUR = SFX["diavolo"].get_length() if "diavolo" in SFX else 8.0


def play_sfx(key):
    pygame.mixer.stop()
    if key in SFX:
        SFX[key].play()


def stop_sfx(key):
    if key in SFX:
        SFX[key].stop()


opts = vision.HolisticLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path="holistic_landmarker.task"),
    running_mode=vision.RunningMode.VIDEO,
    output_segmentation_mask=True,
)
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
if not cap.isOpened():
    cap = cv2.VideoCapture(0)
if not cap.isOpened():
    raise RuntimeError("Webcam could not be opened.")
for _ in range(10):
    ok, _ = cap.read()
    if ok:
        break
    time.sleep(0.05)

du, ds = vision.drawing_utils, vision.drawing_styles
MID = [10, 151, 9, 8, 168, 6, 197, 195, 5, 4, 1, 19, 94, 2, 164, 0, 17, 18, 200, 199, 175, 152]

cin_t, was_up, cin_playing = 0.0, False, False
p_ch, p_xy, fir_t, fir_xy = 0.0, None, 0.0, (320, 240)
bf_ch, bf_t, bf_xy, bf_playing = 0.0, 0.0, (320, 240), False
dia_t, dia_buf, dia_stars = 0.0, [], []
show_hud = True


def pointing(h):
    return h[8].y < h[6].y and h[16].y > h[14].y and h[20].y > h[18].y


def open_palm(h, nose_y=0.0):
    if not h:
        return False
    # Palm must be below nose level so raising hands for Absolute Cinema never triggers it
    if h[9].y < nose_y + 0.05:
        return False
    fingers_open = all(h[tip].y < h[pip].y for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)])
    palm_w = math.hypot(h[5].x - h[17].x, h[5].y - h[17].y) + 1e-6
    thumb_open = math.hypot(h[4].x - h[17].x, h[4].y - h[17].y) > palm_w * 1.25
    return fingers_open and thumb_open


def pt_xy(h, idx, w, height):
    pt = h[idx]
    return int(pt.x * w), int(pt.y * height)
def anime_bloom(f, c, r, core_bgr, glow_bgr, flare=False):
    glow_layer = np.zeros_like(f)
    cv2.circle(glow_layer, c, max(8, r), glow_bgr, -1)
    cv2.circle(glow_layer, c, max(4, int(r * 0.45)), core_bgr, -1)
    if flare:
        cv2.ellipse(glow_layer, c, (int(r * 4.5), max(3, int(r * 0.14))), 0, 0, 360, glow_bgr, -1)
        cv2.ellipse(glow_layer, c, (int(r * 2.8), max(2, int(r * 0.07))), 0, 0, 360, core_bgr, -1)
    k = max(15, (int(r * 1.6) | 1))
    return cv2.add(f, cv2.GaussianBlur(glow_layer, (k, k), 0))


def speed_lines(f, c, inner_r, col=(255, 255, 255), count=36, thick=2):
    h, w, _ = f.shape
    diag = int(math.hypot(w, h))
    for _ in range(count):
        ang = random.uniform(0, 6.283)
        r1 = random.randint(max(10, inner_r), max(20, inner_r + 90))
        cv2.line(
            f,
            (int(c[0] + math.cos(ang) * r1), int(c[1] + math.sin(ang) * r1)),
            (int(c[0] + math.cos(ang) * diag), int(c[1] + math.sin(ang) * diag)),
            col,
            thick,
            cv2.LINE_AA,
        )


def fork_lightning(f, c, length, outer_col, inner_col, bolts=10):
    for _ in range(bolts):
        ang, (px, py), seg = random.uniform(0, 6.283), c, length / 6.0
        for s in range(1, 7):
            ang += random.uniform(-0.45, 0.45)
            nx, ny = int(px + math.cos(ang) * seg), int(py + math.sin(ang) * seg)
            cv2.line(f, (px, py), (nx, ny), outer_col, 4, cv2.LINE_AA)
            cv2.line(f, (px, py), (nx, ny), inner_col, 1, cv2.LINE_AA)
            if s in (2, 4) and random.random() < 0.65:
                b_ang = ang + random.choice([-0.7, 0.7])
                cv2.line(
                    f,
                    (nx, ny),
                    (int(nx + math.cos(b_ang) * seg * 1.4), int(ny + math.sin(b_ang) * seg * 1.4)),
                    outer_col,
                    2,
                    cv2.LINE_AA,
                )
            px, py = nx, ny


def fx_black_flash(f, el, c):
    h, w, _ = f.shape
    t = el / 0.85
    if t < 0.20:
        _, bw = cv2.threshold(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), 110, 255, cv2.THRESH_BINARY_INV)
        f = cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)
        speed_lines(f, c, 45, col=(0, 0, 255), count=48, thick=2)
    else:
        f = cv2.addWeighted(
            cv2.convertScaleAbs(f, alpha=0.65, beta=-20),
            0.8,
            np.full_like(f, (10, 5, 45)),
            0.2 * (1.0 - t),
            0,
        )
        speed_lines(f, c, int(60 + 180 * t), col=(35, 25, 235), count=30, thick=1)
    f = anime_bloom(f, c, int(35 + 45 * (1.0 - t)), (255, 255, 255), (20, 15, 220), flare=True)
    fork_lightning(f, c, int(140 + 220 * t), outer_col=(25, 15, 245), inner_col=(0, 0, 0), bolts=14)
    sk = int(22 * (1.0 - t))
    if sk > 0:
        f = cv2.warpAffine(
            f,
            np.float32([[1, 0, random.randint(-sk, sk)], [0, 1, random.randint(-sk, sk)]]),
            (w, h),
        )
    fn, sc = cv2.FONT_HERSHEY_TRIPLEX, max(0.95, w / 520.0)
    tw = cv2.getTextSize("BLACK FLASH", fn, sc, 3)[0][0]
    tx, ty = max(20, min(w - tw - 20, c[0] - tw // 2)), max(60, c[1] - 55)
    cv2.putText(f, "BLACK FLASH", (tx + 3, ty + 3), fn, sc, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(f, "BLACK FLASH", (tx, ty), fn, sc, (45, 45, 255), 2, cv2.LINE_AA)
    return f


WIN_FONTS = [
    f
    for f in [
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\GOTHIC.TTF",
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\georgia.ttf",
        r"C:\Windows\Fonts\courbd.ttf",
        r"C:\Windows\Fonts\comicbd.ttf",
        r"C:\Windows\Fonts\timesbd.ttf",
        r"C:\Windows\Fonts\trebucbd.ttf",
        r"C:\Windows\Fonts\verdanab.ttf",
        r"C:\Windows\Fonts\palab.ttf",
        r"C:\Windows\Fonts\lucon.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\constanb.ttf",
        r"C:\Windows\Fonts\corbelb.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ]
    if os.path.exists(f)
]


def fx_cinema(f, el):
    h, w, _ = f.shape
    al = el / 0.4 if el < 0.4 else (max(0.0, (3.2 - el) / 0.8) if el > 2.4 else 1.0)
    ly = cv2.cvtColor(
        cv2.convertScaleAbs(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), alpha=1.25, beta=-15),
        cv2.COLOR_GRAY2BGR,
    )
    bh = int(h * 0.15)
    cv2.rectangle(ly, (0, 0), (w, bh), (0, 0, 0), -1)
    cv2.rectangle(ly, (0, h - bh), (w, h), (0, 0, 0), -1)
    t, font_size = "ABSOLUTE CINEMA", max(26, int(w / 18))
    pil_img = Image.fromarray(cv2.cvtColor(ly, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    font = ImageFont.truetype(WIN_FONTS[int(el * 12) % len(WIN_FONTS)], font_size) if WIN_FONTS else ImageFont.load_default()
    bbox = draw.textbbox((0, 0), t, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (w - tw) // 2, h - bh + (bh - th) // 2 - bbox[1]
    draw.text((tx, ty), t, font=font, fill=(255, 255, 255))
    ly = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    line_y = h - bh // 2
    if tx - 18 > 40:
        cv2.line(ly, (40, line_y), (tx - 18, line_y), (220, 220, 220), 2)
        cv2.line(ly, (tx + tw + 18, line_y), (w - 40, line_y), (220, 220, 220), 2)
    return cv2.addWeighted(ly, al, f, 1.0 - al, 0)


def fx_diavolo_loop(live_f, el, buf, stars, live_mask=None):
    h, w, _ = live_f.shape
    cx, cy = w // 2, h // 2
    horizon_y = int(h * 0.62)

    # 1. Deep 80s Synthwave Sky & Horizon Background
    bg = np.zeros_like(live_f)
    y_idx = np.arange(h, dtype=np.float32)[:, None]
    sky_mask = y_idx < horizon_y
    t_sky = np.clip(y_idx / max(1, horizon_y), 0.0, 1.0)
    b_ch = np.where(sky_mask, 55 + 115 * (t_sky ** 1.4), 22)
    g_ch = np.where(sky_mask, 8 + 22 * (t_sky ** 2.0), 6)
    r_ch = np.where(sky_mask, 35 + 175 * (t_sky ** 1.3), 38)
    bg[:, :, 0] = np.clip(b_ch, 0, 255).astype(np.uint8)
    bg[:, :, 1] = np.clip(g_ch, 0, 255).astype(np.uint8)
    bg[:, :, 2] = np.clip(r_ch, 0, 255).astype(np.uint8)

    # Drifting Synthwave Starfield
    for sx, sy, spd in stars:
        py = int(sy * 0.60)
        px = int((sx + el * spd * 35) % w)
        if 0 <= px < w and 0 <= py < horizon_y - 10:
            col = (255, 220, 180) if spd > 1.3 else (255, 160, 240)
            cv2.circle(bg, (px, py), 2 if spd > 1.5 else 1, col, -1)

    # Retro Outrun Sun with horizontal slice bars
    sun_r = int(min(w, h) * 0.19)
    sun_c = (cx, horizon_y - int(sun_r * 0.25))
    sun_layer = np.zeros_like(bg)
    cv2.circle(sun_layer, sun_c, sun_r, (90, 60, 255), -1)
    cv2.circle(sun_layer, (sun_c[0], sun_c[1] - int(sun_r * 0.15)), int(sun_r * 0.78), (60, 165, 255), -1)
    for k in range(5):
        bar_y = sun_c[1] + int(sun_r * (0.08 + k * 0.17))
        bar_h = max(2, int(sun_r * (0.03 + k * 0.015)))
        cv2.rectangle(sun_layer, (sun_c[0] - sun_r, bar_y), (sun_c[0] + sun_r, bar_y + bar_h), (0, 0, 0), -1)
    sun_layer[horizon_y:, :] = 0
    bg = cv2.add(bg, sun_layer)

    # Clean, flat Synthwave Floor Grid
    grid_col = (235, 90, 245)
    cv2.line(bg, (0, horizon_y), (w, horizon_y), (255, 170, 255), 2, cv2.LINE_AA)
    scroll = (el * 1.4) % 1.0
    for i in range(1, 9):
        t = ((i - 1 + scroll) / 8.0) ** 1.8
        gy = int(horizon_y + (h - horizon_y) * t)
        if horizon_y < gy < h:
            cv2.line(bg, (0, gy), (w, gy), grid_col, 1, cv2.LINE_AA)
    for i in range(-10, 11):
        spread = i / 10.0
        x_top = int(cx + spread * (w * 0.28))
        x_bot = int(cx + spread * (w * 1.45))
        cv2.line(bg, (x_top, horizon_y), (x_bot, h), grid_col, 1, cv2.LINE_AA)

    def grade_person(img, tint_bgr=(1.10, 0.94, 1.14)):
        graded = cv2.convertScaleAbs(img, alpha=1.08, beta=6)
        b, g, r = cv2.split(graded)
        return cv2.merge([
            np.clip(b * tint_bgr[0], 0, 255).astype(np.uint8),
            np.clip(g * tint_bgr[1], 0, 255).astype(np.uint8),
            np.clip(r * tint_bgr[2], 0, 255).astype(np.uint8),
        ])

    canvas = bg.copy()

    # 2. Layer 6 Staggered Full-Color Past Clones fanning out behind your live body
    n_buf = len(buf)
    if n_buf >= 2:
        clone_configs = [
            (0.00, -180, 0.36, (1.42, 0.92, 0.85)),  # Far left (oldest frame)
            (0.18,  180, 0.42, (0.95, 0.88, 1.42)),  # Far right
            (0.36, -120, 0.52, (1.32, 1.05, 0.90)),  # Mid-far left
            (0.54,  120, 0.60, (1.12, 0.88, 1.35)),  # Mid-far right
            (0.72,  -60, 0.72, (1.22, 1.02, 1.05)),  # Near left
            (0.88,   60, 0.82, (1.15, 0.95, 1.25)),  # Near right (most recent past frame)
        ]
        for buf_ratio, shift_x, opacity, tint in clone_configs:
            idx = min(n_buf - 1, int(buf_ratio * (n_buf - 1)))
            past_f, past_m = buf[idx]
            if past_m is not None:
                m_shift = np.roll(past_m, shift_x, axis=1)
                if shift_x < 0:
                    m_shift[:, shift_x:] = 0.0
                elif shift_x > 0:
                    m_shift[:, :shift_x] = 0.0
                f_shift = np.roll(grade_person(past_f, tint), shift_x, axis=1)
                alpha = (m_shift * opacity)[..., None]
                canvas = (f_shift * alpha + canvas * (1.0 - alpha)).astype(np.uint8)

    # 3. Composite YOUR Live Full-Color Body cleanly in front
    live_graded = grade_person(live_f)
    if live_mask is not None:
        alpha_live = live_mask[..., None]
        out = (live_graded * alpha_live + canvas * (1.0 - alpha_live)).astype(np.uint8)
    else:
        out = cv2.addWeighted(live_graded, 0.78, canvas, 0.45, 0)

    return out


def draw_hud(f, states, progress_info):
    h, w, _ = f.shape
    overlay = f.copy()
    cv2.rectangle(overlay, (10, 10), (275, 145), (15, 15, 20), -1)
    f = cv2.addWeighted(overlay, 0.55, f, 0.45, 0)
    cv2.rectangle(f, (10, 10), (275, 145), (120, 120, 140), 1)
    items = [
        ("2 Hands Up: Cinema", states["cinema"], (255, 255, 255)),
        ("2 Open Palms: Diavolo Loop", states["diavolo"], (60, 60, 245)),
        ("2 Hands Close: Black Flash", states["bf"], (60, 60, 255)),
        ("2 Index Point: Purple", states["purple"], (245, 90, 220)),
    ]
    cv2.putText(f, "GESTURE HUD [H: Hide]", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (180, 220, 255), 1, cv2.LINE_AA)
    for idx, (label, is_active, active_col) in enumerate(items):
        cv2.putText(
            f,
            ("> " if is_active else "  ") + label,
            (18, 55 + idx * 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            active_col if is_active else (190, 190, 200),
            2 if is_active else 1,
            cv2.LINE_AA,
        )
    if progress_info:
        title, ratio, bar_col = progress_info
        cv2.rectangle(f, (30, h - 22), (w - 30, h - 10), (30, 30, 40), -1)
        cv2.rectangle(f, (30, h - 22), (30 + int((w - 60) * max(0.0, min(1.0, ratio))), h - 10), bar_col, -1)
        cv2.putText(f, title, (30, h - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.48, bar_col, 1, cv2.LINE_AA)
    return f


with vision.HolisticLandmarker.create_from_options(opts) as det:
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = cv2.flip(f, 1)
        raw_f = f.copy()
        h, w, _ = f.shape
        min_dim = min(w, h)
        now = time.monotonic()
        progress_info = None
        out = det.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB)),
            int(now * 1000),
        )

        # Extract smooth segmentation mask for crisp full-body cutouts
        seg_mask = None
        if out.segmentation_mask is not None:
            raw_m = out.segmentation_mask.numpy_view()
            if raw_m.shape[:2] != (h, w):
                raw_m = cv2.resize(raw_m, (w, h))
            seg_mask = cv2.GaussianBlur((raw_m > 0.45).astype(np.float32), (9, 9), 0)

        if out.face_landmarks:
            for i in range(len(MID) - 1):
                p1, p2 = out.face_landmarks[MID[i]], out.face_landmarks[MID[i + 1]]
                cv2.line(f, (int(p1.x * w), int(p1.y * h)), (int(p2.x * w), int(p2.y * h)), (0, 255, 0), 2)

        up = False
        if out.pose_landmarks:
            du.draw_landmarks(
                f,
                out.pose_landmarks,
                vision.PoseLandmarksConnections.POSE_LANDMARKS,
                ds.get_default_pose_landmarks_style(),
            )
            up = out.pose_landmarks[15].y < out.pose_landmarks[0].y and out.pose_landmarks[16].y < out.pose_landmarks[0].y
        if up and not was_up and now - cin_t > 4.2:
            cin_t, cin_playing = now, True
            play_sfx("cinema")
        was_up = up

        cin_on, bf_on, fir_on, dia_on = (
            (cin_t > 0 and now - cin_t < 3.2),
            (bf_t > 0 and now - bf_t < 0.85),
            (fir_t > 0 and now - fir_t < 1.3),
            (dia_t > 0 and now - dia_t < 15.0),
        )
        if not cin_on and cin_playing:
            stop_sfx("cinema")
            cin_playing = False

        ha, hb = out.left_hand_landmarks, out.right_hand_landmarks
        for hd in (ha, hb):
            if hd:
                du.draw_landmarks(
                    f,
                    hd,
                    vision.HandLandmarksConnections.HAND_CONNECTIONS,
                    ds.get_default_hand_landmarks_style(),
                    ds.get_default_hand_connections_style(),
                )

        # Diavolo Infinite Death Loop trigger (Both palms open below nose level)
        nose_y = out.pose_landmarks[0].y if out.pose_landmarks else 0.35
        if not (up or cin_on or bf_on or fir_on or dia_on) and (now - dia_t > DIA_DUR + 1.0):
            if open_palm(ha, nose_y) and open_palm(hb, nose_y):
                dia_t, dia_on = now, True
                dia_buf = [(raw_f.copy(), seg_mask)]
                dia_stars = [(random.randint(0, w - 1), random.randint(0, h - 1), random.uniform(0.6, 2.0)) for _ in range(95)]
                play_sfx("diavolo")

        if dia_on:
            dia_buf.append((raw_f.copy(), seg_mask))
            if len(dia_buf) > 30:
                dia_buf.pop(0)

        covering = False
        close_thresh = min_dim * 0.23
        if ha and hb and not (up or cin_on or bf_on or dia_on):
            ax, ay, bx, by = *pt_xy(ha, 9, w, h), *pt_xy(hb, 9, w, h)
            if math.hypot(bx - ax, by - ay) < close_thresh and not (pointing(ha) and pointing(hb)):
                covering = True
                if not bf_playing:
                    play_sfx("blackflash")
                    bf_playing = True
                bf_ch, bf_xy = min(1.0, bf_ch + 0.07), ((ax + bx) // 2, (ay + by) // 2)
                progress_info = ("CURSED ENERGY", bf_ch, (60, 60, 255))
                f = anime_bloom(f, bf_xy, int(18 + 22 * bf_ch), (255, 200, 200), (20, 15, 210))
                fork_lightning(f, bf_xy, int(55 + 75 * bf_ch), outer_col=(25, 15, 240), inner_col=(0, 0, 0), bolts=7)
                cv2.putText(
                    f,
                    "READY! PUNCH!" if bf_ch >= 0.7 else f"CURSED ENERGY {int(bf_ch * 100)}%",
                    (bf_xy[0] - 95, bf_xy[1] + 75),
                    cv2.FONT_HERSHEY_DUPLEX,
                    0.58,
                    (60, 60, 255),
                    2,
                    cv2.LINE_AA,
                )
        if not covering:
            if bf_ch >= 0.7 and not bf_on:
                sh = ha or hb
                bf_xy = pt_xy(sh, 9, w, h) if sh else bf_xy
                bf_t = now
                bf_playing = False
            elif bf_playing and not bf_on:
                stop_sfx("blackflash")
                bf_playing = False
            bf_ch = max(0.0, bf_ch - 0.12)

        if up or cin_on or covering or bf_on or dia_on:
            p_ch = 0.0
        elif not fir_on:
            pa = ha if (ha and pointing(ha)) else None
            pb = hb if (hb and pointing(hb)) else None
            if pa and pb:
                x1, y1 = pt_xy(pa, 8, w, h)
                x2, y2 = pt_xy(pb, 8, w, h)
                if math.hypot(x2 - x1, y2 - y1) < close_thresh:
                    p_ch, p_xy = min(1.0, p_ch + 0.07), ((x1 + x2) // 2, (y1 + y2) // 2)
                    progress_info = ("HOLLOW PURPLE", p_ch, (245, 90, 220))
                    r = int(26 + 34 * p_ch)
                    f = cv2.convertScaleAbs(f, alpha=0.82, beta=-10)
                    f = anime_bloom(f, p_xy, r, (255, 255, 255), (235, 30, 185), flare=True)
                    fork_lightning(f, p_xy, int(r * 2.6), outer_col=(240, 40, 200), inner_col=(255, 240, 255), bolts=10)
                    cv2.putText(
                        f,
                        "DROP 1 HAND TO FIRE!" if p_ch >= 0.7 else f"HOLLOW PURPLE {int(p_ch * 100)}%",
                        (p_xy[0] - 125, p_xy[1] - r - 25),
                        cv2.FONT_HERSHEY_DUPLEX,
                        0.58,
                        (255, 210, 255),
                        2,
                        cv2.LINE_AA,
                    )
                elif p_ch >= 0.7 and p_xy:
                    fir_t, fir_xy, p_ch = now, p_xy, 0.0
                    play_sfx("purple")
                else:
                    p_ch = max(0.0, p_ch - 0.1)
                    lp, rp = ((x1, y1), (x2, y2)) if x1 < x2 else ((x2, y2), (x1, y1))
                    f = anime_bloom(f, lp, 18, (255, 255, 255), (255, 110, 0))
                    f = anime_bloom(f, rp, 18, (255, 255, 255), (20, 20, 255))
            elif p_ch >= 0.7 and p_xy:
                sh = pa or pb or ha or hb
                fir_xy, fir_t, p_ch = (pt_xy(sh, 8, w, h) if sh else p_xy), now, 0.0
                play_sfx("purple")
            else:
                p_ch = max(0.0, p_ch - 0.1)
                sh = pa or pb
                if sh:
                    px, py = pt_xy(sh, 8, w, h)
                    f = anime_bloom(
                        f,
                        (px, py),
                        18,
                        (255, 255, 255),
                        (255, 110, 0) if px < w // 2 else (20, 20, 255),
                    )

        if fir_on:
            t = (now - fir_t) / 1.3
            ah = ha or hb
            ox, oy = pt_xy(ah, 8, w, h) if ah else fir_xy
            bx, by = int(ox + (w // 2 - ox) * (t ** 1.3)), int(oy + (h // 2 - oy) * (t ** 1.3))
            br = int(45 + max(w, h) * 0.45 * (t ** 1.9))
            f = cv2.convertScaleAbs(f, alpha=0.65, beta=-15)
            speed_lines(f, (bx, by), int(br * 0.8), col=(255, 170, 255), count=42, thick=2)
            f = anime_bloom(f, (bx, by), br, (255, 255, 255), (240, 35, 195), flare=True)
            fork_lightning(f, (bx, by), int(br * 2.2), outer_col=(245, 50, 210), inner_col=(255, 255, 255), bolts=14)
            sk = int(18 * (1.0 - t))
            if sk > 0:
                f = cv2.warpAffine(
                    f,
                    np.float32([[1, 0, random.randint(-sk, sk)], [0, 1, random.randint(-sk, sk)]]),
                    (w, h),
                )

        if dia_on:
            f = fx_diavolo_loop(f, now - dia_t, dia_buf, dia_stars, seg_mask)
        if bf_on:
            bh = ha or hb
            f = fx_black_flash(f, now - bf_t, pt_xy(bh, 9, w, h) if bh else bf_xy)
        if cin_on:
            f = fx_cinema(f, now - cin_t)

        if show_hud:
            states = {
                "cinema": cin_on,
                "diavolo": dia_on,
                "bf": bf_on or covering,
                "purple": fir_on or p_ch > 0,
            }
            f = draw_hud(f, states, progress_info)

        cv2.imshow(WIN_NAME, f)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("h"):
            show_hud = not show_hud

pygame.mixer.stop()
cap.release()
cv2.destroyAllWindows()


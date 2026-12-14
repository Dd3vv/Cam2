<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>CAM2 // PEAK HOLISTIC FX</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: #04060b;
      color: #00f0ff;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      display: flex;
      flex-direction: column;
      align-items: center;
      min-height: 100vh;
      padding: 0.8rem;
    }
    header {
      width: 100%;
      max-width: 820px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 0.6rem;
    }
    header span { font-weight: 800; font-size: 1rem; letter-spacing: 1.5px; }
    a.back {
      color: #00f0ff;
      text-decoration: none;
      border: 1px solid #00f0ff;
      padding: 0.4rem 0.75rem;
      font-size: 0.78rem;
    }
    .viewport {
      position: relative;
      width: 100%;
      max-width: 820px;
      aspect-ratio: 4 / 3;
      background: #0a101c;
      border: 1px solid rgba(0, 240, 255, 0.45);
      overflow: hidden;
    }
    video, canvas { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
    .controls {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 0.55rem;
      margin-top: 0.75rem;
      width: 100%;
      max-width: 820px;
    }
    button {
      min-height: 44px;
      background: #00f0ff;
      color: #04060b;
      border: none;
      font-family: inherit;
      font-weight: 700;
      font-size: 0.8rem;
      cursor: pointer;
      text-transform: uppercase;
    }
    button.secondary { background: transparent; color: #00f0ff; border: 1px solid #00f0ff; }
    #status { margin-top: 0.6rem; font-size: 0.82rem; color: #00ff9d; text-align: center; font-weight: bold; }
  </style>
</head>
<body>
  <header>
    <span>CAM2 // PEAK HOLISTIC FX</span>
    <a href="/" class="back">← VAULT</a>
  </header>
  <div class="viewport">
    <video id="webcam" autoplay playsinline muted></video>
    <canvas id="fxCanvas"></canvas>
  </div>
  <div class="controls">
    <button id="startBtn">▶ Start Camera</button>
    <button id="flipBtn" class="secondary">↻ Flip Cam</button>
    <button id="hudBtn" class="secondary">Toggle HUD</button>
  </div>
  <div id="status">Loading Holistic Landmarker (Face + Pose + Dual Hands)...</div>

  <script type="module">
    const CDN_BASE = "https:/" + "/cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";
    const HOST = "storage." + "googleapis" + ".com";
    const HOLISTIC_MODEL = "https://" + HOST + "/mediapipe-models/holistic_landmarker/holistic_landmarker/float16/1/holistic_landmarker.task";
    const RAW_GH = "https:/" + "/https://githubusercontent.com";

    const video = document.getElementById("webcam");
    const canvas = document.getElementById("fxCanvas");
    const ctx = canvas.getContext("2d");
    const statusEl = document.getElementById("status");

    let holistic = null, facingMode = "user", stream = null, showHud = true;
    let cinT = 0, wasUp = false, cinPlaying = false;
    let pCh = 0, pXY = null, firT = 0, firXY = { x: 320, y: 240 };
    let bfCh = 0, bfT = 0, bfXY = { x: 320, y: 240 }, bfPlaying = false;
    let diaT = 0, diaBuf = [], diaStars = [];
    const segCanvas = document.createElement("canvas");
    const segCtx = segCanvas.getContext("2d");

    const SFX = {
      blackflash: new Audio(RAW_GH + "black-flash-gojo-satoru-jk.mp3"),
      purple: new Audio(RAW_GH + "hollow-purple.mp3"),
      cinema: new Audio(RAW_GH + "absolute-cinema-meme.mp3"),
      diavolo: new Audio(RAW_GH + "diavolo-loop.mp3")
    };
    Object.values(SFX).forEach(a => { a.crossOrigin = "anonymous"; a.preload = "auto"; });

    function playSfx(key) {
      Object.values(SFX).forEach(a => { a.pause(); a.currentTime = 0; });
      if (SFX[key]) SFX[key].play().catch(() => {});
    }
    function stopSfx(key) {
      if (SFX[key]) { SFX[key].pause(); SFX[key].currentTime = 0; }
    }

    const MID = new Array(10,151,9,8,168,6,197,195,5,4,1,19,94,2,164,0,17,18,200,199,175,152);
    const HAND_LINKS = new Array(
      new Array(0,1),new Array(1,2),new Array(2,3),new Array(3,4),
      new Array(0,5),new Array(5,6),new Array(6,7),new Array(7,8),
      new Array(5,9),new Array(9,10),new Array(10,11),new Array(11,12),
      new Array(9,13),new Array(13,14),new Array(14,15),new Array(15,16),
      new Array(13,17),new Array(17,18),new Array(18,19),new Array(19,20),new Array(0,17)
    );
    const POSE_LINKS = new Array(
      new Array(11,12),new Array(11,13),new Array(13,15),new Array(12,14),new Array(14,16),
      new Array(11,23),new Array(12,24),new Array(23,24)
    );
    function mapX(nx, w) { return (facingMode === "user" ? 1 - nx : nx) * w; }
    function ptXY(h, idx, w, height) {
      const pt = h.at(idx);
      return { x: mapX(pt.x, w), y: pt.y * height };
    }
    function pointing(h) {
      return h.at(8).y < h.at(6).y && h.at(16).y > h.at(14).y && h.at(20).y > h.at(18).y;
    }
    function openPalm(h, noseY) {
      if (!h || h.at(9).y < noseY + 0.05) return false;
      const fingersOpen = h.at(8).y < h.at(6).y && h.at(12).y < h.at(10).y && h.at(16).y < h.at(14).y && h.at(20).y < h.at(18).y;
      const palmW = Math.hypot(h.at(5).x - h.at(17).x, h.at(5).y - h.at(17).y) + 1e-6;
      const thumbOpen = Math.hypot(h.at(4).x - h.at(17).x, h.at(4).y - h.at(17).y) > palmW * 1.25;
      return fingersOpen && thumbOpen;
    }

    function animeBloom(c, r, coreCol, glowCol, flare) {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";
      const g = ctx.createRadialGradient(c.x, c.y, 2, c.x, c.y, Math.max(12, r * 2.1));
      g.addColorStop(0, coreCol);
      g.addColorStop(0.35, glowCol);
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(c.x, c.y, Math.max(12, r * 2.1), 0, Math.PI * 2);
      ctx.fill();
      if (flare) {
        const fg = ctx.createRadialGradient(c.x, c.y, 1, c.x, c.y, r * 4.5);
        fg.addColorStop(0, coreCol);
        fg.addColorStop(0.4, glowCol);
        fg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = fg;
        ctx.beginPath();
        ctx.ellipse(c.x, c.y, r * 4.5, Math.max(3, r * 0.14), 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    function speedLines(c, innerR, col, count, thick) {
      const w = canvas.width, h = canvas.height;
      const diag = Math.hypot(w, h);
      ctx.save();
      ctx.strokeStyle = col;
      ctx.lineWidth = thick;
      for (let i = 0; i < count; i++) {
        const ang = Math.random() * Math.PI * 2;
        const r1 = innerR + Math.random() * 90;
        ctx.beginPath();
        ctx.moveTo(c.x + Math.cos(ang) * r1, c.y + Math.sin(ang) * r1);
        ctx.lineTo(c.x + Math.cos(ang) * diag, c.y + Math.sin(ang) * diag);
        ctx.stroke();
      }
      ctx.restore();
    }

    function forkLightning(c, length, outerCol, innerCol, bolts) {
      ctx.save();
      for (let b = 0; b < bolts; b++) {
        let ang = Math.random() * Math.PI * 2;
        let px = c.x, py = c.y;
        const seg = length / 6.0;
        for (let s = 1; s < 7; s++) {
          ang += (Math.random() - 0.5) * 0.9;
          const nx = px + Math.cos(ang) * seg;
          const ny = py + Math.sin(ang) * seg;
          ctx.strokeStyle = outerCol;
          ctx.lineWidth = 4;
          ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(nx, ny); ctx.stroke();
          ctx.strokeStyle = innerCol;
          ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(nx, ny); ctx.stroke();
          if ((s === 2 || s === 4) && Math.random() < 0.65) {
            const bAng = ang + (Math.random() < 0.5 ? -0.7 : 0.7);
            ctx.strokeStyle = outerCol;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(nx, ny);
            ctx.lineTo(nx + Math.cos(bAng) * seg * 1.4, ny + Math.sin(bAng) * seg * 1.4);
            ctx.stroke();
          }
          px = nx; py = ny;
        }
      }
      ctx.restore();
    }

    function fxBlackFlash(el, c) {
      const w = canvas.width, h = canvas.height;
      const t = el / 0.85;
      if (t < 0.20) {
        const img = ctx.getImageData(0, 0, w, h);
        const d = img.data;
        for (let i = 0; i < d.length; i += 4) {
          const gray = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
          const val = gray > 110 ? 0 : 255;
          d[i] = d[i + 1] = d[i + 2] = val;
        }
        ctx.putImageData(img, 0, 0);
        speedLines(c, 45, "#ff0000", 48, 2);
      } else {
        ctx.fillStyle = "rgba(35, 5, 10, 0.35)";
        ctx.fillRect(0, 0, w, h);
        speedLines(c, 60 + 180 * t, "#eb1923", 30, 1);
      }
      animeBloom(c, 35 + 45 * (1 - t), "#ffffff", "rgba(220, 15, 20, 0.9)", true);
      forkLightning(c, 140 + 220 * t, "#f50f19", "#000000", 14);
      const fontSize = Math.max(28, Math.floor(w / 14));
      ctx.font = "900 " + fontSize + "px Impact, sans-serif";
      const tw = ctx.measureText("BLACK FLASH").width;
      const tx = Math.max(20, Math.min(w - tw - 20, c.x - tw / 2));
      const ty = Math.max(60, c.y - 55);
      ctx.fillStyle = "#000000"; ctx.fillText("BLACK FLASH", tx + 3, ty + 3);
      ctx.fillStyle = "#ff2d2d"; ctx.fillText("BLACK FLASH", tx, ty);
    }

    function fxCinema(el) {
      const w = canvas.width, h = canvas.height;
      const al = el < 0.4 ? el / 0.4 : (el > 2.4 ? Math.max(0, (3.2 - el) / 0.8) : 1.0);
      ctx.save();
      ctx.globalAlpha = al;
      ctx.filter = "grayscale(100%) contrast(135%) brightness(90%)";
      ctx.drawImage(canvas, 0, 0);
      ctx.filter = "none";
      const bh = Math.floor(h * 0.15);
      ctx.fillStyle = "#000000";
      ctx.fillRect(0, 0, w, bh);
      ctx.fillRect(0, h - bh, w, bh);
      const fonts = new Array("Impact", "Georgia", "Courier New", "Arial Black", "Times New Roman");
      const fSize = Math.max(24, Math.floor(w / 18));
      ctx.font = "bold " + fSize + "px " + fonts.at(Math.floor(el * 12) % fonts.length);
      ctx.fillStyle = "#ffffff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const textY = h - bh / 2;
      ctx.fillText("ABSOLUTE CINEMA", w / 2, textY);
      const tw = ctx.measureText("ABSOLUTE CINEMA").width;
      if (w / 2 - tw / 2 - 18 > 40) {
        ctx.strokeStyle = "#dcdcdc";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(40, textY); ctx.lineTo(w / 2 - tw / 2 - 18, textY);
        ctx.moveTo(w / 2 + tw / 2 + 18, textY); ctx.lineTo(w - 40, textY);
        ctx.stroke();
      }
      ctx.restore();
    }

    function fxDiavoloLoop(el, liveSnap, maskCanvas) {
      const w = canvas.width, h = canvas.height;
      const cx = w / 2, horizonY = Math.floor(h * 0.62);
      const sky = ctx.createLinearGradient(0, 0, 0, horizonY);
      sky.addColorStop(0, "rgb(35, 8, 55)");
      sky.addColorStop(1, "rgb(210, 30, 170)");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, w, horizonY);
      ctx.fillStyle = "rgb(38, 6, 22)";
      ctx.fillRect(0, horizonY, w, h - horizonY);

      diaStars.forEach(s => {
        const py = s.y * 0.60;
        const px = (s.x + el * s.spd * 35) % w;
        if (py < horizonY - 10) {
          ctx.fillStyle = s.spd > 1.3 ? "rgb(180,220,255)" : "rgb(240,160,255)";
          ctx.fillRect(px, py, s.spd > 1.5 ? 2 : 1, s.spd > 1.5 ? 2 : 1);
        }
      });

      const sunR = Math.min(w, h) * 0.19;
      const sunX = cx, sunY = horizonY - sunR * 0.25;
      ctx.save();
      ctx.beginPath(); ctx.rect(0, 0, w, horizonY); ctx.clip();
      const sunG = ctx.createLinearGradient(0, sunY - sunR, 0, sunY + sunR);
      sunG.addColorStop(0, "rgb(255, 220, 60)");
      sunG.addColorStop(1, "rgb(255, 45, 110)");
      ctx.fillStyle = sunG;
      ctx.beginPath(); ctx.arc(sunX, sunY, sunR, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "rgb(180, 25, 145)";
      for (let k = 0; k < 5; k++) {
        const by = sunY + sunR * (0.08 + k * 0.17);
        const bh = Math.max(2, sunR * (0.03 + k * 0.015));
        ctx.fillRect(sunX - sunR, by, sunR * 2, bh);
      }
      ctx.restore();

      ctx.strokeStyle = "rgb(245, 90, 235)";
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(0, horizonY); ctx.lineTo(w, horizonY); ctx.stroke();
      const scroll = (el * 1.4) % 1.0;
      for (let i = 1; i < 9; i++) {
        const t = Math.pow((i - 1 + scroll) / 8.0, 1.8);
        const gy = horizonY + (h - horizonY) * t;
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke();
      }
      for (let i = -10; i <= 10; i++) {
        const sp = i / 10.0;
        ctx.beginPath();
        ctx.moveTo(cx + sp * (w * 0.28), horizonY);
        ctx.lineTo(cx + sp * (w * 1.45), h);
        ctx.stroke();
      }

      if (diaBuf.length >= 2) {
        const configs = new Array(
          { r: 0.00, sx: -160, a: 0.36 }, { r: 0.18, sx: 160, a: 0.42 },
          { r: 0.36, sx: -105, a: 0.52 }, { r: 0.54, sx: 105, a: 0.60 },
          { r: 0.72, sx: -52,  a: 0.72 }, { r: 0.88, sx: 52,  a: 0.82 }
        );
        configs.forEach(cfg => {
          const idx = Math.min(diaBuf.length - 1, Math.floor(cfg.r * (diaBuf.length - 1)));
          const item = diaBuf.at(idx);
          if (item) {
            ctx.save();
            ctx.globalAlpha = cfg.a;
            ctx.drawImage(item, cfg.sx, 0, w, h);
            ctx.restore();
          }
        });
      }
      ctx.save();
      ctx.globalAlpha = 0.88;
      ctx.drawImage(maskCanvas || liveSnap, 0, 0, w, h);
      ctx.restore();
    }
    function drawHud(states, progressInfo) {
      const w = canvas.width, h = canvas.height;
      ctx.save();
      ctx.fillStyle = "rgba(15, 15, 20, 0.65)";
      ctx.fillRect(10, 10, 275, 138);
      ctx.strokeStyle = "rgb(120, 120, 140)";
      ctx.lineWidth = 1;
      ctx.strokeRect(10, 10, 275, 138);

      ctx.font = "bold 13px monospace";
      ctx.fillStyle = "rgb(180, 220, 255)";
      ctx.fillText("GESTURE HUD [Toggle Below]", 20, 30);

      const items = new Array(
        { label: "2 Hands Up: Cinema", active: states.cinema, col: "#ffffff" },
        { label: "2 Open Palms: Diavolo Loop", active: states.diavolo, col: "#ff3c3c" },
        { label: "2 Hands Close: Black Flash", active: states.bf, col: "#ff3c3c" },
        { label: "2 Index Point: Purple", active: states.purple, col: "#dc5af5" }
      );
      items.forEach((it, idx) => {
        ctx.font = (it.active ? "bold " : "") + "12px monospace";
        ctx.fillStyle = it.active ? it.col : "#bebec8";
        ctx.fillText((it.active ? "> " : "  ") + it.label, 18, 55 + idx * 22);
      });

      if (progressInfo) {
        ctx.fillStyle = "rgba(30, 30, 40, 0.85)";
        ctx.fillRect(30, h - 22, w - 60, 12);
        ctx.fillStyle = progressInfo.col;
        ctx.fillRect(30, h - 22, (w - 60) * Math.max(0, Math.min(1, progressInfo.ratio)), 12);
        ctx.font = "bold 13px monospace";
        ctx.fillText(progressInfo.title, 30, h - 28);
      }
      ctx.restore();
    }

    async function init() {
      try {
        const pkg = await import(CDN_BASE + "/vision_bundle.mjs");
        const vision = await pkg.FilesetResolver.forVisionTasks(CDN_BASE + "/wasm");
        holistic = await pkg.HolisticLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath: HOLISTIC_MODEL, delegate: "GPU" },
          runningMode: "VIDEO",
          outputSegmentationMasks: true
        });
        statusEl.textContent = "HOLISTIC ENGINE READY // TAP START CAMERA";
      } catch (e) { statusEl.textContent = "MODEL ERROR: " + e.message; }
    }

    async function startCamera() {
      Object.values(SFX).forEach(a => { a.play().then(() => { a.pause(); a.currentTime = 0; }).catch(() => {}); });
      if (stream) stream.getTracks().forEach(t => t.stop());
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode }, audio: false });
        video.srcObject = stream;
        video.onloadeddata = () => {
          statusEl.textContent = "● HOLISTIC TRACKER ONLINE";
          requestAnimationFrame(loop);
        };
      } catch (e) { statusEl.textContent = "CAMERA BLOCKED"; }
    }

    function loop() {
      if (video.readyState >= 2) {
        const w = video.videoWidth, h = video.videoHeight;
        canvas.width = w; canvas.height = h;
        const minDim = Math.min(w, h);
        const now = performance.now() / 1000.0;
        let progressInfo = null;

        ctx.save();
        if (facingMode === "user") { ctx.translate(w, 0); ctx.scale(-1, 1); }
        ctx.drawImage(video, 0, 0, w, h);
        ctx.restore();

        const rawSnap = document.createElement("canvas");
        rawSnap.width = w; rawSnap.height = h;
        rawSnap.getContext("2d").drawImage(canvas, 0, 0);

        if (holistic) {
          const out = holistic.detectForVideo(video, performance.now());

          // Build cutout for Diavolo Loop if segmentation mask is available
          let cutoutCanvas = null;
          if (out.segmentationMasks && out.segmentationMasks.length > 0) {
            const mask = out.segmentationMasks.at(0).getAsFloat32Array();
            const mw = out.segmentationMasks.at(0).width, mh = out.segmentationMasks.at(0).height;
            segCanvas.width = mw; segCanvas.height = mh;
            const mImg = segCtx.createImageData(mw, mh);
            for (let i = 0; i < mask.length; i++) {
              mImg.data[i * 4 + 3] = mask[i] > 0.45 ? 255 : 0;
            }
            segCtx.putImageData(mImg, 0, 0);
            cutoutCanvas = document.createElement("canvas");
            cutoutCanvas.width = w; cutoutCanvas.height = h;
            const cCtx = cutoutCanvas.getContext("2d");
            if (facingMode === "user") { cCtx.translate(w, 0); cCtx.scale(-1, 1); }
            cCtx.drawImage(segCanvas, 0, 0, w, h);
            cCtx.globalCompositeOperation = "source-in";
            cCtx.setTransform(1, 0, 0, 1, 0, 0);
            cCtx.drawImage(rawSnap, 0, 0);
          }

          // 1. Green Face Centerline (exact MID landmarks from Cam2.py)
          if (out.faceLandmarks && out.faceLandmarks.length > 0) {
            const flm = out.faceLandmarks.at(0);
            ctx.strokeStyle = "#00ff00";
            ctx.lineWidth = 2;
            ctx.beginPath();
            for (let i = 0; i < MID.length - 1; i++) {
              const p1 = flm.at(MID.at(i)), p2 = flm.at(MID.at(i + 1));
              if (i === 0) ctx.moveTo(mapX(p1.x, w), p1.y * h);
              ctx.lineTo(mapX(p2.x, w), p2.y * h);
            }
            ctx.stroke();
          }

          // 2. Pose Skeleton + Two Hands Up (Absolute Cinema)
          let up = false, noseY = 0.35;
          if (out.poseLandmarks && out.poseLandmarks.length > 0) {
            const plm = out.poseLandmarks.at(0);
            noseY = plm.at(0).y;
            ctx.strokeStyle = "rgba(0, 240, 255, 0.65)";
            ctx.lineWidth = 2;
            POSE_LINKS.forEach(pair => {
              const a = plm.at(pair.at(0)), b = plm.at(pair.at(1));
              ctx.beginPath(); ctx.moveTo(mapX(a.x, w), a.y * h); ctx.lineTo(mapX(b.x, w), b.y * h); ctx.stroke();
            });
            up = plm.at(15).y < plm.at(0).y && plm.at(16).y < plm.at(0).y;
          }
          if (up && !wasUp && now - cinT > 4.2) {
            cinT = now; cinPlaying = true; playSfx("cinema");
          }
          wasUp = up;

          const cinOn = cinT > 0 && now - cinT < 3.2;
          const bfOn = bfT > 0 && now - bfT < 0.85;
          const firOn = firT > 0 && now - firT < 1.3;
          const diaOn = diaT > 0 && now - diaT < 8.5;

          if (!cinOn && cinPlaying) { stopSfx("cinema"); cinPlaying = false; }

          // 3. Draw Both Hands Gridlines
          const ha = out.leftHandLandmarks && out.leftHandLandmarks.length > 0 ? out.leftHandLandmarks.at(0) : null;
          const hb = out.rightHandLandmarks && out.rightHandLandmarks.length > 0 ? out.rightHandLandmarks.at(0) : null;
          new Array(ha, hb).forEach((hd, idx) => {
            if (!hd) return;
            ctx.strokeStyle = idx === 0 ? "#00f0ff" : "#ff2a85";
            ctx.lineWidth = 2;
            HAND_LINKS.forEach(p => {
              const a = hd.at(p.at(0)), b = hd.at(p.at(1));
              ctx.beginPath(); ctx.moveTo(mapX(a.x, w), a.y * h); ctx.lineTo(mapX(b.x, w), b.y * h); ctx.stroke();
            });
            hd.forEach(pt => {
              ctx.fillStyle = "#ffffff";
              ctx.beginPath(); ctx.arc(mapX(pt.x, w), pt.y * h, 3, 0, Math.PI * 2); ctx.fill();
            });
          });

          // 4. Diavolo Loop (Both Open Palms below nose)
          if (!(up || cinOn || bfOn || firOn || diaOn) && (now - diaT > 9.5)) {
            if (openPalm(ha, noseY) && openPalm(hb, noseY)) {
              diaT = now;
              diaBuf = new Array(cutoutCanvas || rawSnap);
              diaStars = Array.from({ length: 95 }, () => ({
                x: Math.random() * w, y: Math.random() * h, spd: 0.6 + Math.random() * 1.4
              }));
              playSfx("diavolo");
            }
          }
          if (diaOn) {
            diaBuf.push(cutoutCanvas || rawSnap);
            if (diaBuf.length > 30) diaBuf.shift();
          }

          // 5. Black Flash Charge & Trigger (2 Hands Close, Not Pointing)
          let covering = false;
          const closeThresh = minDim * 0.23;
          if (ha && hb && !(up || cinOn || bfOn || diaOn)) {
            const pA = ptXY(ha, 9, w, h), pB = ptXY(hb, 9, w, h);
            if (Math.hypot(pB.x - pA.x, pB.y - pA.y) < closeThresh && !(pointing(ha) && pointing(hb))) {
              covering = true;
              if (!bfPlaying) { playSfx("blackflash"); bfPlaying = true; }
              bfCh = Math.min(1.0, bfCh + 0.07);
              bfXY = { x: (pA.x + pB.x) / 2, y: (pA.y + pB.y) / 2 };
              progressInfo = { title: "CURSED ENERGY", ratio: bfCh, col: "#ff3c3c" };
              animeBloom(bfXY, 18 + 22 * bfCh, "#ffc8c8", "rgba(210,15,20,0.85)", false);
              forkLightning(bfXY, 55 + 75 * bfCh, "#f00f19", "#000000", 7);
                ctx.font = "bold 18px sans-serif";
                ctx.fillStyle = "#ffd2ff";
                ctx.fillText(pCh >= 0.7 ? "DROP 1 HAND TO FIRE!" : "HOLLOW PURPLE " + Math.floor(pCh * 100) + "%", pXY.x - 115, pXY.y - r - 25);
              } else if (pCh >= 0.7 && pXY) {
                firT = now;
                firXY = pXY;
                pCh = 0;
                playSfx("purple");
              } else {
                pCh = Math.max(0, pCh - 0.1);
                const lp = p1.x < p2.x ? p1 : p2;
                const rp = p1.x < p2.x ? p2 : p1;
                animeBloom(lp, 18, "#ffffff", "rgba(0, 110, 255, 0.9)", false);
                animeBloom(rp, 18, "#ffffff", "rgba(255, 20, 20, 0.9)", false);
              }
            } else if (pCh >= 0.7 && pXY) {
              const sh = pa || pb || ha || hb;
              firXY = sh ? ptXY(sh, 8, w, h) : pXY;
              firT = now;
              pCh = 0;
              playSfx("purple");
            } else {
              pCh = Math.max(0, pCh - 0.1);
              const sh = pa || pb;
              if (sh) {
                const pt = ptXY(sh, 8, w, h);
                animeBloom(pt, 18, "#ffffff", pt.x < w / 2 ? "rgba(0, 110, 255, 0.9)" : "rgba(255, 20, 20, 0.9)", false);
              }
            }
          }

          if (firOn) {
            const t = (now - firT) / 1.3;
            const ah = ha || hb;
            const orig = ah ? ptXY(ah, 8, w, h) : firXY;
            const bPos = {
              x: orig.x + (w / 2 - orig.x) * Math.pow(t, 1.3),
              y: orig.y + (h / 2 - orig.y) * Math.pow(t, 1.3)
            };
            const br = 45 + Math.max(w, h) * 0.45 * Math.pow(t, 1.9);
            speedLines(bPos, br * 0.8, "#ffaaff", 42, 2);
            animeBloom(bPos, br, "#ffffff", "rgba(195, 35, 240, 0.95)", true);
            forkLightning(bPos, br * 2.2, "#d232f5", "#ffffff", 14);
          }

          if (diaOn) fxDiavoloLoop(now - diaT, rawSnap, cutoutCanvas);
          if (bfOn) {
            const bh = ha || hb;
            fxBlackFlash(now - bfT, bh ? ptXY(bh, 9, w, h) : bfXY);
          }
          if (cinOn) fxCinema(now - cinT);

          if (showHud) {
            drawHud({ cinema: cinOn, diavolo: diaOn, bf: bfOn || covering, purple: firOn || pCh > 0 }, progressInfo);
          }
        }
      }
      requestAnimationFrame(loop);
    }

    document.getElementById("startBtn").addEventListener("click", startCamera);
    document.getElementById("flipBtn").addEventListener("click", () => {
      facingMode = facingMode === "user" ? "environment" : "user";
      startCamera();
    });
    document.getElementById("hudBtn").addEventListener("click", () => { showHud = !showHud; });

    init();
  </script>
</body>
</html>

import * as THREE from "three";

// Role styling for physical wooden nameplates (God-View) & 3D CO badges
export const ROLE_META = {
  werewolf: { ja: "人狼", color: "#e11d48", coLabel: "人狼CO" },
  madman:   { ja: "狂人", color: "#9333ea", coLabel: "狂人CO" },
  seer:     { ja: "占い師", color: "#0284c7", coLabel: "占いCO" },
  medium:   { ja: "霊媒師", color: "#0d9488", coLabel: "霊媒CO" },
  knight:   { ja: "騎士", color: "#d97706", coLabel: "騎士CO" },
  villager: { ja: "市民", color: "#16a34a", coLabel: "市民CO" },
};

// Flagship 8-player stylized character roster (unique colorways + silhouettes + personalities)
export const PLAYER_ROSTER_SPECS = {
  orion: {
    key: "orion",
    hex: 0xf59e0b,
    css: "#f59e0b",
    secondaryHex: 0x1e293b,
    trimHex: 0xfef3c7,
    hairHex: 0x1e293b,
    eyeCss: "#d97706",
    light: "#fef3c7",
    silhouette: "orion", // Commander visor cap + crisp lapel collar + star emblem
    mouthStyle: "confident",
  },
  lyra: {
    key: "lyra",
    hex: 0x10b981,
    css: "#10b981",
    secondaryHex: 0x064e3b,
    trimHex: 0xd1fae5,
    hairHex: 0x065f46,
    eyeCss: "#059669",
    light: "#d1fae5",
    silhouette: "lyra", // Sculpted twin-tail / bob + 3D round glasses + scarf
    mouthStyle: "gentle",
  },
  vega: {
    key: "vega",
    hex: 0xf43f5e,
    css: "#f43f5e",
    secondaryHex: 0x4c0519,
    trimHex: 0xffe4e6,
    hairHex: 0x3b0764,
    eyeCss: "#e11d48",
    light: "#ffe4e6",
    silhouette: "vega", // Tilted beret + cat-ear hood + capelet + sly fang grin
    mouthStyle: "fang",
  },
  draco: {
    key: "draco",
    hex: 0x8b5cf6,
    css: "#8b5cf6",
    secondaryHex: 0x1e1b4b,
    trimHex: 0xede9fe,
    hairHex: 0x1e1b4b,
    eyeCss: "#7c3aed",
    light: "#ede9fe",
    silhouette: "draco", // Cyber-horned hood crest + high collar + intense glowing eyes
    mouthStyle: "sharp",
  },
  kestrel: {
    key: "kestrel",
    hex: 0xeab308,
    css: "#eab308",
    secondaryHex: 0x334155,
    trimHex: 0xfef9c3,
    hairHex: 0x713f12,
    eyeCss: "#ca8a04",
    light: "#fef9c3",
    silhouette: "kestrel", // Aviator goggles on forehead + spiky hair tufts + tactical vest
    mouthStyle: "confident",
  },
  cygni: {
    key: "cygni",
    hex: 0x06b6d4,
    css: "#06b6d4",
    secondaryHex: 0x083344,
    trimHex: 0xcffafe,
    hairHex: 0x0e7490,
    eyeCss: "#0891b2",
    light: "#cffafe",
    silhouette: "cygni", // Mystic pointed star-brim hat + halo + shawl + crystal charm
    mouthStyle: "mystic",
  },
  sirius: {
    key: "sirius",
    hex: 0x0ea5e9,
    css: "#0ea5e9",
    secondaryHex: 0x172554,
    trimHex: 0xe0f2fe,
    hairHex: 0x1e3a8a,
    eyeCss: "#0284c7",
    light: "#e0f2fe",
    silhouette: "sirius", // Knight crest visor + shoulder pauldrons + silver trim
    mouthStyle: "noble",
  },
  altair: {
    key: "altair",
    hex: 0xf97316,
    css: "#f97316",
    secondaryHex: 0x1f2937,
    trimHex: 0xffedd5,
    hairHex: 0x9a3412,
    eyeCss: "#ea580c",
    light: "#ffedd5",
    silhouette: "altair", // Neck headphones + swept hair crest + varsity stripe jacket
    mouthStyle: "energetic",
  },
};

export const PLAYER_PALETTE = [
  PLAYER_ROSTER_SPECS.orion,
  PLAYER_ROSTER_SPECS.lyra,
  PLAYER_ROSTER_SPECS.vega,
  PLAYER_ROSTER_SPECS.draco,
  PLAYER_ROSTER_SPECS.kestrel,
  PLAYER_ROSTER_SPECS.cygni,
  PLAYER_ROSTER_SPECS.sirius,
  PLAYER_ROSTER_SPECS.altair,
];

export function getPlayerSpec(playerMeta, index = 0) {
  const rawName = (playerMeta?.name || playerMeta?.agent_id || "").trim().toLowerCase();
  const base = PLAYER_ROSTER_SPECS[rawName] || PLAYER_PALETTE[index % PLAYER_PALETTE.length];
  if (playerMeta?.avatar_color && /^#[0-9a-f]{6}$/i.test(playerMeta.avatar_color)) {
    const customHex = parseInt(playerMeta.avatar_color.slice(1), 16);
    if (!PLAYER_ROSTER_SPECS[rawName]) {
      return { ...base, hex: customHex, css: playerMeta.avatar_color };
    }
  }
  return base;
}

export function createNameplateTexture(name, roleJa, colorCss, showRole, roleKey) {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 176;
  const ctx = c.getContext("2d");

  // Tactile warm ivory ceramic face with crisp dark frame & player accent header
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, 512, 176);

  ctx.fillStyle = colorCss;
  ctx.fillRect(0, 0, 512, 26);

  // Subtle dark border for high contrast on dark or bright stages
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 10;
  ctx.strokeRect(5, 5, 502, 166);

  // Player name
  ctx.fillStyle = "#0f172a";
  ctx.font = "900 60px 'Noto Sans JP', 'Inter', 'Yu Gothic UI', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(name || "AI", 256, showRole ? 78 : 102);

  if (showRole) {
    const rm = ROLE_META[roleKey] || { ja: roleJa || "", color: "#475569" };
    const label = roleJa || rm.ja;
    if (label) {
      ctx.fillStyle = rm.color;
      ctx.beginPath();
      ctx.roundRect(142, 114, 228, 42, 21);
      ctx.fill();

      ctx.strokeStyle = "rgba(255,255,255,0.45)";
      ctx.lineWidth = 3;
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.font = "900 25px 'Noto Sans JP', 'Yu Gothic UI', sans-serif";
      ctx.fillText(label, 256, 136);
    }
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function createCOBadgeTexture(roleKey) {
  const c = document.createElement("canvas");
  c.width = 320;
  c.height = 128;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, 320, 128);

  const cfg = {
    seer:     { bg1: "#0284c7", bg2: "#0ea5e9", border: "#bae6fd", icon: "★", label: "占いCO" },
    medium:   { bg1: "#0f766e", bg2: "#14b8a6", border: "#99f6e4", icon: "◈", label: "霊媒CO" },
    knight:   { bg1: "#b45309", bg2: "#f59e0b", border: "#fde68a", icon: "⛨", label: "騎士CO" },
    villager: { bg1: "#15803d", bg2: "#22c55e", border: "#bbf7d0", icon: "●", label: "市民CO" },
    werewolf: { bg1: "#be123c", bg2: "#f43f5e", border: "#fecdd3", icon: "▲", label: "人狼CO" },
  }[roleKey] || { bg1: "#334155", bg2: "#475569", border: "#cbd5e1", icon: "★", label: `${roleKey}CO` };

  const grad = ctx.createLinearGradient(0, 10, 320, 118);
  grad.addColorStop(0, cfg.bg1);
  grad.addColorStop(1, cfg.bg2);

  // Pill body with crisp dark drop border + glowing trim
  ctx.fillStyle = "#090d16";
  ctx.beginPath();
  ctx.roundRect(10, 14, 300, 104, 52);
  ctx.fill();

  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.roundRect(14, 18, 292, 92, 46);
  ctx.fill();

  ctx.strokeStyle = cfg.border;
  ctx.lineWidth = 6;
  ctx.stroke();

  // Gloss top sheen
  ctx.fillStyle = "rgba(255,255,255,0.22)";
  ctx.beginPath();
  ctx.roundRect(30, 24, 260, 30, 15);
  ctx.fill();

  ctx.fillStyle = "#ffffff";
  ctx.font = "900 46px 'Noto Sans JP', 'Yu Gothic UI', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.shadowColor = "rgba(0,0,0,0.55)";
  ctx.shadowBlur = 8;
  ctx.fillText(`${cfg.icon} ${cfg.label}`, 160, 66);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/**
 * High-resolution 512x512 transparent stylized anime/vinyl-toy face renderer.
 * Supports glossy eyes with catchlights, pupil gaze offset, expressive eyebrows,
 * lip-sync vowel shapes, character-specific mouth accents (fang/smirk), and blush.
 */
function drawStylizedFace(ctx, { mood, blink, mouthOpen, mouthPhase, gazeX, gazeY, spec }) {
  const W = 512;
  const H = 512;
  ctx.clearRect(0, 0, W, H);

  const eyeY = 236;
  const leftEyeX = 164;
  const rightEyeX = 348;
  const isDraco = spec.silhouette === "draco";

  // Soft anime cheek blush (alive only)
  if (mood !== "dead") {
    const blushColor = mood === "accuse" ? "rgba(244, 63, 94, 0.24)" : "rgba(251, 113, 133, 0.22)";
    for (const bx of [112, 400]) {
      const grad = ctx.createRadialGradient(bx, 308, 4, bx, 308, 44);
      grad.addColorStop(0, blushColor);
      grad.addColorStop(1, "rgba(251, 113, 133, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(bx, 308, 44, 24, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // DEAD / EXILED expression
  if (mood === "dead") {
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 18;
    ctx.lineCap = "round";
    for (const cx of [leftEyeX, rightEyeX]) {
      ctx.beginPath();
      ctx.moveTo(cx - 32, eyeY - 26); ctx.lineTo(cx + 32, eyeY + 26);
      ctx.moveTo(cx + 32, eyeY - 26); ctx.lineTo(cx - 32, eyeY + 26);
      ctx.stroke();
    }
    // Wobbly sad mouth
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(212, 360);
    ctx.quadraticCurveTo(256, 336, 300, 360);
    ctx.stroke();
    return;
  }

  // Eye colors (boost glow for Draco / Seer / Wolf)
  const irisMain =
    mood === "accuse" ? "#e11d48" :
    mood === "smug" ? "#9333ea" :
    mood === "seer" ? "#0284c7" :
    spec.eyeCss || "#0ea5e9";

  // Draw Eyes
  if (blink) {
    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 14;
    ctx.lineCap = "round";
    for (const cx of [leftEyeX, rightEyeX]) {
      ctx.beginPath();
      ctx.moveTo(cx - 42, eyeY + 6);
      ctx.quadraticCurveTo(cx, eyeY + 24, cx + 42, eyeY + 6);
      ctx.stroke();
    }
  } else if (mood === "seer") {
    // Confident sparkling eyes with bright star catchlights
    for (const cx of [leftEyeX, rightEyeX]) {
      drawGlossyEye(ctx, cx, eyeY, 44, 54, irisMain, gazeX, gazeY, true, isDraco);
    }
  } else if (mood === "worry" || mood === "shocked") {
    // Wide shocked eyes with contracted pupils!
    for (const cx of [leftEyeX, rightEyeX]) {
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.ellipse(cx, eyeY, 46, 56, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 11;
      ctx.stroke();

      // Contracted colored iris ring
      const px = cx + gazeX * 12;
      const py = eyeY + gazeY * 8;
      ctx.fillStyle = irisMain;
      ctx.beginPath();
      ctx.arc(px, py, 21, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#0f172a";
      ctx.beginPath();
      ctx.arc(px, py, 10, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(px - 8, py - 8, 7, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (mood === "sad") {
    // Downcast glistening eyes
    for (const cx of [leftEyeX, rightEyeX]) {
      drawGlossyEye(ctx, cx, eyeY + 8, 40, 44, irisMain, gazeX * 0.4, 0.45, false, false);
      // Teardrop shimmer at lower rim
      ctx.fillStyle = "rgba(125, 211, 252, 0.85)";
      ctx.beginPath();
      ctx.ellipse(cx + (cx < 256 ? -18 : 18), eyeY + 42, 10, 6, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  } else {
    // Neutral / Accuse / Smug glossy anime vinyl eyes
    const eyeH = mood === "accuse" ? 46 : mood === "smug" ? 42 : 54;
    for (const cx of [leftEyeX, rightEyeX]) {
      drawGlossyEye(ctx, cx, eyeY, 44, eyeH, irisMain, gazeX, gazeY, false, isDraco);
    }
    // Smug half-lid cover
    if (mood === "smug") {
      ctx.fillStyle = "#fff1e6";
      ctx.fillRect(108, eyeY - 64, 114, 34);
      ctx.fillRect(290, eyeY - 64, 114, 34);
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 12;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(118, eyeY - 26); ctx.lineTo(212, eyeY - 18);
      ctx.moveTo(394, eyeY - 26); ctx.lineTo(300, eyeY - 18);
      ctx.stroke();
    }
  }

  // Expressive Eyebrows
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 14;
  ctx.lineCap = "round";
  if (mood === "accuse") {
    // Sharp intense V-brows
    ctx.beginPath();
    ctx.moveTo(114, 146); ctx.lineTo(214, 178);
    ctx.moveTo(398, 146); ctx.lineTo(298, 178);
    ctx.stroke();
  } else if (mood === "worry" || mood === "shocked" || mood === "sad") {
    // Raised troubled brows
    ctx.beginPath();
    ctx.moveTo(116, 174); ctx.quadraticCurveTo(164, 146, 210, 148);
    ctx.moveTo(396, 174); ctx.quadraticCurveTo(348, 146, 302, 148);
    ctx.stroke();
  } else if (mood === "smug") {
    // Asymmetric cocky grin brows
    ctx.beginPath();
    ctx.moveTo(116, 154); ctx.quadraticCurveTo(164, 144, 212, 166);
    ctx.moveTo(396, 142); ctx.quadraticCurveTo(348, 134, 302, 158);
    ctx.stroke();
  } else if (mood === "seer") {
    // Determined confident brows
    ctx.beginPath();
    ctx.moveTo(116, 158); ctx.quadraticCurveTo(164, 142, 212, 160);
    ctx.moveTo(396, 158); ctx.quadraticCurveTo(348, 142, 300, 160);
    ctx.stroke();
  } else {
    // Friendly clean brows
    ctx.beginPath();
    ctx.moveTo(124, 162); ctx.quadraticCurveTo(164, 148, 206, 158);
    ctx.moveTo(388, 162); ctx.quadraticCurveTo(348, 148, 306, 158);
    ctx.stroke();
  }

  // Tiny cute nose dot
  ctx.fillStyle = "rgba(15, 23, 42, 0.28)";
  ctx.beginPath();
  ctx.ellipse(256, 294, 5, 3.5, 0, 0, Math.PI * 2);
  ctx.fill();

  // Animated Lip-Sync Mouth
  const mouthY = 348;
  ctx.lineWidth = 10;
  ctx.strokeStyle = "#0f172a";
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (mouthOpen > 0.12) {
    // Dynamic vowel cycle (A / O / E)
    const vowel = Math.sin(mouthPhase * 1.7);
    const mw = (mood === "accuse" ? 42 : 34) + (1 - Math.abs(vowel)) * 18;
    const mh = 18 + mouthOpen * (mood === "accuse" ? 36 : 26);

    ctx.fillStyle = "#9f1239";
    ctx.beginPath();
    ctx.ellipse(256, mouthY + 4, mw, mh, 0, 0, Math.PI * 2);
    ctx.fill();

    // Tongue highlight
    ctx.fillStyle = "#fb7185";
    ctx.beginPath();
    ctx.ellipse(256, mouthY + 4 + mh * 0.38, mw * 0.65, mh * 0.42, 0, 0, Math.PI * 2);
    ctx.fill();

    // Upper teeth / Vega fang
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.roundRect(256 - mw * 0.65, mouthY + 4 - mh * 0.85, mw * 1.3, Math.min(12, mh * 0.42), 4);
    ctx.fill();

    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 9;
    ctx.beginPath();
    ctx.ellipse(256, mouthY + 4, mw, mh, 0, 0, Math.PI * 2);
    ctx.stroke();
  } else if (mood === "worry" || mood === "shocked") {
    // Gasp "O" mouth
    ctx.fillStyle = "#9f1239";
    ctx.beginPath();
    ctx.ellipse(256, mouthY + 8, 20, 26, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (mood === "accuse") {
    // Gritted determined frown
    ctx.beginPath();
    ctx.moveTo(212, mouthY + 14);
    ctx.quadraticCurveTo(256, mouthY - 8, 300, mouthY + 14);
    ctx.stroke();
  } else if (mood === "sad") {
    ctx.beginPath();
    ctx.moveTo(222, mouthY + 16);
    ctx.quadraticCurveTo(256, mouthY - 2, 290, mouthY + 16);
    ctx.stroke();
  } else if (mood === "smug" || spec.mouthStyle === "fang") {
    // Sly smirk (+ cute fang for Vega!)
    ctx.beginPath();
    ctx.moveTo(214, mouthY + 4);
    ctx.quadraticCurveTo(260, mouthY + 26, 302, mouthY - 6);
    ctx.stroke();
    if (spec.mouthStyle === "fang" || mood === "smug") {
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.moveTo(278, mouthY + 4);
      ctx.lineTo(291, mouthY + 20);
      ctx.lineTo(296, mouthY - 1);
      ctx.closePath();
      ctx.fill();
      ctx.lineWidth = 5;
      ctx.stroke();
    }
  } else {
    // Crisp confident smile
    ctx.beginPath();
    ctx.moveTo(218, mouthY);
    ctx.quadraticCurveTo(256, mouthY + 24, 294, mouthY);
    ctx.stroke();
  }
}

function drawGlossyEye(ctx, cx, cy, rx, ry, irisColor, gazeX, gazeY, starCatchlight, glowing) {
  // Crisp white sclera
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  ctx.fill();

  // Colored iris gradient shifted by gaze
  const ix = cx + gazeX * 14;
  const iy = cy + gazeY * 9;
  const irX = rx * 0.72;
  const irY = ry * 0.78;

  ctx.save();
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx - 3, ry - 3, 0, 0, Math.PI * 2);
  ctx.clip();

  const grad = ctx.createLinearGradient(ix, iy - irY, ix, iy + irY);
  grad.addColorStop(0, "#0f172a");
  grad.addColorStop(0.45, irisColor);
  grad.addColorStop(1, glowing ? "#c4b5fd" : "#f8fafc");
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.ellipse(ix, iy + 2, irX, irY, 0, 0, Math.PI * 2);
  ctx.fill();

  // Deep pupil
  ctx.fillStyle = "#090d16";
  ctx.beginPath();
  ctx.ellipse(ix, iy + 2, irX * 0.48, irY * 0.48, 0, 0, Math.PI * 2);
  ctx.fill();

  // Main glossy catchlight
  ctx.fillStyle = "#ffffff";
  if (starCatchlight) {
    ctx.beginPath();
    ctx.arc(ix - 11, iy - 14, 12, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(ix + 12, iy + 15, 6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.beginPath();
    ctx.ellipse(ix - 10, iy - 14, 11, 13, -0.25, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(ix + 11, iy + 14, 5.5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Thick stylized upper eyelash & eye rim
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();

  ctx.lineWidth = 15;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.ellipse(cx, cy - 3, rx + 2, ry + 1, 0, Math.PI * 1.12, Math.PI * 1.88);
  ctx.stroke();
}

function addOutline(mesh, scale = 1.045, outlineMat) {
  const outline = new THREE.Mesh(mesh.geometry, outlineMat);
  outline.scale.setScalar(scale);
  outline.renderOrder = -1;
  mesh.add(outline);
  return outline;
}

/**
 * Flagship Stylized 3D Character (Clubhouse Games x Astro Bot x Nendoroid Vinyl Esports Figure).
 * Articulated torso, headPivot, leftArmPivot, rightArmPivot, unique 8-player silhouettes,
 * 512x512 animated facial expressions, 3D CO Claim Emblem, comic emote pops, and Knight Shield dome.
 */
export class TabletopAvatar {
  constructor(playerMeta, index, seatPos) {
    this.meta = playerMeta;
    this.index = index;
    this.palette = getPlayerSpec(playerMeta, index);
    this.seatPos = seatPos.clone();

    this.alive = true;
    this.speaking = false;
    this.mood = "neutral";
    this.showRole = true;
    this.coRole = null;
    this.guarded = false;
    this.accuseWorldTarget = null;
    this.lookTarget = new THREE.Vector3(0, 1.15, 0);
    this.phaseOffset = index * 1.13;

    // Spring physics state for Sakurai-style pop/bounce
    this.jumpY = 0;
    this.jumpVel = 0;
    this.scaleBounce = 1;
    this.scaleVel = 0;
    this.deadTilt = 0;
    this.leanForward = 0;

    this.root = new THREE.Group();
    this.root.position.copy(seatPos);
    this.root.lookAt(0, seatPos.y, 0);

    // 512x512 high-res transparent face CanvasTexture
    this.faceCanvas = document.createElement("canvas");
    this.faceCanvas.width = 512;
    this.faceCanvas.height = 512;
    this.faceCtx = this.faceCanvas.getContext("2d");
    this.faceTex = new THREE.CanvasTexture(this.faceCanvas);
    this.faceTex.colorSpace = THREE.SRGBColorSpace;
    this.faceTex.anisotropy = 4;
    this._lastFaceDraw = -1;

    this._buildMaterials();
    this._buildFigure();
    this._buildEmoteProps();
    this._buildCOBadge();
    this._buildGuardShield();
    this._buildDiegeticNameplate();

    // Initial face draw so frame 0 is never blank
    drawStylizedFace(this.faceCtx, {
      mood: "neutral",
      blink: false,
      mouthOpen: 0,
      mouthPhase: 0,
      gazeX: 0,
      gazeY: 0,
      spec: this.palette,
    });
    this.faceTex.needsUpdate = true;
  }

  _buildMaterials() {
    this.outlineMat = new THREE.MeshBasicMaterial({
      color: 0x0b1120,
      side: THREE.BackSide,
    });

    this.skinMat = new THREE.MeshPhysicalMaterial({
      color: 0xfff1e6,
      roughness: 0.34,
      metalness: 0.0,
      clearcoat: 0.25,
      clearcoatRoughness: 0.35,
    });

    this.primaryMat = new THREE.MeshPhysicalMaterial({
      color: this.palette.hex,
      roughness: 0.26,
      metalness: 0.06,
      clearcoat: 0.65,
      clearcoatRoughness: 0.18,
    });

    this.secondaryMat = new THREE.MeshPhysicalMaterial({
      color: this.palette.secondaryHex,
      roughness: 0.36,
      metalness: 0.12,
      clearcoat: 0.35,
      clearcoatRoughness: 0.28,
    });

    this.trimMat = new THREE.MeshPhysicalMaterial({
      color: this.palette.trimHex,
      roughness: 0.22,
      metalness: 0.18,
      clearcoat: 0.7,
    });

    this.hairMat = new THREE.MeshPhysicalMaterial({
      color: this.palette.hairHex,
      roughness: 0.32,
      metalness: 0.04,
      clearcoat: 0.45,
      clearcoatRoughness: 0.24,
    });

    this.goldMat = new THREE.MeshStandardMaterial({
      color: 0xfbbf24,
      roughness: 0.25,
      metalness: 0.75,
      emissive: 0xb45309,
      emissiveIntensity: 0.18,
    });

    this.silverMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      roughness: 0.22,
      metalness: 0.78,
    });

    this.darkMat = new THREE.MeshStandardMaterial({
      color: 0x1e293b,
      roughness: 0.42,
      metalness: 0.25,
    });
  }

  _buildFigure() {
    // Illuminated esports tabletop seat coaster
    this.coasterMat = new THREE.MeshStandardMaterial({
      color: this.palette.hex,
      emissive: this.palette.hex,
      emissiveIntensity: 0.18,
      roughness: 0.32,
      metalness: 0.12,
    });
    const coaster = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.58, 0.055, 36), this.coasterMat);
    coaster.position.y = 0.028;
    coaster.receiveShadow = true;
    this.root.add(coaster);

    const coasterRing = new THREE.Mesh(new THREE.TorusGeometry(0.54, 0.022, 10, 36), this.trimMat);
    coasterRing.rotation.x = Math.PI / 2;
    coasterRing.position.y = 0.056;
    this.root.add(coasterRing);

    // Articulated bodyPivot (origin at table seat surface)
    this.bodyPivot = new THREE.Group();
    this.figGroup = this.bodyPivot; // Alias for backwards compatibility
    this.root.add(this.bodyPivot);

    // Seated vinyl legs/hips cushion
    const baseHips = new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.34, 0.22, 24), this.secondaryMat);
    baseHips.position.y = 0.16;
    baseHips.castShadow = true;
    baseHips.receiveShadow = true;
    addOutline(baseHips, 1.045, this.outlineMat);
    this.bodyPivot.add(baseHips);

    // Stylized sculpted jacket torso (tapered chibi vinyl proportion)
    const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.31, 0.50, 28), this.primaryMat);
    torso.position.y = 0.50;
    torso.castShadow = true;
    torso.receiveShadow = true;
    addOutline(torso, 1.045, this.outlineMat);
    this.bodyPivot.add(torso);

    // Rounded shoulders cap
    const shoulderCap = new THREE.Mesh(new THREE.SphereGeometry(0.245, 22, 14, 0, Math.PI * 2, 0, Math.PI * 0.55), this.primaryMat);
    shoulderCap.position.y = 0.72;
    shoulderCap.scale.set(1.12, 0.62, 0.94);
    shoulderCap.castShadow = true;
    this.bodyPivot.add(shoulderCap);

    // Crisp inner shirt V-front & team trim tie/stripe
    const shirtFront = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.36, 0.14), this.trimMat);
    shirtFront.position.set(0, 0.54, 0.21);
    this.bodyPivot.add(shirtFront);

    // Belt + buckle
    const belt = new THREE.Mesh(new THREE.CylinderGeometry(0.305, 0.315, 0.065, 24), this.darkMat);
    belt.position.y = 0.29;
    this.bodyPivot.add(belt);
    const buckle = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.075, 0.05), this.goldMat);
    buckle.position.set(0, 0.29, 0.305);
    this.bodyPivot.add(buckle);

    // Neck cylinder
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.11, 0.14, 16), this.skinMat);
    neck.position.y = 0.82;
    this.bodyPivot.add(neck);

    // Articulated Head Pivot (world y ≈ 0.87)
    this.headPivot = new THREE.Group();
    this.headPivot.position.y = 0.88;
    this.headGroup = this.headPivot; // Alias for compatibility
    this.bodyPivot.add(this.headPivot);

    // Rounded vinyl toy head (world center y ≈ 1.18, top ≈ 1.50)
    const headMesh = new THREE.Mesh(new THREE.SphereGeometry(0.34, 32, 26), this.skinMat);
    headMesh.position.y = 0.30;
    headMesh.scale.set(1.06, 0.97, 0.96);
    headMesh.castShadow = true;
    headMesh.receiveShadow = true;
    addOutline(headMesh, 1.042, this.outlineMat);
    this.headPivot.add(headMesh);

    // Subtle 3D side ears
    for (const sx of [-1, 1]) {
      const ear = new THREE.Mesh(new THREE.SphereGeometry(0.075, 14, 12), this.skinMat);
      ear.scale.set(0.55, 0.95, 0.72);
      ear.position.set(sx * 0.355, 0.27, -0.01);
      addOutline(ear, 1.08, this.outlineMat);
      this.headPivot.add(ear);
    }

    // Curved front face surface hugging the exact vinyl head sphere (transparent 512x512 texture)
    const faceMat = new THREE.MeshBasicMaterial({
      map: this.faceTex,
      transparent: true,
      alphaTest: 0.02,
      depthWrite: false,
    });
    const phiSpan = Math.PI * 0.54;
    const thetaSpan = Math.PI * 0.52;
    const frontFaceGeo = new THREE.SphereGeometry(
      0.348,
      28,
      24,
      Math.PI * 0.5 - phiSpan * 0.5,
      phiSpan,
      Math.PI * 0.5 - thetaSpan * 0.46,
      thetaSpan
    );
    const frontFaceMesh = new THREE.Mesh(frontFaceGeo, faceMat);
    frontFaceMesh.position.y = 0.30;
    frontFaceMesh.scale.set(1.06, 0.97, 0.96);
    this.headPivot.add(frontFaceMesh);

    // Base sculpted back-hair cap (no BackSide outline on open shell to prevent inner-bowl occlusion!)
    const hairBack = new THREE.Mesh(
      new THREE.SphereGeometry(0.362, 26, 20, Math.PI * 1.02, Math.PI * 0.96, 0.08, Math.PI * 0.68),
      this.hairMat
    );
    hairBack.position.set(0, 0.31, -0.02);
    hairBack.scale.set(1.06, 0.99, 1.0);
    hairBack.castShadow = true;
    this.headPivot.add(hairBack);

    // Crown/top hair volume + sculpted anime front bangs for charming vinyl-toy silhouette
    const hairTop = new THREE.Mesh(
      new THREE.SphereGeometry(0.358, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.42),
      this.hairMat
    );
    hairTop.position.set(0, 0.325, -0.005);
    hairTop.scale.set(1.07, 0.98, 1.0);
    hairTop.castShadow = true;
    this.headPivot.add(hairTop);

    // Subtle 3D stylized bangs framing the forehead cleanly above the eyebrows
    for (const [bx, bz, ry, rz] of [[-0.14, 0.305, -0.25, 0.14], [0.0, 0.335, 0.0, 0.02], [0.14, 0.305, 0.25, -0.14]]) {
      const bang = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.14, 10), this.hairMat);
      bang.position.set(bx, 0.465, bz);
      bang.rotation.x = Math.PI + 0.16;
      bang.rotation.y = ry;
      bang.rotation.z = rz;
      bang.scale.set(1.05, 0.95, 0.48);
      this.headPivot.add(bang);
    }

    // Articulated Left & Right Arms (shoulder pivot -> upper sleeve -> forearm -> rounded hand)
    this.leftArmPivot = this._buildArm(-1);
    this.rightArmPivot = this._buildArm(1);
    this.bodyPivot.add(this.leftArmPivot, this.rightArmPivot);

    // Add signature character-specific outfit & 3D headgear!
    this._buildSignatureOutfit();
  }

  _buildArm(side) {
    const armPivot = new THREE.Group();
    armPivot.position.set(side * 0.31, 0.69, 0.02);

    const shoulderBall = new THREE.Mesh(new THREE.SphereGeometry(0.09, 14, 12), this.primaryMat);
    shoulderBall.castShadow = true;
    armPivot.add(shoulderBall);

    const sleeve = new THREE.Mesh(new THREE.CapsuleGeometry(0.072, 0.17, 8, 14), this.primaryMat);
    sleeve.position.set(side * 0.04, -0.13, 0.03);
    sleeve.rotation.z = side * 0.22;
    sleeve.rotation.x = -0.25;
    sleeve.castShadow = true;
    addOutline(sleeve, 1.07, this.outlineMat);
    armPivot.add(sleeve);

    const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.068, 0.018, 8, 16), this.trimMat);
    cuff.position.set(side * 0.07, -0.23, 0.07);
    cuff.rotation.x = Math.PI / 2 - 0.25;
    armPivot.add(cuff);

    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.082, 16, 14), this.skinMat);
    hand.position.set(side * 0.085, -0.29, 0.095);
    hand.castShadow = true;
    addOutline(hand, 1.07, this.outlineMat);
    armPivot.add(hand);

    return armPivot;
  }

  _buildSignatureOutfit() {
    const s = this.palette.silhouette;

    if (s === "orion") {
      // Orion (Gold/Navy): Commander visor cap + crisp lapel collar + star chest emblem
      const capCrown = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.37, 0.16, 24), this.secondaryMat);
      capCrown.position.set(0, 0.63, -0.02);
      capCrown.rotation.x = -0.1;
      capCrown.castShadow = true;
      addOutline(capCrown, 1.045, this.outlineMat);
      this.headPivot.add(capCrown);

      const capBand = new THREE.Mesh(new THREE.CylinderGeometry(0.365, 0.365, 0.045, 24), this.goldMat);
      capBand.position.set(0, 0.56, -0.01);
      capBand.rotation.x = -0.1;
      this.headPivot.add(capBand);

      const visor = new THREE.Mesh(new THREE.CylinderGeometry(0.39, 0.41, 0.035, 20, 1, false, -Math.PI * 0.34, Math.PI * 0.68), this.secondaryMat);
      visor.position.set(0, 0.54, 0.16);
      visor.rotation.x = 0.18;
      visor.rotation.y = Math.PI;
      this.headPivot.add(visor);

      const visorBrim = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.032, 0.22), this.darkMat);
      visorBrim.position.set(0, 0.53, 0.30);
      visorBrim.rotation.x = 0.16;
      addOutline(visorBrim, 1.05, this.outlineMat);
      this.headPivot.add(visorBrim);

      const capStar = new THREE.Mesh(new THREE.OctahedronGeometry(0.068, 0), this.goldMat);
      capStar.position.set(0, 0.63, 0.35);
      capStar.scale.set(1.1, 1.1, 0.45);
      this.headPivot.add(capStar);

      // Crisp lapels + chest star
      for (const sx of [-1, 1]) {
        const lapel = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.28, 0.06), this.secondaryMat);
        lapel.position.set(sx * 0.12, 0.60, 0.24);
        lapel.rotation.z = sx * 0.24;
        this.bodyPivot.add(lapel);
      }
      const badge = new THREE.Mesh(new THREE.OctahedronGeometry(0.055, 0), this.goldMat);
      badge.position.set(0.14, 0.58, 0.28);
      badge.scale.set(1, 1, 0.4);
      this.bodyPivot.add(badge);
    } else if (s === "lyra") {
      // Lyra (Emerald): Sculpted twin-tail bob + 3D round glasses + cozy scarf
      for (const sx of [-1, 1]) {
        const sideLock = new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.22, 8, 14), this.hairMat);
        sideLock.position.set(sx * 0.34, 0.20, 0.08);
        sideLock.rotation.z = sx * 0.12;
        addOutline(sideLock, 1.055, this.outlineMat);
        this.headPivot.add(sideLock);

        // Bouncy twin-tail buns
        const tie = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.025, 8, 14), this.trimMat);
        tie.position.set(sx * 0.38, 0.44, -0.10);
        tie.rotation.y = sx * 0.6;
        this.headPivot.add(tie);

        const tail = new THREE.Mesh(new THREE.SphereGeometry(0.155, 18, 14), this.hairMat);
        tail.scale.set(0.85, 1.28, 0.85);
        tail.position.set(sx * 0.47, 0.36, -0.15);
        tail.rotation.z = sx * -0.25;
        tail.castShadow = true;
        addOutline(tail, 1.05, this.outlineMat);
        this.headPivot.add(tail);
      }

      // 3D Round Glasses Frame!
      const glassMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.25, metalness: 0.65 });
      for (const sx of [-1, 1]) {
        const ring = new THREE.Mesh(new THREE.TorusGeometry(0.095, 0.014, 10, 24), glassMat);
        ring.position.set(sx * 0.125, 0.31, 0.345);
        this.headPivot.add(ring);
      }
      const bridge = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.07, 8), glassMat);
      bridge.rotation.z = Math.PI / 2;
      bridge.position.set(0, 0.315, 0.352);
      this.headPivot.add(bridge);

      // Cozy neck scarf
      const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.21, 0.072, 12, 24), this.trimMat);
      scarf.rotation.x = Math.PI / 2;
      scarf.position.y = 0.78;
      addOutline(scarf, 1.05, this.outlineMat);
      this.bodyPivot.add(scarf);

      const scarfTail = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.24, 0.055), this.trimMat);
      scarfTail.position.set(0.13, 0.63, 0.25);
      scarfTail.rotation.z = -0.18;
      addOutline(scarfTail, 1.06, this.outlineMat);
      this.bodyPivot.add(scarfTail);
    } else if (s === "vega") {
      // Vega (Rose): Tilted beret + cat-ear hood tufts + stylish capelet
      const beret = new THREE.Mesh(new THREE.SphereGeometry(0.36, 24, 16), this.primaryMat);
      beret.scale.set(1.12, 0.42, 1.08);
      beret.position.set(0.06, 0.60, -0.02);
      beret.rotation.z = -0.22;
      beret.castShadow = true;
      addOutline(beret, 1.045, this.outlineMat);
      this.headPivot.add(beret);

      const beretStem = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.025, 0.09, 10), this.secondaryMat);
      beretStem.position.set(0.10, 0.75, -0.02);
      beretStem.rotation.z = -0.22;
      this.headPivot.add(beretStem);

      // Cute cat-ear hood accents peeking out
      for (const sx of [-1, 1]) {
        const ear = new THREE.Mesh(new THREE.ConeGeometry(0.095, 0.22, 14), this.secondaryMat);
        ear.position.set(sx * 0.24, 0.61, 0.06);
        ear.rotation.z = -sx * 0.34;
        addOutline(ear, 1.06, this.outlineMat);
        this.headPivot.add(ear);
      }

      // Stylish flared capelet
      const capelet = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.42, 0.26, 24, 1, true), this.secondaryMat);
      capelet.material = this.secondaryMat.clone();
      capelet.material.side = THREE.DoubleSide;
      capelet.position.y = 0.66;
      this.bodyPivot.add(capelet);

      const clasp = new THREE.Mesh(new THREE.SphereGeometry(0.055, 14, 12), this.goldMat);
      clasp.position.set(0, 0.74, 0.24);
      this.bodyPivot.add(clasp);
    } else if (s === "draco") {
      // Draco (Violet): Cyber-horned hood crest + sharp high collar
      for (const sx of [-1, 1]) {
        const horn = new THREE.Mesh(new THREE.ConeGeometry(0.075, 0.28, 12), this.primaryMat);
        horn.position.set(sx * 0.25, 0.63, 0.05);
        horn.rotation.z = -sx * 0.48;
        horn.rotation.x = 0.18;
        horn.castShadow = true;
        addOutline(horn, 1.06, this.outlineMat);
        this.headPivot.add(horn);

        const hornRing = new THREE.Mesh(new THREE.TorusGeometry(0.062, 0.016, 8, 16), this.goldMat);
        hornRing.position.set(sx * 0.21, 0.56, 0.04);
        hornRing.rotation.x = Math.PI / 2;
        hornRing.rotation.y = sx * 0.48;
        this.headPivot.add(hornRing);
      }

      // Center cyber fin crest
      const fin = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.18, 0.38), this.trimMat);
      fin.position.set(0, 0.66, -0.04);
      addOutline(fin, 1.06, this.outlineMat);
      this.headPivot.add(fin);

      // Dramatic high villain/tactician collar
      const highCollar = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.24, 0.24, 22, 1, true, Math.PI * 0.65, Math.PI * 1.7),
        this.secondaryMat
      );
      highCollar.material = this.secondaryMat.clone();
      highCollar.material.side = THREE.DoubleSide;
      highCollar.position.y = 0.84;
      this.bodyPivot.add(highCollar);
    } else if (s === "kestrel") {
      // Kestrel (Amber): Aviator goggles on forehead + spiky hair tufts + tactical vest
      const strap = new THREE.Mesh(new THREE.TorusGeometry(0.355, 0.032, 10, 28), this.secondaryMat);
      strap.rotation.x = Math.PI / 2;
      strap.position.set(0, 0.51, 0.0);
      this.headPivot.add(strap);

      const lensMat = new THREE.MeshPhysicalMaterial({
        color: 0x38bdf8,
        emissive: 0x0284c7,
        emissiveIntensity: 0.35,
        roughness: 0.1,
        metalness: 0.3,
        clearcoat: 1.0,
      });
      for (const sx of [-1, 1]) {
        const frame = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.065, 18), this.goldMat);
        frame.rotation.x = Math.PI / 2;
        frame.position.set(sx * 0.135, 0.52, 0.325);
        addOutline(frame, 1.06, this.outlineMat);
        this.headPivot.add(frame);

        const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.074, 0.074, 0.072, 16), lensMat);
        lens.rotation.x = Math.PI / 2;
        lens.position.set(sx * 0.135, 0.52, 0.328);
        this.headPivot.add(lens);
      }

      // Spiky hair tufts
      for (const [tx, ty, tz, rz] of [[-0.14, 0.66, 0.06, 0.35], [0, 0.71, 0.0, 0.0], [0.16, 0.65, 0.05, -0.38]]) {
        const spike = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.22, 10), this.hairMat);
        spike.position.set(tx, ty, tz);
        spike.rotation.z = rz;
        addOutline(spike, 1.06, this.outlineMat);
        this.headPivot.add(spike);
      }

      // Tactical vest cross-straps
      for (const sx of [-1, 1]) {
        const vestStrap = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.44, 0.06), this.secondaryMat);
        vestStrap.position.set(sx * 0.14, 0.53, 0.25);
        this.bodyPivot.add(vestStrap);
      }
    } else if (s === "cygni") {
      // Cygni (Cyan): Mystic pointed star-brim hat + floating halo + shawl + crystal charm
      const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.50, 0.52, 0.036, 28), this.secondaryMat);
      brim.position.set(0, 0.55, -0.02);
      brim.rotation.x = -0.1;
      brim.castShadow = true;
      addOutline(brim, 1.035, this.outlineMat);
      this.headPivot.add(brim);

      const hatCone = new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.44, 22), this.primaryMat);
      hatCone.position.set(0, 0.76, -0.06);
      hatCone.rotation.x = -0.18;
      hatCone.castShadow = true;
      addOutline(hatCone, 1.045, this.outlineMat);
      this.headPivot.add(hatCone);

      const hatBand = new THREE.Mesh(new THREE.TorusGeometry(0.295, 0.028, 10, 24), this.goldMat);
      hatBand.rotation.x = Math.PI / 2 - 0.1;
      hatBand.position.set(0, 0.575, -0.02);
      this.headPivot.add(hatBand);

      // Glowing mystic crystal charm on chest
      const crystal = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.08, 0),
        new THREE.MeshStandardMaterial({ color: 0x67e8f9, emissive: 0x06b6d4, emissiveIntensity: 0.65, roughness: 0.15 })
      );
      crystal.position.set(0, 0.62, 0.29);
      crystal.scale.set(0.85, 1.25, 0.6);
      this.bodyPivot.add(crystal);

      // Draped shawl collar
      const shawl = new THREE.Mesh(new THREE.TorusGeometry(0.25, 0.065, 10, 24), this.trimMat);
      shawl.rotation.x = Math.PI / 2;
      shawl.position.y = 0.74;
      this.bodyPivot.add(shawl);
    } else if (s === "sirius") {
      // Sirius (Sky/Royal Blue): Knight crest visor + sculpted shoulder pauldrons + silver trim
      const helmet = new THREE.Mesh(
        new THREE.SphereGeometry(0.365, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.46),
        this.secondaryMat
      );
      helmet.position.set(0, 0.34, 0);
      helmet.scale.set(1.07, 1.02, 1.02);
      this.headPivot.add(helmet);

      const crest = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.22, 0.42), this.silverMat);
      crest.position.set(0, 0.69, -0.02);
      addOutline(crest, 1.06, this.outlineMat);
      this.headPivot.add(crest);

      const browPlate = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.06, 0.12), this.silverMat);
      browPlate.position.set(0, 0.51, 0.31);
      addOutline(browPlate, 1.06, this.outlineMat);
      this.headPivot.add(browPlate);

      // Knight shoulder pauldrons!
      for (const sx of [-1, 1]) {
        const pauldron = new THREE.Mesh(new THREE.SphereGeometry(0.145, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.6), this.silverMat);
        pauldron.position.set(sx * 0.34, 0.72, 0.02);
        pauldron.rotation.z = -sx * 0.35;
        pauldron.castShadow = true;
        this.bodyPivot.add(pauldron);
      }

      // Chest shield emblem
      const chestShield = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.05, 0.04, 6), this.goldMat);
      chestShield.rotation.x = Math.PI / 2;
      chestShield.position.set(0, 0.58, 0.28);
      this.bodyPivot.add(chestShield);
    } else {
      // Altair (Coral): Chunky neck headphones + swept hair crest + varsity stripe jacket
      const band = new THREE.Mesh(new THREE.TorusGeometry(0.40, 0.036, 10, 24, Math.PI), this.darkMat);
      band.position.set(0, 0.33, 0);
      addOutline(band, 1.06, this.outlineMat);
      this.headPivot.add(band);

      for (const sx of [-1, 1]) {
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.125, 0.085, 18), this.primaryMat);
        cup.rotation.z = Math.PI / 2;
        cup.position.set(sx * 0.40, 0.29, 0.0);
        addOutline(cup, 1.06, this.outlineMat);
        this.headPivot.add(cup);

        const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.095, 16), this.trimMat);
        pad.rotation.z = Math.PI / 2;
        pad.position.set(sx * 0.40, 0.29, 0.0);
        this.headPivot.add(pad);
      }

      // Swept hair crest
      const tuft = new THREE.Mesh(new THREE.ConeGeometry(0.12, 0.26, 12), this.hairMat);
      tuft.position.set(0.08, 0.67, 0.08);
      tuft.rotation.z = -0.52;
      tuft.rotation.x = 0.22;
      addOutline(tuft, 1.06, this.outlineMat);
      this.headPivot.add(tuft);

      // Varsity jacket collar stripes
      const varsityCollar = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.045, 10, 22), this.trimMat);
      varsityCollar.rotation.x = Math.PI / 2;
      varsityCollar.position.y = 0.77;
      this.bodyPivot.add(varsityCollar);
    }
  }

  _buildEmoteProps() {
    // 3D comic pop-up icons hovering at upper-right of the head
    this.emoteGroup = new THREE.Group();
    this.emoteGroup.position.set(0.45, 0.56, 0.14);
    this.emoteGroup.visible = false;
    this.headPivot.add(this.emoteGroup);

    // Exclamation / Alert icon (!)
    this.emoteAlert = new THREE.Group();
    const alertMat = new THREE.MeshStandardMaterial({
      color: 0xf43f5e,
      emissive: 0xe11d48,
      emissiveIntensity: 0.45,
      roughness: 0.25,
    });
    const bar = new THREE.Mesh(new THREE.CapsuleGeometry(0.036, 0.14, 6, 12), alertMat);
    bar.position.y = 0.10;
    addOutline(bar, 1.12, this.outlineMat);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.042, 12, 10), alertMat);
    dot.position.y = -0.05;
    addOutline(dot, 1.12, this.outlineMat);
    this.emoteAlert.add(bar, dot);
    this.emoteGroup.add(this.emoteAlert);

    // Sweat drop (worry / shocked)
    this.emoteSweat = new THREE.Group();
    const sweatMat = new THREE.MeshPhysicalMaterial({
      color: 0x38bdf8,
      emissive: 0x0284c7,
      emissiveIntensity: 0.35,
      roughness: 0.12,
      clearcoat: 1.0,
    });
    const dropBottom = new THREE.Mesh(new THREE.SphereGeometry(0.065, 14, 12), sweatMat);
    const dropTop = new THREE.Mesh(new THREE.ConeGeometry(0.062, 0.13, 14), sweatMat);
    dropTop.position.y = 0.085;
    addOutline(dropBottom, 1.1, this.outlineMat);
    this.emoteSweat.add(dropBottom, dropTop);
    this.emoteGroup.add(this.emoteSweat);

    // Sparkle star (CO / Seer / Victory)
    this.emoteStar = new THREE.Group();
    const starMesh = new THREE.Mesh(new THREE.OctahedronGeometry(0.095, 0), this.goldMat);
    addOutline(starMesh, 1.1, this.outlineMat);
    this.emoteStar.add(starMesh);
    this.emoteGroup.add(this.emoteStar);
  }

  _buildCOBadge() {
    // Floating 3D holographic/enamel CO Claim Emblem perched beside the player's shoulder
    this.coBadgeGroup = new THREE.Group();
    this.coBadgeGroup.position.set(-0.56, 1.14, 0.28);
    this.coBadgeGroup.visible = false;

    this.coBadgeMat = new THREE.MeshBasicMaterial({
      transparent: true,
      side: THREE.DoubleSide,
    });
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(0.68, 0.27), this.coBadgeMat);
    this.coBadgeGroup.add(plane);

    // Subtle energy stem linking badge down toward nameplate/coaster
    const stem = new THREE.Mesh(
      new THREE.CylinderGeometry(0.012, 0.012, 0.22, 8),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.65 })
    );
    stem.position.y = -0.22;
    this.coBadgeGroup.add(stem);

    this.root.add(this.coBadgeGroup);
  }

  _buildGuardShield() {
    // Dramatic golden 3D hexagonal/geodesic energy shield for Knight guard_success (GJ!)
    this.shieldGroup = new THREE.Group();
    this.shieldGroup.position.set(0, 0.85, 0.05);
    this.shieldGroup.visible = false;

    const domeGeo = new THREE.IcosahedronGeometry(0.84, 1);
    const domeFillMat = new THREE.MeshPhysicalMaterial({
      color: 0xfde047,
      emissive: 0xf59e0b,
      emissiveIntensity: 0.45,
      transparent: true,
      opacity: 0.24,
      roughness: 0.1,
      metalness: 0.15,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    this.shieldDome = new THREE.Mesh(domeGeo, domeFillMat);
    this.shieldGroup.add(this.shieldDome);

    const wireMat = new THREE.MeshBasicMaterial({
      color: 0xfef08a,
      wireframe: true,
      transparent: true,
      opacity: 0.78,
    });
    this.shieldWire = new THREE.Mesh(new THREE.IcosahedronGeometry(0.855, 1), wireMat);
    this.shieldGroup.add(this.shieldWire);

    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xfbbf24,
      transparent: true,
      opacity: 0.85,
    });
    this.shieldRing = new THREE.Mesh(new THREE.TorusGeometry(0.88, 0.022, 10, 40), ringMat);
    this.shieldRing.rotation.x = Math.PI / 2;
    this.shieldRing.position.y = -0.32;
    this.shieldGroup.add(this.shieldRing);

    this.shieldLight = new THREE.PointLight(0xfbbf24, 0, 7.5, 1.4);
    this.shieldLight.position.set(0, 0.95, 1.35);
    this.shieldGroup.add(this.shieldLight);

    this.root.add(this.shieldGroup);
  }

  _buildDiegeticNameplate() {
    const tex = createNameplateTexture(this.meta.name, this.meta.role_ja, this.palette.css, true, this.meta.role);
    this.plateMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.32, metalness: 0.04 });
    const woodMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.6 });

    this.plateGroup = new THREE.Group();
    this.plateGroup.position.set(0, 0.17, 0.78);

    const holder = new THREE.Mesh(new THREE.BoxGeometry(0.80, 0.065, 0.15), woodMat);
    holder.position.y = -0.12;
    holder.castShadow = true;
    holder.receiveShadow = true;

    const plaque = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.26, 0.036), [
      woodMat, woodMat, woodMat, woodMat, this.plateMat, this.plateMat,
    ]);
    plaque.rotation.x = -0.26;
    plaque.castShadow = true;

    this.plateGroup.add(holder, plaque);
    this.root.add(this.plateGroup);
  }

  setShowRole(show) {
    if (this.showRole === show) return;
    this.showRole = show;
    const oldMap = this.plateMat.map;
    this.plateMat.map = createNameplateTexture(this.meta.name, this.meta.role_ja, this.palette.css, show, this.meta.role);
    this.plateMat.needsUpdate = true;
    if (oldMap) oldMap.dispose();
  }

  setCOClaim(roleKey) {
    const normalized = roleKey && roleKey !== "none" ? String(roleKey).toLowerCase() : null;
    if (this.coRole === normalized) return;
    this.coRole = normalized;
    if (this.coBadgeMat.map) {
      this.coBadgeMat.map.dispose();
      this.coBadgeMat.map = null;
    }
    if (!normalized) {
      this.coBadgeGroup.visible = false;
      return;
    }
    this.coBadgeMat.map = createCOBadgeTexture(normalized);
    this.coBadgeMat.needsUpdate = true;
    this.coBadgeGroup.visible = true;
  }

  setGuarded(active) {
    this.guarded = Boolean(active);
    this.shieldGroup.visible = this.guarded;
    this.shieldLight.intensity = this.guarded ? 2.2 : 0.0;
  }

  triggerPop(strength = 4.2) {
    this.jumpVel = strength;
    this.scaleVel = 2.4;
  }

  setState({ alive, speaking, mood, lookTarget, accuseTargetPos = null, coRole = undefined, guarded = undefined }) {
    const justStartedSpeaking = speaking && !this.speaking;
    this.alive = alive;
    this.speaking = speaking;
    this.mood = alive ? (mood || "neutral") : "dead";
    if (lookTarget) this.lookTarget.copy(lookTarget);
    this.accuseWorldTarget = accuseTargetPos ? accuseTargetPos.clone() : null;

    if (coRole !== undefined) this.setCOClaim(coRole);
    if (guarded !== undefined) this.setGuarded(guarded);

    if (justStartedSpeaking && alive) {
      this.triggerPop(mood === "accuse" || mood === "seer" ? 5.2 : 3.6);
    }

    this.coasterMat.emissiveIntensity = alive ? (speaking ? 1.55 : (this.guarded ? 1.2 : 0.18)) : 0.0;

    // Show appropriate comic 3D emote
    const showAlert = alive && (this.mood === "accuse");
    const showSweat = alive && (this.mood === "worry" || this.mood === "shocked");
    const showStar = alive && (this.mood === "seer" || this.guarded);
    this.emoteGroup.visible = showAlert || showSweat || showStar;
    this.emoteAlert.visible = showAlert;
    this.emoteSweat.visible = showSweat;
    this.emoteStar.visible = showStar;

    // Immediately redraw face on state change so frame 0 after jumpTo reflects new mood!
    this._lastFaceDraw = -1;
  }

  dispose() {
    if (this.faceTex) this.faceTex.dispose();
    if (this.plateMat?.map) this.plateMat.map.dispose();
    if (this.coBadgeMat?.map) this.coBadgeMat.map.dispose();
    this.root.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) m.dispose();
      }
    });
  }

  update(t, dt, camera = null) {
    // Spring physics for punchy Sakurai jump + squash-and-stretch
    this.jumpVel += (-26.0 * this.jumpY - 7.5 * this.jumpVel) * dt;
    this.jumpY += this.jumpVel * dt;
    if (this.jumpY < 0) {
      this.jumpY = 0;
      this.jumpVel *= -0.22;
    }

    this.scaleVel += (-38.0 * (this.scaleBounce - 1.0) - 8.2 * this.scaleVel) * dt;
    this.scaleBounce += this.scaleVel * dt;

    const s = Math.max(0.88, Math.min(1.18, this.scaleBounce));
    this.bodyPivot.scale.set(1 / Math.sqrt(s), s, 1 / Math.sqrt(s));

    // Dead tilt OR dramatic forward accusation lean
    const targetTilt = !this.alive ? -0.62 : (this.speaking && this.mood === "accuse" ? 0.14 : 0.0);
    this.deadTilt += (targetTilt - this.deadTilt) * Math.min(1, dt * 7);
    this.bodyPivot.rotation.x = this.deadTilt;

    const idleBob = this.alive ? Math.sin(t * 2.5 + this.phaseOffset) * 0.022 : -0.16;
    this.bodyPivot.position.y = idleBob + this.jumpY;

    // Articulated Arm Acting (Pointing across table at accuse_target, proud CO, defensive worry, idle sway)
    const lerpA = Math.min(1, dt * 9);
    let lRx = 0, lRz = 0.12, rRx = 0, rRz = -0.12, rRy = 0;

    if (this.alive && this.speaking) {
      if (this.mood === "accuse") {
        // Point articulated right arm dramatically across table at accuse_target!
        rRx = -1.35 + Math.sin(t * 9) * 0.08;
        rRz = -0.18;
        if (this.accuseWorldTarget) {
          const localAcc = this.root.worldToLocal(this.accuseWorldTarget.clone());
          rRy = Math.max(-0.75, Math.min(0.75, Math.atan2(localAcc.x, Math.max(0.2, localAcc.z))));
        }
        lRx = -0.35;
        lRz = 0.34 + Math.sin(t * 7) * 0.08;
      } else if (this.mood === "seer") {
        // Proud declaration raise
        lRx = -1.05 + Math.sin(t * 6) * 0.1;
        rRx = -1.15 + Math.cos(t * 6) * 0.1;
        lRz = 0.35;
        rRz = -0.35;
      } else {
        // Expressive conversational gestures
        lRx = -0.45 + Math.sin(t * 6.5 + this.phaseOffset) * 0.22;
        rRx = -0.45 + Math.cos(t * 6.5 + this.phaseOffset) * 0.22;
        lRz = 0.22;
        rRz = -0.22;
      }
    } else if (this.alive && (this.mood === "worry" || this.mood === "shocked")) {
      // Defensive startled hands up near cheeks!
      lRx = -1.18 + Math.sin(t * 10) * 0.06;
      rRx = -1.18 + Math.cos(t * 10) * 0.06;
      lRz = -0.28;
      rRz = 0.28;
    } else if (!this.alive) {
      lRx = 0.18;
      rRx = 0.18;
      lRz = 0.25;
      rRz = -0.25;
    } else {
      // Calm breathing arm sway
      lRx = -0.12 + Math.sin(t * 2.0 + this.phaseOffset) * 0.05;
      rRx = -0.12 - Math.sin(t * 2.0 + this.phaseOffset) * 0.05;
    }

    this.leftArmPivot.rotation.x += (lRx - this.leftArmPivot.rotation.x) * lerpA;
    this.leftArmPivot.rotation.z += (lRz - this.leftArmPivot.rotation.z) * lerpA;
    this.rightArmPivot.rotation.x += (rRx - this.rightArmPivot.rotation.x) * lerpA;
    this.rightArmPivot.rotation.y += (rRy - this.rightArmPivot.rotation.y) * lerpA;
    this.rightArmPivot.rotation.z += (rRz - this.rightArmPivot.rotation.z) * lerpA;

    // Collective Gaze Tracking (all living characters smoothly turn headPivot toward active speaker / accused)
    const localTarget = this.root.worldToLocal(this.lookTarget.clone());
    const rawYaw = Math.atan2(localTarget.x, Math.max(0.15, localTarget.z));
    const targetYaw = this.alive ? Math.max(-0.92, Math.min(0.92, rawYaw)) : 0.0;
    const targetPitch = this.alive ? (this.speaking ? -0.05 : 0.02) : 0.34;
    this.headPivot.rotation.y += (targetYaw - this.headPivot.rotation.y) * Math.min(1, dt * 7);
    this.headPivot.rotation.x += (targetPitch - this.headPivot.rotation.x) * Math.min(1, dt * 7);

    // Subtle pupil gaze tracks residual yaw difference for ultra-alive eyes
    const gazeX = Math.max(-1, Math.min(1, (rawYaw - this.headPivot.rotation.y) * 1.4));
    const gazeY = this.mood === "sad" ? 0.45 : (this.speaking ? -0.08 : 0.0);

    // Emote prop bounce animation
    if (this.emoteGroup.visible) {
      this.emoteGroup.position.y = 0.56 + Math.sin(t * 8.5 + this.phaseOffset) * 0.045;
      this.emoteStar.rotation.y = t * 3.0;
    }

    // Floating CO badge gentle hover + billboard slightly toward camera for razor-sharp readability
    if (this.coBadgeGroup.visible) {
      this.coBadgeGroup.position.y = 1.14 + Math.sin(t * 3.2 + this.phaseOffset) * 0.03;
      if (camera) {
        this.coBadgeGroup.lookAt(camera.position);
      }
    }

    // Golden Knight Energy Shield pulse & spin
    if (this.shieldGroup.visible) {
      this.shieldWire.rotation.y = t * 0.85;
      this.shieldWire.rotation.x = Math.sin(t * 0.6) * 0.18;
      this.shieldDome.rotation.y = -t * 0.45;
      this.shieldRing.rotation.z = t * 1.8;
      const pulse = 1.0 + Math.sin(t * 5.0) * 0.035;
      this.shieldGroup.scale.setScalar(pulse);
      this.shieldLight.intensity = 2.0 + Math.sin(t * 7.0) * 0.65;
    }

    // Redraw 512x512 face texture at ~24fps (or immediately when _lastFaceDraw < 0)
    if (this._lastFaceDraw < 0 || t - this._lastFaceDraw > 0.042) {
      this._lastFaceDraw = t;
      const blink = this.alive && Math.sin(t * 0.85 + this.phaseOffset * 3.7) > 0.982;
      const mouthOpen = this.alive && this.speaking
        ? 0.25 + 0.75 * Math.abs(Math.sin(t * 12.5 + this.phaseOffset))
        : 0;
      drawStylizedFace(this.faceCtx, {
        mood: this.mood,
        blink,
        mouthOpen,
        mouthPhase: t * 9 + this.phaseOffset,
        gazeX,
        gazeY,
        spec: this.palette,
      });
      this.faceTex.needsUpdate = true;
    }
  }
}

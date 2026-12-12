import * as THREE from "three";

// Vibrant, cheerful Nintendo / Fall Guys / Astro Bot tabletop palette
export const PLAYER_PALETTE = [
  { hex: 0x0ea5e9, css: "#0ea5e9", light: "#e0f2fe", accessory: "antenna" },    // Kestrel (Sky Blue)
  { hex: 0xf43f5e, css: "#f43f5e", light: "#ffe4e6", accessory: "ears" },       // Vega (Coral Red)
  { hex: 0xf59e0b, css: "#f59e0b", light: "#fef3c7", accessory: "headphones" }, // Orion (Warm Amber)
  { hex: 0x10b981, css: "#10b981", light: "#d1fae5", accessory: "crown" },      // Lyra (Mint Emerald)
  { hex: 0x8b5cf6, css: "#8b5cf6", light: "#ede9fe", accessory: "visor" },      // Cygni (Soft Violet)
  { hex: 0x3b82f6, css: "#3b82f6", light: "#dbeafe", accessory: "crest" },      // Draco (Cobalt Blue)
];

export function createNameplateTexture(name, roleJa, colorCss, showRole, roleKey) {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 160;
  const ctx = c.getContext("2d");

  // Clean tactile white ceramic tile with colored top strip
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, 512, 160);
  ctx.fillStyle = colorCss;
  ctx.fillRect(0, 0, 512, 24);

  // Player name
  ctx.fillStyle = "#0f172a";
  ctx.font = "900 58px 'Noto Sans JP', 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(name, 256, showRole ? 76 : 94);

  if (showRole && roleJa) {
    const badgeColor = roleKey === "werewolf" ? "#e11d48" : (roleKey === "seer" ? "#0284c7" : "#059669");
    ctx.fillStyle = badgeColor;
    ctx.beginPath();
    ctx.roundRect(166, 110, 180, 36, 18);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = "800 22px 'Noto Sans JP', sans-serif";
    ctx.fillText(roleJa, 256, 129);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function drawFaceExpression(ctx, mood, blink, mouthOpen) {
  const w = 256, h = 160;
  ctx.fillStyle = "#111827";
  ctx.fillRect(0, 0, w, h);

  // Subtle screen scanline sheen
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, "rgba(255,255,255,0.08)");
  grad.addColorStop(1, "rgba(0,0,0,0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h * 0.45);

  if (mood === "dead") {
    ctx.strokeStyle = "#64748b";
    ctx.lineWidth = 10;
    ctx.lineCap = "round";
    for (const cx of [84, 172]) {
      ctx.beginPath();
      ctx.moveTo(cx - 18, 62); ctx.lineTo(cx + 18, 98);
      ctx.moveTo(cx + 18, 62); ctx.lineTo(cx - 18, 98);
      ctx.stroke();
    }
    return;
  }

  const eyeColor = mood === "accuse" ? "#fb7185" : (mood === "seer" ? "#38bdf8" : (mood === "worry" ? "#fbbf24" : "#67e8f9"));
  ctx.fillStyle = eyeColor;
  ctx.strokeStyle = eyeColor;
  ctx.shadowColor = eyeColor;
  ctx.shadowBlur = 14;

  if (blink) {
    ctx.lineWidth = 8;
    ctx.lineCap = "round";
    for (const cx of [84, 172]) {
      ctx.beginPath();
      ctx.moveTo(cx - 20, 78); ctx.lineTo(cx + 20, 78);
      ctx.stroke();
    }
  } else if (mood === "accuse") {
    // Sharp furrowed confident/accusing eyes
    for (const [cx, dir] of [[84, 1], [172, -1]]) {
      ctx.beginPath();
      ctx.moveTo(cx - 22, 66 - dir * 8);
      ctx.lineTo(cx + 22, 66 + dir * 8);
      ctx.lineTo(cx + 16, 94);
      ctx.lineTo(cx - 16, 94);
      ctx.closePath();
      ctx.fill();
    }
  } else if (mood === "worry") {
    // Wide startled eyes + sweat drop
    for (const cx of [84, 172]) {
      ctx.beginPath();
      ctx.ellipse(cx, 78, 16, 22, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#111827";
      ctx.beginPath();
      ctx.arc(cx, 80, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = eyeColor;
    }
    // Cute cyan sweat drop
    ctx.fillStyle = "#38bdf8";
    ctx.beginPath();
    ctx.arc(216, 52, 8, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === "seer") {
    // Sparkling happy/confident arched eyes
    ctx.lineWidth = 10;
    ctx.lineCap = "round";
    for (const cx of [84, 172]) {
      ctx.beginPath();
      ctx.arc(cx, 84, 20, Math.PI * 1.1, Math.PI * 1.9);
      ctx.stroke();
    }
  } else {
    // Friendly Astro Bot rounded pill eyes
    for (const cx of [84, 172]) {
      ctx.beginPath();
      ctx.roundRect(cx - 16, 56, 32, 44, 16);
      ctx.fill();
    }
  }

  // Animated mouth bar when speaking
  ctx.shadowBlur = 8;
  ctx.fillStyle = eyeColor;
  const mw = 26 + mouthOpen * 38;
  const mh = 6 + mouthOpen * 14;
  ctx.beginPath();
  ctx.roundRect(128 - mw / 2, 124 - mh / 2, mw, mh, 6);
  ctx.fill();
}

/**
 * Tactile Astro Bot / Clubhouse Games tabletop figure with spring physics,
 * expressive Canvas face display, and diegetic wooden nameplate on the table.
 */
export class TabletopAvatar {
  constructor(playerMeta, index, seatPos) {
    this.meta = playerMeta;
    this.index = index;
    this.palette = PLAYER_PALETTE[index % PLAYER_PALETTE.length];
    this.seatPos = seatPos.clone();

    this.alive = true;
    this.speaking = false;
    this.mood = "neutral";
    this.showRole = true;
    this.lookTarget = new THREE.Vector3(0, 1.4, 0);
    this.phaseOffset = index * 1.07;

    // Spring physics state for punchy Sakurai-style pop/bounce
    this.jumpY = 0;
    this.jumpVel = 0;
    this.scaleBounce = 1;
    this.scaleVel = 0;
    this.deadTilt = 0;

    this.root = new THREE.Group();
    this.root.position.copy(seatPos);
    this.root.lookAt(0, seatPos.y, 0);

    // Canvas face display
    this.faceCanvas = document.createElement("canvas");
    this.faceCanvas.width = 256;
    this.faceCanvas.height = 160;
    this.faceCtx = this.faceCanvas.getContext("2d");
    this.faceTex = new THREE.CanvasTexture(this.faceCanvas);
    this.faceTex.colorSpace = THREE.SRGBColorSpace;
    this._lastFaceDraw = 0;

    this._buildFigure();
    this._buildDiegeticNameplate();
  }

  _buildFigure() {
    // High-craft glossy ceramic / vinyl toy materials
    const ceramicWhite = new THREE.MeshPhysicalMaterial({
      color: 0xf8fafc,
      roughness: 0.18,
      metalness: 0.02,
      clearcoat: 0.75,
      clearcoatRoughness: 0.12,
    });
    const colorMat = new THREE.MeshPhysicalMaterial({
      color: this.palette.hex,
      roughness: 0.24,
      metalness: 0.05,
      clearcoat: 0.6,
      clearcoatRoughness: 0.18,
    });
    const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.4, metalness: 0.2 });

    // Glowing tabletop seat coaster
    this.coasterMat = new THREE.MeshStandardMaterial({
      color: this.palette.hex,
      emissive: this.palette.hex,
      emissiveIntensity: 0.12,
      roughness: 0.35,
    });
    const coaster = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.62, 0.06, 32), this.coasterMat);
    coaster.position.y = 0.03;
    coaster.receiveShadow = true;
    this.root.add(coaster);

    // Animated figure group
    this.figGroup = new THREE.Group();
    this.root.add(this.figGroup);

    // Chubby toy body (lathe/capsule feel)
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.33, 0.34, 12, 24), colorMat);
    body.position.y = 0.62;
    body.castShadow = true;
    body.receiveShadow = true;
    this.figGroup.add(body);

    // White belly patch
    const belly = new THREE.Mesh(new THREE.SphereGeometry(0.26, 20, 16), ceramicWhite);
    belly.scale.set(0.95, 1.05, 0.6);
    belly.position.set(0, 0.58, 0.2);
    this.figGroup.add(belly);

    // Neck ring
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.25, 0.045, 12, 24), ceramicWhite);
    collar.rotation.x = Math.PI / 2;
    collar.position.y = 0.96;
    this.figGroup.add(collar);

    // Head pivot
    this.headGroup = new THREE.Group();
    this.headGroup.position.y = 1.32;
    this.figGroup.add(this.headGroup);

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.4, 28, 22), ceramicWhite);
    head.scale.set(1.08, 0.94, 0.96);
    head.castShadow = true;
    this.headGroup.add(head);

    // Curved front face visor with live expressive CanvasTexture
    const faceGeo = new THREE.PlaneGeometry(0.56, 0.34, 12, 6);
    const pos = faceGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const curveZ = -0.35 * (x * x) - 0.18 * (y * y);
      pos.setZ(i, curveZ);
    }
    faceGeo.computeVertexNormals();
    const faceMat = new THREE.MeshBasicMaterial({ map: this.faceTex });
    const faceScreen = new THREE.Mesh(faceGeo, faceMat);
    faceScreen.position.set(0, -0.01, 0.385);
    this.headGroup.add(faceScreen);

    // Helmet rim framing face
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.032, 10, 28), colorMat);
    rim.scale.set(1.06, 0.72, 0.5);
    rim.position.set(0, -0.01, 0.27);
    this.headGroup.add(rim);

    this._addAccessory(colorMat, darkMat);

    // Expressive floating toy hands
    this.leftHand = new THREE.Mesh(new THREE.SphereGeometry(0.115, 16, 14), ceramicWhite);
    this.leftHand.position.set(-0.46, 0.72, 0.22);
    this.leftHand.castShadow = true;
    this.rightHand = new THREE.Mesh(new THREE.SphereGeometry(0.115, 16, 14), ceramicWhite);
    this.rightHand.position.set(0.46, 0.72, 0.22);
    this.rightHand.castShadow = true;
    this.figGroup.add(this.leftHand, this.rightHand);
  }

  _addAccessory(colorMat, darkMat) {
    const acc = this.palette.accessory;
    if (acc === "antenna") {
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.026, 0.24, 10), darkMat);
      stem.position.set(0, 0.44, 0);
      const ball = new THREE.Mesh(new THREE.SphereGeometry(0.065, 16, 14), colorMat);
      ball.position.set(0, 0.57, 0);
      this.headGroup.add(stem, ball);
    } else if (acc === "ears") {
      for (const sx of [-1, 1]) {
        const ear = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.22, 14), colorMat);
        ear.position.set(sx * 0.24, 0.36, 0);
        ear.rotation.z = -sx * 0.36;
        this.headGroup.add(ear);
      }
    } else if (acc === "headphones") {
      const band = new THREE.Mesh(new THREE.TorusGeometry(0.43, 0.035, 10, 24, Math.PI), colorMat);
      band.position.y = 0.02;
      for (const sx of [-1, 1]) {
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.08, 16), darkMat);
        cup.rotation.z = Math.PI / 2;
        cup.position.set(sx * 0.43, 0.0, 0);
        this.headGroup.add(cup);
      }
      this.headGroup.add(band);
    } else if (acc === "crown") {
      const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.14, 0.14, 6), colorMat);
      crown.position.set(0, 0.42, 0);
      this.headGroup.add(crown);
    } else if (acc === "visor") {
      const cap = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.05, 0.24), colorMat);
      cap.position.set(0, 0.24, 0.26);
      cap.rotation.x = 0.15;
      this.headGroup.add(cap);
    } else {
      const crest = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.18, 0.38), colorMat);
      crest.position.set(0, 0.38, -0.02);
      this.headGroup.add(crest);
    }
  }

  _buildDiegeticNameplate() {
    // Physical standing plaque on the table edge in front of the avatar (Diegetic UI!)
    const tex = createNameplateTexture(this.meta.name, this.meta.role_ja, this.palette.css, true, this.meta.role);
    this.plateMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.35, metalness: 0.05 });
    const woodMat = new THREE.MeshStandardMaterial({ color: 0x92400e, roughness: 0.65 });

    this.plateGroup = new THREE.Group();
    this.plateGroup.position.set(0, 0.16, 0.82);

    const holder = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.06, 0.14), woodMat);
    holder.position.y = -0.11;
    holder.castShadow = true;

    const plaque = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.23, 0.03), [
      woodMat, woodMat, woodMat, woodMat, this.plateMat, this.plateMat,
    ]);
    plaque.rotation.x = -0.25;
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

  triggerPop(strength = 4.2) {
    this.jumpVel = strength;
    this.scaleVel = 2.4;
  }

  setState({ alive, speaking, mood, lookTarget }) {
    const justStartedSpeaking = speaking && !this.speaking;
    this.alive = alive;
    this.speaking = speaking;
    this.mood = alive ? (mood || "neutral") : "dead";
    if (lookTarget) this.lookTarget.copy(lookTarget);

    if (justStartedSpeaking && alive) {
      this.triggerPop(mood === "accuse" || mood === "seer" ? 5.6 : 3.8);
    }
    this.coasterMat.emissiveIntensity = alive ? (speaking ? 1.4 : 0.12) : 0.0;
  }

  dispose() {
    if (this.faceTex) this.faceTex.dispose();
    if (this.plateMat && this.plateMat.map) this.plateMat.map.dispose();
    this.root.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) m.dispose();
      }
    });
  }

  update(t, dt) {
    // Spring physics for punchy jump + squash-and-stretch
    this.jumpVel += (-26.0 * this.jumpY - 7.5 * this.jumpVel) * dt;
    this.jumpY += this.jumpVel * dt;
    if (this.jumpY < 0) { this.jumpY = 0; this.jumpVel *= -0.25; }

    this.scaleVel += (-38.0 * (this.scaleBounce - 1.0) - 8.0 * this.scaleVel) * dt;
    this.scaleBounce += this.scaleVel * dt;

    const s = Math.max(0.85, Math.min(1.22, this.scaleBounce));
    this.figGroup.scale.set(1 / Math.sqrt(s), s, 1 / Math.sqrt(s));

    // Eliminated figure tilts gently back and dims
    const targetTilt = this.alive ? 0 : -0.68;
    this.deadTilt += (targetTilt - this.deadTilt) * Math.min(1, dt * 6);
    this.figGroup.rotation.x = this.deadTilt;

    const idleBob = this.alive ? Math.sin(t * 2.4 + this.phaseOffset) * 0.025 : -0.22;
    this.figGroup.position.y = idleBob + this.jumpY;

    // Hands animation (pointing forward when accusing, raised when CO)
    if (this.alive && this.speaking) {
      if (this.mood === "accuse") {
        this.rightHand.position.set(0.32, 0.92, 0.62);
        this.leftHand.position.set(-0.44, 0.78 + Math.sin(t * 8) * 0.05, 0.24);
      } else if (this.mood === "seer") {
        this.leftHand.position.set(-0.48, 1.15 + Math.sin(t * 6) * 0.06, 0.28);
        this.rightHand.position.set(0.48, 1.15 + Math.cos(t * 6) * 0.06, 0.28);
      } else {
        this.leftHand.position.set(-0.46, 0.78 + Math.sin(t * 7) * 0.08, 0.26);
        this.rightHand.position.set(0.46, 0.78 + Math.cos(t * 7) * 0.08, 0.26);
      }
    } else {
      this.leftHand.position.lerp(new THREE.Vector3(-0.46, 0.7, 0.2), Math.min(1, dt * 8));
      this.rightHand.position.lerp(new THREE.Vector3(0.46, 0.7, 0.2), Math.min(1, dt * 8));
    }

    // Smooth head turn toward speaker or suspect
    const localTarget = this.root.worldToLocal(this.lookTarget.clone());
    const targetYaw = Math.max(-0.85, Math.min(0.85, Math.atan2(localTarget.x, localTarget.z)));
    const targetPitch = this.alive ? (this.speaking ? -0.05 : 0.02) : 0.35;
    this.headGroup.rotation.y += (targetYaw - this.headGroup.rotation.y) * Math.min(1, dt * 6);
    this.headGroup.rotation.x += (targetPitch - this.headGroup.rotation.x) * Math.min(1, dt * 6);

    // Update Canvas face expression at ~24fps
    if (t - this._lastFaceDraw > 0.042) {
      this._lastFaceDraw = t;
      const blink = this.alive && Math.sin(t * 0.8 + this.phaseOffset * 4.1) > 0.985;
      const mouthOpen = this.alive && this.speaking ? Math.abs(Math.sin(t * 14 + this.phaseOffset)) : 0;
      drawFaceExpression(this.faceCtx, this.mood, blink, mouthOpen);
      this.faceTex.needsUpdate = true;
    }
  }
}

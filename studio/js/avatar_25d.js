import * as THREE from "three";
import { PLAYER_PALETTE, createNameplateTexture } from "./avatar.js";

/**
 * Standard HD-2D / Nano Banana 3 / See-through multi-layer Z-axis parallax specs.
 * Ordered back-to-front with explicit renderOrder to prevent Z-fighting on alpha edges.
 */
export const DEFAULT_LAYER_SPECS = [
  { key: "back_hair",  z: -0.04, renderOrder: 1, sway: 0.014 },
  { key: "body",       z:  0.00, renderOrder: 2, sway: 0.000 },
  { key: "face",       z:  0.02, renderOrder: 3, sway: 0.004 },
  { key: "front_hair", z:  0.05, renderOrder: 4, sway: 0.018 },
];

const MOOD_COLORS = {
  seer:    0x38bdf8, // Cyan glow for CO_SEER
  accuse:  0xf43f5e, // Crimson glow for ACCUSE
  worry:   0xf59e0b, // Amber glow + wobble for worry
  neutral: null,
  dead:    0x475569,
};

const sharedLoader = new THREE.TextureLoader();
let sharedBlobShadowTex = null;
let sharedAuraTex = null;
let sharedSheenTex = null;

function getBlobShadowTexture() {
  if (sharedBlobShadowTex) return sharedBlobShadowTex;
  const c = document.createElement("canvas");
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 62);
  grad.addColorStop(0.0, "rgba(15, 23, 42, 0.44)");
  grad.addColorStop(0.55, "rgba(15, 23, 42, 0.22)");
  grad.addColorStop(1.0, "rgba(15, 23, 42, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  sharedBlobShadowTex = tex;
  return tex;
}

function getAuraTexture() {
  if (sharedAuraTex) return sharedAuraTex;
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(128, 128, 36, 128, 128, 124);
  grad.addColorStop(0.0, "rgba(255, 255, 255, 0.95)");
  grad.addColorStop(0.58, "rgba(255, 255, 255, 0.55)");
  grad.addColorStop(0.84, "rgba(255, 255, 255, 0.16)");
  grad.addColorStop(1.0, "rgba(255, 255, 255, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  sharedAuraTex = tex;
  return tex;
}

function getAcrylicSheenTexture() {
  if (sharedSheenTex) return sharedSheenTex;
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, 256, 256);

  // Subtle diagonal acrylic gloss streak across upper-left
  const grad = ctx.createLinearGradient(0, 0, 220, 220);
  grad.addColorStop(0.0, "rgba(255, 255, 255, 0.26)");
  grad.addColorStop(0.28, "rgba(255, 255, 255, 0.08)");
  grad.addColorStop(0.45, "rgba(255, 255, 255, 0.0)");
  grad.addColorStop(1.0, "rgba(255, 255, 255, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);

  // Crisp inner glass edge highlight
  ctx.strokeStyle = "rgba(255, 255, 255, 0.42)";
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.roundRect(6, 6, 244, 244, 28);
  ctx.stroke();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  sharedSheenTex = tex;
  return tex;
}

function createFallbackPortraitTexture(name, colorCss) {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext("2d");
  const grad = ctx.createLinearGradient(0, 0, 0, 512);
  grad.addColorStop(0, "#1e293b");
  grad.addColorStop(1, "#0f172a");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);

  ctx.fillStyle = colorCss;
  ctx.beginPath();
  ctx.arc(256, 210, 96, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.roundRect(126, 324, 260, 188, 90);
  ctx.fill();

  ctx.fillStyle = "#ffffff";
  ctx.font = "900 92px 'Inter', 'Noto Sans JP', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText((name || "?").slice(0, 2).toUpperCase(), 256, 214);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Rounded-rectangle ShapeGeometry with bottom-center pivot (y in [0, h])
 * and normalized [0..1] UVs for crisp die-cut standee silhouettes.
 */
function createRoundedCardGeometry(w, h, r, curveSegments = 16) {
  const hw = w / 2;
  const rr = Math.min(r, hw * 0.9, h * 0.45);
  const shape = new THREE.Shape();
  shape.moveTo(-hw + rr, 0);
  shape.lineTo(hw - rr, 0);
  shape.quadraticCurveTo(hw, 0, hw, rr);
  shape.lineTo(hw, h - rr);
  shape.quadraticCurveTo(hw, h, hw - rr, h);
  shape.lineTo(-hw + rr, h);
  shape.quadraticCurveTo(-hw, h, -hw, h - rr);
  shape.lineTo(-hw, rr);
  shape.quadraticCurveTo(-hw, 0, -hw + rr, 0);

  const geo = new THREE.ShapeGeometry(shape, curveSegments);
  const pos = geo.attributes.position;
  const uvs = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    uvs.setXY(i, (x + hw) / w, y / h);
  }
  uvs.needsUpdate = true;
  return geo;
}

/**
 * HD-2D / Paper Mario-inspired 2.5D Layered Tabletop Avatar.
 *
 * Features:
 * - Cylindrical Billboarding (Y-axis rotation only; stays upright on top-down vote cameras)
 * - Multi-plane Z-axis parallax layering:
 *     (A) Single-image portraits (`./assets/{name}.jpg`) framed as crisp die-cut acrylic
 *         tabletop standees with aura back-plane, white die-cut rim, portrait card, and
 *         floating foreground acrylic sheen.
 *     (B) Multi-layer transparent PNG manifests (`back_hair`, `body`, `face`, `front_hair`)
 *         at Z offsets `-0.04, 0.0, 0.02, 0.05` with explicit `renderOrder` (1..4).
 * - Soft blob shadow (`CircleGeometry`) + physical wooden nameplate in front of each seat.
 * - Alive/eliminated tilt & dim, speaking spring-bounce & tilt, mood aura/border cues.
 */
export class LayeredAvatar25D {
  constructor(playerMeta, index, seatPos, options = {}) {
    this.meta = playerMeta;
    this.index = index;
    this.palette = PLAYER_PALETTE[index % PLAYER_PALETTE.length];
    this.seatPos = seatPos.clone();

    this.alive = true;
    this.speaking = false;
    this.mood = "neutral";
    this.showRole = true;
    this.lookTarget = new THREE.Vector3(0, 1.3, 0);
    this.phaseOffset = index * 1.13;

    // Spring physics state (matches 3D TabletopAvatar feel)
    this.jumpY = 0;
    this.jumpVel = 0;
    this.scaleBounce = 1;
    this.scaleVel = 0;
    this.deadTilt = 0;
    this.dimFactor = 1.0;

    // Clean Y-only seat orientation facing table center (0, 0, 0)
    this.seatYaw = Math.atan2(-seatPos.x, -seatPos.z);
    this.root = new THREE.Group();
    this.root.position.copy(seatPos);
    this.root.rotation.set(0, this.seatYaw, 0);

    // Owned textures to dispose cleanly on mode switch
    this._ownedTextures = [];
    this.parallaxLayers = [];
    this.portraitMaterials = [];

    this._buildBaseAndBlobShadow();
    this._buildDiegeticNameplate();

    // Cylindrical billboard pivot (rotates around Y only in update())
    this.billboardPivot = new THREE.Group();
    this.root.add(this.billboardPivot);

    // Subtle acrylic standee slot bar aligned with the billboarded standee
    const slotMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.2, metalness: 0.05 });
    const slot = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.035, 0.11), slotMat);
    slot.position.y = 0.055;
    this.billboardPivot.add(slot);

    // Animated standee rig (breathing, spring jump, speaking tilt, elimination tilt)
    this.standeeGroup = new THREE.Group();
    this.standeeGroup.position.y = 0.05;
    this.billboardPivot.add(this.standeeGroup);

    const manifest = options.layerManifest || playerMeta.layers || null;
    if (manifest && this._hasValidLayers(manifest)) {
      this._buildMultiLayerStandee(manifest);
    } else {
      this._buildSinglePortraitStandee(options.portraitUrl);
    }
  }

  _hasValidLayers(manifest) {
    if (Array.isArray(manifest)) return manifest.length > 0;
    return typeof manifest === "object" && Object.keys(manifest).length > 0;
  }

  _buildBaseAndBlobShadow() {
    // Soft blob shadow directly on tabletop surface (avoids jagged 2D shadow-map artifacts)
    this.blobShadowMat = new THREE.MeshBasicMaterial({
      map: getBlobShadowTexture(),
      transparent: true,
      opacity: 0.78,
      depthWrite: false,
    });
    this.blobShadow = new THREE.Mesh(new THREE.CircleGeometry(0.76, 32), this.blobShadowMat);
    this.blobShadow.rotation.x = -Math.PI / 2;
    this.blobShadow.position.y = 0.012;
    this.blobShadow.renderOrder = 0;
    this.root.add(this.blobShadow);

    // Low-profile glowing tabletop standee pedestal / coaster
    this.coasterMat = new THREE.MeshStandardMaterial({
      color: this.palette.hex,
      emissive: this.palette.hex,
      emissiveIntensity: 0.14,
      roughness: 0.32,
      metalness: 0.08,
    });
    const coaster = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.60, 0.048, 32), this.coasterMat);
    coaster.position.y = 0.024;
    coaster.receiveShadow = true;
    this.root.add(coaster);
  }

  _buildAuraPlane(w, h, zOffset) {
    this.auraMat = new THREE.MeshBasicMaterial({
      map: getAuraTexture(),
      color: this.palette.hex,
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const auraMesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), this.auraMat);
    auraMesh.position.set(0, h * 0.48, zOffset);
    auraMesh.renderOrder = 1;
    this.standeeGroup.add(auraMesh);
    this.auraMesh = auraMesh;
  }

  /**
   * Mode A: Multi-layer transparent PNG standee (Nano Banana 3 / See-through pipeline).
   */
  _buildMultiLayerStandee(manifest) {
    const cardW = 1.38;
    const cardH = 1.54;
    this._buildAuraPlane(cardW * 1.42, cardH * 1.32, -0.065);

    const entries = Array.isArray(manifest)
      ? manifest
      : DEFAULT_LAYER_SPECS
          .filter((spec) => Boolean(manifest[spec.key]))
          .map((spec) => ({ ...spec, url: manifest[spec.key] }));

    const fallbackTex = createFallbackPortraitTexture(this.meta.name, this.palette.css);
    this._ownedTextures.push(fallbackTex);

    for (const item of entries) {
      const z = typeof item.z === "number" ? item.z : 0.0;
      const renderOrder = typeof item.renderOrder === "number" ? item.renderOrder : 2;
      const sway = typeof item.sway === "number" ? item.sway : 0.0;

      const mat = new THREE.MeshStandardMaterial({
        map: fallbackTex,
        emissive: new THREE.Color(0xffffff),
        emissiveMap: fallbackTex,
        emissiveIntensity: 0.28,
        transparent: true,
        alphaTest: 0.04,
        depthWrite: false,
        roughness: 0.78,
        metalness: 0.0,
        side: THREE.DoubleSide,
      });

      sharedLoader.load(
        item.url,
        (tex) => {
          tex.colorSpace = THREE.SRGBColorSpace;
          tex.anisotropy = 4;
          this._ownedTextures.push(tex);
          mat.map = tex;
          mat.emissiveMap = tex;
          mat.needsUpdate = true;
        },
        undefined,
        () => {}
      );

      const geo = new THREE.PlaneGeometry(cardW, cardH);
      geo.translate(0, cardH / 2, 0);
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.z = z;
      mesh.renderOrder = renderOrder;
      this.standeeGroup.add(mesh);

      this.portraitMaterials.push(mat);
      this.parallaxLayers.push({ mesh, baseZ: z, sway });
    }
  }

  /**
   * Mode B: Single-image portrait framed as a multi-plane die-cut acrylic tabletop standee.
   * Planes from back to front:
   *   z = -0.045 (renderOrder 1): Mood Aura Halo
   *   z = -0.026 (renderOrder 2): Colored Outer Rim / Mood Border
   *   z = -0.015 (renderOrder 2): Crisp White Die-Cut Acrylic Backing
   *   z =  0.000 (renderOrder 3): Portrait Card (`studio/assets/{name}.jpg`)
   *   z = +0.032 (renderOrder 4): Floating Acrylic Specular Sheen & Inner Rim (Parallax!)
   */
  _buildSinglePortraitStandee(customPortraitUrl) {
    const cardW = 1.24;
    const cardH = 1.32;
    const cornerR = 0.16;

    // 1. Mood Aura Back-Plane (z = -0.045, renderOrder = 1)
    this._buildAuraPlane(cardW * 1.48, cardH * 1.42, -0.045);

    // 2. Colored Outer Die-Cut Rim (z = -0.026, renderOrder = 2)
    this.rimMat = new THREE.MeshStandardMaterial({
      color: this.palette.hex,
      emissive: this.palette.hex,
      emissiveIntensity: 0.22,
      roughness: 0.35,
      metalness: 0.08,
      side: THREE.DoubleSide,
    });
    const rimGeo = createRoundedCardGeometry(cardW + 0.13, cardH + 0.13, cornerR + 0.05);
    const rimMesh = new THREE.Mesh(rimGeo, this.rimMat);
    rimMesh.position.set(0, -0.045, -0.026);
    rimMesh.renderOrder = 2;
    this.standeeGroup.add(rimMesh);

    // 3. Crisp White Paper-Mario / Acrylic Backing (z = -0.014, renderOrder = 2)
    this.backingMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      emissive: 0xffffff,
      emissiveIntensity: 0.12,
      roughness: 0.3,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    const backingGeo = createRoundedCardGeometry(cardW + 0.065, cardH + 0.065, cornerR + 0.025);
    const backingMesh = new THREE.Mesh(backingGeo, this.backingMat);
    backingMesh.position.set(0, -0.015, -0.014);
    backingMesh.renderOrder = 2;
    this.standeeGroup.add(backingMesh);

    // 4. Main Illustrated Portrait Plane (z = 0.0, renderOrder = 3)
    const fallbackTex = createFallbackPortraitTexture(this.meta.name, this.palette.css);
    this._ownedTextures.push(fallbackTex);

    const portraitMat = new THREE.MeshStandardMaterial({
      map: fallbackTex,
      emissive: new THREE.Color(0xffffff),
      emissiveMap: fallbackTex,
      emissiveIntensity: 0.32,
      roughness: 0.72,
      metalness: 0.0,
      side: THREE.DoubleSide,
    });

    const slug = (this.meta.name || "player").toLowerCase().replace(/[^a-z0-9_-]/g, "");
    const portraitUrl = customPortraitUrl || `./assets/${slug}.jpg`;

    sharedLoader.load(
      portraitUrl,
      (tex) => {
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.anisotropy = 4;
        this._ownedTextures.push(tex);
        portraitMat.map = tex;
        portraitMat.emissiveMap = tex;
        portraitMat.needsUpdate = true;
      },
      undefined,
      () => {
        // Keep graceful fallback portrait if asset is missing
      }
    );

    const portraitGeo = createRoundedCardGeometry(cardW, cardH, cornerR);
    const portraitMesh = new THREE.Mesh(portraitGeo, portraitMat);
    portraitMesh.position.set(0, 0.015, 0.0);
    portraitMesh.renderOrder = 3;
    this.standeeGroup.add(portraitMesh);
    this.portraitMaterials.push(portraitMat);

    // 5. Floating Foreground Acrylic Gloss Sheen (z = +0.032, renderOrder = 4)
    const sheenMat = new THREE.MeshBasicMaterial({
      map: getAcrylicSheenTexture(),
      transparent: true,
      opacity: 0.55,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const sheenGeo = createRoundedCardGeometry(cardW, cardH, cornerR);
    const sheenMesh = new THREE.Mesh(sheenGeo, sheenMat);
    sheenMesh.position.set(0, 0.015, 0.032);
    sheenMesh.renderOrder = 4;
    this.standeeGroup.add(sheenMesh);
    this.parallaxLayers.push({ mesh: sheenMesh, baseZ: 0.032, sway: 0.003 });
  }

  _buildDiegeticNameplate() {
    // Physical wooden nameplate anchored in front of each seat (shared with 3D mode)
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
      this.triggerPop(this.mood === "accuse" || this.mood === "seer" ? 5.4 : 3.8);
    }

    const activeHex = MOOD_COLORS[this.mood] ?? this.palette.hex;
    this.coasterMat.color.setHex(alive ? activeHex : 0x475569);
    this.coasterMat.emissive.setHex(activeHex);
    this.coasterMat.emissiveIntensity = alive ? (speaking || this.mood !== "neutral" ? 1.35 : 0.14) : 0.0;

    if (this.rimMat) {
      this.rimMat.color.setHex(alive ? activeHex : 0x475569);
      this.rimMat.emissive.setHex(activeHex);
      this.rimMat.emissiveIntensity = alive ? (speaking || this.mood !== "neutral" ? 0.95 : 0.18) : 0.0;
    }

    if (this.auraMat) {
      this.auraMat.color.setHex(activeHex);
    }
  }

  update(t, dt, camera) {
    // 1. Cylindrical Billboarding (Y-axis rotation ONLY so top-down cameras never tilt standees)
    if (camera) {
      const dx = camera.position.x - this.root.position.x;
      const dz = camera.position.z - this.root.position.z;
      const worldYaw = Math.atan2(dx, dz);
      this.billboardPivot.rotation.y = worldYaw - this.seatYaw;
    }

    // 2. Spring physics for punchy jump + squash-and-stretch
    this.jumpVel += (-26.0 * this.jumpY - 7.5 * this.jumpVel) * dt;
    this.jumpY += this.jumpVel * dt;
    if (this.jumpY < 0) {
      this.jumpY = 0;
      this.jumpVel *= -0.25;
    }

    this.scaleVel += (-38.0 * (this.scaleBounce - 1.0) - 8.0 * this.scaleVel) * dt;
    this.scaleBounce += this.scaleVel * dt;

    // Subtle alive breathing + spring bounce
    const breath = this.alive ? Math.sin(t * 2.3 + this.phaseOffset) * 0.018 : 0;
    const s = Math.max(0.86, Math.min(1.22, this.scaleBounce)) * (1 + breath);
    const speakScale = this.alive && this.speaking ? 1.06 : 1.0;
    this.standeeGroup.scale.set((1 / Math.sqrt(s)) * speakScale, s * speakScale, 1.0);

    // 3. Eliminated backward tilt & mood-specific tilt/wobble
    const targetTiltX = this.alive ? (this.speaking ? 0.06 : 0.0) : -0.78;
    this.deadTilt += (targetTiltX - this.deadTilt) * Math.min(1, dt * 6.5);
    this.standeeGroup.rotation.x = this.deadTilt;

    let tiltZ = 0;
    let wobbleX = 0;
    if (this.alive) {
      if (this.mood === "worry") {
        // Nervous amber wobble
        wobbleX = Math.sin(t * 24 + this.phaseOffset) * 0.032;
        tiltZ = Math.sin(t * 18 + this.phaseOffset) * 0.045;
      } else if (this.speaking) {
        // Expressive speaking cadence tilt
        const amp = this.mood === "accuse" ? 0.06 : 0.04;
        tiltZ = Math.sin(t * 7.2 + this.phaseOffset) * amp;
      } else {
        tiltZ = Math.sin(t * 1.4 + this.phaseOffset) * 0.012;
      }
    }
    this.standeeGroup.rotation.z = tiltZ;
    this.standeeGroup.position.x = wobbleX;

    const idleBob = this.alive ? Math.sin(t * 2.4 + this.phaseOffset) * 0.016 : -0.02;
    this.standeeGroup.position.y = 0.05 + idleBob + this.jumpY;

    // 4. Soft blob shadow reacts to jump height
    const shadowScale = Math.max(0.62, 1.0 - this.jumpY * 0.28);
    this.blobShadow.scale.set(shadowScale, shadowScale, 1);
    this.blobShadowMat.opacity = (this.alive ? 0.78 : 0.45) * shadowScale;

    // 5. Smooth dim/brighten on alive vs eliminated
    const targetDim = this.alive ? 1.0 : 0.42;
    this.dimFactor += (targetDim - this.dimFactor) * Math.min(1, dt * 6);
    for (const mat of this.portraitMaterials) {
      mat.color.setRGB(this.dimFactor, this.dimFactor, this.dimFactor * (this.alive ? 1.0 : 1.08));
      mat.emissiveIntensity = this.alive ? (this.speaking ? 0.42 : 0.30) : 0.05;
    }
    if (this.backingMat) {
      this.backingMat.color.setRGB(this.dimFactor, this.dimFactor, this.dimFactor);
      this.backingMat.emissiveIntensity = this.alive ? 0.12 : 0.0;
    }

    // 6. Mood aura pulse (CO_SEER cyan, ACCUSE crimson, worry amber, or speaking glow)
    if (this.auraMat) {
      const hasMoodAura = this.alive && (this.mood === "seer" || this.mood === "accuse" || this.mood === "worry");
      const targetOpacity = !this.alive
        ? 0.0
        : hasMoodAura
          ? 0.72 + Math.sin(t * 6.0 + this.phaseOffset) * 0.16
          : (this.speaking ? 0.46 + Math.sin(t * 4.5) * 0.1 : 0.0);
      this.auraMat.opacity += (targetOpacity - this.auraMat.opacity) * Math.min(1, dt * 8);
    }

    // 7. Subtle multi-layer parallax sway (for hair layers / foreground gloss)
    for (const layer of this.parallaxLayers) {
      if (layer.sway > 0) {
        layer.mesh.position.x = this.alive ? Math.sin(t * 2.8 + this.phaseOffset) * layer.sway : 0;
      }
    }
  }

  dispose() {
    if (this.plateMat && this.plateMat.map) this.plateMat.map.dispose();
    for (const tex of this._ownedTextures) tex.dispose();
    this._ownedTextures = [];
    this.root.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) m.dispose();
      }
    });
  }
}

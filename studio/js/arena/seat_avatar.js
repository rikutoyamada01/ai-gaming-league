import * as THREE from "three";

const sharedLoader = new THREE.TextureLoader();

const ACTION_BADGE_STYLES = {
  CHECK:  { bg: "#FFFFFF", border: "#111318", text: "#111318" },
  CALL:   { bg: "#1D5BFF", border: "#1D5BFF", text: "#FFFFFF" },
  BET:    { bg: "#111318", border: "#111318", text: "#F5F6F8" },
  RAISE:  { bg: "#D92D3E", border: "#D92D3E", text: "#FFFFFF" },
  ALL_IN: { bg: "#D92D3E", border: "#111318", text: "#FFFFFF" },
  FOLD:   { bg: "#EBEEF3", border: "#5A6270", text: "#5A6270" },
  WINNER: { bg: "#111318", border: "#D92D3E", text: "#FFFFFF" },
};

const EXPRESSION_GLOW = {
  neutral:   0x2b303b,
  thinking:  0x1d5bff,
  confident: 0x111318,
  all_in:    0xd92d3e,
  sweat:     0x5a6270,
  winner:    0xf5f6f8,
  folded:    0x1e222b,
};

function formatChips(amount) {
  if (amount === null || amount === undefined) return "";
  const n = Number(amount);
  if (!Number.isFinite(n)) return String(amount);
  return n.toLocaleString("en-US");
}

function createBroadcastPlateTexture({
  name,
  subtitle = "",
  stack = null,
  isAnonymous = false,
  folded = false,
}) {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 148;
  const ctx = c.getContext("2d");

  ctx.clearRect(0, 0, c.width, c.height);

  // AGL Signature: 2-Tone Split-Band Chamfered Scoreplate (Zero left accent bar!)
  const ch = 18;
  const x0 = 8, y0 = 10, x1 = 504, y1 = 138, midY = 62;

  // Top Dark Band (Player identity)
  ctx.fillStyle = folded ? "rgba(30, 34, 43, 0.78)" : "#14161D";
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x1 - ch, y0);
  ctx.lineTo(x1, y0 + ch);
  ctx.lineTo(x1, midY);
  ctx.lineTo(x0, midY);
  ctx.closePath();
  ctx.fill();

  // Bottom Off-White Band (Stack telemetry)
  ctx.fillStyle = folded ? "rgba(235, 238, 243, 0.78)" : "#F5F6F8";
  ctx.beginPath();
  ctx.moveTo(x0, midY);
  ctx.lineTo(x1, midY);
  ctx.lineTo(x1, y1 - ch);
  ctx.lineTo(x1 - ch, y1);
  ctx.lineTo(x0, y1);
  ctx.closePath();
  ctx.fill();

  // Player name on top dark band
  ctx.font = "900 32px 'Inter', 'Noto Sans JP', sans-serif";
  ctx.fillStyle = folded ? "#9CA3AF" : "#F5F6F8";
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillText(String(name || "AI").slice(0, 14), 26, 37);

  const tagText = folded ? "FOLD" : (isAnonymous ? "AI" : (subtitle || "公式").slice(0, 12));
  ctx.font = folded ? "900 20px 'Inter', sans-serif" : "700 18px 'Noto Sans JP', 'Inter', sans-serif";
  ctx.fillStyle = folded ? "#D92D3E" : "#9CA3AF";
  ctx.textAlign = "right";
  ctx.fillText(tagText, 476, 37);

  if (stack !== null && stack !== undefined) {
    ctx.textAlign = "left";
    ctx.font = "800 18px 'Inter', sans-serif";
    ctx.fillStyle = "#5A6270";
    ctx.fillText("STACK", 26, 102);

    ctx.textAlign = "right";
    ctx.font = "900 44px 'Inter', monospace";
    ctx.fillStyle = folded ? "#5A6270" : "#111318";
    ctx.fillText(formatChips(stack), 478, 102);
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createActionBadgeTexture(actionKey, labelText) {
  const style = ACTION_BADGE_STYLES[actionKey] || ACTION_BADGE_STYLES.CHECK;
  const c = document.createElement("canvas");
  c.width = 420;
  c.height = 96;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);

  // AGL Signature 45° Chamfered Action Tag
  const ch = 16;
  ctx.fillStyle = style.bg;
  ctx.beginPath();
  ctx.moveTo(10 + ch, 8);
  ctx.lineTo(410, 8);
  ctx.lineTo(410 - ch, 88);
  ctx.lineTo(10, 88);
  ctx.closePath();
  ctx.fill();

  ctx.font = "900 38px 'Inter', 'Noto Sans JP', sans-serif";
  ctx.fillStyle = style.text;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(labelText, 210, 49);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Shared base class for all AGL SeatAvatars (AnonymousUnitAvatar, VTuberAvatar).
 */
class BaseSeatAvatar {
  constructor(spec) {
    this.agentId = spec.agent_id || spec.id || "ai";
    this.name = spec.name || this.agentId;
    this.subtitle = spec.subtitle || spec.model || "";
    this.accentHex = spec.accentHex ?? 0x38bdf8;
    this.accentCss = spec.accentCss || `#${this.accentHex.toString(16).padStart(6, "0")}`;
    this.stack = spec.stack ?? 10000;
    this.isAnonymous = Boolean(spec.avatarType === "anonymous" || !spec.vtuberManifestUrl);

    this.group = new THREE.Group();
    this.basePos = new THREE.Vector3();
    this.expression = "neutral";
    this.folded = false;
    this.active = false;
    this.winner = false;
    this._leanTarget = 0;
    this._leanCurrent = 0;
    this._bobPhase = Math.random() * Math.PI * 2;

    this._buildHudSprites();
  }

  _buildHudSprites() {
    const plateTex = createBroadcastPlateTexture({
      name: this.name,
      subtitle: this.subtitle,
      stack: this.stack,
      accentCss: this.accentCss,
      isAnonymous: this.isAnonymous,
      folded: this.folded,
    });
    this.plateMat = new THREE.SpriteMaterial({
      map: plateTex,
      transparent: true,
      depthTest: false,
    });
    this.plateSprite = new THREE.Sprite(this.plateMat);
    this.plateSprite.scale.set(1.68, 0.48, 1);
    this.plateSprite.position.set(0, 0.22, 0.22);
    this.plateSprite.renderOrder = 30;
    this.group.add(this.plateSprite);

    this.badgeMat = new THREE.SpriteMaterial({
      transparent: true,
      depthTest: false,
      opacity: 0,
    });
    this.badgeSprite = new THREE.Sprite(this.badgeMat);
    this.badgeSprite.scale.set(1.12, 0.26, 1);
    this.badgeSprite.position.set(0, 2.58, 0.15);
    this.badgeSprite.renderOrder = 35;
    this.badgeSprite.visible = false;
    this.group.add(this.badgeSprite);
  }

  setSeatTransform(pos, lookAtTarget = new THREE.Vector3(0, 0, 0)) {
    this.basePos.copy(pos);
    this.group.position.copy(pos);
    const lookPos = new THREE.Vector3(lookAtTarget.x, pos.y, lookAtTarget.z);
    this.group.lookAt(lookPos);
  }

  getWorldPosition(out = new THREE.Vector3()) {
    return out.copy(this.basePos);
  }

  setStack(stack) {
    if (this.stack === stack) return;
    this.stack = stack;
    this._refreshPlate();
  }

  setFolded(folded) {
    this.folded = Boolean(folded);
    if (this.folded) {
      this.expression = "folded";
      this._leanTarget = -0.22;
    } else if (this.expression === "folded") {
      this.expression = "neutral";
      this._leanTarget = 0;
    }
    this._refreshPlate();
  }

  setActive(active) {
    this.active = Boolean(active);
    if (this.active && !this.folded) {
      this._leanTarget = 0.22;
    } else if (!this.folded) {
      this._leanTarget = 0;
    }
  }

  setExpression(expr) {
    this.expression = expr || "neutral";
    this.winner = this.expression === "winner";
    if (this.expression === "all_in" || this.expression === "confident") {
      this._leanTarget = 0.28;
    } else if (this.expression === "folded") {
      this._leanTarget = -0.22;
    } else if (!this.active) {
      this._leanTarget = 0;
    }
  }

  setActionBadge(actionKey, labelText = null) {
    const key = actionKey ? String(actionKey).toUpperCase().replace("-", "_").replace(" ", "_") : "";
    // Fold state is rendered cleanly inside the nameplate header (never blocks table center)
    if (!key || key === "FOLD") {
      this.badgeSprite.visible = false;
      this.badgeMat.opacity = 0;
      return;
    }
    const display = labelText || key.replace("_", " ");
    const oldMap = this.badgeMat.map;
    this.badgeMat.map = createActionBadgeTexture(key, display);
    this.badgeMat.opacity = 1;
    this.badgeMat.needsUpdate = true;
    this.badgeSprite.visible = true;
    if (oldMap) oldMap.dispose();
  }

  _refreshPlate() {
    const oldMap = this.plateMat.map;
    this.plateMat.map = createBroadcastPlateTexture({
      name: this.name,
      subtitle: this.subtitle,
      stack: this.stack,
      accentCss: this.accentCss,
      isAnonymous: this.isAnonymous,
      folded: this.folded,
    });
    this.plateMat.needsUpdate = true;
    if (oldMap) oldMap.dispose();
  }

  dispose() {
    this.group.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        if (obj.material.map) obj.material.map.dispose();
        obj.material.dispose();
      }
    });
  }
}

/**
 * Tier 0: AnonymousUnitAvatar — MMORPG-style "Unranked / Unknown Challenger" AI Unit.
 */
export class AnonymousUnitAvatar extends BaseSeatAvatar {
  constructor(spec) {
    super({ ...spec, avatarType: "anonymous" });
    this._buildUnitMesh();
  }

  _buildUnitMesh() {
    this.rig = new THREE.Group();
    this.group.add(this.rig);

    const chassisMat = new THREE.MeshStandardMaterial({
      color: 0x111827,
      roughness: 0.32,
      metalness: 0.78,
    });
    const darkArmorMat = new THREE.MeshStandardMaterial({
      color: 0x0b1120,
      roughness: 0.45,
      metalness: 0.65,
    });
    this.glowMat = new THREE.MeshStandardMaterial({
      color: this.accentHex,
      emissive: this.accentHex,
      emissiveIntensity: 1.4,
      roughness: 0.15,
      metalness: 0.2,
    });

    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.64, 0.14, 24), darkArmorMat);
    base.position.y = 0.07;
    base.castShadow = true;
    base.receiveShadow = true;
    this.rig.add(base);

    const baseGlowRing = new THREE.Mesh(new THREE.TorusGeometry(0.58, 0.025, 10, 32), this.glowMat);
    baseGlowRing.rotation.x = Math.PI / 2;
    baseGlowRing.position.y = 0.14;
    this.rig.add(baseGlowRing);

    const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.44, 0.88, 8), chassisMat);
    torso.position.y = 0.62;
    torso.castShadow = true;
    torso.receiveShadow = true;
    this.rig.add(torso);

    const shoulder = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.16, 0.34), darkArmorMat);
    shoulder.position.y = 0.96;
    shoulder.castShadow = true;
    this.rig.add(shoulder);

    this.headGroup = new THREE.Group();
    this.headGroup.position.set(0, 1.46, 0.02);
    this.rig.add(this.headGroup);

    const helm = new THREE.Mesh(new THREE.CylinderGeometry(0.30, 0.26, 0.44, 8), chassisMat);
    helm.castShadow = true;
    this.headGroup.add(helm);

    const visor = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.085, 0.14), this.glowMat);
    visor.position.set(0, 0.03, 0.22);
    this.headGroup.add(visor);

    this.orbitRing = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.018, 8, 36), this.glowMat);
    this.orbitRing.rotation.x = Math.PI / 2.6;
    this.headGroup.add(this.orbitRing);

    const crownMat = new THREE.MeshStandardMaterial({
      color: 0xfde047,
      emissive: 0xf59e0b,
      emissiveIntensity: 1.4,
      roughness: 0.2,
      metalness: 0.8,
    });
    this.crownHalo = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.03, 10, 32), crownMat);
    this.crownHalo.rotation.x = Math.PI / 2;
    this.crownHalo.position.set(0, 0.44, 0);
    this.crownHalo.visible = false;
    this.headGroup.add(this.crownHalo);
  }

  update(dt, elapsed) {
    this._leanCurrent += (this._leanTarget - this._leanCurrent) * Math.min(1, dt * 6);
    this.rig.position.z = this._leanCurrent;

    const bob = this.folded ? -0.08 : Math.sin(elapsed * 2.4 + this._bobPhase) * 0.045;
    this.headGroup.position.y = 1.46 + bob;
    this.headGroup.rotation.x = this.folded ? 0.28 : (this.active ? -0.06 : 0);

    const spinSpeed = this.folded ? 0.15 : (this.expression === "all_in" ? 3.8 : this.active ? 1.8 : 0.7);
    this.orbitRing.rotation.z += dt * spinSpeed;
    this.orbitRing.rotation.y += dt * spinSpeed * 0.4;

    const targetHex = EXPRESSION_GLOW[this.expression] ?? this.accentHex;
    this.glowMat.color.lerp(new THREE.Color(targetHex), Math.min(1, dt * 7));
    this.glowMat.emissive.copy(this.glowMat.color);
    const pulse = this.expression === "all_in" ? 1.9 + Math.sin(elapsed * 12) * 0.6 : (this.active ? 1.55 : 1.0);
    this.glowMat.emissiveIntensity = this.folded ? 0.18 : pulse;

    this.crownHalo.visible = this.winner;
    if (this.winner) {
      this.crownHalo.rotation.z = elapsed * 1.6;
    }
  }
}

const LIVE2D_VERTEX_SHADER = `
  uniform float uYaw;
  uniform float uPitch;
  uniform float uBreath;
  uniform vec2 uHairSway;
  uniform vec2 uFaceCenter;
  uniform float uNeckY;
  uniform float uHairRootY;
  uniform vec2 uSize;
  uniform float uLayerType; // 0=body, 1=face/eyes, 2=front_hair, 3=back_hair
  varying vec2 vUv;

  void main() {
    vUv = uv;
    vec3 pos = position;
    vec2 d = uv - uFaceCenter;

    // Unified rigid skull translation (100% shared across face, front_hair crown, and back_hair crown)
    // Kept tight so the chin always stays cleanly seated over body.png's neck even at extreme angles!
    float skullShiftX = uYaw * 0.008 * uSize.x;
    float skullShiftY = uPitch * 0.008 * uSize.y;

    if (uLayerType < 0.5) {
      // 0: Body — bottom hem anchored; subtle upper-chest breath & gentle neck/shoulder follow
      float chestW = smoothstep(0.05, 0.55, uv.y);
      pos.y += uBreath * chestW * 0.004 * uSize.y;
      pos.x += uYaw * chestW * 0.007 * uSize.x;
    } else if (uLayerType < 1.5) {
      // 1: Face & Eyes — solid anatomical head (ZERO chin-pinning distortion, ZERO diagonal eye shear!)
      float r = length(vec2(d.x / 0.18, d.y / 0.14));
      float innerBulge = cos(clamp(r, 0.0, 1.0) * 1.5707963);
      innerBulge = innerBulge * innerBulge;

      pos.x += skullShiftX + uYaw * 0.017 * innerBulge * uSize.x;
      pos.y += skullShiftY + uPitch * 0.012 * innerBulge * uSize.y;
      // Clean horizontal perspective compression only (no vertical tilt/melting)
      pos.x -= d.x * abs(uYaw) * 0.042 * uSize.x;
    } else if (uLayerType < 2.5) {
      // 2: Front hair / bangs — crown 100% locked to skull; bangs follow forehead softly; lower side-locks sway
      float foreheadR = length(vec2(d.x / 0.20, (uv.y - (uFaceCenter.y + 0.05)) / 0.14));
      float bangBulge = cos(clamp(foreheadR, 0.0, 1.0) * 1.5707963);
      float crownLock = smoothstep(uHairRootY, uHairRootY - 0.12, uv.y);

      pos.x += skullShiftX + uYaw * 0.011 * bangBulge * crownLock * uSize.x;
      pos.y += skullShiftY + uPitch * 0.008 * bangBulge * crownLock * uSize.y;
      pos.x -= d.x * abs(uYaw) * 0.038 * uSize.x;

      float strand = clamp((uFaceCenter.y + 0.02 - uv.y) / 0.45, 0.0, 1.0);
      float bend = strand * strand;
      pos.x += uHairSway.x * bend * 0.035 * uSize.x;
      pos.y += uHairSway.y * bend * 0.012 * uSize.y;
    } else {
      // 3: Back hair — crown 100% locked to skullShift; ONLY lower hair behind shoulders has gentle reverse parallax
      float belowEar = smoothstep(uFaceCenter.y + 0.02, uFaceCenter.y - 0.15, uv.y);
      pos.x += skullShiftX - uYaw * 0.018 * belowEar * uSize.x;
      pos.y += skullShiftY - uPitch * 0.010 * belowEar * uSize.y;

      float strand = clamp((uFaceCenter.y - uv.y) / 0.60, 0.0, 1.0);
      float bend = strand * strand;
      pos.x += uHairSway.x * bend * 0.055 * uSize.x;
      pos.y += uHairSway.y * bend * 0.016 * uSize.y;
    }

    gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
  }
`;

const LIVE2D_FRAGMENT_SHADER = `
  uniform sampler2D uMap;
  uniform vec3 uTint;
  uniform float uOpacity;
  uniform float uReady;
  varying vec2 vUv;

  void main() {
    if (uReady < 0.5) discard;
    vec4 tex = texture2D(uMap, vUv);
    if (tex.a < 0.02) discard;
    gl_FragColor = vec4(tex.rgb * uTint, tex.a * uOpacity);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

/**
 * Tier 1+: Frameless 2D VTuber Avatar (Zero card frame, zero backplate).
 *
 * Loads a rigged RGBA manifest generated by scripts/build_vtuber_avatar.py:
 * - body.png: independent torso breathing & posture
 * - head_*.png: pivoted around the exact detected neck joint (pivot.x, pivot.y)
 *   with automatic eye-blinking (neutral <-> blink), talking, and poker expression swaps
 *   (neutral, confident, sweat, talk).
 */
export class VTuberAvatar extends BaseSeatAvatar {
  constructor(spec) {
    super({ ...spec, avatarType: "vtuber" });
    this.manifestUrl = spec.vtuberManifestUrl;
    this.avatarHeight = spec.avatarHeight ?? 2.42;

    this.rig = new THREE.Group();
    this.group.add(this.rig);

    // Subtle matte seat base ring (zero neon bloom)
    this.floorRingMat = new THREE.MeshStandardMaterial({
      color: 0x2b303b,
      emissive: 0x14161d,
      emissiveIntensity: 0.25,
      roughness: 0.75,
      metalness: 0.15,
    });
    const floorRing = new THREE.Mesh(new THREE.TorusGeometry(0.60, 0.018, 10, 48), this.floorRingMat);
    floorRing.rotation.x = Math.PI / 2;
    floorRing.position.y = 0.03;
    this.rig.add(floorRing);

    // Billboard pivot so the frameless 2D VTuber always faces the camera cleanly
    this.billboardGroup = new THREE.Group();
    this.billboardGroup.position.set(0, 0.02, 0);
    this.rig.add(this.billboardGroup);

    this.bodyPivot = new THREE.Group();
    this.headPivot = new THREE.Group();
    this.backHairPivot = new THREE.Group();
    this.frontHairPivot = new THREE.Group();
    this.billboardGroup.add(this.bodyPivot);
    this.bodyPivot.add(this.headPivot);

    this.isV2 = false;
    this.bodyMat = null;
    this.headMat = null;
    this.backHairMat = null;
    this.frontHairMat = null;
    this.eyeMesh = null;
    this.eyeMat = null;
    this._eyeBounds = { maxOffsetX: 0.011, maxOffsetY: 0.006 };
    this._gazeCurrent = new THREE.Vector2(0, 0);
    this._gazeTarget = new THREE.Vector2(0, 0);
    this._gazeTimer = 1.2 + Math.random() * 1.8;

    this._headTextures = new Map();
    this._blinkTimer = 2.0 + Math.random() * 2.4;
    this._isBlinking = false;
    this._talkTimer = 0;
    this._isTalking = false;
    this._headTiltCurrent = 0;
    this._headTiltPrev = 0;
    this._idleTiltTarget = 0;
    this._idleTiltTimer = 2.5 + Math.random() * 3.0;
    this._neckLocalY = 0;

    // Live2D Pseudo-3D Parameters (ParamAngleX=yaw, ParamAngleY=pitch, ParamAngleZ=roll)
    this._yawCurrent = 0;
    this._yawTarget = 0;
    this._yawPrev = 0;
    this._pitchCurrent = 0;
    this._pitchTarget = 0;
    this._manualRig = false;
    this._manualOverride = { yaw: 0, pitch: 0, roll: 0, gazeX: 0, gazeY: 0 };

    // Spring-damper hair physics state
    this._hairSwayX = 0;
    this._hairVelX = 0;
    this._hairSwayY = 0;
    this._hairVelY = 0;
    this._backHairAngle = 0;
    this._backHairVel = 0;
    this._frontHairAngle = 0;
    this._frontHairVel = 0;
    this._v2ShaderMats = [];
    this._ready = false;

    this._loadManifest();
  }

  _makeLayerMat() {
    return new THREE.MeshBasicMaterial({
      color: 0xffffff,
      transparent: true,
      alphaTest: 0.01,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
  }

  _makeLive2DMat(layerType, { w, h, faceCenter, neckY, hairRootY }) {
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      uniforms: {
        uMap: { value: null },
        uTint: { value: new THREE.Color(0xffffff) },
        uOpacity: { value: 1.0 },
        uReady: { value: 0.0 },
        uYaw: { value: 0.0 },
        uPitch: { value: 0.0 },
        uBreath: { value: 0.0 },
        uHairSway: { value: new THREE.Vector2(0, 0) },
        uFaceCenter: { value: faceCenter.clone() },
        uNeckY: { value: neckY },
        uHairRootY: { value: hairRootY },
        uSize: { value: new THREE.Vector2(w, h) },
        uLayerType: { value: layerType },
      },
      vertexShader: LIVE2D_VERTEX_SHADER,
      fragmentShader: LIVE2D_FRAGMENT_SHADER,
    });
    this._v2ShaderMats.push(mat);
    return mat;
  }

  setLive2DTarget({ yaw = 0, pitch = 0, roll = 0, gazeX = 0, gazeY = 0, manual = true } = {}) {
    this._manualRig = Boolean(manual);
    this._manualOverride.yaw = THREE.MathUtils.clamp(yaw, -1, 1);
    this._manualOverride.pitch = THREE.MathUtils.clamp(pitch, -1, 1);
    this._manualOverride.roll = THREE.MathUtils.clamp(roll, -0.22, 0.22);
    this._manualOverride.gazeX = gazeX;
    this._manualOverride.gazeY = gazeY;
  }

  impulseHair(strengthX = 0.75) {
    this._hairVelX += strengthX * 3.8;
  }

  _loadTex(url, onLoad) {
    sharedLoader.load(url, (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      onLoad(tex);
    });
  }

  async _loadManifest() {
    try {
      const res = await fetch(this.manifestUrl);
      if (!res.ok) throw new Error(`HTTP ${res.status} for ${this.manifestUrl}`);
      const manifest = await res.json();
      const baseDir = this.manifestUrl.slice(0, this.manifestUrl.lastIndexOf("/") + 1);

      const h = this.avatarHeight;
      const w = h * (manifest.aspect || 0.75);
      const pivotX = (manifest.pivot?.x ?? 0.5) - 0.5;
      const pivotYFromBottom = 1.0 - (manifest.pivot?.y ?? 0.4);
      const neckLocalX = pivotX * w;
      const neckLocalY = pivotYFromBottom * h;

      this.isV2 = manifest.schema_version === "2.0" && Boolean(manifest.layers);
      const neckY = 1.0 - (manifest.pivot?.y ?? 0.4);
      const faceCenter = new THREE.Vector2(
        manifest.pivot?.x ?? 0.5,
        Math.min(0.86, neckY + 0.13),
      );
      const hairRootY = 1.0 - (manifest.hair_pivot?.y ?? 0.14);
      const rigMeta = { w, h, faceCenter, neckY, hairRootY };
      const segs = this.isV2 ? 24 : 1;

      // 1) Body layer: anchored at bottom center (y = 0..h)
      const bodyGeo = new THREE.PlaneGeometry(w, h, segs, segs);
      bodyGeo.translate(0, h / 2, 0);
      this.bodyMat = this.isV2 ? this._makeLive2DMat(0, rigMeta) : this._makeLayerMat();
      const bodyMesh = new THREE.Mesh(bodyGeo, this.bodyMat);
      bodyMesh.renderOrder = 10;
      bodyMesh.visible = false;
      this.bodyPivot.add(bodyMesh);
      const bodyFile = this.isV2 ? (manifest.layers.body || manifest.body) : manifest.body;
      if (bodyFile) {
        this._loadTex(baseDir + bodyFile, (tex) => {
          if (this.isV2) {
            this.bodyMat.uniforms.uMap.value = tex;
            this.bodyMat.uniforms.uReady.value = 1.0;
          } else {
            this.bodyMat.map = tex;
            this.bodyMat.needsUpdate = true;
          }
          bodyMesh.visible = true;
        });
      }

      // 2) Head pivot placed at the exact anatomical neck joint
      this._neckLocalY = neckLocalY;
      this.headPivot.position.set(neckLocalX, neckLocalY, 0.015);

      const headGeo = new THREE.PlaneGeometry(w, h, segs, segs);
      headGeo.translate(-neckLocalX, h / 2 - neckLocalY, 0);
      this.headMat = this.isV2 ? this._makeLive2DMat(1, rigMeta) : this._makeLayerMat();
      const headMesh = new THREE.Mesh(headGeo, this.headMat);
      headMesh.renderOrder = 12;
      this.headPivot.add(headMesh);

      // Load all expression face/head textures
      const faceEntries = this.isV2 ? (manifest.faces || {}) : (manifest.heads || {});
      for (const [key, filename] of Object.entries(faceEntries)) {
        this._loadTex(baseDir + filename, (tex) => {
          this._headTextures.set(key, tex);
          if (key === "neutral") {
            if (this.isV2 && !this.headMat.uniforms.uMap.value) {
              this.headMat.uniforms.uMap.value = tex;
              this.headMat.uniforms.uReady.value = 1.0;
            } else if (!this.isV2 && !this.headMat.map) {
              this.headMat.map = tex;
              this.headMat.needsUpdate = true;
            }
          }
          this._syncHeadTexture();
        });
      }

      if (this.isV2) {
        const layers = manifest.layers;
        const hairPivotX = (manifest.hair_pivot?.x ?? manifest.pivot?.x ?? 0.5) - 0.5;
        const hairPivotYFromBottom = 1.0 - (manifest.hair_pivot?.y ?? 0.14);
        const hairLocalX = hairPivotX * w;
        const hairLocalY = hairPivotYFromBottom * h;

        // 3) Back hair (24x24 mesh: negative 3D parallax + silky trailing vertex physics)
        if (layers.back_hair) {
          this.backHairPivot.position.set(
            hairLocalX - neckLocalX,
            hairLocalY - neckLocalY,
            -0.04,
          );
          const backGeo = new THREE.PlaneGeometry(w, h, 24, 24);
          backGeo.translate(-hairLocalX, h / 2 - hairLocalY, 0);
          this.backHairMat = this._makeLive2DMat(3, rigMeta);
          this._loadTex(baseDir + layers.back_hair, (tex) => {
            this.backHairMat.uniforms.uMap.value = tex;
            this.backHairMat.uniforms.uReady.value = 1.0;
          });
          const backMesh = new THREE.Mesh(backGeo, this.backHairMat);
          backMesh.renderOrder = 8;
          this.backHairPivot.add(backMesh);
          this.headPivot.add(this.backHairPivot);
        }

        // 4) Front hair / bangs (24x24 mesh: foreground 3D parallax + crown-locked strand flow)
        if (layers.front_hair) {
          this.frontHairPivot.position.set(
            hairLocalX - neckLocalX,
            hairLocalY - neckLocalY,
            0.018,
          );
          const frontGeo = new THREE.PlaneGeometry(w, h, 24, 24);
          frontGeo.translate(-hairLocalX, h / 2 - hairLocalY, 0);
          this.frontHairMat = this._makeLive2DMat(2, rigMeta);
          this._loadTex(baseDir + layers.front_hair, (tex) => {
            this.frontHairMat.uniforms.uMap.value = tex;
            this.frontHairMat.uniforms.uReady.value = 1.0;
          });
          const frontMesh = new THREE.Mesh(frontGeo, this.frontHairMat);
          frontMesh.renderOrder = 14;
          this.frontHairPivot.add(frontMesh);
          this.headPivot.add(this.frontHairPivot);
        }

        // 5) Clipped eye-tracking overlay (24x24 mesh locked 1:1 to face spherical deformation!)
        if (layers.eyes_sclera && layers.eyes_pupil) {
          if (manifest.eye_bounds) {
            this._eyeBounds = {
              maxOffsetX: manifest.eye_bounds.max_offset_x ?? 0.011,
              maxOffsetY: manifest.eye_bounds.max_offset_y ?? 0.006,
            };
          }
          const eyeGeo = new THREE.PlaneGeometry(w, h, 24, 24);
          eyeGeo.translate(-neckLocalX, h / 2 - neckLocalY, 0.007);
          this.eyeMat = new THREE.ShaderMaterial({
            transparent: true,
            depthWrite: false,
            side: THREE.DoubleSide,
            uniforms: {
              uSclera: { value: null },
              uPupil: { value: null },
              uOffset: { value: new THREE.Vector2(0, 0) },
              uTint: { value: new THREE.Color(0xffffff) },
              uReady: { value: 0.0 },
              uYaw: { value: 0.0 },
              uPitch: { value: 0.0 },
              uBreath: { value: 0.0 },
              uHairSway: { value: new THREE.Vector2(0, 0) },
              uFaceCenter: { value: faceCenter.clone() },
              uNeckY: { value: neckY },
              uHairRootY: { value: hairRootY },
              uSize: { value: new THREE.Vector2(w, h) },
              uLayerType: { value: 1.0 },
            },
            vertexShader: LIVE2D_VERTEX_SHADER,
            fragmentShader: `
              uniform sampler2D uSclera;
              uniform sampler2D uPupil;
              uniform vec2 uOffset;
              uniform vec3 uTint;
              uniform float uReady;
              varying vec2 vUv;
              void main() {
                if (uReady < 0.5) discard;
                vec4 sc = texture2D(uSclera, vUv);
                if (sc.a < 0.05) discard;
                vec4 pu = texture2D(uPupil, vUv - uOffset);
                vec3 rgb = mix(sc.rgb, pu.rgb, pu.a) * uTint;
                gl_FragColor = vec4(rgb, sc.a);
                #include <tonemapping_fragment>
                #include <colorspace_fragment>
              }
            `,
          });
          this._v2ShaderMats.push(this.eyeMat);
          let loadedCount = 0;
          const markEyeReady = () => {
            loadedCount += 1;
            if (loadedCount >= 2) this.eyeMat.uniforms.uReady.value = 1.0;
          };
          this._loadTex(baseDir + layers.eyes_sclera, (tex) => {
            this.eyeMat.uniforms.uSclera.value = tex;
            markEyeReady();
          });
          this._loadTex(baseDir + layers.eyes_pupil, (tex) => {
            this.eyeMat.uniforms.uPupil.value = tex;
            markEyeReady();
          });
          this.eyeMesh = new THREE.Mesh(eyeGeo, this.eyeMat);
          this.eyeMesh.renderOrder = 13;
          this.headPivot.add(this.eyeMesh);
        }
      }

      this._ready = true;
      this._syncHeadTexture();
    } catch (err) {
      console.error("[VTuberAvatar] Failed to load manifest:", this.manifestUrl, err);
    }
  }

  _resolveHeadTextureKey() {
    if (this.folded) return this._headTextures.has("blink") ? "blink" : "neutral";
    if (this.expression === "sweat") return this._headTextures.has("sweat") ? "sweat" : "neutral";
    if (this.expression === "confident" || this.expression === "all_in" || this.expression === "winner") {
      return this._headTextures.has("confident") ? "confident" : "neutral";
    }
    if (this._isBlinking && this._headTextures.has("blink")) return "blink";
    if (this._isTalking && this._headTextures.has("talk")) return "talk";
    return "neutral";
  }

  _syncHeadTexture() {
    if (!this.headMat) return;
    const key = this._resolveHeadTextureKey();
    const tex = this._headTextures.get(key) || this._headTextures.get("neutral");
    if (tex) {
      if (this.isV2) {
        if (this.headMat.uniforms.uMap.value !== tex) {
          this.headMat.uniforms.uMap.value = tex;
          this.headMat.uniforms.uReady.value = 1.0;
        }
      } else if (this.headMat.map !== tex) {
        this.headMat.map = tex;
        this.headMat.needsUpdate = true;
      }
    }
    if (this.eyeMesh) {
      this.eyeMesh.visible = !this.folded && (key === "neutral" || key === "talk");
    }
  }

  setExpression(expr) {
    super.setExpression(expr);
    this._syncHeadTexture();
  }

  setFolded(folded) {
    super.setFolded(folded);
    this._syncHeadTexture();
  }

  update(dt, elapsed, camera) {
    this._leanCurrent += (this._leanTarget - this._leanCurrent) * Math.min(1, dt * 6);
    this.rig.position.z = this._leanCurrent;

    // Cylindrical Y-axis billboarding toward camera so 2D VTuber always faces the viewer naturally
    if (camera) {
      const worldPos = new THREE.Vector3();
      this.billboardGroup.getWorldPosition(worldPos);
      const dx = camera.position.x - worldPos.x;
      const dz = camera.position.z - worldPos.z;
      const worldYaw = Math.atan2(dx, dz);
      const parentQuat = new THREE.Quaternion();
      this.rig.getWorldQuaternion(parentQuat);
      const parentEuler = new THREE.Euler().setFromQuaternion(parentQuat, "YXZ");
      this.billboardGroup.rotation.y = worldYaw - parentEuler.y;
    }

    // Natural eye-blink cycle (paused during strong expressions like sweat/confident)
    this._blinkTimer -= dt;
    if (this._blinkTimer <= 0) {
      this._isBlinking = !this._isBlinking;
      this._blinkTimer = this._isBlinking ? 0.11 : 2.6 + Math.random() * 2.8;
      this._syncHeadTexture();
    }

    // Subtle mouth-talk micro animation when active
    if (this.active && !this.folded && this.expression === "thinking") {
      this._talkTimer -= dt;
      if (this._talkTimer <= 0) {
        this._isTalking = !this._isTalking;
        this._talkTimer = 0.14 + Math.random() * 0.16;
        this._syncHeadTexture();
      }
    } else if (this._isTalking) {
      this._isTalking = false;
      this._syncHeadTexture();
    }

    // 1) Natural grounded human breathing (vertex-weighted chest lift in v2; ZERO rubber stretching)
    const breathPhase = (Math.sin(elapsed * 1.35 + this._bobPhase) + 1.0) * 0.5;
    const breathValue = this.folded ? 0 : Math.pow(breathPhase, 1.4);
    this.bodyPivot.scale.set(1, 1, 1);
    this.bodyPivot.rotation.z = 0;
    this.bodyPivot.position.y = this.isV2 ? 0 : breathValue * 0.008;

    // 2) Live2D Eyes-Lead-Head Tracking & Calm Human Posture
    const clampedDt = Math.min(dt, 0.05);
    let targetYaw = 0;
    let targetPitch = 0;
    let targetTiltZ = 0;

    if (this._manualRig) {
      targetYaw = this._manualOverride.yaw;
      targetPitch = this._manualOverride.pitch;
      targetTiltZ = this._manualOverride.roll;
      this._gazeTarget.set(this._manualOverride.gazeX, this._manualOverride.gazeY);
    } else {
      // Autonomous gaze saccades first -> head yaw/pitch follows naturally ~150ms later
      this._gazeTimer -= dt;
      if (this._gazeTimer <= 0) {
        this._gazeTimer = 2.0 + Math.random() * 2.8;
        const rx = this._eyeBounds.maxOffsetX;
        const ry = this._eyeBounds.maxOffsetY;
        const gx = (Math.random() - 0.5) * rx * (this.active ? 1.5 : 1.1);
        const gy = (Math.random() - 0.5) * ry * 0.9 - (this.active ? ry * 0.15 : 0);
        this._gazeTarget.set(gx, gy);
        this._idleTiltTarget = -gx / Math.max(rx, 0.001) * 0.022;
      }

      const normGX = this._gazeTarget.x / Math.max(this._eyeBounds.maxOffsetX, 0.001);
      const normGY = this._gazeTarget.y / Math.max(this._eyeBounds.maxOffsetY, 0.001);
      targetYaw = THREE.MathUtils.clamp(normGX * 0.34, -0.55, 0.55);
      targetPitch = THREE.MathUtils.clamp(normGY * 0.28, -0.45, 0.45);
      targetTiltZ = this._idleTiltTarget;

      if (this.expression === "confident" || this.expression === "all_in") {
        targetPitch += 0.12;
        targetTiltZ = 0.024;
      } else if (this.expression === "sweat") {
        targetPitch -= 0.10;
        targetTiltZ = -0.020;
      } else if (this.expression === "winner") {
        targetPitch += 0.14;
        targetTiltZ = 0.018;
      } else if (this.folded) {
        targetPitch = -0.22;
        targetTiltZ = -0.028;
      }
    }

    // Smoothly track gaze (fast eye saccade) and head (slower physical inertia)
    const gazeLerp = Math.min(1, dt * 14.0);
    this._gazeCurrent.lerp(this._gazeTarget, gazeLerp);

    this._yawPrev = this._yawCurrent;
    this._yawCurrent += (targetYaw - this._yawCurrent) * Math.min(1, dt * 4.2);
    this._pitchCurrent += (targetPitch - this._pitchCurrent) * Math.min(1, dt * 4.2);
    const yawVel = (this._yawCurrent - this._yawPrev) / Math.max(clampedDt, 0.001);

    this._headTiltPrev = this._headTiltCurrent;
    this._headTiltCurrent += (targetTiltZ - this._headTiltCurrent) * Math.min(1, dt * 4.0);
    const headAngularVel = (this._headTiltCurrent - this._headTiltPrev) / Math.max(clampedDt, 0.001);

    this.headPivot.rotation.z = this._headTiltCurrent;
    this.headPivot.rotation.x = 0; // Never hinge a 2D plane backward/forward in 3D
    this.headPivot.position.y = this._neckLocalY + breathValue * 0.009;
    this.headPivot.position.z = 0.015;
    this.headPivot.scale.set(1, 1, 1);

    // 3) v2.0 Live2D 24x24 Pseudo-3D Mesh + Crown-Locked Quadratic Hair Physics
    if (this.isV2) {
      // Hair tip spring-damper reacts to both head Roll (tilt) and head Yaw (turn) velocity!
      const swayTargetX = -this._headTiltCurrent * 3.8 - this._yawCurrent * 0.25;
      const swayAccelX = (swayTargetX - this._hairSwayX) * 30.0 - this._hairVelX * 6.8 - headAngularVel * 1.4 - yawVel * 0.35;
      this._hairVelX += swayAccelX * clampedDt;
      this._hairSwayX = THREE.MathUtils.clamp(this._hairSwayX + this._hairVelX * clampedDt, -1.2, 1.2);

      const swayTargetY = -Math.abs(this._hairSwayX) * 0.18 - this._pitchCurrent * 0.15;
      const swayAccelY = (swayTargetY - this._hairSwayY) * 34.0 - this._hairVelY * 7.5;
      this._hairVelY += swayAccelY * clampedDt;
      this._hairSwayY = THREE.MathUtils.clamp(this._hairSwayY + this._hairVelY * clampedDt, -0.5, 0.5);

      this._backHairAngle = this._hairSwayX;
      this._frontHairAngle = this._hairSwayX * 0.6;
      this.backHairPivot.rotation.z = 0;
      this.frontHairPivot.rotation.z = 0;

      for (const mat of this._v2ShaderMats) {
        mat.uniforms.uYaw.value = this._yawCurrent;
        mat.uniforms.uPitch.value = this._pitchCurrent;
        mat.uniforms.uBreath.value = breathValue;
        mat.uniforms.uHairSway.value.set(this._hairSwayX, this._hairSwayY);
      }
      if (this.eyeMat) {
        this.eyeMat.uniforms.uOffset.value.copy(this._gazeCurrent);
      }
    }

    // Subtle seat ring state indicator (zero neon bloom)
    const targetHex = EXPRESSION_GLOW[this.expression] ?? 0x2b303b;
    this.floorRingMat.color.lerp(new THREE.Color(targetHex), Math.min(1, dt * 7));
    this.floorRingMat.emissive.copy(this.floorRingMat.color);
    this.floorRingMat.emissiveIntensity = this.folded ? 0.05 : (this.expression === "all_in" ? 0.65 : this.active ? 0.38 : 0.15);

    const tint = new THREE.Color(this.folded ? 0x52525b : 0xffffff);
    const tintLerp = Math.min(1, dt * 8);
    if (this.isV2) {
      for (const mat of this._v2ShaderMats) {
        mat.uniforms.uTint.value.lerp(tint, tintLerp);
      }
    } else {
      if (this.bodyMat) this.bodyMat.color.lerp(tint, tintLerp);
      if (this.headMat) this.headMat.color.lerp(tint, tintLerp);
    }
  }
}

/**
 * Factory: creates VTuberAvatar when vtuberManifestUrl is provided, else AnonymousUnitAvatar.
 */
export function createSeatAvatar(playerSpec) {
  if (playerSpec.avatarType !== "anonymous" && playerSpec.vtuberManifestUrl) {
    return new VTuberAvatar(playerSpec);
  }
  return new AnonymousUnitAvatar(playerSpec);
}

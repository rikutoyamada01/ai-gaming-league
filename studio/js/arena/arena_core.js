import * as THREE from "three";

/**
 * AGL ArenaCore — Game-agnostic Esports Broadcast 3D Studio.
 *
 * Responsibilities:
 * - Dark, high-contrast esports broadcast lighting & stadium floor
 * - Deterministic camera rig with smooth lerp + instant snapCamera() for video capture
 * - Mood presets ("standard", "tension", "all_in", "showdown", "winner")
 * - Pluggable TablePlugin slot (e.g. PokerTablePlugin, future board games)
 * - Pluggable SeatAvatar slot manager (AnonymousUnitAvatar, Live2DLiteAvatar, future VRM)
 */
export class ArenaCore {
  constructor(canvas) {
    this.canvas = canvas;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x14161d);
    this.scene.fog = new THREE.FogExp2(0x14161d, 0.032);

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: "high-performance",
      preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    this.camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 120);
    this.camera.position.set(0, 5.8, 8.8);
    this.camTarget = new THREE.Vector3(0, 0.55, 0);
    this.desiredCamPos = this.camera.position.clone();
    this.desiredCamTarget = this.camTarget.clone();
    this.shakeIntensity = 0;

    // Smoothly interpolated broadcast studio mood targets (Calm Dark Charcoal + Restrained Accent)
    this.targetBg = new THREE.Color(0x14161d);
    this.targetHemi = 0.62;
    this.targetOverhead = 3.4;
    this.targetOverheadColor = new THREE.Color(0xf5f6f8);
    this.targetRim = 0.95;
    this.targetRimColor = new THREE.Color(0xe2e8f0);
    this.targetSpot = 0.0;
    this.targetSpotColor = new THREE.Color(0xd92d3e);

    this._elapsed = 0;
    this.tablePlugin = null;
    this.avatars = new Map();

    this.tableRoot = new THREE.Group();
    this.avatarRoot = new THREE.Group();
    this.scene.add(this.tableRoot);
    this.scene.add(this.avatarRoot);

    this._buildEnvironment();
    this._buildLights();
  }

  _buildEnvironment() {
    // Matte architectural dark charcoal studio floor (zero neon rings)
    const floorCanvas = document.createElement("canvas");
    floorCanvas.width = 512;
    floorCanvas.height = 512;
    const ctx = floorCanvas.getContext("2d");
    const grad = ctx.createRadialGradient(256, 256, 24, 256, 256, 256);
    grad.addColorStop(0, "#232833");
    grad.addColorStop(0.55, "#191d26");
    grad.addColorStop(1, "#14161d");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 512);

    // Ultra-subtle architectural floor hairline
    ctx.strokeStyle = "rgba(245, 246, 248, 0.045)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(256, 256, 150, 0, Math.PI * 2);
    ctx.stroke();

    const floorTex = new THREE.CanvasTexture(floorCanvas);
    floorTex.colorSpace = THREE.SRGBColorSpace;

    const floorMat = new THREE.MeshStandardMaterial({
      map: floorTex,
      roughness: 0.82,
      metalness: 0.08,
    });
    const floor = new THREE.Mesh(new THREE.CylinderGeometry(24, 24, 0.2, 64), floorMat);
    floor.position.y = -1.05;
    floor.receiveShadow = true;
    this.scene.add(floor);

    // Subtle matte architectural plinth ring beneath the table (non-emissive)
    const plinthMat = new THREE.MeshStandardMaterial({
      color: 0x1e222b,
      roughness: 0.78,
      metalness: 0.12,
    });
    const plinth = new THREE.Mesh(new THREE.CylinderGeometry(5.55, 5.75, 0.09, 72), plinthMat);
    plinth.position.y = -0.92;
    plinth.receiveShadow = true;
    this.scene.add(plinth);

    // Understated matte architectural background columns (no glowing neon strips)
    const pillarMat = new THREE.MeshStandardMaterial({
      color: 0x1b1f28,
      roughness: 0.85,
      metalness: 0.08,
    });
    const pillarCount = 12;
    for (let i = 0; i < pillarCount; i++) {
      const angle = (i / pillarCount) * Math.PI * 2 + Math.PI / pillarCount;
      const dist = 14.2;
      const px = Math.cos(angle) * dist;
      const pz = Math.sin(angle) * dist;

      const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.85, 11, 0.45), pillarMat);
      pillar.position.set(px, 4.4, pz);
      pillar.lookAt(0, 4.4, 0);
      this.scene.add(pillar);
    }

    // Overhead matte studio lighting rig
    const trussMat = new THREE.MeshStandardMaterial({
      color: 0x1c2029,
      roughness: 0.65,
      metalness: 0.35,
    });
    const truss = new THREE.Mesh(new THREE.TorusGeometry(5.2, 0.075, 10, 64), trussMat);
    truss.rotation.x = Math.PI / 2;
    truss.position.y = 7.4;
    this.scene.add(truss);
  }

  _buildLights() {
    // Balanced neutral studio ambient hemisphere
    this.hemi = new THREE.HemisphereLight(0xf5f6f8, 0x14161d, 0.62);
    this.scene.add(this.hemi);

    // Primary overhead table spotlight (M-League / WSOP style crisp pool of light)
    this.overheadLight = new THREE.SpotLight(0xf5f6f8, 3.4, 26, Math.PI / 3.4, 0.55, 1.1);
    this.overheadLight.position.set(0, 9.2, 0.8);
    this.overheadLight.target.position.set(0, 0, 0);
    this.overheadLight.castShadow = true;
    this.overheadLight.shadow.mapSize.set(2048, 2048);
    this.overheadLight.shadow.bias = -0.0004;
    this.overheadLight.shadow.camera.near = 3;
    this.overheadLight.shadow.camera.far = 22;
    this.scene.add(this.overheadLight, this.overheadLight.target);

    // Soft warm-neutral front key fill for crisp card & avatar readability
    this.frontKey = new THREE.DirectionalLight(0xfffdf8, 0.92);
    this.frontKey.position.set(3.5, 7.5, 7.5);
    this.scene.add(this.frontKey);

    // Neutral studio rim backlight (replaces cyan neon rim)
    this.rimLight = new THREE.DirectionalLight(0xe2e8f0, 0.95);
    this.rimLight.position.set(0, 5.5, -9.5);
    this.scene.add(this.rimLight);

    // Subtle warm side kicker
    this.sideKicker = new THREE.DirectionalLight(0xf3efe6, 0.36);
    this.sideKicker.position.set(-7.5, 4.5, 2.0);
    this.scene.add(this.sideKicker);

    // Dynamic dramatic spotlight for active player / ALL-IN / SHOWDOWN
    this.dramaticSpot = new THREE.SpotLight(0xd92d3e, 0.0, 22, Math.PI / 6.2, 0.5, 1.0);
    this.dramaticSpot.position.set(0, 8.2, 0);
    this.dramaticSpot.target.position.set(0, 0.6, 0);
    this.scene.add(this.dramaticSpot, this.dramaticSpot.target);
  }

  setTablePlugin(plugin) {
    if (this.tablePlugin) {
      if (this.tablePlugin.group) this.tableRoot.remove(this.tablePlugin.group);
      if (typeof this.tablePlugin.dispose === "function") this.tablePlugin.dispose();
    }
    this.tablePlugin = plugin;
    if (plugin && plugin.group) {
      this.tableRoot.add(plugin.group);
    }
  }

  clearAvatars() {
    for (const avatar of this.avatars.values()) {
      if (avatar.group) this.avatarRoot.remove(avatar.group);
      if (typeof avatar.dispose === "function") avatar.dispose();
    }
    this.avatars.clear();
  }

  registerAvatar(agentId, avatar) {
    if (this.avatars.has(agentId)) {
      const old = this.avatars.get(agentId);
      if (old.group) this.avatarRoot.remove(old.group);
      if (typeof old.dispose === "function") old.dispose();
    }
    this.avatars.set(agentId, avatar);
    if (avatar && avatar.group) {
      this.avatarRoot.add(avatar.group);
    }
  }

  getAvatar(agentId) {
    return this.avatars.get(agentId) || null;
  }

  setMood(mode, focusPos = null) {
    if (mode === "standard") {
      this.targetBg.setHex(0x14161d);
      this.targetHemi = 0.62;
      this.targetOverhead = 3.4;
      this.targetOverheadColor.setHex(0xf5f6f8);
      this.targetRim = 0.95;
      this.targetRimColor.setHex(0xe2e8f0);
      this.targetSpot = 0.0;
    } else if (mode === "tension") {
      this.targetBg.setHex(0x12141b);
      this.targetHemi = 0.48;
      this.targetOverhead = 2.9;
      this.targetOverheadColor.setHex(0xf5f6f8);
      this.targetRim = 1.1;
      this.targetRimColor.setHex(0xcbd5e1);
      this.targetSpot = 2.6;
      this.targetSpotColor.setHex(0x1d5bff);
    } else if (mode === "all_in") {
      this.targetBg.setHex(0x181216);
      this.targetHemi = 0.40;
      this.targetOverhead = 2.5;
      this.targetOverheadColor.setHex(0xfef2f2);
      this.targetRim = 1.3;
      this.targetRimColor.setHex(0xd92d3e);
      this.targetSpot = 4.8;
      this.targetSpotColor.setHex(0xd92d3e);
    } else if (mode === "showdown") {
      this.targetBg.setHex(0x14161d);
      this.targetHemi = 0.52;
      this.targetOverhead = 3.3;
      this.targetOverheadColor.setHex(0xfffbeb);
      this.targetRim = 1.15;
      this.targetRimColor.setHex(0xf5f6f8);
      this.targetSpot = 4.2;
      this.targetSpotColor.setHex(0xf5f6f8);
    } else if (mode === "winner") {
      this.targetBg.setHex(0x14161d);
      this.targetHemi = 0.64;
      this.targetOverhead = 3.6;
      this.targetOverheadColor.setHex(0xffffff);
      this.targetRim = 1.2;
      this.targetRimColor.setHex(0xf5f6f8);
      this.targetSpot = 4.5;
      this.targetSpotColor.setHex(0xfffbeb);
    }

    if (focusPos) {
      this.dramaticSpot.position.set(focusPos.x * 0.45, 7.8, focusPos.z * 0.45);
      this.dramaticSpot.target.position.set(focusPos.x, 0.7, focusPos.z);
    } else {
      this.dramaticSpot.position.set(0, 8.2, 0);
      this.dramaticSpot.target.position.set(0, 0.15, 0);
    }

    if (this.tablePlugin && typeof this.tablePlugin.setMood === "function") {
      this.tablePlugin.setMood(mode);
    }
  }

  /**
   * High-level camera presets designed for both 16:9 broadcast and 9:16 Shorts.
   */
  applyCameraPreset(preset, { actorPos = null, targetPos = null, portrait = false } = {}) {
    if (preset === "wide") {
      if (portrait) {
        this.setCamera(new THREE.Vector3(0, 7.6, 8.9), new THREE.Vector3(0, 0.25, 0.2));
      } else {
        this.setCamera(new THREE.Vector3(0, 5.4, 8.4), new THREE.Vector3(0, 0.45, 0));
      }
      return;
    }

    if (preset === "board") {
      // Crisp top-angled view of community cards + central pot
      if (portrait) {
        this.setCamera(new THREE.Vector3(0, 5.2, 3.6), new THREE.Vector3(0, 0.08, 0.0));
      } else {
        this.setCamera(new THREE.Vector3(0, 4.3, 3.8), new THREE.Vector3(0, 0.1, 0.0));
      }
      return;
    }

    if (preset === "focus" && actorPos) {
      // Frame the acting VTuber with full headroom + shoulders + table edge cleanly visible
      const dir = actorPos.clone().setY(0).normalize();
      const dist = portrait ? 5.8 : 5.2;
      const camPos = actorPos
        .clone()
        .addScaledVector(dir, -dist)
        .add(new THREE.Vector3(0, portrait ? 2.55 : 2.15, 0));
      const lookTarget = actorPos.clone().multiplyScalar(0.84).setY(1.32);
      this.setCamera(camPos, lookTarget);
      return;
    }

    if (preset === "duel" && actorPos && targetPos) {
      // Over-the-shoulder / split-angle framing two showdown opponents + board between them
      const mid = actorPos.clone().add(targetPos).multiplyScalar(0.5);
      const axis = targetPos.clone().sub(actorPos).setY(0);
      if (axis.lengthSq() < 0.01) axis.set(1, 0, 0);
      const perp = new THREE.Vector3(-axis.z, 0, axis.x).normalize();
      if (perp.z < 0) perp.negate();
      const dist = portrait ? 7.4 : 6.2;
      const camPos = mid.clone().addScaledVector(perp, dist).setY(portrait ? 4.4 : 3.4);
      const lookTarget = mid.clone().multiplyScalar(0.45).setY(0.55);
      this.setCamera(camPos, lookTarget);
      return;
    }

    // Fallback to wide
    this.applyCameraPreset("wide", { portrait });
  }

  setCamera(pos, target) {
    this.desiredCamPos.copy(pos);
    this.desiredCamTarget.copy(target);
  }

  triggerShake(amount = 0.14) {
    this.shakeIntensity = Math.max(this.shakeIntensity, amount);
  }

  snapCamera(snapMood = true) {
    this.camera.position.copy(this.desiredCamPos);
    this.camTarget.copy(this.desiredCamTarget);
    this.camera.lookAt(this.camTarget);
    if (snapMood) {
      this.scene.background.copy(this.targetBg);
      this.scene.fog.color.copy(this.targetBg);
      this.hemi.intensity = this.targetHemi;
      this.overheadLight.intensity = this.targetOverhead;
      this.overheadLight.color.copy(this.targetOverheadColor);
      this.rimLight.intensity = this.targetRim;
      this.rimLight.color.copy(this.targetRimColor);
      this.dramaticSpot.intensity = this.targetSpot;
      this.dramaticSpot.color.copy(this.targetSpotColor);
    }
  }

  resize(width, height) {
    const aspect = width / Math.max(height, 1);
    this.camera.aspect = aspect;
    this.camera.fov = aspect < 1 ? 45 : 38;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  update(dt) {
    this._elapsed += dt;
    const k = Math.min(1, dt * 5.0);

    this.camera.position.lerp(this.desiredCamPos, k);
    this.camTarget.lerp(this.desiredCamTarget, k);

    if (this.shakeIntensity > 0.002) {
      this.camera.position.x += (Math.random() - 0.5) * this.shakeIntensity;
      this.camera.position.y += (Math.random() - 0.5) * this.shakeIntensity;
      this.shakeIntensity *= Math.pow(0.05, dt);
    } else {
      this.shakeIntensity = 0;
    }
    this.camera.lookAt(this.camTarget);

    // Smooth lighting transitions
    this.scene.background.lerp(this.targetBg, k);
    this.scene.fog.color.copy(this.scene.background);
    this.hemi.intensity += (this.targetHemi - this.hemi.intensity) * k;
    this.overheadLight.intensity += (this.targetOverhead - this.overheadLight.intensity) * k;
    this.overheadLight.color.lerp(this.targetOverheadColor, k);
    this.rimLight.intensity += (this.targetRim - this.rimLight.intensity) * k;
    this.rimLight.color.lerp(this.targetRimColor, k);
    this.dramaticSpot.intensity += (this.targetSpot - this.dramaticSpot.intensity) * k;
    this.dramaticSpot.color.lerp(this.targetSpotColor, k);

    if (this.tablePlugin && typeof this.tablePlugin.update === "function") {
      this.tablePlugin.update(dt, this._elapsed);
    }

    for (const avatar of this.avatars.values()) {
      if (typeof avatar.update === "function") {
        avatar.update(dt, this._elapsed, this.camera);
      }
    }

    this.renderer.render(this.scene, this.camera);
  }
}

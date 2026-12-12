import * as THREE from "three";

function createWoodTexture() {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#c89b6e";
  ctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 90; i++) {
    ctx.strokeStyle = i % 2 === 0 ? "rgba(138, 90, 43, 0.14)" : "rgba(255, 238, 214, 0.14)";
    ctx.lineWidth = 2 + (i % 5);
    ctx.beginPath();
    const y = (i / 90) * 512;
    ctx.moveTo(0, y);
    ctx.bezierCurveTo(170, y + Math.sin(i) * 10, 340, y - Math.cos(i) * 10, 512, y);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

function createFeltMatTexture() {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(256, 256, 30, 256, 256, 256);
  grad.addColorStop(0, "#1f7865");
  grad.addColorStop(1, "#13473c");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);

  // Subtle Clubhouse Games tabletop rings & emblem
  ctx.strokeStyle = "rgba(255, 255, 255, 0.16)";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(256, 256, 215, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "rgba(253, 224, 71, 0.30)";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(256, 256, 98, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = "rgba(255, 255, 255, 0.22)";
  ctx.font = "900 44px 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("AGL", 256, 256);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Clean, bright "Clubhouse Games x Astro Bot x Esports Studio" 3D environment.
 * Supports 6 to 8 players dynamically with rim lighting, portrait/landscape FOV adaptation,
 * physical vote chips, suspect pointer arcs, and instant deterministic camera snapping.
 */
export class TabletopStudioScene {
  constructor(canvas) {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xeef2f7);
    this.scene.fog = new THREE.Fog(0xeef2f7, 16, 36);

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.1;

    this.camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 100);
    this.camera.position.set(0, 5.6, 8.6);
    this.camTarget = new THREE.Vector3(0, 0.85, 0);
    this.desiredCamPos = this.camera.position.clone();
    this.desiredCamTarget = this.camTarget.clone();
    this.shakeIntensity = 0;

    // Smoothly interpolated lighting targets
    this.targetBg = new THREE.Color(0xeef2f7);
    this.targetFloorColor = new THREE.Color(0xe2e8f0);
    this.targetHemi = 1.32;
    this.targetKey = 1.85;
    this.targetKeyColor = new THREE.Color(0xfffbeb);
    this.targetRim = 0.85;
    this.targetSpot = 0.0;

    this._buildLights();
    this._buildTabletop();

    // Dynamic physical props (vote tokens & suspect pointer)
    this.tokenGroup = new THREE.Group();
    this.scene.add(this.tokenGroup);
    this.activeTokens = [];

    this.pointerGroup = new THREE.Group();
    this.scene.add(this.pointerGroup);
    this._arcPulseMat = null;
    this._elapsed = 0;
  }

  static getSeatRadius(playerCount) {
    if (playerCount >= 8) return 3.45;
    if (playerCount === 7) return 3.30;
    return 3.15;
  }

  _buildLights() {
    this.hemi = new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 1.32);
    this.scene.add(this.hemi);

    this.keyLight = new THREE.DirectionalLight(0xfffbeb, 1.85);
    this.keyLight.position.set(5.5, 11.5, 6.5);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(2048, 2048);
    this.keyLight.shadow.camera.near = 2;
    this.keyLight.shadow.camera.far = 28;
    const d = 7.2;
    this.keyLight.shadow.camera.left = -d;
    this.keyLight.shadow.camera.right = d;
    this.keyLight.shadow.camera.top = d;
    this.keyLight.shadow.camera.bottom = -d;
    this.keyLight.shadow.bias = -0.0005;
    this.scene.add(this.keyLight);

    // Cool studio fill light
    this.fillLight = new THREE.DirectionalLight(0xbae6fd, 0.65);
    this.fillLight.position.set(-6.5, 5.5, -4.5);
    this.scene.add(this.fillLight);

    // Crisp rim backlight to give stylized vinyl toys a broadcast pop!
    this.rimLight = new THREE.DirectionalLight(0xe0f2fe, 0.85);
    this.rimLight.position.set(0.0, 6.0, -9.5);
    this.scene.add(this.rimLight);

    this.spotLight = new THREE.SpotLight(0xffffff, 0.0, 24, Math.PI / 5.2, 0.48, 1.0);
    this.spotLight.position.set(0, 8.5, 0);
    this.spotLight.target.position.set(0, 0.8, 0);
    this.scene.add(this.spotLight, this.spotLight.target);
  }

  _buildTabletop() {
    // Studio floor (color adapts cleanly between bright daytime and dark spotlight/night!)
    this.floorMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.85, metalness: 0.0 });
    const floor = new THREE.Mesh(
      new THREE.CylinderGeometry(22, 22, 0.2, 64),
      this.floorMat
    );
    floor.position.y = -1.0;
    floor.receiveShadow = true;
    this.scene.add(floor);

    const woodTex = createWoodTexture();
    const woodMat = new THREE.MeshPhysicalMaterial({
      map: woodTex,
      roughness: 0.4,
      metalness: 0.04,
      clearcoat: 0.38,
      clearcoatRoughness: 0.24,
    });
    const brassMat = new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.26, metalness: 0.74 });

    // Thick tactile round oak tabletop sized comfortably for 6 to 8 stylized 3D players
    const outerTable = new THREE.Mesh(new THREE.CylinderGeometry(4.42, 4.26, 0.36, 72), woodMat);
    outerTable.position.y = -0.18;
    outerTable.receiveShadow = true;
    outerTable.castShadow = true;
    this.scene.add(outerTable);

    // Table pedestal
    const pedestal = new THREE.Mesh(
      new THREE.CylinderGeometry(1.15, 1.7, 0.8, 32),
      new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.48, metalness: 0.22 })
    );
    pedestal.position.y = -0.65;
    this.scene.add(pedestal);

    // Replaceable central game felt mat
    const feltMat = new THREE.MeshStandardMaterial({
      map: createFeltMatTexture(),
      roughness: 0.9,
      metalness: 0.0,
    });
    this.feltDisc = new THREE.Mesh(new THREE.CylinderGeometry(2.48, 2.48, 0.04, 64), feltMat);
    this.feltDisc.position.y = 0.01;
    this.feltDisc.receiveShadow = true;
    this.scene.add(this.feltDisc);

    // Brass trim inlay around the felt mat
    const brassTrim = new THREE.Mesh(new THREE.TorusGeometry(2.50, 0.034, 12, 72), brassMat);
    brassTrim.rotation.x = Math.PI / 2;
    brassTrim.position.y = 0.025;
    this.scene.add(brassTrim);

    // Outer raised wooden bumper rim
    const outerTrim = new THREE.Mesh(new THREE.TorusGeometry(4.38, 0.095, 14, 72), woodMat);
    outerTrim.rotation.x = Math.PI / 2;
    outerTrim.position.y = 0.02;
    outerTrim.receiveShadow = true;
    this.scene.add(outerTrim);
  }

  setMood(mode, focusPos = null) {
    if (mode === "day") {
      this.targetBg.setHex(0xeef2f7);
      this.targetFloorColor.setHex(0xe2e8f0);
      this.targetHemi = 1.32;
      this.targetKey = 1.85;
      this.targetKeyColor.setHex(0xfffbeb);
      this.targetRim = 0.85;
      this.targetSpot = 0.0;
    } else if (mode === "night_wolf") {
      this.targetBg.setHex(0x1a0b12);
      this.targetFloorColor.setHex(0x14080e);
      this.targetHemi = 0.36;
      this.targetKey = 0.50;
      this.targetKeyColor.setHex(0xfca5a5);
      this.targetRim = 0.72;
      this.targetSpot = 4.6;
      this.spotLight.color.setHex(0xf43f5e);
    } else if (mode === "night_seer") {
      this.targetBg.setHex(0x0b162c);
      this.targetFloorColor.setHex(0x091224);
      this.targetHemi = 0.40;
      this.targetKey = 0.55;
      this.targetKeyColor.setHex(0x7dd3fc);
      this.targetRim = 0.78;
      this.targetSpot = 4.6;
      this.spotLight.color.setHex(0x38bdf8);
    } else if (mode === "gold_shield") {
      this.targetBg.setHex(0x131626);
      this.targetFloorColor.setHex(0x0f1220);
      this.targetHemi = 0.48;
      this.targetKey = 0.68;
      this.targetKeyColor.setHex(0xfde68a);
      this.targetRim = 0.95;
      this.targetSpot = 6.2;
      this.spotLight.color.setHex(0xfbbf24);
    } else if (mode === "spotlight") {
      this.targetBg.setHex(0x141926);
      this.targetFloorColor.setHex(0x101521);
      this.targetHemi = 0.42;
      this.targetKey = 0.58;
      this.targetKeyColor.setHex(0xf8fafc);
      this.targetRim = 0.85;
      this.targetSpot = 5.8;
      this.spotLight.color.setHex(0xfffbeb);
    }

    if (focusPos) {
      this.spotLight.position.set(focusPos.x * 0.42, 8.2, focusPos.z * 0.42);
      this.spotLight.target.position.set(focusPos.x, 0.75, focusPos.z);
    } else {
      this.spotLight.position.set(0, 8.2, 0);
      this.spotLight.target.position.set(0, 0.5, 0);
    }
  }

  triggerShake(amount = 0.14) {
    this.shakeIntensity = Math.max(this.shakeIntensity, amount);
  }

  setCamera(pos, target) {
    this.desiredCamPos.copy(pos);
    this.desiredCamTarget.copy(target);
  }

  /**
   * Immediately snap camera (and optionally lighting mood) so frame 0 of captured clips
   * is razor-sharp with zero mid-pan blur or transition lag.
   */
  snapCamera(snapMood = true) {
    this.camera.position.copy(this.desiredCamPos);
    this.camTarget.copy(this.desiredCamTarget);
    this.camera.lookAt(this.camTarget);
    if (snapMood) {
      this.scene.background.copy(this.targetBg);
      this.scene.fog.color.copy(this.targetBg);
      this.floorMat.color.copy(this.targetFloorColor);
      this.hemi.intensity = this.targetHemi;
      this.keyLight.intensity = this.targetKey;
      this.keyLight.color.copy(this.targetKeyColor);
      this.rimLight.intensity = this.targetRim;
      this.spotLight.intensity = this.targetSpot;
    }
  }

  // Drop physical colored wooden voting chips in front of targeted players!
  setVoteTokens(voteSpecs, instant = false) {
    while (this.tokenGroup.children.length) {
      const child = this.tokenGroup.children[0];
      this.tokenGroup.remove(child);
      if (child.geometry) child.geometry.dispose();
      if (child.material) child.material.dispose();
    }
    this.activeTokens = [];
    const stackCount = {};

    for (const spec of voteSpecs) {
      const tid = spec.targetId;
      const idx = stackCount[tid] || 0;
      stackCount[tid] = idx + 1;

      const mat = new THREE.MeshPhysicalMaterial({
        color: spec.voterColorHex,
        roughness: 0.24,
        clearcoat: 0.65,
      });
      const chip = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.085, 24), mat);
      chip.castShadow = true;
      chip.receiveShadow = true;

      // Place cleanly on the felt mat in front of target's seat
      const anchor = spec.targetPos.clone().multiplyScalar(0.55);
      const restY = 0.075 + idx * 0.09;
      chip.position.set(anchor.x, instant ? restY : restY + 1.8 + idx * 0.35, anchor.z);
      this.tokenGroup.add(chip);
      this.activeTokens.push({ mesh: chip, restY, vel: 0 });
    }
  }

  // Glowing crimson physical accusation arc + arrowhead pointing from speaker to suspect
  setSuspectArc(fromPos, toPos) {
    while (this.pointerGroup.children.length) {
      const child = this.pointerGroup.children[0];
      this.pointerGroup.remove(child);
      if (child.geometry) child.geometry.dispose();
      if (child.material) child.material.dispose();
    }
    this._arcPulseMat = null;
    if (!fromPos || !toPos) return;

    // Start & end neatly inside the felt mat ring (0.58) so the arc never clips over wooden nameplates!
    const start = fromPos.clone().multiplyScalar(0.58).setY(0.14);
    const end = toPos.clone().multiplyScalar(0.56).setY(0.14);
    const mid = start.clone().lerp(end, 0.5).setY(0.56);
    const curve = new THREE.QuadraticBezierCurve3(start, mid, end);

    const mat = new THREE.MeshStandardMaterial({
      color: 0xf43f5e,
      emissive: 0xf43f5e,
      emissiveIntensity: 0.65,
      roughness: 0.25,
    });
    this._arcPulseMat = mat;

    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 28, 0.036, 10, false), mat);
    this.pointerGroup.add(tube);

    // Arrowhead cone aimed along end tangent
    const tangent = curve.getTangent(0.98).normalize();
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.105, 0.26, 14), mat);
    arrow.position.copy(end);
    arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tangent);
    this.pointerGroup.add(arrow);
  }

  resize(width, height) {
    const aspect = width / Math.max(height, 1);
    this.camera.aspect = aspect;
    // Dynamic portrait/landscape FOV per SHORTS_PRODUCTION_MANUAL.md Section 4.5 & 6.1
    this.camera.fov = aspect < 1 ? 44 : 38;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  update(dt) {
    this._elapsed += dt;
    const k = Math.min(1, dt * 4.8);
    this.camera.position.lerp(this.desiredCamPos, k);
    this.camTarget.lerp(this.desiredCamTarget, k);

    // Punchy camera shake decay
    if (this.shakeIntensity > 0.002) {
      const sx = (Math.random() - 0.5) * this.shakeIntensity;
      const sy = (Math.random() - 0.5) * this.shakeIntensity;
      this.camera.position.x += sx;
      this.camera.position.y += sy;
      this.shakeIntensity *= Math.pow(0.06, dt);
    } else {
      this.shakeIntensity = 0;
    }
    this.camera.lookAt(this.camTarget);

    // Smooth day/night studio lighting transitions
    this.scene.background.lerp(this.targetBg, k);
    this.scene.fog.color.lerp(this.targetBg, k);
    this.floorMat.color.lerp(this.targetFloorColor, k);
    this.hemi.intensity += (this.targetHemi - this.hemi.intensity) * k;
    this.keyLight.intensity += (this.targetKey - this.keyLight.intensity) * k;
    this.keyLight.color.lerp(this.targetKeyColor, k);
    this.rimLight.intensity += (this.targetRim - this.rimLight.intensity) * k;
    this.spotLight.intensity += (this.targetSpot - this.spotLight.intensity) * k;

    // Subtle accusation arc glow pulse
    if (this._arcPulseMat) {
      this._arcPulseMat.emissiveIntensity = 0.55 + Math.sin(this._elapsed * 7.5) * 0.25;
    }

    // Gravity + bounce physics for dropped wooden vote tokens
    for (const tk of this.activeTokens) {
      if (tk.mesh.position.y > tk.restY || Math.abs(tk.vel) > 0.05) {
        tk.vel -= 18.0 * dt;
        tk.mesh.position.y += tk.vel * dt;
        if (tk.mesh.position.y <= tk.restY) {
          tk.mesh.position.y = tk.restY;
          tk.vel = -tk.vel * 0.32;
        }
      }
    }

    this.renderer.render(this.scene, this.camera);
  }
}

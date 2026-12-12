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
  grad.addColorStop(0, "#1f6e5c");
  grad.addColorStop(1, "#14493e");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);

  // Subtle Clubhouse Games tabletop rings & emblem
  ctx.strokeStyle = "rgba(255, 255, 255, 0.14)";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(256, 256, 215, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "rgba(253, 224, 71, 0.25)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(256, 256, 95, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = "rgba(255, 255, 255, 0.18)";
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
 * Day phase = bright tactile oak & felt studio; Night phase = dramatic indigo/crimson drop.
 */
export class TabletopStudioScene {
  constructor(canvas) {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xeef2f7);
    this.scene.fog = new THREE.Fog(0xeef2f7, 15, 34);

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;

    this.camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 100);
    this.camera.position.set(0, 5.6, 8.2);
    this.camTarget = new THREE.Vector3(0, 1.0, 0);
    this.desiredCamPos = this.camera.position.clone();
    this.desiredCamTarget = this.camTarget.clone();
    this.shakeIntensity = 0;

    // Smoothly interpolated lighting targets
    this.targetBg = new THREE.Color(0xeef2f7);
    this.targetHemi = 1.25;
    this.targetKey = 1.75;
    this.targetKeyColor = new THREE.Color(0xfffbeb);
    this.targetSpot = 0.0;

    this._buildLights();
    this._buildTabletop();

    // Dynamic physical props (vote tokens & suspect pointer)
    this.tokenGroup = new THREE.Group();
    this.scene.add(this.tokenGroup);
    this.activeTokens = [];

    this.pointerGroup = new THREE.Group();
    this.scene.add(this.pointerGroup);
  }

  _buildLights() {
    this.hemi = new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 1.25);
    this.scene.add(this.hemi);

    this.keyLight = new THREE.DirectionalLight(0xfffbeb, 1.75);
    this.keyLight.position.set(5, 11, 6);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(2048, 2048);
    this.keyLight.shadow.camera.near = 2;
    this.keyLight.shadow.camera.far = 26;
    const d = 6.5;
    this.keyLight.shadow.camera.left = -d;
    this.keyLight.shadow.camera.right = d;
    this.keyLight.shadow.camera.top = d;
    this.keyLight.shadow.camera.bottom = -d;
    this.keyLight.shadow.bias = -0.0005;
    this.scene.add(this.keyLight);

    this.fillLight = new THREE.DirectionalLight(0xbae6fd, 0.55);
    this.fillLight.position.set(-6, 5, -4);
    this.scene.add(this.fillLight);

    this.spotLight = new THREE.SpotLight(0xffffff, 0.0, 22, Math.PI / 5.5, 0.5, 1.0);
    this.spotLight.position.set(0, 8.5, 0);
    this.spotLight.target.position.set(0, 1.0, 0);
    this.scene.add(this.spotLight, this.spotLight.target);
  }

  _buildTabletop() {
    // Bright studio floor
    const floor = new THREE.Mesh(
      new THREE.CylinderGeometry(20, 20, 0.2, 64),
      new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.85, metalness: 0.0 })
    );
    floor.position.y = -1.0;
    floor.receiveShadow = true;
    this.scene.add(floor);

    const woodTex = createWoodTexture();
    const woodMat = new THREE.MeshPhysicalMaterial({
      map: woodTex,
      roughness: 0.42,
      metalness: 0.04,
      clearcoat: 0.35,
      clearcoatRoughness: 0.25,
    });
    const brassMat = new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.28, metalness: 0.72 });

    // Thick tactile round oak tabletop (y = 0 is the surface where avatars & pieces rest!)
    const outerTable = new THREE.Mesh(new THREE.CylinderGeometry(4.15, 4.0, 0.36, 64), woodMat);
    outerTable.position.y = -0.18;
    outerTable.receiveShadow = true;
    outerTable.castShadow = true;
    this.scene.add(outerTable);

    // Table pedestal
    const pedestal = new THREE.Mesh(
      new THREE.CylinderGeometry(1.1, 1.6, 0.8, 32),
      new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.5, metalness: 0.2 })
    );
    pedestal.position.y = -0.65;
    this.scene.add(pedestal);

    // Replaceable central game felt mat (Werewolf forest green; swappable for Poker/Mahjong/Auction)
    const feltMat = new THREE.MeshStandardMaterial({
      map: createFeltMatTexture(),
      roughness: 0.92,
      metalness: 0.0,
    });
    this.feltDisc = new THREE.Mesh(new THREE.CylinderGeometry(2.35, 2.35, 0.04, 64), feltMat);
    this.feltDisc.position.y = 0.01;
    this.feltDisc.receiveShadow = true;
    this.scene.add(this.feltDisc);

    // Brass trim inlay around the felt mat
    const brassTrim = new THREE.Mesh(new THREE.TorusGeometry(2.37, 0.032, 12, 64), brassMat);
    brassTrim.rotation.x = Math.PI / 2;
    brassTrim.position.y = 0.025;
    this.scene.add(brassTrim);

    // Outer raised wooden bumper rim
    const outerTrim = new THREE.Mesh(new THREE.TorusGeometry(4.12, 0.09, 14, 64), woodMat);
    outerTrim.rotation.x = Math.PI / 2;
    outerTrim.position.y = 0.02;
    outerTrim.receiveShadow = true;
    this.scene.add(outerTrim);
  }

  setMood(mode, focusPos = null) {
    if (mode === "day") {
      this.targetBg.setHex(0xeef2f7);
      this.targetHemi = 1.25;
      this.targetKey = 1.75;
      this.targetKeyColor.setHex(0xfffbeb);
      this.targetSpot = 0.0;
    } else if (mode === "night_wolf") {
      this.targetBg.setHex(0x1a0b12);
      this.targetHemi = 0.26;
      this.targetKey = 0.35;
      this.targetKeyColor.setHex(0xfca5a5);
      this.targetSpot = 4.0;
      this.spotLight.color.setHex(0xf43f5e);
    } else if (mode === "night_seer") {
      this.targetBg.setHex(0x0b162c);
      this.targetHemi = 0.32;
      this.targetKey = 0.4;
      this.targetKeyColor.setHex(0x7dd3fc);
      this.targetSpot = 4.0;
      this.spotLight.color.setHex(0x38bdf8);
    } else if (mode === "spotlight") {
      this.targetBg.setHex(0x141926);
      this.targetHemi = 0.25;
      this.targetKey = 0.35;
      this.targetKeyColor.setHex(0xf8fafc);
      this.targetSpot = 5.5;
      this.spotLight.color.setHex(0xfffbeb);
    }

    if (focusPos) {
      this.spotLight.position.set(focusPos.x * 0.4, 8.2, focusPos.z * 0.4);
      this.spotLight.target.position.set(focusPos.x, 0.8, focusPos.z);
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

  // Drop physical colored wooden voting chips in front of targeted players!
  setVoteTokens(voteSpecs) {
    while (this.tokenGroup.children.length) {
      this.tokenGroup.remove(this.tokenGroup.children[0]);
    }
    this.activeTokens = [];
    const stackCount = {};

    for (const spec of voteSpecs) {
      const tid = spec.targetId;
      const idx = stackCount[tid] || 0;
      stackCount[tid] = idx + 1;

      const mat = new THREE.MeshPhysicalMaterial({
        color: spec.voterColorHex,
        roughness: 0.28,
        clearcoat: 0.55,
      });
      const chip = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.08, 24), mat);
      chip.castShadow = true;
      chip.receiveShadow = true;

      // Place slightly inward from the target's seat toward table center
      const anchor = spec.targetPos.clone().multiplyScalar(0.56);
      const restY = 0.07 + idx * 0.085;
      chip.position.set(anchor.x, restY + 1.8 + idx * 0.35, anchor.z);
      this.tokenGroup.add(chip);
      this.activeTokens.push({ mesh: chip, restY, vel: 0 });
    }
  }

  // Subtle physical pointer arc on table from speaker to suspect
  setSuspectArc(fromPos, toPos) {
    while (this.pointerGroup.children.length) {
      this.pointerGroup.remove(this.pointerGroup.children[0]);
    }
    if (!fromPos || !toPos) return;
    const start = fromPos.clone().multiplyScalar(0.68).setY(0.12);
    const end = toPos.clone().multiplyScalar(0.68).setY(0.12);
    const mid = start.clone().lerp(end, 0.5).setY(0.45);
    const curve = new THREE.QuadraticBezierCurve3(start, mid, end);
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 24, 0.032, 8, false),
      new THREE.MeshStandardMaterial({ color: 0xf43f5e, emissive: 0xf43f5e, emissiveIntensity: 0.5, roughness: 0.3 })
    );
    this.pointerGroup.add(tube);
  }

  resize(width, height) {
    this.camera.aspect = width / Math.max(height, 1);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  update(dt) {
    const k = Math.min(1, dt * 4.5);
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
    this.hemi.intensity += (this.targetHemi - this.hemi.intensity) * k;
    this.keyLight.intensity += (this.targetKey - this.keyLight.intensity) * k;
    this.keyLight.color.lerp(this.targetKeyColor, k);
    this.spotLight.intensity += (this.targetSpot - this.spotLight.intensity) * k;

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

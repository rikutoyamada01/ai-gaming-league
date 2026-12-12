import * as THREE from "three";

/**
 * Shared casual-esports 3D studio environment.
 * Lighting and tabletop surface adapt dynamically to game phase & game type.
 */
export class StudioScene {
  constructor(canvas) {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0f1626);
    this.scene.fog = new THREE.FogExp2(0x0f1626, 0.045);

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    this.camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.1, 100);
    this.camera.position.set(0, 4.8, 7.6);
    this.camTarget = new THREE.Vector3(0, 1.1, 0);
    this.desiredCamPos = this.camera.position.clone();
    this.desiredCamTarget = this.camTarget.clone();

    this.targetBg = new THREE.Color(0x0f1626);
    this.targetAmbient = 0.85;
    this.targetKeyColor = new THREE.Color(0xf8fafc);

    this._buildLights();
    this._buildEnvironment();
    this.voteLasers = new THREE.Group();
    this.scene.add(this.voteLasers);
  }

  _buildLights() {
    this.ambient = new THREE.HemisphereLight(0xdbeafe, 0x1e293b, 0.85);
    this.scene.add(this.ambient);

    this.keyLight = new THREE.DirectionalLight(0xf8fafc, 1.5);
    this.keyLight.position.set(4, 9, 5);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(1024, 1024);
    this.scene.add(this.keyLight);

    this.rimLight = new THREE.PointLight(0x38bdf8, 1.8, 16);
    this.rimLight.position.set(-5, 4, -4);
    this.scene.add(this.rimLight);

    this.spotLight = new THREE.SpotLight(0xffffff, 0.0, 18, Math.PI / 6, 0.45, 1.2);
    this.spotLight.position.set(0, 7.5, 0);
    this.spotLight.target.position.set(0, 1.0, 0);
    this.scene.add(this.spotLight, this.spotLight.target);
  }

  _buildEnvironment() {
    // Clean studio floor with subtle circular grid
    const floor = new THREE.Mesh(
      new THREE.CylinderGeometry(14, 14, 0.2, 48),
      new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.75, metalness: 0.15 })
    );
    floor.position.y = -0.1;
    floor.receiveShadow = true;
    this.scene.add(floor);

    const outerRing = new THREE.Mesh(
      new THREE.RingGeometry(4.4, 4.5, 64),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.28, side: THREE.DoubleSide })
    );
    outerRing.rotation.x = -Math.PI / 2;
    outerRing.position.y = 0.01;
    this.scene.add(outerRing);

    // Central round tabletop (replaceable surface plugin per game)
    const tableBase = new THREE.Mesh(
      new THREE.CylinderGeometry(0.9, 1.35, 0.9, 32),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.5, metalness: 0.25 })
    );
    tableBase.position.y = 0.45;
    tableBase.castShadow = true;
    this.scene.add(tableBase);

    const tableTop = new THREE.Mesh(
      new THREE.CylinderGeometry(2.15, 2.25, 0.16, 48),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.35, metalness: 0.2 })
    );
    tableTop.position.y = 0.94;
    tableTop.receiveShadow = true;
    tableTop.castShadow = true;
    this.scene.add(tableTop);

    // Game mat (Werewolf slate-teal felt)
    this.tableMatMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(1.96, 1.96, 0.03, 48),
      new THREE.MeshStandardMaterial({ color: 0x172536, roughness: 0.85, metalness: 0.05 })
    );
    this.tableMatMesh.position.y = 1.03;
    this.tableMatMesh.receiveShadow = true;
    this.scene.add(this.tableMatMesh);

    // Glowing tabletop rim
    this.tableRimMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      emissive: 0x38bdf8,
      emissiveIntensity: 0.9,
    });
    const tableRim = new THREE.Mesh(new THREE.TorusGeometry(2.16, 0.025, 10, 64), this.tableRimMat);
    tableRim.rotation.x = Math.PI / 2;
    tableRim.position.y = 1.01;
    this.scene.add(tableRim);
  }

  setLightingMode(mode, focusPos = null) {
    if (mode === "day") {
      this.targetBg.setHex(0x131c31);
      this.targetAmbient = 0.95;
      this.targetKeyColor.setHex(0xf8fafc);
      this.tableRimMat.color.setHex(0x38bdf8);
      this.tableRimMat.emissive.setHex(0x38bdf8);
      this.spotLight.intensity = 0.0;
    } else if (mode === "night_wolf") {
      this.targetBg.setHex(0x1f0a12);
      this.targetAmbient = 0.32;
      this.targetKeyColor.setHex(0xfca5a5);
      this.tableRimMat.color.setHex(0xef4444);
      this.tableRimMat.emissive.setHex(0xef4444);
      this.spotLight.intensity = 1.2;
    } else if (mode === "night_seer") {
      this.targetBg.setHex(0x09152b);
      this.targetAmbient = 0.38;
      this.targetKeyColor.setHex(0x7dd3fc);
      this.tableRimMat.color.setHex(0x38bdf8);
      this.tableRimMat.emissive.setHex(0x38bdf8);
      this.spotLight.intensity = 1.6;
    } else if (mode === "spotlight") {
      this.targetBg.setHex(0x0a0d16);
      this.targetAmbient = 0.25;
      this.targetKeyColor.setHex(0xe2e8f0);
      this.tableRimMat.color.setHex(0xf59e0b);
      this.tableRimMat.emissive.setHex(0xf59e0b);
      this.spotLight.intensity = 3.2;
    }

    if (focusPos) {
      this.spotLight.position.set(focusPos.x * 0.5, 7.0, focusPos.z * 0.5);
      this.spotLight.target.position.set(focusPos.x, 1.1, focusPos.z);
    }
  }

  setCameraView(pos, target) {
    this.desiredCamPos.copy(pos);
    this.desiredCamTarget.copy(target);
  }

  setVoteLasers(pairs) {
    while (this.voteLasers.children.length) {
      this.voteLasers.remove(this.voteLasers.children[0]);
    }
    const mat = new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.85 });
    for (const [fromPos, toPos] of pairs) {
      const start = new THREE.Vector3(fromPos.x, 1.35, fromPos.z);
      const end = new THREE.Vector3(toPos.x, 1.35, toPos.z);
      const mid = start.clone().lerp(end, 0.5);
      mid.y += 0.55;
      const curve = new THREE.QuadraticBezierCurve3(start, mid, end);
      const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 20, 0.028, 8, false), mat);
      this.voteLasers.add(tube);
    }
  }

  resize(width, height) {
    this.camera.aspect = width / Math.max(height, 1);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  update(dt) {
    const k = Math.min(1, dt * 3.8);
    this.camera.position.lerp(this.desiredCamPos, k);
    this.camTarget.lerp(this.desiredCamTarget, k);
    this.camera.lookAt(this.camTarget);

    this.scene.background.lerp(this.targetBg, k);
    this.scene.fog.color.lerp(this.targetBg, k);
    this.ambient.intensity += (this.targetAmbient - this.ambient.intensity) * k;
    this.keyLight.color.lerp(this.targetKeyColor, k);

    this.renderer.render(this.scene, this.camera);
  }
}

import * as THREE from "three";

const PLAYER_PALETTE = [
  { body: 0x38bdf8, accent: 0xbae6fd, eye: 0x7dd3fc, accessory: "antenna" },   // Kestrel (Cyan)
  { body: 0xf43f5e, accent: 0xfecdd3, eye: 0xfda4af, accessory: "horns" },     // Vega (Coral)
  { body: 0xf59e0b, accent: 0xfde68a, eye: 0xfcd34d, accessory: "headphones" },// Orion (Amber)
  { body: 0x10b981, accent: 0xa7f3d0, eye: 0x6ee7b7, accessory: "halo" },      // Lyra (Emerald)
  { body: 0x8b5cf6, accent: 0xddd6fe, eye: 0xc4b5fd, accessory: "visor" },     // Cygni (Violet)
  { body: 0x6366f1, accent: 0xc7d2fe, eye: 0xa5b4fc, accessory: "crest" },     // Draco (Indigo)
];

/**
 * Stylized, slightly casual 3D figure avatar (Astro Bot / tabletop studio aesthetic).
 * Reusable across any AGL game (Werewolf, Poker, Auction, etc.).
 */
export class StylizedAvatar {
  constructor(playerMeta, index, seatPos) {
    this.meta = playerMeta;
    this.index = index;
    this.palette = PLAYER_PALETTE[index % PLAYER_PALETTE.length];
    this.seatPos = seatPos.clone();
    this.alive = true;
    this.speaking = false;
    this.mood = "neutral"; // neutral | accuse | seer | worry | dead
    this.lookTarget = new THREE.Vector3(0, 1.4, 0);
    this.phaseOffset = index * 1.1;

    this.root = new THREE.Group();
    this.root.position.copy(seatPos);
    this.root.lookAt(0, seatPos.y, 0);

    this._buildMesh();
  }

  _buildMesh() {
    const bodyMat = new THREE.MeshStandardMaterial({
      color: this.palette.body,
      roughness: 0.35,
      metalness: 0.15,
    });
    const whiteMat = new THREE.MeshStandardMaterial({
      color: 0xf1f5f9,
      roughness: 0.25,
      metalness: 0.1,
    });
    const visorMat = new THREE.MeshStandardMaterial({
      color: 0x0f172a,
      roughness: 0.15,
      metalness: 0.6,
    });
    this.eyeMat = new THREE.MeshStandardMaterial({
      color: this.palette.eye,
      emissive: this.palette.eye,
      emissiveIntensity: 1.4,
      roughness: 0.1,
    });
    this.ringMat = new THREE.MeshStandardMaterial({
      color: this.palette.body,
      emissive: this.palette.body,
      emissiveIntensity: 0.3,
      roughness: 0.3,
    });

    // Seat base ring (lights up when speaking)
    const baseRing = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.04, 12, 32), this.ringMat);
    baseRing.rotation.x = Math.PI / 2;
    baseRing.position.y = 0.05;
    this.root.add(baseRing);

    // Character body container (for breathing/elim animation)
    this.bodyGroup = new THREE.Group();
    this.root.add(this.bodyGroup);

    // Rounded torso (capsule)
    const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.32, 0.42, 8, 16), bodyMat);
    torso.position.y = 0.72;
    torso.castShadow = true;
    this.bodyGroup.add(torso);

    // Collar accent
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.27, 0.045, 10, 24), whiteMat);
    collar.rotation.x = Math.PI / 2;
    collar.position.y = 1.05;
    this.bodyGroup.add(collar);

    // Head pivot (rotates smoothly toward speaker or suspect)
    this.headGroup = new THREE.Group();
    this.headGroup.position.y = 1.38;
    this.bodyGroup.add(this.headGroup);

    const head = new THREE.Mesh(new THREE.SphereGeometry(0.36, 24, 20), whiteMat);
    head.scale.set(1.06, 0.94, 0.98);
    head.castShadow = true;
    this.headGroup.add(head);

    // Face visor screen
    const visor = new THREE.Mesh(new THREE.SphereGeometry(0.31, 20, 16, -Math.PI * 0.36, Math.PI * 0.72, Math.PI * 0.3, Math.PI * 0.42), visorMat);
    visor.rotation.y = Math.PI / 2;
    visor.position.z = 0.06;
    this.headGroup.add(visor);

    // Glowing eyes
    this.leftEye = new THREE.Mesh(new THREE.CapsuleGeometry(0.04, 0.05, 6, 10), this.eyeMat);
    this.leftEye.position.set(-0.11, 0.02, 0.34);
    this.rightEye = new THREE.Mesh(new THREE.CapsuleGeometry(0.04, 0.05, 6, 10), this.eyeMat);
    this.rightEye.position.set(0.11, 0.02, 0.34);
    this.headGroup.add(this.leftEye, this.rightEye);

    // Voice indicator bar on visor
    this.mouthBar = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.025, 0.02), this.eyeMat);
    this.mouthBar.position.set(0, -0.1, 0.35);
    this.mouthBar.scale.x = 0.2;
    this.headGroup.add(this.mouthBar);

    // Unique silhouette accessory per player
    this._addAccessory(bodyMat);

    // Floating stylized hands
    this.leftHand = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 12), whiteMat);
    this.leftHand.position.set(-0.46, 0.78, 0.25);
    this.rightHand = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 12), whiteMat);
    this.rightHand.position.set(0.46, 0.78, 0.25);
    this.bodyGroup.add(this.leftHand, this.rightHand);
  }

  _addAccessory(accentMat) {
    const acc = this.palette.accessory;
    if (acc === "antenna") {
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.22, 8), accentMat);
      stem.position.set(0, 0.42, 0);
      const tip = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 10), this.eyeMat);
      tip.position.set(0, 0.54, 0);
      this.headGroup.add(stem, tip);
    } else if (acc === "headphones") {
      const band = new THREE.Mesh(new THREE.TorusGeometry(0.39, 0.03, 8, 20, Math.PI), accentMat);
      band.position.y = 0.03;
      const earL = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.07, 14), accentMat);
      earL.rotation.z = Math.PI / 2;
      earL.position.set(-0.39, 0.02, 0);
      const earR = earL.clone();
      earR.position.x = 0.39;
      this.headGroup.add(band, earL, earR);
    } else if (acc === "halo") {
      const halo = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.025, 10, 24), this.eyeMat);
      halo.rotation.x = Math.PI / 2;
      halo.position.y = 0.48;
      this.headGroup.add(halo);
    } else if (acc === "horns") {
      const hL = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.18, 10), accentMat);
      hL.position.set(-0.2, 0.35, 0);
      hL.rotation.z = 0.35;
      const hR = hL.clone();
      hR.position.x = 0.2;
      hR.rotation.z = -0.35;
      this.headGroup.add(hL, hR);
    } else if (acc === "visor") {
      const brim = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.04, 0.22), accentMat);
      brim.position.set(0, 0.22, 0.22);
      brim.rotation.x = 0.15;
      this.headGroup.add(brim);
    } else {
      const crest = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.16, 0.36), accentMat);
      crest.position.set(0, 0.36, -0.02);
      this.headGroup.add(crest);
    }
  }

  setState({ alive, speaking, mood, lookTarget }) {
    this.alive = alive;
    this.speaking = speaking;
    this.mood = alive ? (mood || "neutral") : "dead";
    if (lookTarget) this.lookTarget.copy(lookTarget);

    if (!alive) {
      this.eyeMat.emissiveIntensity = 0.05;
      this.ringMat.emissiveIntensity = 0.0;
    } else if (this.mood === "accuse") {
      this.eyeMat.color.setHex(0xfb7185);
      this.eyeMat.emissive.setHex(0xf43f5e);
      this.eyeMat.emissiveIntensity = 2.0;
    } else if (this.mood === "seer") {
      this.eyeMat.color.setHex(0x7dd3fc);
      this.eyeMat.emissive.setHex(0x38bdf8);
      this.eyeMat.emissiveIntensity = 2.4;
    } else {
      this.eyeMat.color.setHex(this.palette.eye);
      this.eyeMat.emissive.setHex(this.palette.eye);
      this.eyeMat.emissiveIntensity = speaking ? 2.0 : 1.2;
    }
    this.ringMat.emissiveIntensity = alive ? (speaking ? 2.0 : 0.35) : 0.0;
  }

  update(t, dt) {
    const targetY = this.alive ? Math.sin(t * 2.2 + this.phaseOffset) * 0.035 : -0.35;
    this.bodyGroup.position.y += (targetY - this.bodyGroup.position.y) * Math.min(1, dt * 6);

    // Eye shape by mood + natural blink
    const blink = this.alive && Math.sin(t * 0.7 + this.phaseOffset * 3) > 0.985 ? 0.15 : 1.0;
    const eyeScaleY = !this.alive ? 0.12 : (this.mood === "accuse" ? 0.55 : 1.0) * blink;
    this.leftEye.scale.y += (eyeScaleY - this.leftEye.scale.y) * Math.min(1, dt * 14);
    this.rightEye.scale.y = this.leftEye.scale.y;

    // Speaking lip-sync pulse & hand gestures
    if (this.alive && this.speaking) {
      const pulse = 0.4 + Math.abs(Math.sin(t * 15)) * 0.9;
      this.mouthBar.scale.x = pulse;
      this.leftHand.position.y = 0.85 + Math.sin(t * 6) * 0.09;
      this.rightHand.position.y = 0.85 + Math.cos(t * 6) * 0.09;
      this.rightHand.position.z = this.mood === "accuse" ? 0.55 : 0.32;
    } else {
      this.mouthBar.scale.x = 0.15;
      this.leftHand.position.y += (0.76 - this.leftHand.position.y) * Math.min(1, dt * 6);
      this.rightHand.position.y += (0.76 - this.rightHand.position.y) * Math.min(1, dt * 6);
      this.rightHand.position.z += (0.25 - this.rightHand.position.z) * Math.min(1, dt * 6);
    }

    // Smoothly turn head toward lookTarget (in local space)
    const localTarget = this.root.worldToLocal(this.lookTarget.clone());
    const targetYaw = Math.max(-0.85, Math.min(0.85, Math.atan2(localTarget.x, localTarget.z)));
    const targetPitch = this.alive ? 0 : 0.45;
    this.headGroup.rotation.y += (targetYaw - this.headGroup.rotation.y) * Math.min(1, dt * 5);
    this.headGroup.rotation.x += (targetPitch - this.headGroup.rotation.x) * Math.min(1, dt * 5);
  }
}

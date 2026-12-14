import * as THREE from "three";

const SUIT_META = {
  s: { symbol: "♠", color: "#111318" },
  h: { symbol: "♥", color: "#D92D3E" },
  d: { symbol: "♦", color: "#D92D3E" },
  c: { symbol: "♣", color: "#111318" },
};

const CHIP_DENOMS = [
  { value: 5000, color: 0xd92d3e, stripe: 0xf5f6f8 },
  { value: 1000, color: 0xc88a1e, stripe: 0xfef3c7 },
  { value: 500,  color: 0x1d5bff, stripe: 0xf5f6f8 },
  { value: 100,  color: 0x1c1f26, stripe: 0xe5e7eb },
  { value: 25,   color: 0x1b6b4a, stripe: 0xf5f6f8 },
];

const cardTextureCache = new Map();
let cachedCardBackTex = null;

function createCardBackTexture() {
  if (cachedCardBackTex) return cachedCardBackTex;
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 360;
  const ctx = c.getContext("2d");

  ctx.fillStyle = "#F5F6F8";
  ctx.beginPath();
  ctx.roundRect(0, 0, 256, 360, 20);
  ctx.fill();

  ctx.fillStyle = "#14161D";
  ctx.beginPath();
  ctx.roundRect(14, 14, 228, 332, 12);
  ctx.fill();

  ctx.strokeStyle = "rgba(245, 246, 248, 0.35)";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.roundRect(26, 26, 204, 308, 8);
  ctx.stroke();

  ctx.fillStyle = "#F5F6F8";
  ctx.font = "900 50px 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("AGL", 128, 180);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  cachedCardBackTex = tex;
  return tex;
}

function getCardFaceTexture(code) {
  const key = String(code || "").trim();
  if (cardTextureCache.has(key)) return cardTextureCache.get(key);

  const rankRaw = key.slice(0, -1).toUpperCase();
  const rank = rankRaw === "T" ? "10" : rankRaw;
  const suitKey = key.slice(-1).toLowerCase();
  const suit = SUIT_META[suitKey] || SUIT_META.s;

  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 360;
  const ctx = c.getContext("2d");

  // Crisp ivory-white card face
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.roundRect(0, 0, 256, 360, 22);
  ctx.fill();

  ctx.strokeStyle = "#cbd5e1";
  ctx.lineWidth = 6;
  ctx.stroke();

  // Top-left bold index (huge for mobile Shorts readability!)
  ctx.fillStyle = suit.color;
  ctx.font = "900 72px 'Inter', sans-serif";
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.fillText(rank, 22, 18);

  ctx.font = "900 62px 'Inter', sans-serif";
  ctx.fillText(suit.symbol, 24, 88);

  // Giant center suit watermark
  ctx.font = "900 156px 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(suit.symbol, 146, 228);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  cardTextureCache.set(key, tex);
  return tex;
}

function createPokerFeltTexture() {
  const c = document.createElement("canvas");
  c.width = 1024;
  c.height = 640;
  const ctx = c.getContext("2d");

  // Refined deep tournament slate-green felt with calm vignette
  const grad = ctx.createRadialGradient(512, 320, 60, 512, 320, 520);
  grad.addColorStop(0, "#14362E");
  grad.addColorStop(0.65, "#102B25");
  grad.addColorStop(1, "#0B1E1A");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 640);

  // Subtle woven felt micro-noise
  ctx.fillStyle = "rgba(255, 255, 255, 0.012)";
  for (let i = 0; i < 3200; i++) {
    ctx.fillRect(Math.random() * 1024, Math.random() * 640, 2, 2);
  }

  // Crisp editorial off-white betting-line oval
  ctx.strokeStyle = "rgba(245, 246, 248, 0.18)";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.ellipse(512, 320, 395, 225, 0, 0, Math.PI * 2);
  ctx.stroke();

  // Inner subtle hairline
  ctx.strokeStyle = "rgba(245, 246, 248, 0.08)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.ellipse(512, 320, 375, 206, 0, 0, Math.PI * 2);
  ctx.stroke();

  // Restrained monochrome AGL watermark (zero cheesy English slogans)
  ctx.fillStyle = "rgba(245, 246, 248, 0.11)";
  ctx.font = "900 54px 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("AGL", 512, 195);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createPotBadgeTexture(potAmount) {
  const c = document.createElement("canvas");
  c.width = 400;
  c.height = 96;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);

  // AGL Signature: 2-Tone Split-Band Chamfered Pot Bug (Zero left red bar!)
  const ch = 16;
  ctx.fillStyle = "#14161D";
  ctx.beginPath();
  ctx.moveTo(10 + ch, 10);
  ctx.lineTo(132, 10);
  ctx.lineTo(132, 86);
  ctx.lineTo(10, 86);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = "#F5F6F8";
  ctx.beginPath();
  ctx.moveTo(132, 10);
  ctx.lineTo(390, 10);
  ctx.lineTo(390 - ch, 86);
  ctx.lineTo(132, 86);
  ctx.closePath();
  ctx.fill();

  ctx.font = "800 22px 'Inter', sans-serif";
  ctx.fillStyle = "#9CA3AF";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("POT", 76, 49);

  ctx.font = "900 44px 'Inter', monospace";
  ctx.fillStyle = "#111318";
  ctx.textAlign = "right";
  ctx.fillText(Number(potAmount || 0).toLocaleString("en-US"), 360, 50);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createDealerButtonTexture() {
  const c = document.createElement("canvas");
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#F5F6F8";
  ctx.beginPath();
  ctx.arc(64, 64, 60, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#111318";
  ctx.lineWidth = 8;
  ctx.stroke();
  ctx.fillStyle = "#111318";
  ctx.font = "900 68px 'Inter', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("D", 64, 68);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildChipStackGroup(amount, maxChips = 10) {
  const group = new THREE.Group();
  let remaining = Math.max(0, Math.floor(Number(amount) || 0));
  if (remaining <= 0) return group;

  const chips = [];
  for (const denom of CHIP_DENOMS) {
    while (remaining >= denom.value && chips.length < maxChips) {
      chips.push(denom);
      remaining -= denom.value;
    }
  }
  if (chips.length === 0) chips.push(CHIP_DENOMS[CHIP_DENOMS.length - 1]);

  const chipGeo = new THREE.CylinderGeometry(0.145, 0.145, 0.045, 20);
  chips.forEach((denom, idx) => {
    const mat = new THREE.MeshStandardMaterial({
      color: denom.color,
      roughness: 0.3,
      metalness: 0.15,
    });
    const mesh = new THREE.Mesh(chipGeo, mat);
    mesh.position.y = 0.025 + idx * 0.048;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);
  });

  return group;
}

function createCardMesh(code, width = 0.52, height = 0.74, faceUp = true) {
  const geo = new THREE.BoxGeometry(width, 0.016, height);
  const edgeMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.5 });
  const faceMat = new THREE.MeshStandardMaterial({
    map: code ? getCardFaceTexture(code) : createCardBackTexture(),
    roughness: 0.35,
    metalness: 0.05,
  });
  const backMat = new THREE.MeshStandardMaterial({
    map: createCardBackTexture(),
    roughness: 0.4,
    metalness: 0.1,
  });

  // BoxGeometry face order: +x, -x, +y (top), -y (bottom), +z, -z
  const mesh = new THREE.Mesh(geo, [
    edgeMat,
    edgeMat,
    faceUp ? faceMat : backMat,
    faceUp ? backMat : faceMat,
    edgeMat,
    edgeMat,
  ]);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/**
 * PokerTablePlugin — Authentic No-Limit Texas Hold'em broadcast table for ArenaCore.
 */
export class PokerTablePlugin {
  constructor() {
    this.group = new THREE.Group();
    this.rx = 3.85; // Oval X semi-axis
    this.rz = 2.35; // Oval Z semi-axis

    this.boardGroup = new THREE.Group();
    this.holeCardsGroup = new THREE.Group();
    this.betsGroup = new THREE.Group();
    this.potGroup = new THREE.Group();
    this.group.add(this.boardGroup, this.holeCardsGroup, this.betsGroup, this.potGroup);

    this._seatLayout = [];
    this._boardMeshes = [];
    this._potAmount = 0;
    this._ledTargetHex = 0x1e222b;
    this._ledTargetIntensity = 0.0;

    this._buildTableMesh();
    this._buildDealerButton();
    this._buildPotBadge();
  }

  _buildTableMesh() {
    const scaleZ = this.rz / this.rx;

    // Pedestal base
    const pedMat = new THREE.MeshStandardMaterial({
      color: 0x0f172a,
      roughness: 0.5,
      metalness: 0.6,
    });
    const ped = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.9, 0.92, 32), pedMat);
    ped.scale.set(1.35, 1, 0.85);
    ped.position.y = -0.54;
    this.group.add(ped);

    // Padded matte-black leather outer rail
    const railMat = new THREE.MeshPhysicalMaterial({
      color: 0x111827,
      roughness: 0.42,
      metalness: 0.08,
      clearcoat: 0.25,
    });
    const outerBody = new THREE.Mesh(new THREE.CylinderGeometry(this.rx + 0.34, this.rx + 0.26, 0.28, 72), railMat);
    outerBody.scale.set(1, 1, scaleZ);
    outerBody.position.y = -0.14;
    outerBody.receiveShadow = true;
    outerBody.castShadow = true;
    this.group.add(outerBody);

    // Padded torus bumper rail around the oval
    const bumper = new THREE.Mesh(new THREE.TorusGeometry(this.rx + 0.16, 0.19, 16, 84), railMat);
    bumper.rotation.x = Math.PI / 2;
    bumper.scale.set(1, scaleZ, 1);
    bumper.position.y = 0.04;
    bumper.castShadow = true;
    bumper.receiveShadow = true;
    this.group.add(bumper);

    // Brushed gold inner trim
    const goldMat = new THREE.MeshStandardMaterial({
      color: 0xd97706,
      roughness: 0.28,
      metalness: 0.82,
    });
    const innerTrim = new THREE.Mesh(new THREE.TorusGeometry(this.rx - 0.04, 0.036, 12, 84), goldMat);
    innerTrim.rotation.x = Math.PI / 2;
    innerTrim.scale.set(1, scaleZ, 1);
    innerTrim.position.y = 0.035;
    this.group.add(innerTrim);

    // Matte dark-metal under-rail trim (illuminates only on dramatic moods)
    this.ledMat = new THREE.MeshStandardMaterial({
      color: 0x1e222b,
      emissive: 0x1e222b,
      emissiveIntensity: 0.0,
      roughness: 0.45,
      metalness: 0.65,
    });
    const ledStrip = new THREE.Mesh(new THREE.TorusGeometry(this.rx + 0.31, 0.028, 10, 84), this.ledMat);
    ledStrip.rotation.x = Math.PI / 2;
    ledStrip.scale.set(1, scaleZ, 1);
    ledStrip.position.y = -0.14;
    this.group.add(ledStrip);

    // Central poker felt surface
    const feltMat = new THREE.MeshStandardMaterial({
      map: createPokerFeltTexture(),
      roughness: 0.88,
      metalness: 0.0,
    });
    const feltGeo = new THREE.CylinderGeometry(this.rx - 0.02, this.rx - 0.02, 0.04, 72);
    const feltMesh = new THREE.Mesh(feltGeo, feltMat);
    feltMesh.scale.set(1, 1, scaleZ);
    feltMesh.position.y = 0.0;
    feltMesh.receiveShadow = true;
    this.group.add(feltMesh);
  }

  _buildDealerButton() {
    const btnGeo = new THREE.CylinderGeometry(0.18, 0.18, 0.055, 24);
    const sideMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.3, metalness: 0.5 });
    const topMat = new THREE.MeshStandardMaterial({ map: createDealerButtonTexture(), roughness: 0.25 });
    this.dealerBtn = new THREE.Mesh(btnGeo, [sideMat, topMat, sideMat]);
    this.dealerBtn.castShadow = true;
    this.dealerBtn.position.set(0, 0.05, 0);
    this.dealerBtn.visible = false;
    this.group.add(this.dealerBtn);
  }

  _buildPotBadge() {
    this.potBadgeMat = new THREE.SpriteMaterial({
      map: createPotBadgeTexture(0),
      transparent: true,
      depthTest: false,
    });
    this.potBadge = new THREE.Sprite(this.potBadgeMat);
    this.potBadge.scale.set(1.65, 0.43, 1);
    this.potBadge.position.set(0, 0.62, -0.78);
    this.potBadge.renderOrder = 18;
    this.group.add(this.potBadge);
  }

  /**
   * Computes balanced 6-Max (or 2..8p) oval seat transforms.
   * Seat 0 starts at front-left/bottom and proceeds clockwise.
   */
  getSeatLayout(playerCount) {
    const n = Math.max(2, Math.min(8, playerCount));
    // Place seats around the oval with best broadcast framing (leaving clean front camera sightline)
    const anglesByCount = {
      2: [Math.PI, 0],
      3: [Math.PI * 0.78, Math.PI * 1.5, Math.PI * 0.22],
      4: [Math.PI * 0.82, Math.PI * 1.28, Math.PI * 1.72, Math.PI * 0.18],
      5: [Math.PI * 0.78, Math.PI * 1.15, Math.PI * 1.5, Math.PI * 1.85, Math.PI * 0.22],
      6: [Math.PI * 0.78, Math.PI * 1.16, Math.PI * 1.5, Math.PI * 1.84, Math.PI * 0.22, Math.PI * 0.5],
    };
    const angles = anglesByCount[n] || Array.from({ length: n }, (_, i) => (i / n) * Math.PI * 2 + Math.PI * 0.5);

    this._seatLayout = angles.map((theta) => {
      const cos = Math.cos(theta);
      const sin = Math.sin(theta);
      return {
        angle: theta,
        avatarPos: new THREE.Vector3(cos * (this.rx + 0.92), 0, sin * (this.rz + 0.98)),
        cardPos:   new THREE.Vector3(cos * (this.rx - 0.82), 0.04, sin * (this.rz - 0.52)),
        betPos:    new THREE.Vector3(cos * (this.rx - 1.58), 0.02, sin * (this.rz - 0.98)),
        btnPos:    new THREE.Vector3(cos * (this.rx - 1.12) + 0.35, 0.05, sin * (this.rz - 0.72)),
      };
    });
    return this._seatLayout;
  }

  setMood(mode) {
    if (mode === "all_in") {
      this._ledTargetHex = 0xd92d3e;
      this._ledTargetIntensity = 0.75;
    } else if (mode === "showdown" || mode === "winner") {
      this._ledTargetHex = 0xc89b3c;
      this._ledTargetIntensity = 0.45;
    } else {
      // standard / tension / default -> matte dark-metal neutral
      this._ledTargetHex = 0x1e222b;
      this._ledTargetIntensity = 0.0;
    }
  }

  setDealerSeat(seatIndex) {
    const slot = this._seatLayout[seatIndex];
    if (!slot) {
      this.dealerBtn.visible = false;
      return;
    }
    this.dealerBtn.position.copy(slot.btnPos);
    this.dealerBtn.visible = true;
  }

  setBoard(cards = []) {
    while (this.boardGroup.children.length) {
      const ch = this.boardGroup.children[0];
      this.boardGroup.remove(ch);
      if (ch.geometry) ch.geometry.dispose();
    }
    this._boardMeshes = [];

    const spacing = 0.64;
    const totalW = (5 - 1) * spacing;
    const startX = -totalW / 2;

    for (let i = 0; i < Math.min(5, cards.length); i++) {
      const mesh = createCardMesh(cards[i], 0.56, 0.78, true);
      mesh.position.set(startX + i * spacing, 0.04, 0.14);
      // Slight tilt toward broadcast camera for instant mobile readability
      mesh.rotation.x = 0.14;
      this.boardGroup.add(mesh);
      this._boardMeshes.push(mesh);
    }
  }

  setHoleCards(seatCardsMap, { showFaceUp = true } = {}) {
    while (this.holeCardsGroup.children.length) {
      const ch = this.holeCardsGroup.children[0];
      this.holeCardsGroup.remove(ch);
      if (ch.geometry) ch.geometry.dispose();
    }

    for (const [seatIdxStr, entry] of Object.entries(seatCardsMap || {})) {
      const seatIdx = Number(seatIdxStr);
      const slot = this._seatLayout[seatIdx];
      if (!slot || !entry || !entry.cards || entry.cards.length === 0) continue;

      const pairGroup = new THREE.Group();
      pairGroup.position.copy(slot.cardPos);
      // Face toward the main broadcast camera (z > 0) so God-View hole cards are cleanly readable
      const isFaceUp = Boolean(showFaceUp && !entry.folded);

      entry.cards.slice(0, 2).forEach((code, idx) => {
        const card = createCardMesh(code, 0.42, 0.58, isFaceUp);
        card.position.set((idx - 0.5) * 0.34, isFaceUp ? 0.18 : 0.02, idx * 0.02);
        if (isFaceUp) {
          card.rotation.x = Math.PI * 0.34;
          card.rotation.z = (idx === 0 ? 0.08 : -0.08);
        } else {
          card.rotation.y = (idx === 0 ? 0.12 : -0.14);
        }
        if (entry.folded) {
          card.scale.set(0.82, 1, 0.82);
        }
        pairGroup.add(card);
      });

      this.holeCardsGroup.add(pairGroup);
    }
  }

  setPot(amount) {
    this._potAmount = Number(amount || 0);
    while (this.potGroup.children.length) {
      this.potGroup.remove(this.potGroup.children[0]);
    }
    if (this._potAmount > 0) {
      const stack = buildChipStackGroup(this._potAmount, 12);
      stack.position.set(0, 0.02, -0.58);
      this.potGroup.add(stack);
    }

    const oldMap = this.potBadgeMat.map;
    this.potBadgeMat.map = createPotBadgeTexture(this._potAmount);
    this.potBadgeMat.needsUpdate = true;
    this.potBadge.visible = this._potAmount > 0;
    if (oldMap) oldMap.dispose();
  }

  setSeatBets(betsBySeat = {}) {
    while (this.betsGroup.children.length) {
      this.betsGroup.remove(this.betsGroup.children[0]);
    }
    for (const [seatIdxStr, amount] of Object.entries(betsBySeat)) {
      const amt = Number(amount || 0);
      if (amt <= 0) continue;
      const slot = this._seatLayout[Number(seatIdxStr)];
      if (!slot) continue;
      const stack = buildChipStackGroup(amt, 8);
      stack.position.copy(slot.betPos);
      this.betsGroup.add(stack);
    }
  }

  update(dt, _elapsed) {
    const k = Math.min(1, dt * 6);
    const targetColor = new THREE.Color(this._ledTargetHex);
    this.ledMat.color.lerp(targetColor, k);
    this.ledMat.emissive.copy(this.ledMat.color);
    this.ledMat.emissiveIntensity += (this._ledTargetIntensity - this.ledMat.emissiveIntensity) * k;
  }

  dispose() {
    this.group.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (m.map && m.map !== cachedCardBackTex) m.map.dispose();
          m.dispose();
        }
      }
    });
  }
}

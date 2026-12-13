import { ArenaCore } from "./arena_core.js";
import { PokerTablePlugin } from "./poker_table.js";
import { createSeatAvatar } from "./seat_avatar.js";

/**
 * Built-in 6-Max No-Limit Texas Hold'em Showcase Hand:
 * Official Star Players (LYRA, ORION with Live2DLiteAvatar)
 * vs. Unranked Anonymous AI Units (ANON_04, GHOST_09, UNIT_12, NULL_01).
 * Demonstrates: Preflop -> Flop -> Turn -> River All-In Bluff -> Showdown.
 */
const DEMO_POKER_HAND = {
  match_id: "agl_poker_showcase_001",
  game: "nlhe_poker",
  blinds: "100 / 200",
  hand_number: 14,
  dealer_seat: 0,
  players: [
    {
      agent_id: "orion",
      name: "ORION",
      subtitle: "STAR VTUBER",
      avatarType: "vtuber",
      vtuberManifestUrl: "./assets/vtuber/orion/manifest.json",
      accentHex: 0xf59e0b,
      accentCss: "#f59e0b",
      stack: 12400,
      hole_cards: ["As", "Kd"],
    },
    {
      agent_id: "anon_04",
      name: "ANON_04",
      subtitle: "UNRANKED",
      avatarType: "anonymous",
      accentHex: 0x38bdf8,
      accentCss: "#38bdf8",
      stack: 11800,
      hole_cards: ["7h", "6h"],
    },
    {
      agent_id: "lyra",
      name: "LYRA",
      subtitle: "STAR VTUBER",
      avatarType: "vtuber",
      vtuberManifestUrl: "./assets/vtuber/lyra/manifest.json",
      accentHex: 0x10b981,
      accentCss: "#10b981",
      stack: 15200,
      hole_cards: ["Qh", "Qs"],
    },
    {
      agent_id: "ghost_09",
      name: "GHOST_09",
      subtitle: "UNRANKED",
      avatarType: "anonymous",
      accentHex: 0x94a3b8,
      accentCss: "#94a3b8",
      stack: 8900,
      hole_cards: ["Jc", "9d"],
    },
    {
      agent_id: "unit_12",
      name: "UNIT_12",
      subtitle: "UNRANKED",
      avatarType: "anonymous",
      accentHex: 0x818cf8,
      accentCss: "#818cf8",
      stack: 9600,
      hole_cards: ["4s", "4c"],
    },
    {
      agent_id: "null_01",
      name: "NULL_01",
      subtitle: "UNRANKED",
      avatarType: "anonymous",
      accentHex: 0x64748b,
      accentCss: "#64748b",
      stack: 7100,
      hole_cards: ["Td", "2c"],
    },
  ],
  steps: [
    {
      street: "PREFLOP",
      street_ja: "プリフロップ",
      mood: "standard",
      camera: "wide",
      actor_id: "lyra",
      action: "RAISE",
      action_label: "RAISE 600",
      pot: 1500,
      board: [],
      stacks: { orion: 12400, anon_04: 11200, lyra: 14600, ghost_09: 8900, unit_12: 9600, null_01: 7100 },
      bets: { 1: 600, 2: 600 },
      folded: ["ghost_09", "unit_12", "null_01"],
      expressions: { lyra: "confident", anon_04: "thinking", orion: "neutral" },
      commentary: "スター選手LYRAがポケットQで先制レイズ！無名AIのANON_04がスーテッドコネクター7♥6♥でコールし、3人戦へ。",
      thought_actor: "ANON_04",
      thought: "LYRAのレイズレンジは強いが、ポジションとインプライドオッズで十分戦える。ここは静かにコール。",
    },
    {
      street: "FLOP",
      street_ja: "フロップ",
      mood: "tension",
      camera: "focus",
      actor_id: "lyra",
      action: "BET",
      action_label: "BET 1,200",
      pot: 3900,
      board: ["Kh", "9h", "2s"],
      stacks: { orion: 12400, anon_04: 10000, lyra: 13400, ghost_09: 8900, unit_12: 9600, null_01: 7100 },
      bets: { 1: 1200, 2: 1200 },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { lyra: "confident", anon_04: "thinking", orion: "folded" },
      commentary: "フロップはK♥ 9♥ 2♠！LYRAがポケットQで強気のコンティニュエーションベット1,200！無名AIのANON_04がフラッシュドローで食らいつく！",
      thought_actor: "LYRA",
      thought: "Kは少し怖いが、主導権は私にある。ドローを降ろすサイズで強気に打つ。",
    },
    {
      street: "TURN",
      street_ja: "ターン",
      mood: "tension",
      camera: "board",
      actor_id: "anon_04",
      action: "CALL",
      action_label: "CALL 2,200",
      pot: 8300,
      board: ["Kh", "9h", "2s", "5c"],
      stacks: { orion: 12400, anon_04: 7800, lyra: 11200, ghost_09: 8900, unit_12: 9600, null_01: 7100 },
      bets: { 1: 2200, 2: 2200 },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { lyra: "confident", anon_04: "thinking" },
      commentary: "ターンは5♣。ハートは落ちずANON_04の勝率は20%！それでも2,200の特大ベットにコールで応戦！",
      thought_actor: "ANON_04",
      thought: "ハートが落ちればフラッシュ完成。外れてもリバーで特大圧力をかければLYRAを降ろせる余地がある。",
    },
    {
      street: "RIVER",
      street_ja: "リバー — ALL-IN!",
      mood: "all_in",
      camera: "focus",
      cutin: { text: "ALL-IN!! 7,800", tone: "danger" },
      shake: 0.22,
      actor_id: "lyra",
      action: "THINKING",
      action_label: "FACING ALL-IN",
      pot: 16100,
      board: ["Kh", "9h", "2s", "5c", "Ah"],
      stacks: { orion: 12400, anon_04: 0, lyra: 11200, ghost_09: 8900, unit_12: 9600, null_01: 7100 },
      bets: { 1: 7800 },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { anon_04: "all_in", lyra: "sweat" },
      commentary: "リバーで運命のA♥!! 無名AIのANON_04が全額オールインを叩きつけ、スター選手LYRAが絶体絶命の長考に追い込まれる!!",
      thought_actor: "LYRA",
      thought: "最悪のA♥…フラッシュ完成か、それとも無名AIの度胸ブラフか！？ここで降りたら負け犬だが、コールして飛ぶリスクが高すぎる…！",
    },
    {
      street: "SHOWDOWN",
      street_ja: "ショーダウン",
      mood: "showdown",
      camera: "duel",
      target_id: "lyra",
      cutin: { text: "CALL → SHOWDOWN!", tone: "gold" },
      shake: 0.16,
      actor_id: "anon_04",
      action: "WINNER",
      action_label: "FLUSH WIN!",
      pot: 23900,
      board: ["Kh", "9h", "2s", "5c", "Ah"],
      stacks: { orion: 12400, anon_04: 23900, lyra: 3400, ghost_09: 8900, unit_12: 9600, null_01: 7100 },
      bets: {},
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { anon_04: "winner", lyra: "sweat" },
      commentary: "LYRAが意地のコール！しかし開かれたのは7♥6♥のハートフラッシュ！無名の初期アバターANON_04がスター選手LYRAから23,900ポットを完全奪取!!",
      thought_actor: "ANON_04",
      thought: "予測通りスター選手はブラフを疑ってコールした。初期ユニットの勝利だ。",
    },
  ],
};

const canvas = document.getElementById("glCanvas");
const viewport = document.getElementById("viewport");
const arena = new ArenaCore(canvas);
const pokerTable = new PokerTablePlugin();
arena.setTablePlugin(pokerTable);

let handData = DEMO_POKER_HAND;
let stepIndex = 0;
let cameraOverride = "auto"; // "auto" | "wide" | "board" | "focus" | "duel"
let showHoleCards = true;
let showThought = true;
let aspectMode = "16:9";
let playTimer = null;
let cutinTimer = null;

const el = {
  matchTitle: document.getElementById("matchTitle"),
  streetBadge: document.getElementById("streetBadge"),
  handInfo: document.getElementById("handInfo"),
  stepCounter: document.getElementById("stepCounter"),
  potHud: document.getElementById("potHud"),
  cutinWrap: document.getElementById("cutinWrap"),
  cutinBar: document.getElementById("cutinBar"),
  commentaryText: document.getElementById("commentaryText"),
  thoughtStrip: document.getElementById("thoughtStrip"),
  thoughtActor: document.getElementById("thoughtActor"),
  thoughtText: document.getElementById("thoughtText"),
  cameraBtn: document.getElementById("cameraBtn"),
  aspectBtn: document.getElementById("aspectBtn"),
  cardsBtn: document.getElementById("cardsBtn"),
  thoughtBtn: document.getElementById("thoughtBtn"),
  recBtn: document.getElementById("recBtn"),
  playBtn: document.getElementById("playBtn"),
  prevBtn: document.getElementById("prevBtn"),
  nextBtn: document.getElementById("nextBtn"),
  fileInput: document.getElementById("fileInput"),
};

function resizeViewport() {
  const rect = viewport.getBoundingClientRect();
  arena.resize(Math.max(1, Math.floor(rect.width)), Math.max(1, Math.floor(rect.height)));
}

function triggerCutin(text, tone = "gold") {
  if (!text) {
    el.cutinWrap.classList.remove("show");
    return;
  }
  el.cutinBar.textContent = text;
  el.cutinBar.className = `cutin-bar ${tone}`;
  el.cutinWrap.classList.add("show");
  clearTimeout(cutinTimer);
  cutinTimer = setTimeout(() => el.cutinWrap.classList.remove("show"), 2000);
}

function loadHand(data) {
  handData = data;
  stepIndex = 0;
  arena.clearAvatars();

  const players = data.players || [];
  const layout = pokerTable.getSeatLayout(players.length);
  pokerTable.setDealerSeat(data.dealer_seat ?? 0);

  players.forEach((p, idx) => {
    const avatar = createSeatAvatar(p);
    avatar.setSeatTransform(layout[idx].avatarPos);
    arena.registerAvatar(p.agent_id, avatar);
  });

  el.matchTitle.textContent = `AGL POKER — HAND #${data.hand_number ?? 1} (${data.blinds || "100/200"})`;
  renderStep(0, { snap: true });
}

function renderStep(idx, { snap = false } = {}) {
  const steps = handData.steps || [];
  if (!steps.length) return;
  stepIndex = Math.max(0, Math.min(idx, steps.length - 1));
  const step = steps[stepIndex];
  const players = handData.players || [];

  el.streetBadge.textContent = step.street || "HAND";
  el.handInfo.textContent = `${step.street_ja || step.street}  •  BLINDS ${handData.blinds || "100/200"}`;
  el.stepCounter.textContent = `${stepIndex + 1} / ${steps.length}`;
  el.potHud.textContent = Number(step.pot || 0).toLocaleString("en-US");

  // Update board, pot, and active bets
  pokerTable.setBoard(step.board || []);
  pokerTable.setPot(step.pot || 0);
  pokerTable.setSeatBets(step.bets || {});

  const foldedSet = new Set(step.folded || []);
  const holeMap = {};

  players.forEach((p, seatIdx) => {
    const av = arena.getAvatar(p.agent_id);
    if (!av) return;
    const isFolded = foldedSet.has(p.agent_id);
    const isActor = step.actor_id === p.agent_id;
    const stackVal = step.stacks?.[p.agent_id] ?? p.stack ?? 0;

    av.setStack(stackVal);
    av.setFolded(isFolded);
    av.setActive(isActor);

    const expr = step.expressions?.[p.agent_id] || (isFolded ? "folded" : isActor ? "confident" : "neutral");
    av.setExpression(expr);

    if (isActor && step.action) {
      av.setActionBadge(step.action, step.action_label || step.action);
    } else if (isFolded) {
      av.setActionBadge("FOLD", "FOLD");
    } else {
      av.setActionBadge(null);
    }

    holeMap[seatIdx] = { cards: p.hole_cards || [], folded: isFolded };
  });

  pokerTable.setHoleCards(holeMap, { showFaceUp: showHoleCards });

  // Focus & camera choreography
  const actorAv = step.actor_id ? arena.getAvatar(step.actor_id) : null;
  const targetAv = step.target_id ? arena.getAvatar(step.target_id) : null;
  const actorPos = actorAv ? actorAv.getWorldPosition() : null;
  const targetPos = targetAv ? targetAv.getWorldPosition() : null;

  arena.setMood(step.mood || "standard", actorPos);
  const effectiveCam = cameraOverride === "auto" ? (step.camera || "wide") : cameraOverride;
  arena.applyCameraPreset(effectiveCam, {
    actorPos,
    targetPos,
    portrait: aspectMode === "9:16",
  });

  if (snap) {
    arena.snapCamera(true);
  }
  if (step.shake) {
    arena.triggerShake(step.shake);
  }
  if (step.cutin) {
    triggerCutin(step.cutin.text, step.cutin.tone || "gold");
  } else {
    triggerCutin(null);
  }

  // Minimal 1-row broadcast commentary (no inner-thought overload)
  el.commentaryText.textContent = step.commentary || "";
}

// UI Controls
const CAM_CYCLE = ["auto", "wide", "board", "focus", "duel"];
el.cameraBtn.addEventListener("click", () => {
  const next = CAM_CYCLE[(CAM_CYCLE.indexOf(cameraOverride) + 1) % CAM_CYCLE.length];
  cameraOverride = next;
  el.cameraBtn.textContent = `カメラ: ${next.toUpperCase()}`;
  renderStep(stepIndex);
});

el.aspectBtn.addEventListener("click", () => {
  aspectMode = aspectMode === "16:9" ? "9:16" : "16:9";
  viewport.classList.toggle("shorts", aspectMode === "9:16");
  el.aspectBtn.textContent = `画面比: ${aspectMode}`;
  resizeViewport();
  renderStep(stepIndex);
});

el.cardsBtn.addEventListener("click", () => {
  showHoleCards = !showHoleCards;
  el.cardsBtn.textContent = `手札公開: ${showHoleCards ? "ON" : "OFF"}`;
  renderStep(stepIndex);
});

if (el.thoughtBtn) {
  el.thoughtBtn.addEventListener("click", () => {
    showThought = !showThought;
    el.thoughtBtn.textContent = `思考ログ: ${showThought ? "ON" : "OFF"}`;
    renderStep(stepIndex);
  });
}

function toggleRecMode() {
  document.body.classList.toggle("rec-mode");
  resizeViewport();
  renderStep(stepIndex, { snap: true });
}
el.recBtn.addEventListener("click", toggleRecMode);

el.prevBtn.addEventListener("click", () => renderStep(stepIndex - 1));
el.nextBtn.addEventListener("click", () => renderStep(stepIndex + 1));

el.playBtn.addEventListener("click", () => {
  if (playTimer) {
    clearInterval(playTimer);
    playTimer = null;
    el.playBtn.textContent = "▶ 再生";
    return;
  }
  el.playBtn.textContent = "⏸ 停止";
  playTimer = setInterval(() => {
    const nextIdx = (stepIndex + 1) % (handData.steps?.length || 1);
    renderStep(nextIdx);
  }, 3600);
});

el.fileInput.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const text = await file.text();
  loadHand(JSON.parse(text));
});

window.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") renderStep(stepIndex + 1);
  else if (e.key === "ArrowLeft") renderStep(stepIndex - 1);
  else if (e.key === "h" || e.key === "H" || e.key === "Escape") toggleRecMode();
});

window.addEventListener("resize", resizeViewport);

// Deterministic capture hook for Playwright / Remotion pipeline
window.AGL_ARENA = {
  loadHand,
  goToStep: (idx, snap = true) => renderStep(idx, { snap }),
  setAspect: (mode) => {
    aspectMode = mode === "9:16" ? "9:16" : "16:9";
    viewport.classList.toggle("shorts", aspectMode === "9:16");
    resizeViewport();
    renderStep(stepIndex, { snap: true });
  },
  setRecMode: (enabled) => {
    document.body.classList.toggle("rec-mode", Boolean(enabled));
    resizeViewport();
  },
  setCameraPreset: (preset) => {
    cameraOverride = preset;
    renderStep(stepIndex, { snap: true });
  },
  getState: () => ({ stepIndex, totalSteps: handData.steps?.length || 0, aspectMode, cameraOverride }),
};

// Boot
let lastTime = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, (now - lastTime) / 1000);
  lastTime = now;
  arena.update(dt);
}

resizeViewport();
loadHand(DEMO_POKER_HAND);
requestAnimationFrame(animate);

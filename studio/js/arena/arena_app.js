import * as THREE from "three";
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
      accentHex: 0x1d5bff,
      accentCss: "#1D5BFF",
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
      accentHex: 0x64748b,
      accentCss: "#64748B",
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
      equities: { orion: 28.4, anon_04: 18.2, lyra: 53.4, ghost_09: 0, unit_12: 0, null_01: 0 },
      hand_ranks_ja: { orion: "エースハイ", anon_04: "7ハイ (スーテッド)", lyra: "ポケットクイーン" },
      folded: ["ghost_09", "unit_12", "null_01"],
      expressions: { lyra: "confident", anon_04: "thinking", orion: "neutral" },
      commentary: "スター選手LYRAがポケットQで先制レイズ！無名AIのANON_04がスーテッドコネクター7♥6♥でコールし、3人戦へ。",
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
      equities: { orion: 0, anon_04: 36.8, lyra: 63.2, ghost_09: 0, unit_12: 0, null_01: 0 },
      hand_ranks_ja: { anon_04: "フラッシュドロー", lyra: "ワンペア (Q)" },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { lyra: "confident", anon_04: "thinking", orion: "folded" },
      commentary: "フロップはK♥ 9♥ 2♠！LYRAがポケットQで強気のコンティニュエーションベット1,200！無名AIのANON_04がフラッシュドローで食らいつく！",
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
      equities: { orion: 0, anon_04: 20.5, lyra: 79.5, ghost_09: 0, unit_12: 0, null_01: 0 },
      hand_ranks_ja: { anon_04: "フラッシュドロー", lyra: "ワンペア (Q)" },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { lyra: "confident", anon_04: "thinking" },
      commentary: "ターンは5♣。ハートは落ちずANON_04の勝率は20%！それでも2,200の特大ベットにコールで応戦！",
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
      equities: { orion: 0, anon_04: 100.0, lyra: 0.0, ghost_09: 0, unit_12: 0, null_01: 0 },
      hand_ranks_ja: { anon_04: "フラッシュ (ハート)", lyra: "ワンペア (Q)" },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { anon_04: "all_in", lyra: "sweat" },
      commentary: "リバーで運命のA♥!! 無名AIのANON_04が全額オールインを叩きつけ、スター選手LYRAが絶体絶命の長考に追い込まれる!!",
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
      equities: { orion: 0, anon_04: 100.0, lyra: 0.0, ghost_09: 0, unit_12: 0, null_01: 0 },
      hand_ranks_ja: { anon_04: "フラッシュ (ハート)", lyra: "ワンペア (Q)" },
      folded: ["ghost_09", "unit_12", "null_01", "orion"],
      expressions: { anon_04: "winner", lyra: "sweat" },
      commentary: "LYRAが意地のコール！しかし開かれたのは7♥6♥のハートフラッシュ！無名の初期アバターANON_04がスター選手LYRAから23,900ポットを完全奪取!!",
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
let cameraOverride = "auto"; // "auto" | "wide" | "board" | "focus" | "duel" | "heads_up"
let showHoleCards = true;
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
  duelScorebug: document.getElementById("duelScorebug"),
  duelSlots: [0, 1].map((i) => ({
    slot: document.getElementById(`duelSlot${i}`),
    dot: document.getElementById(`duelDot${i}`),
    name: document.getElementById(`duelName${i}`),
    stack: document.getElementById(`duelStack${i}`),
    bet: document.getElementById(`duelBet${i}`),
    cards: document.getElementById(`duelCards${i}`),
    rank: document.getElementById(`duelRank${i}`),
    eqVal: document.getElementById(`equityVal${i}`),
    eqFill: document.getElementById(`equityFill${i}`),
  })),
  cameraBtn: document.getElementById("cameraBtn"),
  aspectBtn: document.getElementById("aspectBtn"),
  cardsBtn: document.getElementById("cardsBtn"),
  recBtn: document.getElementById("recBtn"),
  playBtn: document.getElementById("playBtn"),
  prevBtn: document.getElementById("prevBtn"),
  nextBtn: document.getElementById("nextBtn"),
  fileInput: document.getElementById("fileInput"),
};

const SAFE_ACCENT_PALETTE = [
  { hex: 0xd92d3e, css: "#D92D3E" },
  { hex: 0x1d5bff, css: "#1D5BFF" },
  { hex: 0xc89b3c, css: "#C89B3C" },
  { hex: 0x10b981, css: "#10B981" },
  { hex: 0x64748b, css: "#64748B" },
  { hex: 0x94a3b8, css: "#94A3B8" },
];

function isForbiddenAccentRgb(hexNum) {
  const r = (hexNum >> 16) & 0xff;
  const g = (hexNum >> 8) & 0xff;
  const b = hexNum & 0xff;
  const isCyanNeon = b >= 180 && g >= 150 && r <= 95;
  const isPurpleNeon = b >= 200 && r >= 115 && g <= 165;
  const isPitchBlack = r <= 20 && g <= 20 && b <= 28;
  return isCyanNeon || isPurpleNeon || isPitchBlack;
}

const STREET_JA_MAP = {
  HAND_START: "ハンド開始",
  PREFLOP: "プリフロップ",
  FLOP: "フロップ",
  TURN: "ターン",
  RIVER: "リバー",
  SHOWDOWN: "ショーダウン",
  HAND_RESULT: "ハンド決着",
};

const SUIT_META = {
  s: { sym: "♠", red: false },
  h: { sym: "♥", red: true },
  d: { sym: "♦", red: true },
  c: { sym: "♣", red: false },
};

function sanitizeAccent(rawCss, idx) {
  const fallback = SAFE_ACCENT_PALETTE[idx % SAFE_ACCENT_PALETTE.length];
  if (typeof rawCss !== "string") return fallback;
  const norm = rawCss.trim().toLowerCase();
  if (!/^#[0-9a-f]{6}$/.test(norm)) {
    return fallback;
  }
  const hexNum = parseInt(norm.slice(1), 16);
  if (isForbiddenAccentRgb(hexNum)) {
    return fallback;
  }
  return { hex: hexNum, css: norm.toUpperCase() };
}

function formatCardInline(code) {
  if (!code || code.length < 2) return "";
  const r = code[0] === "T" ? "10" : code[0].toUpperCase();
  const s = SUIT_META[code[1].toLowerCase()]?.sym || code[1];
  return `${r}${s}`;
}

function formatCardsInline(cards) {
  return (cards || []).map(formatCardInline).join(" ");
}

function normalizeFoldedList(rawFolded) {
  if (Array.isArray(rawFolded)) return rawFolded.slice();
  if (rawFolded && typeof rawFolded === "object") {
    return Object.entries(rawFolded)
      .filter(([, v]) => Boolean(v))
      .map(([k]) => k);
  }
  return [];
}

function mapPlayerBetsToSeats(betsByPlayer, seatIndexById) {
  const bySeat = {};
  if (!betsByPlayer || typeof betsByPlayer !== "object") return bySeat;
  for (const [key, val] of Object.entries(betsByPlayer)) {
    const amt = Number(val || 0);
    if (amt <= 0) continue;
    const seatIdx = seatIndexById.has(key) ? seatIndexById.get(key) : Number(key);
    if (Number.isInteger(seatIdx) && seatIdx >= 0) {
      bySeat[seatIdx] = amt;
    }
  }
  return bySeat;
}

/**
 * Adapts an AGL `nlhe_poker` EventLog JSON into the studio's `players` + `steps` format.
 */
function adaptEventLogToHand(data) {
  const allEvents = Array.isArray(data.events) ? data.events : [];
  const highlightIdx = Number(
    data.result?.highlight_hand_index ?? data.highlight_hand_index ?? 0
  );
  let targetHandNumber = highlightIdx + 1;

  const HAND_EVENT_TYPES = new Set([
    "hand_start",
    "deal_hole_cards",
    "equity_update",
    "player_action",
    "deal_community",
    "showdown",
    "hand_result",
  ]);

  const getEventHandNum = (e) => Number(e.public_payload?.hand_number ?? e.day ?? 0);
  let handEvents = allEvents.filter(
    (e) => HAND_EVENT_TYPES.has(e.event_type) && getEventHandNum(e) === targetHandNumber
  );
  if (!handEvents.length) {
    const firstStart = allEvents.find((e) => HAND_EVENT_TYPES.has(e.event_type));
    if (firstStart) {
      targetHandNumber = getEventHandNum(firstStart);
      handEvents = allEvents.filter(
        (e) => HAND_EVENT_TYPES.has(e.event_type) && getEventHandNum(e) === targetHandNumber
      );
    }
  }

  const startEvt = handEvents.find((e) => e.event_type === "hand_start");
  const dealEvt = handEvents.find((e) => e.event_type === "deal_hole_cards");
  const resultEvt = handEvents.find((e) => e.event_type === "hand_result");
  const showdownEvt = handEvents.find((e) => e.event_type === "showdown");

  const holeCardsMap = {
    ...(dealEvt?.private_payload?.hole_cards || {}),
    ...(resultEvt?.private_payload?.hole_cards || {}),
    ...(showdownEvt?.public_payload?.revealed_hands || {}),
  };

  const initialStacks = startEvt?.public_payload?.stacks || {};
  const rawPlayers =
    (Array.isArray(data.players) && data.players.length && data.players) ||
    (Array.isArray(data.result?.players) && data.result.players.length && data.result.players) ||
    Object.keys(initialStacks).map((pid) => ({ agent_id: pid, name: pid }));

  const VTUBER_IDS = new Set(["lyra", "orion", "gemma", "mistral", "qwen"]);
  const players = rawPlayers.map((p, idx) => {
    const pid = p.agent_id || p.id || `p${idx}`;
    const pidKey = String(pid).toLowerCase();
    const nameKey = String(p.name || "").toLowerCase();
    const matchedVtuberId = VTUBER_IDS.has(pidKey)
      ? pidKey
      : VTUBER_IDS.has(nameKey)
      ? nameKey
      : null;
    const accent = sanitizeAccent(p.accentCss || p.avatar_color, idx);
    return {
      agent_id: pid,
      name: p.name || pid,
      subtitle: p.model || p.provider || "AI UNIT",
      avatarType: p.avatarType || (matchedVtuberId ? "vtuber" : "anonymous"),
      vtuberManifestUrl:
        p.vtuberManifestUrl ||
        (matchedVtuberId ? `./assets/vtuber/${matchedVtuberId}/manifest.json` : undefined),
      accentHex: accent.hex,
      accentCss: accent.css,
      stack: Number(initialStacks[pid] ?? p.stack ?? 0),
      hole_cards: holeCardsMap[pid] || p.hole_cards || [],
    };
  });

  const seatIndexById = new Map(players.map((p, idx) => [p.agent_id, idx]));
  const nameById = new Map(players.map((p) => [p.agent_id, p.name]));

  const dealerId = startEvt?.public_payload?.dealer_id || startEvt?.actor_id;
  const dealerSeat = dealerId && seatIndexById.has(dealerId) ? seatIndexById.get(dealerId) : 0;

  const blindsObj = startEvt?.public_payload?.blinds;
  const sbVal = blindsObj?.sb ?? blindsObj?.small_blind ?? 100;
  const bbVal = blindsObj?.bb ?? blindsObj?.big_blind ?? 200;
  const blindsText = typeof blindsObj === "string" ? blindsObj : `${sbVal} / ${bbVal}`;

  const steps = [];
  let lastEquities = {};
  let lastRanks = {};

  for (const evt of handEvents) {
    const pub = evt.public_payload || {};
    const type = evt.event_type;

    if (pub.equities && Object.keys(pub.equities).length) {
      lastEquities = { ...pub.equities };
    }
    if (pub.hand_ranks_ja && Object.keys(pub.hand_ranks_ja).length) {
      lastRanks = { ...pub.hand_ranks_ja };
    }

    if (type === "hand_start") {
      continue;
    }

    if (type === "equity_update") {
      if (steps.length > 0) {
        const prev = steps[steps.length - 1];
        prev.equities = { ...lastEquities };
        prev.hand_ranks_ja = { ...lastRanks };
      }
      continue;
    }

    const foldedList = normalizeFoldedList(pub.folded);
    const betsByPlayer = pub.bets && typeof pub.bets === "object" ? { ...pub.bets } : {};
    const seatBets = mapPlayerBetsToSeats(betsByPlayer, seatIndexById);
    const stacks = pub.stacks ? { ...pub.stacks } : {};
    const board = Array.isArray(pub.board) ? pub.board.slice() : [];
    const pot = Number(pub.pot ?? 0);
    const street = String(pub.street || evt.phase || "PREFLOP").toUpperCase();

    if (type === "deal_hole_cards") {
      steps.push({
        street: "PREFLOP",
        street_ja: STREET_JA_MAP.PREFLOP,
        mood: "standard",
        camera: "wide",
        actor_id: dealerId || players[0]?.agent_id || null,
        action: null,
        action_label: null,
        pot,
        board,
        stacks,
        bets: seatBets,
        bets_by_player: betsByPlayer,
        equities: { ...lastEquities },
        hand_ranks_ja: { ...lastRanks },
        folded: foldedList,
        expressions: {},
        commentary: `ハンド #${targetHandNumber} 開始。ブラインド ${blindsText}、各プレイヤーに手札が配られた。`,
      });
      continue;
    }

    if (type === "player_action") {
      const actorId = pub.actor_id || evt.actor_id;
      const actorName = nameById.get(actorId) || actorId || "PLAYER";
      const rawAct = String(pub.action || "").toLowerCase();
      const actUpper = rawAct.toUpperCase();
      const amount = Number(pub.bet_to || pub.amount || pub.added || 0);
      const isAllIn = rawAct === "all_in" || Boolean(pub.all_in?.[actorId]);

      let actionLabel = actUpper;
      let commentary = `${actorName}がアクション。`;
      if (isAllIn) {
        actionLabel = amount > 0 ? `ALL-IN ${amount.toLocaleString("en-US")}` : "ALL-IN";
        commentary = `${actorName}が全額オールイン（${amount.toLocaleString("en-US")}）を叩きつけた！`;
      } else if (rawAct === "raise") {
        actionLabel = `RAISE ${amount.toLocaleString("en-US")}`;
        commentary = `${actorName}が${amount.toLocaleString("en-US")}へ強気にレイズ！`;
      } else if (rawAct === "bet") {
        actionLabel = `BET ${amount.toLocaleString("en-US")}`;
        commentary = `${actorName}が${amount.toLocaleString("en-US")}をベット。`;
      } else if (rawAct === "call") {
        actionLabel = amount > 0 ? `CALL ${amount.toLocaleString("en-US")}` : "CALL";
        commentary = `${actorName}がコールで応戦。ポットは${pot.toLocaleString("en-US")}へ。`;
      } else if (rawAct === "check") {
        actionLabel = "CHECK";
        commentary = `${actorName}はチェックを選択。`;
      } else if (rawAct === "fold") {
        actionLabel = "FOLD";
        commentary = `${actorName}はフォールドで降りた。`;
      }

      const mood = isAllIn
        ? "all_in"
        : rawAct === "raise" || rawAct === "bet" || pot >= bbVal * 10
          ? "tension"
          : "standard";
      const camera = isAllIn || rawAct === "raise" || rawAct === "bet" ? "focus" : "wide";
      const expressions = {};
      if (actorId) {
        expressions[actorId] = isAllIn
          ? "all_in"
          : rawAct === "fold"
            ? "folded"
            : rawAct === "raise" || rawAct === "bet"
              ? "confident"
              : "thinking";
      }

      steps.push({
        street,
        street_ja: isAllIn ? `${STREET_JA_MAP[street] || street} — ALL-IN!` : (STREET_JA_MAP[street] || street),
        mood,
        camera,
        cutin: isAllIn ? { text: `ALL-IN!! ${amount.toLocaleString("en-US")}`, tone: "danger" } : null,
        shake: isAllIn ? 0.22 : 0,
        actor_id: actorId,
        action: isAllIn ? "ALL-IN" : actUpper,
        action_label: actionLabel,
        pot,
        board,
        stacks,
        bets: seatBets,
        bets_by_player: betsByPlayer,
        equities: { ...lastEquities },
        hand_ranks_ja: { ...lastRanks },
        folded: foldedList,
        expressions,
        commentary,
      });
      continue;
    }

    if (type === "deal_community") {
      const streetJa = STREET_JA_MAP[street] || street;
      steps.push({
        street,
        street_ja: streetJa,
        mood: "tension",
        camera: "board",
        actor_id: null,
        action: null,
        action_label: null,
        pot,
        board,
        stacks,
        bets: seatBets,
        bets_by_player: betsByPlayer,
        equities: { ...lastEquities },
        hand_ranks_ja: { ...lastRanks },
        folded: foldedList,
        expressions: {},
        commentary: `${streetJa}が開かれた：${formatCardsInline(board)}`,
      });
      continue;
    }

    if (type === "showdown") {
      const payouts = pub.payouts || {};
      const sortedWinners = Object.entries(payouts)
        .filter(([, amt]) => Number(amt) > 0)
        .sort((a, b) => Number(b[1]) - Number(a[1]))
        .map(([pid]) => pid);
      const revealedIds = Object.keys(pub.revealed_hands || {});
      const primaryId = sortedWinners[0] || revealedIds[0] || null;
      const secondaryId = revealedIds.find((pid) => pid !== primaryId) || null;
      steps.push({
        street: "SHOWDOWN",
        street_ja: STREET_JA_MAP.SHOWDOWN,
        mood: "showdown",
        camera: "duel",
        cutin: { text: "SHOWDOWN", tone: "gold" },
        shake: 0.14,
        actor_id: primaryId,
        target_id: secondaryId,
        action: "SHOWDOWN",
        action_label: "SHOWDOWN",
        pot,
        board,
        stacks,
        bets: seatBets,
        bets_by_player: betsByPlayer,
        equities: { ...lastEquities },
        hand_ranks_ja: { ...lastRanks },
        folded: foldedList,
        expressions: primaryId ? { [primaryId]: "confident" } : {},
        commentary: `ショーダウン突入！ボード ${formatCardsInline(board)} で決着の時。`,
      });
      continue;
    }

    if (type === "hand_result") {
      const winners = Array.isArray(pub.winners) ? pub.winners : [];
      const winnerId = winners[0] || pub.actor_id || evt.actor_id || null;
      const winnerName = nameById.get(winnerId) || winnerId || "WINNER";
      const potAwarded = Number(pub.pot_awarded ?? pub.amount ?? pot);
      const winHandJa = pub.winning_hand_ja || lastRanks[winnerId] || "";
      const opponentId = players.find((p) => p.agent_id !== winnerId && !foldedList.includes(p.agent_id))?.agent_id || null;
      const winCommentary = winHandJa
        ? `${winnerName}が「${winHandJa}」で${potAwarded.toLocaleString("en-US")}ポットを獲得！`
        : `${winnerName}が${potAwarded.toLocaleString("en-US")}ポットを獲得！`;

      steps.push({
        street: "SHOWDOWN",
        street_ja: STREET_JA_MAP.HAND_RESULT,
        mood: "winner",
        camera: "duel",
        actor_id: winnerId,
        target_id: opponentId,
        action: "WINNER",
        action_label: winHandJa || "POT WIN",
        pot: potAwarded,
        board,
        stacks,
        bets: {},
        bets_by_player: {},
        equities: { ...lastEquities },
        hand_ranks_ja: { ...lastRanks },
        folded: foldedList,
        expressions: winnerId ? { [winnerId]: "winner" } : {},
        commentary: winCommentary,
      });
    }
  }

  return {
    match_id: data.match_id || "agl_poker_eventlog",
    game: "nlhe_poker",
    blinds: blindsText,
    hand_number: targetHandNumber,
    dealer_seat: dealerSeat,
    players,
    steps,
  };
}

function selectFeaturedDuelists(players, step) {
  if (!players.length) return [];
  if (players.length === 1) return [players[0]];

  const foldedSet = new Set(step.folded || []);
  const byId = new Map(players.map((p, idx) => [p.agent_id, { player: p, seatIdx: idx }]));
  const eqOf = (pid) => Number(step.equities?.[pid] ?? -1);
  const betOf = (pid, seatIdx) =>
    Number(step.bets_by_player?.[pid] ?? step.bets?.[seatIdx] ?? step.bets?.[pid] ?? 0);
  const stackOf = (pid, fallback) => Number(step.stacks?.[pid] ?? fallback ?? 0);

  const active = players.filter((p) => !foldedSet.has(p.agent_id));
  const pool = active.length >= 2 ? active : players;

  let first = null;
  if (step.actor_id && byId.has(step.actor_id)) {
    const actorEntry = byId.get(step.actor_id).player;
    if (!foldedSet.has(actorEntry.agent_id) || active.length < 2) {
      first = actorEntry;
    }
  }
  if (!first) {
    first = [...pool].sort((a, b) => eqOf(b.agent_id) - eqOf(a.agent_id))[0];
  }

  let second = null;
  if (step.target_id && step.target_id !== first.agent_id && byId.has(step.target_id)) {
    second = byId.get(step.target_id).player;
  }
  if (!second) {
    const candidates = pool.filter((p) => p.agent_id !== first.agent_id);
    candidates.sort((a, b) => {
      const eqDiff = eqOf(b.agent_id) - eqOf(a.agent_id);
      if (Math.abs(eqDiff) > 0.05) return eqDiff;
      const seatA = byId.get(a.agent_id).seatIdx;
      const seatB = byId.get(b.agent_id).seatIdx;
      const betDiff = betOf(b.agent_id, seatB) - betOf(a.agent_id, seatA);
      if (betDiff !== 0) return betDiff;
      return stackOf(b.agent_id, b.stack) - stackOf(a.agent_id, a.stack);
    });
    second = candidates[0] || players.find((p) => p.agent_id !== first.agent_id);
  }

  const pair = [first, second].filter(Boolean);
  pair.sort((a, b) => byId.get(a.agent_id).seatIdx - byId.get(b.agent_id).seatIdx);
  return pair;
}

function renderHoleCardEl(code, faceUp) {
  const card = document.createElement("div");
  if (!faceUp || !code || code.length < 2) {
    card.className = "hud-card card-back";
    card.textContent = "AGL";
    return card;
  }
  const rank = code[0] === "T" ? "10" : code[0].toUpperCase();
  const suitKey = code[1].toLowerCase();
  const meta = SUIT_META[suitKey] || { sym: suitKey, red: false };
  card.className = `hud-card ${meta.red ? "suit-red" : "suit-dark"}`;

  const rankEl = document.createElement("span");
  rankEl.className = "hud-card-rank";
  rankEl.textContent = rank;

  const suitEl = document.createElement("span");
  suitEl.className = "hud-card-suit";
  suitEl.textContent = meta.sym;

  card.append(rankEl, suitEl);
  return card;
}

function renderScorebug(players, step, duelists) {
  if (!el.duelScorebug) return;
  if (duelists.length < 2) {
    el.duelScorebug.style.display = "none";
    return;
  }
  el.duelScorebug.style.display = "";

  const foldedSet = new Set(step.folded || []);
  const seatIndexById = new Map(players.map((p, idx) => [p.agent_id, idx]));

  const eqRaw = duelists.map((p) => {
    const val = step.equities?.[p.agent_id];
    return typeof val === "number" && Number.isFinite(val) ? Math.max(0, val) : null;
  });

  const eqDisplay = [
    eqRaw[0] !== null ? eqRaw[0] : 50,
    eqRaw[1] !== null ? eqRaw[1] : 50,
  ];
  const eqSum = eqDisplay[0] + eqDisplay[1];
  const barWidths = eqSum > 0
    ? [(eqDisplay[0] / eqSum) * 100, (eqDisplay[1] / eqSum) * 100]
    : [50, 50];

  const barColors = [
    duelists[0].accentCss || "#1D5BFF",
    duelists[1].accentCss || "#D92D3E",
  ];
  if (barColors[0].toLowerCase() === barColors[1].toLowerCase()) {
    barColors[1] = "#D92D3E";
  }

  duelists.forEach((p, i) => {
    const ui = el.duelSlots[i];
    if (!ui || !ui.slot) return;

    const seatIdx = seatIndexById.get(p.agent_id);
    const isFolded = foldedSet.has(p.agent_id);
    const isActor = step.actor_id === p.agent_id;
    const stackVal = Number(step.stacks?.[p.agent_id] ?? p.stack ?? 0);
    const betVal = Number(step.bets_by_player?.[p.agent_id] ?? step.bets?.[seatIdx] ?? 0);

    ui.slot.classList.toggle("is-actor", isActor);
    ui.slot.classList.toggle("is-folded", isFolded);
    ui.dot.style.background = barColors[i];
    ui.name.textContent = p.name || p.agent_id;
    ui.stack.textContent = stackVal.toLocaleString("en-US");

    if (stackVal === 0 && !isFolded && (betVal > 0 || step.mood === "all_in")) {
      ui.bet.textContent = "ALL-IN";
      ui.bet.classList.add("is-allin");
    } else if (betVal > 0) {
      ui.bet.textContent = `BET ${betVal.toLocaleString("en-US")}`;
      ui.bet.classList.remove("is-allin");
    } else {
      ui.bet.textContent = "";
      ui.bet.classList.remove("is-allin");
    }

    ui.cards.replaceChildren();
    const cards = (p.hole_cards || []).slice(0, 2);
    const showFace = Boolean(showHoleCards && !isFolded);
    if (cards.length) {
      cards.forEach((code) => ui.cards.appendChild(renderHoleCardEl(code, showFace)));
    } else {
      ui.cards.appendChild(renderHoleCardEl(null, false));
      ui.cards.appendChild(renderHoleCardEl(null, false));
    }

    ui.rank.textContent = isFolded
      ? "フォールド"
      : (step.hand_ranks_ja?.[p.agent_id] || "—");

    ui.eqVal.textContent = `${eqDisplay[i].toFixed(1)}%`;
    ui.eqFill.style.width = `${barWidths[i].toFixed(2)}%`;
    ui.eqFill.style.background = barColors[i];
  });
}

function applyHeadsUpCamera({ duelists, actorPos, targetPos, portrait }) {
  const posA = duelists[0] ? arena.getAvatar(duelists[0].agent_id)?.getWorldPosition() : actorPos;
  const posB = duelists[1] ? arena.getAvatar(duelists[1].agent_id)?.getWorldPosition() : targetPos;

  if (posA && posB) {
    const mid = posA.clone().add(posB).multiplyScalar(0.5);
    const axis = posB.clone().sub(posA).setY(0);
    if (axis.lengthSq() < 0.01) axis.set(1, 0, 0);
    const perp = new THREE.Vector3(-axis.z, 0, axis.x).normalize();
    if (perp.z < 0) perp.negate();
    const dist = portrait ? 5.8 : 5.0;
    const camPos = mid.clone().addScaledVector(perp, dist).setY(portrait ? 3.8 : 3.0);
    const lookTarget = mid.clone().multiplyScalar(0.38).setY(portrait ? 0.58 : 0.48);
    arena.setCamera(camPos, lookTarget);
    return;
  }

  if (actorPos) {
    const dir = actorPos.clone().setY(0).normalize();
    const camPos = actorPos
      .clone()
      .addScaledVector(dir, -(portrait ? 4.8 : 4.2))
      .add(new THREE.Vector3(0, portrait ? 2.6 : 2.1, 0));
    const lookTarget = actorPos.clone().multiplyScalar(0.65).setY(1.05);
    arena.setCamera(camPos, lookTarget);
    return;
  }

  arena.setCamera(new THREE.Vector3(0, 5.4, 6.2), new THREE.Vector3(0, 0.25, 0.1));
}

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
  const adapted =
    data && data.game === "nlhe_poker" && Array.isArray(data.events)
      ? adaptEventLogToHand(data)
      : data;

  handData = adapted;
  stepIndex = 0;
  arena.clearAvatars();

  const players = adapted.players || [];
  const layout = pokerTable.getSeatLayout(players.length);
  pokerTable.setDealerSeat(adapted.dealer_seat ?? 0);

  players.forEach((p, idx) => {
    const avatar = createSeatAvatar(p);
    avatar.setSeatTransform(layout[idx].avatarPos);
    arena.registerAvatar(p.agent_id, avatar);
  });

  el.matchTitle.textContent = `AGL POKER — HAND #${adapted.hand_number ?? 1} (${adapted.blinds || "100/200"})`;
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

  // Update 2-player Precision Chamfer Scorebug
  const duelists = selectFeaturedDuelists(players, step);
  renderScorebug(players, step, duelists);

  // Focus & camera choreography
  const actorAv = step.actor_id ? arena.getAvatar(step.actor_id) : null;
  const targetAv = step.target_id ? arena.getAvatar(step.target_id) : null;
  const actorPos = actorAv ? actorAv.getWorldPosition() : null;
  const targetPos = targetAv ? targetAv.getWorldPosition() : null;
  const isPortrait = aspectMode === "9:16";

  arena.setMood(step.mood || "standard", actorPos);
  const effectiveCam =
    cameraOverride === "auto"
      ? (isPortrait ? "heads_up" : (step.camera || "wide"))
      : cameraOverride;

  if (effectiveCam === "heads_up") {
    applyHeadsUpCamera({ duelists, actorPos, targetPos, portrait: isPortrait });
  } else {
    arena.applyCameraPreset(effectiveCam, {
      actorPos,
      targetPos,
      portrait: isPortrait,
    });
  }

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
const CAM_CYCLE = ["auto", "wide", "board", "focus", "duel", "heads_up"];
el.cameraBtn.addEventListener("click", () => {
  const next = CAM_CYCLE[(CAM_CYCLE.indexOf(cameraOverride) + 1) % CAM_CYCLE.length];
  cameraOverride = next;
  el.cameraBtn.textContent = `カメラ: ${next.toUpperCase()}`;
  renderStep(stepIndex);
});

function syncAspectClasses() {
  const isPortrait = aspectMode === "9:16";
  viewport.classList.toggle("shorts", isPortrait);
  viewport.classList.toggle("ratio-9-16", isPortrait);
}

el.aspectBtn.addEventListener("click", () => {
  aspectMode = aspectMode === "16:9" ? "9:16" : "16:9";
  syncAspectClasses();
  el.aspectBtn.textContent = `画面比: ${aspectMode}`;
  resizeViewport();
  renderStep(stepIndex);
});

el.cardsBtn.addEventListener("click", () => {
  showHoleCards = !showHoleCards;
  el.cardsBtn.textContent = `手札公開: ${showHoleCards ? "ON" : "OFF"}`;
  renderStep(stepIndex);
});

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
    syncAspectClasses();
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

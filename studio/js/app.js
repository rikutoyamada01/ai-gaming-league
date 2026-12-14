import * as THREE from "three";
import { TabletopAvatar, ROLE_META } from "./archive/avatar.js";
import { LayeredAvatar25D } from "./archive/avatar_25d.js";
import { TabletopStudioScene } from "./scene.js";
import { GameSFX } from "./sfx.js";

const PHASE_JA = {
  SETUP: "試合開始",
  DAY_DISCUSSION: "昼の議論",
  DAY_VOTE: "投票タイム",
  DAY_RESULT: "追放・遺言",
  NIGHT_ACTION: "夜の行動",
  NIGHT_RESULT: "夜明け",
  GAME_OVER: "試合決着",
};

const WINNER_JA = {
  werewolf: "人狼陣営",
  wolves: "人狼陣営",
  villager: "市民陣営",
  villagers: "市民陣営",
  human: "市民陣営",
};

const canvas = document.getElementById("glCanvas");
const viewport = document.getElementById("viewport");
const studio = new TabletopStudioScene(canvas);
const sfx = new GameSFX();

let matchData = null;
let avatars = {};
let avatarList = [];
let cursor = 0;
let showSecrets = true;
let avatarMode = "3D"; // Flagship 3D characters by default! ("3D" | "2.5D")
let subtitleMode = "all"; // "all" | "public" | "off"
let aspectMode = "16:9";
let cameraPreset = "auto"; // "auto" | "wide" | "closeup" | "duel" | "top"
let cameraPresetActorId = null;
let cameraPresetTargetId = null;
let playTimer = null;
let cutinTimeout = null;
let typeTimer = null;

const SUBTITLE_MODES = [
  { key: "all", label: "字幕: 全表示" },
  { key: "public", label: "表のみ" },
  { key: "off", label: "字幕OFF(実況録画)" },
];

function roleToJa(roleKey, fallback = "") {
  if (!roleKey) return fallback;
  return ROLE_META[String(roleKey).toLowerCase()]?.ja || fallback || String(roleKey);
}

/**
 * Infer public CO claim role from explicit fields or Japanese speech keywords.
 */
function extractCOClaim(ev) {
  const pub = ev.public_payload || {};
  const explicit = pub.claim_role || pub.co_role;
  if (explicit && explicit !== "none" && explicit !== "villager") {
    return String(explicit).toLowerCase();
  }
  const stance = String(pub.stance || "").toUpperCase();
  if (stance === "CO_SEER") return "seer";
  if (stance === "CO_MEDIUM") return "medium";
  if (stance === "CO_KNIGHT") return "knight";

  const txt = String(pub.message || pub.text || "");
  if (!txt) return null;
  // Require first-person or explicit self-declaration so quoting another player's CO doesn't false-trigger
  if (/(?:私|俺|僕|自分)(?:は|が|こそ)?(?:真の)?占い師|^(?:まず|ここで)?占い師?\s*CO|占い師?\s*CO(?:します|する|だ|です)/.test(txt)) return "seer";
  if (/(?:私|俺|僕|自分)(?:は|が|こそ)?(?:真の)?霊媒師|^(?:まず|ここで)?霊媒師?\s*CO|霊媒師?\s*CO(?:します|する|だ|です)/.test(txt)) return "medium";
  if (/(?:私|俺|僕|自分)(?:は|が|こそ)?(?:真の)?騎士|^(?:まず|ここで)?騎士\s*CO|騎士\s*CO(?:します|する|だ|です)/.test(txt)) return "knight";
  return null;
}

/**
 * Normalizes both v1 (agl_werewolf_s3030.json) and v2 (7-8p multi-day schema)
 * without altering event count or 0-based event indices.
 */
function normalizeMatchData(raw) {
  if (!raw || typeof raw !== "object") return raw;

  const rolesMap = raw.roles || raw.metadata?.roles || {};
  const rawPlayers = raw.metadata?.players || raw.players || [];

  const players = rawPlayers.map((p, idx) => {
    const agentId = p.agent_id || p.id || `p${idx + 1}`;
    const role = (p.role || rolesMap[agentId] || rolesMap[p.name] || "villager").toLowerCase();
    return {
      agent_id: agentId,
      name: p.name || agentId,
      model: p.model || "",
      role,
      role_ja: p.role_ja || roleToJa(role),
      avatar_color: p.avatar_color || null,
      seat: p.seat ?? idx,
      persona: p.persona || "",
    };
  });

  const nameById = {};
  const idByName = {};
  for (const p of players) {
    nameById[p.agent_id] = p.name;
    idByName[p.name.toLowerCase()] = p.agent_id;
    idByName[p.agent_id.toLowerCase()] = p.agent_id;
  }

  const resolvePid = (val) => {
    if (!val) return null;
    const key = String(val).trim().toLowerCase();
    return idByName[key] || val;
  };

  const rawEvents = raw.events || [];
  let inferredDay = 0;

  const events = rawEvents.map((e, idx) => {
    const typeRaw = e.event_type || e.type || "unknown";
    const payload = e.payload || {};
    const pub = { ...(e.public_payload || {}), ...(!e.private ? payload : {}) };
    const priv = { ...(e.private_payload || {}), ...(e.private ? payload : {}) };

    if (e.day !== undefined && e.day !== null) inferredDay = Number(e.day);
    else if (payload.day !== undefined && payload.day !== null) inferredDay = Number(payload.day);

    const actorId = resolvePid(e.actor_id ?? e.actor ?? pub.actor_id ?? priv.actor_id ?? null);

    // Map v2 event aliases to unified event_type
    let eventType = typeRaw;
    if (typeRaw === "vote_cast") eventType = "vote";
    else if (typeRaw === "night_kill") eventType = "night_victim";
    else if (typeRaw === "divine_result") eventType = "divine";
    else if (typeRaw === "game_over") eventType = "match_end";

    // Normalize speech fields
    if (eventType === "speak" || eventType === "last_words") {
      if (!pub.message && (pub.text || payload.text)) pub.message = pub.text || payload.text;
      if (!priv.thought && (priv.inner_thought || payload.inner_thought || e.inner_thought)) {
        priv.thought = priv.inner_thought || payload.inner_thought || e.inner_thought;
      }
      const accuse = resolvePid(pub.suspect_id || pub.accuse_target || payload.accuse_target || null);
      if (accuse) {
        pub.suspect_id = accuse;
        pub.suspect_name = pub.suspect_name || nameById[accuse] || accuse;
      }
      if (!pub.claim_role && payload.claim_role) pub.claim_role = payload.claim_role;
      const co = extractCOClaim({ public_payload: pub });
      if (co && !pub.stance) {
        pub.stance = `CO_${co.toUpperCase()}`;
        pub.stance_ja = ROLE_META[co]?.coLabel || `${co}CO`;
      } else if (accuse && !pub.stance) {
        pub.stance = "ACCUSE";
        pub.stance_ja = `追及 → ${pub.suspect_name}`;
      }
    } else if (eventType === "vote") {
      const targetId = resolvePid(pub.target_id || pub.target || payload.target || null);
      if (targetId) {
        pub.target_id = targetId;
        pub.target_name = pub.target_name || nameById[targetId] || targetId;
      }
      if (!pub.reason && (pub.text || payload.reason || payload.text)) {
        pub.reason = pub.text || payload.reason || payload.text;
      }
      if (!priv.thought && (payload.inner_thought || priv.inner_thought)) {
        priv.thought = payload.inner_thought || priv.inner_thought;
      }
    } else if (eventType === "vote_tally") {
      const rawVotes = pub.votes || payload.votes || {};
      const normVotes = {};
      for (const [k, v] of Object.entries(rawVotes)) {
        const vPid = resolvePid(k);
        const tPid = resolvePid(v);
        if (vPid && tPid) normVotes[vPid] = tPid;
      }
      pub.votes = normVotes;
      pub.vote_counts = pub.vote_counts || payload.vote_counts || payload.tally || {};
    } else if (eventType === "exile") {
      const exId = resolvePid(pub.exiled_id || pub.exiled || pub.target || payload.exiled || payload.target || null);
      if (exId) {
        pub.exiled_id = exId;
        pub.exiled_name = pub.exiled_name || nameById[exId] || exId;
      }
    } else if (eventType === "night_victim") {
      const vicId = resolvePid(pub.victim_id || pub.target || payload.target || null);
      if (vicId) {
        pub.victim_id = vicId;
        pub.victim_name = pub.victim_name || nameById[vicId] || vicId;
      }
    } else if (eventType === "guard_success") {
      const targetId = resolvePid(pub.target_id || pub.target || payload.target || null);
      const knightId = resolvePid(pub.knight_id || pub.knight || payload.knight || actorId || null);
      if (targetId) {
        pub.target_id = targetId;
        pub.target_name = pub.target_name || nameById[targetId] || targetId;
      }
      if (knightId) {
        pub.knight_id = knightId;
        pub.knight_name = pub.knight_name || nameById[knightId] || knightId;
      }
      pub.message = pub.message || pub.text || payload.text || `騎士の護衛成功！ ${pub.target_name || ""} が襲撃から守られました！`;
    } else if (eventType === "guard_action") {
      const targetId = resolvePid(priv.target_id || priv.target || payload.target || null);
      if (targetId) {
        priv.target_id = targetId;
        priv.target_name = priv.target_name || nameById[targetId] || targetId;
      }
      if (!priv.thought && (priv.inner_thought || payload.inner_thought)) {
        priv.thought = priv.inner_thought || payload.inner_thought;
      }
    } else if (eventType === "divine" || eventType === "medium_result") {
      const targetId = resolvePid(priv.target_id || priv.target || payload.target || null);
      if (targetId) {
        priv.target_id = targetId;
        priv.target_name = priv.target_name || nameById[targetId] || targetId;
      }
      if (!priv.result_ja && typeof (priv.is_wolf ?? payload.is_wolf) === "boolean") {
        const isWolf = priv.is_wolf ?? payload.is_wolf;
        priv.result_ja = isWolf ? "黒（人狼）" : "白（人間）";
      }
    } else if (eventType === "wolf_chat" || eventType === "wolf_attack") {
      const targetId = resolvePid(priv.target_id || priv.target || payload.target || null);
      if (targetId) {
        priv.target_id = targetId;
        priv.target_name = priv.target_name || nameById[targetId] || targetId;
      }
      if (!priv.message && (priv.text || payload.text || payload.inner_thought)) {
        priv.message = priv.text || payload.text || payload.inner_thought;
      }
    } else if (eventType === "match_end") {
      const w = pub.winner || raw.winner || raw.metadata?.winner || "";
      pub.winner = w;
      pub.winner_ja = pub.winner_ja || raw.metadata?.winner_ja || WINNER_JA[String(w).toLowerCase()] || String(w);
      if (!pub.all_roles) {
        const allRoles = {};
        for (const pl of players) allRoles[pl.name] = pl.role_ja;
        pub.all_roles = allRoles;
      }
    }

    // Infer phase if omitted
    let phase = e.phase;
    if (!phase) {
      if (eventType === "match_start" || eventType === "role_assigned") phase = "SETUP";
      else if (eventType === "speak") phase = "DAY_DISCUSSION";
      else if (eventType === "vote" || eventType === "vote_tally") phase = "DAY_VOTE";
      else if (eventType === "exile" || eventType === "last_words") phase = "DAY_RESULT";
      else if (["wolf_chat", "wolf_attack", "divine", "medium_result", "guard_action"].includes(eventType)) phase = "NIGHT_ACTION";
      else if (["night_victim", "guard_success"].includes(eventType)) phase = "NIGHT_RESULT";
      else if (eventType === "match_end") phase = "GAME_OVER";
      else phase = "DAY_DISCUSSION";
    }

    return {
      ...e,
      seq: e.seq ?? idx,
      day: inferredDay,
      phase,
      event_type: eventType,
      actor_id: actorId,
      public_payload: pub,
      private_payload: priv,
    };
  });

  return {
    ...raw,
    match_id: raw.match_id || `${raw.game || "agl_werewolf"}_s${raw.seed ?? 0}`,
    metadata: {
      ...(raw.metadata || {}),
      players,
      winner: raw.metadata?.winner || raw.winner,
      winner_ja: raw.metadata?.winner_ja || WINNER_JA[String(raw.winner || "").toLowerCase()] || raw.winner,
    },
    events,
  };
}

function clearAvatars() {
  for (const av of avatarList) {
    studio.scene.remove(av.root);
    if (typeof av.dispose === "function") av.dispose();
  }
  avatars = {};
  avatarList = [];
}

function buildAvatars() {
  clearAvatars();
  if (!matchData) return;

  const players = matchData.metadata.players;
  const radius = TabletopStudioScene.getSeatRadius(players.length);
  const AvatarClass = avatarMode === "2.5D" ? LayeredAvatar25D : TabletopAvatar;

  players.forEach((p, idx) => {
    const angle = (idx / players.length) * Math.PI * 2 - Math.PI / 2;
    const pos = new THREE.Vector3(Math.cos(angle) * radius, 0, Math.sin(angle) * radius);
    const av = new AvatarClass(p, idx, pos);
    av.setShowRole(showSecrets);
    // Slightly compact nameplate width on 8-player tables so neighbors stay crisp
    if (players.length >= 8 && av.plateGroup) {
      av.plateGroup.scale.setScalar(0.92);
    }
    avatars[p.agent_id] = av;
    avatarList.push(av);
    studio.scene.add(av.root);
  });
}

function loadMatch(raw) {
  matchData = normalizeMatchData(raw);
  cursor = 0;
  buildAvatars();

  const pCount = matchData.metadata.players.length;
  document.getElementById("matchTitle").textContent = `${matchData.match_id} // ${pCount}P WEREWOLF`;
  applyCursor(false, { snap: true });
}

function showCutIn(text, style = "") {
  if (subtitleMode === "off" || document.body.classList.contains("rec-mode") || document.body.classList.contains("hud-off")) {
    return;
  }
  const wrap = document.getElementById("cutinWrap");
  const bar = document.getElementById("cutinBar");
  bar.textContent = text;
  bar.className = "cutin-bar" + (style ? ` ${style}` : "");
  wrap.classList.add("show");
  clearTimeout(cutinTimeout);
  cutinTimeout = setTimeout(() => wrap.classList.remove("show"), 1350);
}

function typeText(el, fullText) {
  clearInterval(typeTimer);
  const text = String(fullText || "");
  el.textContent = "";
  let i = 0;
  const step = Math.max(1, Math.ceil(text.length / 26));
  typeTimer = setInterval(() => {
    i += step;
    el.textContent = text.slice(0, i);
    if (i >= text.length) clearInterval(typeTimer);
  }, 18);
}

function findAvatarByIdOrName(idOrName) {
  if (!idOrName) return null;
  if (avatars[idOrName]) return avatars[idOrName];
  const lower = String(idOrName).trim().toLowerCase();
  return avatarList.find(
    (av) => av.meta.agent_id.toLowerCase() === lower || av.meta.name.toLowerCase() === lower
  ) || null;
}

/**
 * Precision camera framing calibrated for both 16:9 (Mode A) and 9:16 (Mode B, 1080x1920).
 * In 9:16 closeup/duel, character head-to-table + full wooden nameplate sit inside y = 200..1120
 * (zero empty top void, zero clipped bottom nameplate, clear of y >= 1130 captions!).
 */
function applyCameraPresetGeometry(preset, actorAv = null, targetAv = null) {
  const isShorts = aspectMode === "9:16";
  const playerCount = matchData?.metadata?.players?.length || 7;
  const seatR = TabletopStudioScene.getSeatRadius(playerCount);

  if (preset === "closeup" && actorAv) {
    const radial = actorAv.seatPos.clone().normalize();
    const inward = radial.clone().negate();
    const right = new THREE.Vector3(-radial.z, 0, radial.x);

    if (isShorts) {
      // Mode B 9:16 Hero Framing: fov=44°, distance ~5.35m, calibrated pitch
      // Places full 3D character (even tall hats!) + full wooden nameplate squarely in y = 215..1095
      // Leaving y = 0..165 100% clear for top brand bar and y = 1130..1450 100% clear for captions!
      const camPos = actorAv.seatPos.clone()
        .addScaledVector(inward, 5.35)
        .addScaledVector(right, 0.24)
        .setY(1.56);
      const lookAt = actorAv.seatPos.clone()
        .addScaledVector(inward, 0.25)
        .setY(0.46);
      studio.setCamera(camPos, lookAt);
    } else {
      // 16:9 Cinematic Medium Close-up
      const camPos = actorAv.seatPos.clone()
        .addScaledVector(inward, 3.55)
        .addScaledVector(right, 0.48)
        .setY(1.58);
      const lookAt = actorAv.seatPos.clone().setY(0.78);
      studio.setCamera(camPos, lookAt);
    }
    return;
  }

  if (preset === "duel" && actorAv && targetAv && actorAv !== targetAv) {
    const aPos = actorAv.seatPos;
    const tPos = targetAv.seatPos;
    const dir = tPos.clone().sub(aPos).normalize();
    let side = new THREE.Vector3(-dir.z, 0, dir.x);
    // Pick the outward-facing shoulder of actorAv so camera looks over actor's shoulder at targetAv!
    if (aPos.clone().add(side).lengthSq() < aPos.clone().sub(side).lengthSq()) {
      side.negate();
    }

    if (isShorts) {
      // Over-the-shoulder two-shot along accusation vector so BOTH players fit inside narrow 9:16 FOV!
      const camPos = aPos.clone()
        .addScaledVector(dir, -1.75)
        .addScaledVector(side, 1.35)
        .setY(1.68);
      const lookAt = tPos.clone().lerp(aPos, 0.24).setY(0.46);
      studio.setCamera(camPos, lookAt);
    } else {
      const camPos = aPos.clone()
        .addScaledVector(dir, -1.55)
        .addScaledVector(side, 1.45)
        .setY(1.64);
      const lookAt = tPos.clone().lerp(aPos, 0.28).setY(0.80);
      studio.setCamera(camPos, lookAt);
    }
    return;
  }

  if (preset === "top") {
    if (isShorts) {
      studio.setCamera(new THREE.Vector3(0, 12.2, 4.2), new THREE.Vector3(0, 0.1, 0.95));
    } else {
      studio.setCamera(new THREE.Vector3(0, 10.6, 4.2), new THREE.Vector3(0, 0.2, 0.15));
    }
    return;
  }

  // "wide" (Mode A 16:9 standard overview showing ALL 6-8 players, CO badges, arcs & vote tokens!)
  const wideDist = isShorts ? seatR * 3.45 : seatR * 2.82;
  const wideY = isShorts ? 6.9 : 5.35;
  if (actorAv) {
    // Position opposite the featured speaker so they face forward as the back-center hero!
    const radial = actorAv.seatPos.clone().normalize();
    const right = new THREE.Vector3(-radial.z, 0, radial.x);
    const camPos = radial.clone()
      .multiplyScalar(-wideDist)
      .addScaledVector(right, isShorts ? 0.5 : 1.15)
      .setY(wideY);
    studio.setCamera(camPos, new THREE.Vector3(0, isShorts ? 0.25 : 0.72, 0));
  } else {
    studio.setCamera(new THREE.Vector3(0, wideY, wideDist), new THREE.Vector3(0, isShorts ? 0.25 : 0.72, 0));
  }
}

function applyCursor(playSound = true, opts = {}) {
  if (!matchData) return;
  const events = matchData.events;
  const ev = events[cursor];
  if (!ev) return;

  // Replay game state up to cursor: alive map, public CO claims, vote tokens
  const alive = {};
  const coClaims = {};
  for (const p of matchData.metadata.players) {
    alive[p.agent_id] = true;
    coClaims[p.agent_id] = null;
  }
  const voteSpecs = [];
  const votePairsSeen = new Set();

  for (let i = 0; i <= cursor; i++) {
    const e = events[i];
    const ep = e.public_payload || {};
    if (e.event_type === "exile" && ep.exiled_id) {
      alive[ep.exiled_id] = false;
    } else if (e.event_type === "night_victim" && ep.victim_id) {
      alive[ep.victim_id] = false;
    }

    if (e.event_type === "speak" && e.actor_id) {
      const claim = extractCOClaim(e);
      if (claim) coClaims[e.actor_id] = claim;
    }

    const showVotes = ev.phase === "DAY_VOTE" || ev.event_type === "exile" || ev.event_type === "vote_tally";
    if (showVotes && e.day === ev.day) {
      if (e.event_type === "vote" && e.actor_id && ep.target_id) {
        const key = `${e.actor_id}->${ep.target_id}`;
        if (!votePairsSeen.has(key)) {
          votePairsSeen.add(key);
          const voterAv = avatars[e.actor_id];
          const targetAv = avatars[ep.target_id];
          if (voterAv && targetAv) {
            voteSpecs.push({
              targetId: ep.target_id,
              targetPos: targetAv.seatPos,
              voterColorHex: voterAv.palette.hex,
            });
          }
        }
      } else if (e.event_type === "vote_tally" && ep.votes) {
        for (const [voterId, targetId] of Object.entries(ep.votes)) {
          const key = `${voterId}->${targetId}`;
          if (!votePairsSeen.has(key)) {
            votePairsSeen.add(key);
            const voterAv = avatars[voterId];
            const targetAv = avatars[targetId];
            if (voterAv && targetAv) {
              voteSpecs.push({
                targetId,
                targetPos: targetAv.seatPos,
                voterColorHex: voterAv.palette.hex,
              });
            }
          }
        }
      }
    }
  }
  studio.setVoteTokens(voteSpecs, Boolean(opts.snap));

  const actorId = ev.actor_id;
  const actorAv = actorId ? avatars[actorId] : null;
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const suspectAv = p.suspect_id ? avatars[p.suspect_id] : null;
  const guardedTargetId = ev.event_type === "guard_success" ? p.target_id : null;
  const guardedTargetAv = guardedTargetId ? avatars[guardedTargetId] : null;

  // Suspect physical arc on table
  if (ev.event_type === "speak" && actorAv && suspectAv) {
    studio.setSuspectArc(actorAv.seatPos, suspectAv.seatPos);
  } else {
    studio.setSuspectArc(null, null);
  }

  // Update all 3D avatars (collective gaze tracking, pointing, CO badges, Knight shield, emotions!)
  const centerLook = new THREE.Vector3(0, 1.15, 0);
  const focusSpeakerAv =
    actorAv ||
    (ev.event_type === "exile" && p.exiled_id ? avatars[p.exiled_id] : null) ||
    (ev.event_type === "night_victim" && p.victim_id ? avatars[p.victim_id] : null) ||
    guardedTargetAv;

  for (const av of avatarList) {
    const pid = av.meta.agent_id;
    const isSpeaker = pid === actorId;
    let mood = "neutral";

    if (isSpeaker && (p.stance === "CO_SEER" || p.stance === "CO_MEDIUM" || p.stance === "CO_KNIGHT" || p.claim_role === "seer" || p.claim_role === "medium" || p.claim_role === "knight")) {
      mood = "seer";
    } else if (isSpeaker && (p.stance === "ACCUSE" || Boolean(p.suspect_id))) {
      mood = "accuse";
    } else if (isSpeaker && ev.event_type === "last_words") {
      mood = "sad";
    } else if (isSpeaker && (ev.event_type === "wolf_chat" || ev.event_type === "wolf_attack")) {
      mood = "smug";
    } else if (ev.event_type === "speak" && pid === p.suspect_id) {
      mood = "shocked";
    } else if (ev.event_type === "guard_success" && pid === guardedTargetId) {
      mood = "seer";
    } else if (ev.event_type === "exile" && pid === p.exiled_id) {
      mood = "sad";
    }

    // Collective Gaze Tracking: everyone turns headPivot toward the active speaker (or guarded hero on guard_success)!
    let look = centerLook;
    if (ev.event_type === "guard_success" && pid === guardedTargetId) {
      look = centerLook;
    } else if (ev.event_type === "guard_success" && guardedTargetAv) {
      look = guardedTargetAv.seatPos.clone().setY(1.22);
    } else if (isSpeaker && suspectAv) {
      look = suspectAv.seatPos.clone().setY(1.22);
    } else if (focusSpeakerAv && pid !== focusSpeakerAv.meta.agent_id) {
      look = focusSpeakerAv.seatPos.clone().setY(1.22);
    }

    // For exiled last_words, let the speaker still animate upright while delivering their final line!
    const displayAlive = ev.event_type === "last_words" && isSpeaker ? true : alive[pid];

    av.setState({
      alive: displayAlive,
      speaking: isSpeaker && ["speak", "last_words", "wolf_chat", "vote"].includes(ev.event_type),
      mood,
      lookTarget: look,
      accuseTargetPos: isSpeaker && suspectAv ? suspectAv.seatPos : null,
      coRole: coClaims[pid] || null,
      guarded: Boolean(guardedTargetId && pid === guardedTargetId),
    });
  }

  // Lighting mood + Sound Effects + Cut-In
  const isShorts = aspectMode === "9:16";
  let autoPreset = "wide";
  let autoActor = actorAv;
  let autoTarget = suspectAv;

  if (ev.event_type === "speak" && actorAv) {
    studio.setMood("day");
    autoPreset = isShorts ? "closeup" : "wide";
    if (playSound) {
      if (p.stance === "CO_SEER" || p.claim_role === "seer") {
        sfx.playChime();
        studio.triggerShake(0.08);
        showCutIn("占い師 CO !!");
      } else if (p.stance === "CO_MEDIUM" || p.claim_role === "medium") {
        sfx.playChime();
        studio.triggerShake(0.08);
        showCutIn("霊媒師 CO !!");
      } else if (p.stance === "CO_KNIGHT" || p.claim_role === "knight") {
        sfx.playChime();
        studio.triggerShake(0.08);
        showCutIn("騎士 CO !!", "gold");
      } else if (p.stance === "ACCUSE" || p.suspect_id) {
        sfx.playImpact();
        studio.triggerShake(0.14);
        showCutIn(`追及 → ${p.suspect_name || ""}`, "danger");
      } else {
        sfx.playPop(actorAv.index);
      }
    }
  } else if (ev.event_type === "vote" || ev.event_type === "vote_tally") {
    studio.setMood("day");
    autoPreset = "top";
    if (playSound) sfx.playTokenDrop(0.06);
  } else if (ev.event_type === "exile") {
    const exiledAv = p.exiled_id ? avatars[p.exiled_id] : null;
    studio.setMood("spotlight", exiledAv ? exiledAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    autoActor = exiledAv;
    if (playSound) {
      sfx.playImpact();
      studio.triggerShake(0.22);
      showCutIn(`追放決定 : ${p.exiled_name || ""}`, "danger");
    }
  } else if (ev.event_type === "last_words" && actorAv) {
    studio.setMood("spotlight", actorAv.seatPos);
    autoPreset = "closeup";
    autoActor = actorAv;
    if (playSound) {
      sfx.playPop(actorAv.index);
      showCutIn("最後の遺言", "gold");
    }
  } else if (ev.event_type === "wolf_chat" || ev.event_type === "wolf_attack") {
    studio.setMood("night_wolf", actorAv ? actorAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    if (playSound) {
      sfx.playImpact();
      showCutIn("夜 ・ 人狼の密談", "danger");
    }
  } else if (ev.event_type === "divine" || ev.event_type === "medium_result") {
    studio.setMood("night_seer", actorAv ? actorAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    if (playSound) {
      sfx.playChime();
      showCutIn(ev.event_type === "medium_result" ? "夜 ・ 霊媒透視" : "夜 ・ 占い透視");
    }
  } else if (ev.event_type === "guard_action") {
    studio.setMood("gold_shield", actorAv ? actorAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    if (playSound) {
      sfx.playChime();
      showCutIn("夜 ・ 騎士の護衛", "gold");
    }
  } else if (ev.event_type === "guard_success") {
    studio.setMood("gold_shield", guardedTargetAv ? guardedTargetAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    autoActor = guardedTargetAv || actorAv;
    if (playSound) {
      sfx.playFanfare();
      studio.triggerShake(0.16);
      showCutIn(`騎士護衛成功 GJ!! (${p.target_name || ""})`, "gold");
    }
  } else if (ev.event_type === "night_victim") {
    const vicAv = p.victim_id ? avatars[p.victim_id] : null;
    studio.setMood("night_wolf", vicAv ? vicAv.seatPos : null);
    autoPreset = isShorts ? "closeup" : "wide";
    autoActor = vicAv;
    if (playSound) {
      sfx.playImpact();
      studio.triggerShake(0.2);
      showCutIn(`襲撃 : ${p.victim_name || ""}`, "danger");
    }
  } else if (ev.event_type === "match_end") {
    studio.setMood("day");
    autoPreset = "wide";
    autoActor = null;
    if (playSound) {
      sfx.playFanfare();
      showCutIn(`勝者 : ${p.winner_ja || ""}`, "gold");
    }
  } else {
    studio.setMood("day");
    autoPreset = "wide";
    autoActor = null;
  }

  // Apply either explicit cameraPreset override or event-driven autoPreset
  const effectivePreset = cameraPreset === "auto" ? autoPreset : cameraPreset;
  const effectiveActor =
    (cameraPresetActorId ? findAvatarByIdOrName(cameraPresetActorId) : null) ||
    autoActor ||
    avatarList.find((a) => a.alive) ||
    avatarList[0] ||
    null;
  const effectiveTarget =
    (cameraPresetTargetId ? findAvatarByIdOrName(cameraPresetTargetId) : null) ||
    autoTarget ||
    avatarList.find((a) => a !== effectiveActor && a.alive) ||
    null;

  applyCameraPresetGeometry(effectivePreset, effectiveActor, effectiveTarget);

  if (opts.snap) {
    studio.snapCamera(true);
  }

  updateHUD(ev, actorAv);
}

function updateHUD(ev, actorAv) {
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};

  document.getElementById("dayLabel").textContent = `DAY ${ev.day}`;
  const rnd = ev.event_type === "speak" && p.round ? ` 第${p.round}巡` : "";
  document.getElementById("phaseLabel").textContent = (PHASE_JA[ev.phase] || ev.phase) + rnd;
  document.getElementById("turnCounter").textContent = `${cursor + 1} / ${matchData.events.length}`;

  const plate = document.getElementById("speakerPlate");
  const tag = document.getElementById("actionTag");
  let speaker = "AGL";
  let plateColor = "#0f172a";
  let tagText = "";
  let tagDanger = false;
  let body = "";

  if (actorAv) {
    speaker = actorAv.meta.name;
    plateColor = actorAv.palette.css;
  }

  if (ev.event_type === "match_start") {
    speaker = "SHORT WEREWOLF";
    body = p.rule_summary || `${matchData.metadata.players.length}人制 AI人狼`;
  } else if (ev.event_type === "speak") {
    tagText = p.stance_ja || "";
    tagDanger = p.stance === "ACCUSE";
    body = p.message || "";
  } else if (ev.event_type === "vote") {
    tagText = `投票 → ${p.target_name || ""}`;
    body = p.reason || "";
  } else if (ev.event_type === "vote_tally") {
    speaker = "投票集計";
    plateColor = "#0284c7";
    tagText = "VOTE TALLY";
    body = Object.entries(p.vote_counts || {}).map(([k, v]) => `${k} ${v}票`).join(" / ");
  } else if (ev.event_type === "exile") {
    speaker = "投票結果";
    plateColor = "#e11d48";
    tagText = `${p.exiled_name || ""} 追放`;
    tagDanger = true;
    const summary = Object.entries(p.vote_counts || {}).map(([k, v]) => `${k} ${v}票`).join(" / ");
    body = `最多票により ${p.exiled_name || ""} が追放されました${summary ? `（${summary}）` : ""}`;
  } else if (ev.event_type === "last_words") {
    tagText = "最後の遺言";
    tagDanger = true;
    body = p.message || "";
  } else if (ev.event_type === "wolf_chat" || ev.event_type === "wolf_attack") {
    tagText = "人狼密談";
    tagDanger = true;
    body = showSecrets ? `${priv.message || ""}${priv.target_name ? `（襲撃案: ${priv.target_name}）` : ""}` : "夜の行動中…";
  } else if (ev.event_type === "divine") {
    tagText = "占い結果";
    body = showSecrets ? `${priv.target_name || ""} を占った結果 → 「${priv.result_ja || ""}」` : "夜の行動中…";
  } else if (ev.event_type === "medium_result") {
    tagText = "霊媒結果";
    body = showSecrets ? `追放された ${priv.target_name || ""} の霊媒結果 → 「${priv.result_ja || ""}」` : "夜の行動中…";
  } else if (ev.event_type === "guard_action") {
    tagText = "騎士護衛";
    body = showSecrets ? `${priv.target_name || ""} を今夜の襲撃から護衛します。` : "夜の行動中…";
  } else if (ev.event_type === "guard_success") {
    speaker = "護衛成功 GJ!";
    plateColor = "#d97706";
    tagText = "GUARD SAVE";
    body = p.message || `騎士の護衛により ${p.target_name || ""} が救われました！`;
  } else if (ev.event_type === "night_victim") {
    speaker = "夜明け";
    plateColor = "#e11d48";
    tagText = "襲撃発生";
    tagDanger = true;
    body = `昨夜、${p.victim_name || ""} が人狼に襲撃されました。`;
  } else if (ev.event_type === "match_end") {
    speaker = `勝者: ${p.winner_ja || ""}`;
    plateColor = "#f59e0b";
    tagText = "FINISH";
    body = Object.entries(p.all_roles || {}).map(([k, v]) => `${k}(${v})`).join("  ");
  }

  plate.textContent = speaker;
  plate.style.background = plateColor;
  tag.textContent = tagText;
  tag.style.display = tagText ? "inline-block" : "none";
  tag.className = "action-tag" + (tagDanger ? " danger" : "");

  const dock = document.getElementById("speechDock");
  if (subtitleMode === "off") {
    dock.classList.add("hidden");
  } else {
    dock.classList.remove("hidden");
  }

  const card = document.getElementById("speechCard");
  card.classList.add("pop");
  setTimeout(() => card.classList.remove("pop"), 140);
  typeText(document.getElementById("speechText"), body);

  const tStrip = document.getElementById("thoughtStrip");
  if (subtitleMode === "all" && showSecrets && priv.thought) {
    tStrip.style.display = "flex";
    document.getElementById("thoughtText").textContent = priv.thought;
  } else {
    tStrip.style.display = "none";
  }
}

function handleResize() {
  const rect = viewport.getBoundingClientRect();
  studio.resize(rect.width, rect.height);
}
window.addEventListener("resize", handleResize);

document.getElementById("prevBtn").onclick = () => { if (matchData && cursor > 0) { cursor--; applyCursor(true); } };
document.getElementById("nextBtn").onclick = () => { if (matchData && cursor < matchData.events.length - 1) { cursor++; applyCursor(true); } };
document.getElementById("avatarModeBtn").onclick = () => {
  setAvatarMode(avatarMode === "3D" ? "2.5D" : "3D");
};
document.getElementById("subtitleModeBtn").onclick = (e) => {
  const idx = SUBTITLE_MODES.findIndex((m) => m.key === subtitleMode);
  const next = SUBTITLE_MODES[(idx + 1) % SUBTITLE_MODES.length];
  setSubtitleMode(next.key);
};
document.getElementById("secretBtn").onclick = () => {
  setSecretsMode(!showSecrets);
};
document.getElementById("sfxBtn").onclick = () => {
  setMutedMode(!sfx.muted);
};
document.getElementById("aspectBtn").onclick = () => {
  setAspectMode(aspectMode === "16:9" ? "9:16" : "16:9");
};
document.getElementById("recBtn").onclick = () => {
  setRecMode(!document.body.classList.contains("rec-mode"));
};
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape" || e.key.toLowerCase() === "h") {
    setRecMode(!document.body.classList.contains("rec-mode"));
  } else if (e.key === "ArrowRight") document.getElementById("nextBtn").click();
  else if (e.key === "ArrowLeft") document.getElementById("prevBtn").click();
});
document.getElementById("playBtn").onclick = (e) => {
  if (playTimer) {
    clearInterval(playTimer); playTimer = null; e.target.textContent = "▶ 再生";
  } else {
    e.target.textContent = "⏸ 停止";
    playTimer = setInterval(() => {
      if (matchData && cursor < matchData.events.length - 1) { cursor++; applyCursor(true); }
      else { clearInterval(playTimer); playTimer = null; e.target.textContent = "▶ 再生"; }
    }, 2800);
  }
};
document.getElementById("fileInput").onchange = async (e) => {
  const f = e.target.files?.[0];
  if (f) loadMatch(JSON.parse(await f.text()));
};

function setAvatarMode(mode) {
  const raw = String(mode || "3d").toLowerCase();
  const normalized = raw === "25d" || raw === "2.5d" ? "2.5D" : "3D";
  avatarMode = normalized;
  const btn = document.getElementById("avatarModeBtn");
  if (btn) btn.textContent = avatarMode === "3D" ? "アバター: 3D" : "アバター: 2.5D";
  if (matchData) {
    buildAvatars();
    applyCursor(false, { snap: true });
  }
}

function setSubtitleMode(mode) {
  if (!["all", "public", "off"].includes(mode)) return;
  subtitleMode = mode;
  const btn = document.getElementById("subtitleModeBtn");
  const found = SUBTITLE_MODES.find((m) => m.key === subtitleMode);
  if (btn && found) {
    btn.textContent = found.label;
    btn.classList.toggle("active-mode", subtitleMode === "off");
  }
  if (matchData) applyCursor(false);
}

function setSecretsMode(val) {
  showSecrets = Boolean(val);
  const btn = document.getElementById("secretBtn");
  if (btn) btn.textContent = `役職・本音: ${showSecrets ? "ON" : "OFF"}`;
  for (const av of avatarList) av.setShowRole(showSecrets);
  if (matchData) applyCursor(false);
}

function setAspectMode(mode) {
  if (!["16:9", "9:16"].includes(mode)) return;
  aspectMode = mode;
  viewport.className = aspectMode === "9:16" ? "viewport shorts" : "viewport";
  const btn = document.getElementById("aspectBtn");
  if (btn) btn.textContent = `画面比: ${aspectMode}`;
  handleResize();
  if (matchData) applyCursor(false, { snap: true });
}

function setRecMode(enabled) {
  document.body.classList.toggle("rec-mode", Boolean(enabled));
  handleResize();
}

function setHudHidden(hidden) {
  document.body.classList.toggle("hud-off", Boolean(hidden));
}

function setMutedMode(muted) {
  sfx.muted = Boolean(muted);
  const btn = document.getElementById("sfxBtn");
  if (btn) btn.textContent = `効果音: ${sfx.muted ? "OFF" : "ON"}`;
}

function setCameraPreset(preset = "auto", actorId = null, targetId = null, opts = {}) {
  const valid = ["auto", "wide", "closeup", "duel", "top"];
  const p = String(preset || "auto").toLowerCase();
  if (!valid.includes(p)) return false;

  cameraPreset = p;
  cameraPresetActorId = actorId || null;
  cameraPresetTargetId = targetId || null;

  const snap = opts.snap !== undefined ? Boolean(opts.snap) : true;
  if (matchData) {
    if (cameraPreset === "auto") {
      applyCursor(false, { snap });
    } else {
      const ev = matchData.events[cursor];
      const fallbackActor =
        findAvatarByIdOrName(cameraPresetActorId) ||
        (ev?.actor_id ? avatars[ev.actor_id] : null) ||
        (ev?.public_payload?.exiled_id ? avatars[ev.public_payload.exiled_id] : null) ||
        (ev?.public_payload?.victim_id ? avatars[ev.public_payload.victim_id] : null) ||
        (ev?.public_payload?.target_id ? avatars[ev.public_payload.target_id] : null) ||
        avatarList.find((a) => a.alive) ||
        avatarList[0] ||
        null;
      const fallbackTarget =
        findAvatarByIdOrName(cameraPresetTargetId) ||
        (ev?.public_payload?.suspect_id ? avatars[ev.public_payload.suspect_id] : null) ||
        avatarList.find((a) => a !== fallbackActor && a.alive) ||
        null;

      if (cameraPreset === "duel" && fallbackActor && fallbackTarget) {
        studio.setSuspectArc(fallbackActor.seatPos, fallbackTarget.seatPos);
      }
      applyCameraPresetGeometry(cameraPreset, fallbackActor, fallbackTarget);
      if (snap) studio.snapCamera(true);
    }
  }
  return true;
}

let manualClock = false;
let manualElapsed = 0;

window.aglStudio = {
  get ready() { return Boolean(matchData); },
  get eventCount() { return matchData ? matchData.events.length : 0; },
  get cursor() { return cursor; },
  get avatarMode() { return avatarMode; },
  get cameraPreset() { return cameraPreset; },
  getPlayers() {
    return (matchData?.metadata?.players || []).map((p) => ({ ...p }));
  },
  getCameraState() {
    return {
      preset: cameraPreset,
      aspect: aspectMode,
      fov: studio.camera.fov,
      position: studio.camera.position.toArray(),
      target: studio.camTarget.toArray(),
    };
  },
  loadMatchData(jsonObj) {
    loadMatch(jsonObj);
    return true;
  },
  jumpTo(idx, opts = {}) {
    if (!matchData) return false;
    cursor = Math.max(0, Math.min(matchData.events.length - 1, Number(idx) || 0));
    const triggerEffects = opts.triggerEffects !== undefined ? Boolean(opts.triggerEffects) : true;
    const snap = opts.snap !== undefined ? Boolean(opts.snap) : true;
    applyCursor(triggerEffects, { snap });
    // Advance one micro-step so headPivot/arm/face updates are immediately baked into frame 0
    if (snap) {
      for (const av of avatarList) av.update(manualElapsed, 0.016, studio.camera);
      studio.snapCamera(true);
      studio.renderer.render(studio.scene, studio.camera);
    }
    return true;
  },
  setCameraPreset,
  snapCamera(snapMood = true) {
    studio.snapCamera(snapMood);
    studio.renderer.render(studio.scene, studio.camera);
    return true;
  },
  setSecrets: setSecretsMode,
  setSubtitles: setSubtitleMode,
  setAspect: setAspectMode,
  setAvatarMode,
  setRecMode,
  setHudHidden,
  setMuted: setMutedMode,
  setManualClock(enabled) {
    manualClock = Boolean(enabled);
  },
  step(dt = 1 / 30) {
    const clampedDt = Math.min(Math.max(Number(dt) || 1 / 30, 0.0001), 0.05);
    manualElapsed += clampedDt;
    for (const av of avatarList) av.update(manualElapsed, clampedDt, studio.camera);
    studio.update(clampedDt);
    return manualElapsed;
  },
  hideCutIn() {
    clearTimeout(cutinTimeout);
    const wrap = document.getElementById("cutinWrap");
    if (wrap) wrap.classList.remove("show");
  },
};

async function init() {
  const params = new URLSearchParams(window.location.search);
  const qMode = params.get("mode");
  setAvatarMode(qMode || "3d");
  const qSub = params.get("subtitles");
  if (qSub) setSubtitleMode(qSub);
  const qSecrets = params.get("secrets");
  if (qSecrets !== null) setSecretsMode(!["0", "false", "off"].includes(qSecrets.toLowerCase()));
  const qRec = params.get("rec");
  if (qRec !== null && ["1", "true", "on"].includes(qRec.toLowerCase())) setRecMode(true);
  const qHud = params.get("hud");
  if (qHud !== null && ["0", "false", "off"].includes(qHud.toLowerCase())) setHudHidden(true);
  const qAspect = params.get("aspect");
  if (qAspect) setAspectMode(qAspect);
  const qMute = params.get("mute");
  if (qMute !== null && ["1", "true", "on"].includes(qMute.toLowerCase())) setMutedMode(true);
  const qCam = params.get("cam");
  if (qCam) cameraPreset = qCam.toLowerCase();

  handleResize();
  const candidates = [
    "../matches/agl_werewolf_v2.json",
    "../matches/agl_werewolf_s3030.json",
    "../matches/agl_werewolf_s2027.json",
  ];
  const qMatch = params.get("match");
  if (qMatch) candidates.unshift(qMatch);
  for (const candidate of candidates) {
    try {
      const res = await fetch(candidate);
      if (res.ok) { loadMatch(await res.json()); break; }
    } catch (_) {}
  }

  const qEvent = params.get("event");
  if (qEvent !== null && matchData) {
    const idx = Number(qEvent);
    if (!Number.isNaN(idx)) {
      window.aglStudio.jumpTo(idx, { triggerEffects: true, snap: true });
    }
  }

  const clock = new THREE.Clock();
  function loop() {
    requestAnimationFrame(loop);
    if (manualClock) return;
    const dt = Math.min(clock.getDelta(), 0.05);
    const t = clock.elapsedTime;
    manualElapsed = t;
    for (const av of avatarList) av.update(t, dt, studio.camera);
    studio.update(dt);
  }
  loop();
}
init();

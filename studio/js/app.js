import * as THREE from "three";
import { TabletopAvatar, PLAYER_PALETTE } from "./avatar.js";
import { LayeredAvatar25D } from "./avatar_25d.js";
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

const canvas = document.getElementById("glCanvas");
const viewport = document.getElementById("viewport");
const studio = new TabletopStudioScene(canvas);
const sfx = new GameSFX();

let matchData = null;
let avatars = {};
let avatarList = [];
let cursor = 0;
let showSecrets = true;
let avatarMode = "2.5D"; // "2.5D" | "3D"
let subtitleMode = "all"; // "all" | "public" | "off"
let aspectMode = "16:9";
let playTimer = null;
let cutinTimeout = null;
let typeTimer = null;

const SUBTITLE_MODES = [
  { key: "all", label: "字幕: 全表示" },
  { key: "public", label: "表のみ" },
  { key: "off", label: "字幕OFF(実況録画)" },
];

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
  const radius = 3.15;
  const AvatarClass = avatarMode === "2.5D" ? LayeredAvatar25D : TabletopAvatar;
  players.forEach((p, idx) => {
    const angle = (idx / players.length) * Math.PI * 2 - Math.PI / 2;
    const pos = new THREE.Vector3(Math.cos(angle) * radius, 0, Math.sin(angle) * radius);
    const av = new AvatarClass(p, idx, pos);
    av.setShowRole(showSecrets);
    avatars[p.agent_id] = av;
    avatarList.push(av);
    studio.scene.add(av.root);
  });
}

function loadMatch(data) {
  matchData = data;
  cursor = 0;
  buildAvatars();

  document.getElementById("matchTitle").textContent = `${data.match_id} // SHORT WEREWOLF`;
  applyCursor(false);
}

function showCutIn(text, style = "") {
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
  el.textContent = "";
  let i = 0;
  const step = Math.max(1, Math.ceil(fullText.length / 26));
  typeTimer = setInterval(() => {
    i += step;
    el.textContent = fullText.slice(0, i);
    if (i >= fullText.length) clearInterval(typeTimer);
  }, 18);
}

function applyCursor(playSound = true) {
  if (!matchData) return;
  const events = matchData.events;
  const ev = events[cursor];

  const alive = {};
  for (const p of matchData.metadata.players) alive[p.agent_id] = true;
  const voteSpecs = [];

  for (let i = 0; i <= cursor; i++) {
    const e = events[i];
    if (e.event_type === "exile" && e.public_payload.exiled_id) {
      alive[e.public_payload.exiled_id] = false;
    } else if (e.event_type === "night_victim" && e.public_payload.victim_id) {
      alive[e.public_payload.victim_id] = false;
    }
    if ((ev.phase === "DAY_VOTE" || ev.event_type === "exile") && e.day === ev.day && e.event_type === "vote") {
      const voterAv = avatars[e.actor_id];
      const targetAv = avatars[e.public_payload.target_id];
      if (voterAv && targetAv) {
        voteSpecs.push({
          targetId: e.public_payload.target_id,
          targetPos: targetAv.seatPos,
          voterColorHex: voterAv.palette.hex,
        });
      }
    }
  }
  studio.setVoteTokens(voteSpecs);

  const actorId = ev.actor_id;
  const actorAv = actorId ? avatars[actorId] : null;
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const suspectAv = p.suspect_id ? avatars[p.suspect_id] : null;

  // Suspect physical arc on table
  if (ev.event_type === "speak" && actorAv && suspectAv) {
    studio.setSuspectArc(actorAv.seatPos, suspectAv.seatPos);
  } else {
    studio.setSuspectArc(null, null);
  }

  // Update avatars (mood, spring pop, look-at)
  const centerLook = new THREE.Vector3(0, 1.25, 0);
  for (const av of avatarList) {
    const pid = av.meta.agent_id;
    const isSpeaker = pid === actorId;
    let mood = "neutral";
    if (isSpeaker && p.stance === "CO_SEER") mood = "seer";
    else if (isSpeaker && p.stance === "ACCUSE") mood = "accuse";
    else if (ev.event_type === "speak" && pid === p.suspect_id) mood = "worry";

    let look = centerLook;
    if (isSpeaker && suspectAv) look = suspectAv.seatPos.clone().setY(1.3);
    else if (actorAv && !isSpeaker) look = actorAv.seatPos.clone().setY(1.3);

    av.setState({
      alive: alive[pid],
      speaking: isSpeaker && ["speak", "last_words", "wolf_chat", "vote"].includes(ev.event_type),
      mood,
      lookTarget: look,
    });
  }

  // Camera framing + Lighting + Sound Effects + Cut-In (Sakurai Game Feel!)
  const isShorts = aspectMode === "9:16";
  if (ev.event_type === "speak" && actorAv) {
    studio.setMood("day");
    const radial = actorAv.seatPos.clone().normalize();
    const right = new THREE.Vector3(-radial.z, 0, radial.x);
    const camPos = actorAv.seatPos.clone()
      .multiplyScalar(isShorts ? -0.58 : -0.32)
      .addScaledVector(right, isShorts ? 0.55 : 0.95)
      .setY(isShorts ? 2.65 : 2.35);
    studio.setCamera(camPos, actorAv.seatPos.clone().setY(isShorts ? 1.05 : 1.15));

    if (playSound) {
      if (p.stance === "CO_SEER") {
        sfx.playChime();
        studio.triggerShake(0.08);
        showCutIn("占い師 CO !!");
      } else if (p.stance === "ACCUSE") {
        sfx.playImpact();
        studio.triggerShake(0.14);
        showCutIn(`追及 → ${p.suspect_name}`, "danger");
      } else {
        sfx.playPop(actorAv.index);
      }
    }
  } else if (ev.event_type === "vote") {
    studio.setMood("day");
    studio.setCamera(new THREE.Vector3(0, isShorts ? 9.8 : 8.4, 2.8), new THREE.Vector3(0, 0.2, 0));
    if (playSound) sfx.playTokenDrop(0.06);
  } else if (ev.event_type === "exile") {
    const exiledAv = p.exiled_id ? avatars[p.exiled_id] : null;
    studio.setMood("spotlight", exiledAv ? exiledAv.seatPos : null);
    studio.setCamera(new THREE.Vector3(0, 5.4, 7.4), exiledAv ? exiledAv.seatPos.clone().setY(0.9) : new THREE.Vector3(0, 0.8, 0));
    if (playSound) {
      sfx.playImpact();
      studio.triggerShake(0.22);
      showCutIn(`追放決定 : ${p.exiled_name}`, "danger");
    }
  } else if (ev.event_type === "last_words" && actorAv) {
    studio.setMood("spotlight", actorAv.seatPos);
    const camPos = actorAv.seatPos.clone().multiplyScalar(-0.22).setY(1.2);
    studio.setCamera(camPos, actorAv.seatPos.clone().setY(1.2));
    if (playSound) {
      sfx.playPop(actorAv.index);
      showCutIn("最後の遺言", "gold");
    }
  } else if (ev.event_type === "wolf_chat" && actorAv) {
    studio.setMood("night_wolf", actorAv.seatPos);
    studio.setCamera(actorAv.seatPos.clone().multiplyScalar(-0.3).setY(2.1), actorAv.seatPos.clone().setY(1.2));
    if (playSound) {
      sfx.playImpact();
      showCutIn("夜 ・ 人狼の密談", "danger");
    }
  } else if (ev.event_type === "divine" && actorAv) {
    studio.setMood("night_seer", actorAv.seatPos);
    studio.setCamera(actorAv.seatPos.clone().multiplyScalar(-0.3).setY(2.1), actorAv.seatPos.clone().setY(1.2));
    if (playSound) {
      sfx.playChime();
      showCutIn("夜 ・ 占い透視");
    }
  } else if (ev.event_type === "night_victim") {
    const vicAv = p.victim_id ? avatars[p.victim_id] : null;
    studio.setMood("night_wolf", vicAv ? vicAv.seatPos : null);
    studio.setCamera(new THREE.Vector3(0, 5.5, 7.6), vicAv ? vicAv.seatPos.clone().setY(0.9) : new THREE.Vector3(0, 0.8, 0));
    if (playSound) {
      sfx.playImpact();
      studio.triggerShake(0.2);
      showCutIn(`襲撃 : ${p.victim_name}`, "danger");
    }
  } else if (ev.event_type === "match_end") {
    studio.setMood("day");
    studio.setCamera(new THREE.Vector3(0, 5.4, 8.2), new THREE.Vector3(0, 0.9, 0));
    if (playSound) {
      sfx.playFanfare();
      showCutIn(`勝者 : ${p.winner_ja}`, "gold");
    }
  } else {
    studio.setMood("day");
    studio.setCamera(new THREE.Vector3(0, isShorts ? 6.8 : 5.4, isShorts ? 9.8 : 8.2), new THREE.Vector3(0, 0.8, 0));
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
    body = p.rule_summary;
  } else if (ev.event_type === "speak") {
    tagText = p.stance_ja || "";
    tagDanger = p.stance === "ACCUSE";
    body = p.message;
  } else if (ev.event_type === "vote") {
    tagText = `投票 → ${p.target_name}`;
    body = p.reason;
  } else if (ev.event_type === "exile") {
    speaker = "投票結果";
    plateColor = "#e11d48";
    tagText = `${p.exiled_name} 追放`;
    tagDanger = true;
    const summary = Object.entries(p.vote_counts || {}).map(([k, v]) => `${k} ${v}票`).join(" / ");
    body = `最多票により ${p.exiled_name} が追放されました（${summary}）`;
  } else if (ev.event_type === "last_words") {
    tagText = "最後の遺言";
    tagDanger = true;
    body = p.message;
  } else if (ev.event_type === "wolf_chat") {
    tagText = "人狼密談";
    tagDanger = true;
    body = showSecrets ? `${priv.message}（襲撃案: ${priv.target_name}）` : "夜の行動中…";
  } else if (ev.event_type === "divine") {
    tagText = "占い結果";
    body = showSecrets ? `${priv.target_name} を占った結果 → 「${priv.result_ja}」` : "夜の行動中…";
  } else if (ev.event_type === "night_victim") {
    speaker = "夜明け";
    plateColor = "#e11d48";
    tagText = "襲撃発生";
    tagDanger = true;
    body = `昨夜、${p.victim_name} が人狼に襲撃されました。`;
  } else if (ev.event_type === "match_end") {
    speaker = `勝者: ${p.winner_ja}`;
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
document.getElementById("avatarModeBtn").onclick = (e) => {
  avatarMode = avatarMode === "2.5D" ? "3D" : "2.5D";
  e.target.textContent = avatarMode === "2.5D" ? "アバター: 2.5D" : "3Dフィギュア";
  buildAvatars();
  applyCursor(false);
};
document.getElementById("subtitleModeBtn").onclick = (e) => {
  const idx = SUBTITLE_MODES.findIndex((m) => m.key === subtitleMode);
  const next = SUBTITLE_MODES[(idx + 1) % SUBTITLE_MODES.length];
  subtitleMode = next.key;
  e.target.textContent = next.label;
  e.target.classList.toggle("active-mode", subtitleMode === "off");
  applyCursor(false);
};
document.getElementById("secretBtn").onclick = (e) => {
  showSecrets = !showSecrets;
  e.target.textContent = `役職・本音: ${showSecrets ? "ON" : "OFF"}`;
  for (const av of avatarList) av.setShowRole(showSecrets);
  applyCursor(false);
};
document.getElementById("sfxBtn").onclick = (e) => {
  sfx.muted = !sfx.muted;
  e.target.textContent = `効果音: ${sfx.muted ? "OFF" : "ON"}`;
};
document.getElementById("aspectBtn").onclick = (e) => {
  aspectMode = aspectMode === "16:9" ? "9:16" : "16:9";
  viewport.className = aspectMode === "9:16" ? "viewport shorts" : "viewport";
  e.target.textContent = `画面比: ${aspectMode}`;
  setTimeout(() => { handleResize(); applyCursor(false); }, 30);
};
document.getElementById("recBtn").onclick = () => {
  document.body.classList.toggle("rec-mode");
  setTimeout(handleResize, 30);
};
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape" || e.key.toLowerCase() === "h") {
    document.body.classList.toggle("rec-mode");
    setTimeout(handleResize, 30);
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
  const normalized = mode === "3d" || mode === "3D" ? "3D" : "2.5D";
  avatarMode = normalized;
  const btn = document.getElementById("avatarModeBtn");
  if (btn) btn.textContent = avatarMode === "2.5D" ? "アバター: 2.5D" : "3Dフィギュア";
  if (matchData) {
    buildAvatars();
    applyCursor(false);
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
  if (matchData) applyCursor(false);
}

function setRecMode(enabled) {
  document.body.classList.toggle("rec-mode", Boolean(enabled));
  handleResize();
}

function setMutedMode(muted) {
  sfx.muted = Boolean(muted);
  const btn = document.getElementById("sfxBtn");
  if (btn) btn.textContent = `効果音: ${sfx.muted ? "OFF" : "ON"}`;
}

let manualClock = false;
let manualElapsed = 0;

window.aglStudio = {
  get ready() { return Boolean(matchData); },
  get eventCount() { return matchData ? matchData.events.length : 0; },
  get cursor() { return cursor; },
  jumpTo(idx, opts = {}) {
    if (!matchData) return false;
    cursor = Math.max(0, Math.min(matchData.events.length - 1, Number(idx) || 0));
    const triggerEffects = opts.triggerEffects !== undefined ? Boolean(opts.triggerEffects) : true;
    applyCursor(triggerEffects);
    return true;
  },
  setSecrets: setSecretsMode,
  setSubtitles: setSubtitleMode,
  setAspect: setAspectMode,
  setAvatarMode,
  setRecMode,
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
  if (qMode) setAvatarMode(qMode);
  const qSub = params.get("subtitles");
  if (qSub) setSubtitleMode(qSub);
  const qSecrets = params.get("secrets");
  if (qSecrets !== null) setSecretsMode(!["0", "false", "off"].includes(qSecrets.toLowerCase()));
  const qRec = params.get("rec");
  if (qRec !== null && ["1", "true", "on"].includes(qRec.toLowerCase())) setRecMode(true);
  const qAspect = params.get("aspect");
  if (qAspect) setAspectMode(qAspect);
  const qMute = params.get("mute");
  if (qMute !== null && ["1", "true", "on"].includes(qMute.toLowerCase())) setMutedMode(true);

  handleResize();
  const candidates = ["../matches/agl_werewolf_s3030.json", "../matches/agl_werewolf_s2027.json"];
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
      window.aglStudio.jumpTo(idx, { triggerEffects: true });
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

import * as THREE from "three";
import { StylizedAvatar } from "./avatar.js";
import { StudioScene } from "./scene.js";

const canvas = document.getElementById("glCanvas");
const viewport = document.getElementById("viewport");
const studio = new StudioScene(canvas);

let matchData = null;
let avatars = {};
let avatarList = [];
let cursor = 0;
let showSecrets = true;
let aspectMode = "16:9";
let playTimer = null;

function clearAvatars() {
  for (const av of avatarList) studio.scene.remove(av.root);
  avatars = {};
  avatarList = [];
}

function loadMatch(data) {
  matchData = data;
  cursor = 0;
  clearAvatars();

  const players = data.metadata.players;
  const radius = 3.05;
  players.forEach((p, idx) => {
    const angle = (idx / players.length) * Math.PI * 2 - Math.PI / 2;
    const pos = new THREE.Vector3(Math.cos(angle) * radius, 0, Math.sin(angle) * radius);
    const av = new StylizedAvatar(p, idx, pos);
    avatars[p.agent_id] = av;
    avatarList.push(av);
    studio.scene.add(av.root);
  });

  document.getElementById("matchTitle").textContent = `${data.match_id} // ${data.game.toUpperCase()}`;
  applyCursor();
}

function applyCursor() {
  if (!matchData) return;
  const events = matchData.events;
  const ev = events[cursor];

  // Reconstruct alive state & active votes up to cursor
  const alive = {};
  for (const p of matchData.metadata.players) alive[p.agent_id] = true;
  const votePairs = [];

  for (let i = 0; i <= cursor; i++) {
    const e = events[i];
    if (e.event_type === "exile" && e.public_payload.exiled_id) {
      alive[e.public_payload.exiled_id] = false;
    } else if (e.event_type === "night_victim" && e.public_payload.victim_id) {
      alive[e.public_payload.victim_id] = false;
    }
    if (ev.phase === "DAY_VOTE" && e.day === ev.day && e.event_type === "vote") {
      if (avatars[e.actor_id] && avatars[e.public_payload.target_id]) {
        votePairs.push([avatars[e.actor_id].seatPos, avatars[e.public_payload.target_id].seatPos]);
      }
    }
  }
  studio.setVoteLasers(votePairs);

  const actorId = ev.actor_id;
  const actorAv = actorId ? avatars[actorId] : null;
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const suspectAv = p.suspect_id ? avatars[p.suspect_id] : null;

  // Update all 6 avatars (mood, speaking, look-at)
  const centerLook = new THREE.Vector3(0, 1.35, 0);
  for (const av of avatarList) {
    const pid = av.meta.agent_id;
    const isSpeaker = pid === actorId;
    let mood = "neutral";
    if (isSpeaker && p.stance === "CO_SEER") mood = "seer";
    else if (isSpeaker && p.stance === "ACCUSE") mood = "accuse";
    else if (ev.event_type === "speak" && pid === p.suspect_id) mood = "worry";

    let look = centerLook;
    if (isSpeaker && suspectAv) {
      look = suspectAv.seatPos.clone().setY(1.38);
    } else if (actorAv && !isSpeaker) {
      look = actorAv.seatPos.clone().setY(1.38);
    }

    av.setState({
      alive: alive[pid],
      speaking: isSpeaker && ["speak", "last_words", "wolf_chat", "vote"].includes(ev.event_type),
      mood,
      lookTarget: look,
    });
  }

  // Dynamic cinematic camera + studio lighting
  if (ev.event_type === "speak" && actorAv) {
    studio.setLightingMode("day");
    const radial = actorAv.seatPos.clone().normalize();
    const right = new THREE.Vector3(-radial.z, 0, radial.x);
    const camPos = actorAv.seatPos.clone()
      .multiplyScalar(-0.35)
      .addScaledVector(right, 0.9)
      .setY(2.25);
    const target = actorAv.seatPos.clone().setY(1.35);
    studio.setCameraView(camPos, target);
  } else if (ev.event_type === "vote") {
    studio.setLightingMode("day");
    studio.setCameraView(new THREE.Vector3(0, 8.6, 2.2), new THREE.Vector3(0, 1.0, 0));
  } else if (ev.event_type === "last_words" && actorAv) {
    studio.setLightingMode("spotlight", actorAv.seatPos);
    const camPos = actorAv.seatPos.clone().multiplyScalar(-0.15).setY(1.1);
    studio.setCameraView(camPos, actorAv.seatPos.clone().setY(1.45));
  } else if (ev.event_type === "wolf_chat" && actorAv) {
    studio.setLightingMode("night_wolf", actorAv.seatPos);
    const camPos = actorAv.seatPos.clone().multiplyScalar(-0.25).setY(2.0);
    studio.setCameraView(camPos, actorAv.seatPos.clone().setY(1.35));
  } else if (ev.event_type === "divine" && actorAv) {
    studio.setLightingMode("night_seer", actorAv.seatPos);
    const camPos = actorAv.seatPos.clone().multiplyScalar(-0.25).setY(2.0);
    studio.setCameraView(camPos, actorAv.seatPos.clone().setY(1.35));
  } else if (ev.event_type === "exile" || ev.event_type === "night_victim") {
    studio.setLightingMode(ev.event_type === "night_victim" ? "night_wolf" : "spotlight");
    studio.setCameraView(new THREE.Vector3(0, 5.4, 7.2), new THREE.Vector3(0, 1.1, 0));
  } else {
    studio.setLightingMode("day");
    studio.setCameraView(new THREE.Vector3(0, 5.0, 7.6), new THREE.Vector3(0, 1.1, 0));
  }

  updateOverlay(ev, alive);
}

function updateOverlay(ev, alive) {
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const actor = ev.actor_id && avatars[ev.actor_id] ? avatars[ev.actor_id].meta : null;

  document.getElementById("phaseChip").textContent = `DAY ${ev.day} // ${ev.phase}`;
  document.getElementById("stepChip").textContent = `${cursor + 1} / ${matchData.events.length}`;

  // Roster mini-chips
  const strip = document.getElementById("rosterStrip");
  strip.innerHTML = matchData.metadata.players.map((pl) => {
    const isAlive = alive[pl.agent_id];
    const isActive = pl.agent_id === ev.actor_id;
    const roleText = showSecrets ? ` · ${pl.role_ja}` : "";
    return `<span class="chip ${isActive ? "active" : ""} ${isAlive ? "" : "dead"}">${pl.name}${roleText}</span>`;
  }).join("");

  let speakerLabel = "AGL SYSTEM";
  let badgeText = "";
  let mainText = "";

  if (ev.event_type === "match_start") {
    speakerLabel = "MATCH START";
    badgeText = "SETUP";
    mainText = p.rule_summary;
  } else if (ev.event_type === "speak") {
    speakerLabel = actor.name;
    badgeText = p.stance_ja || "";
    mainText = p.message;
  } else if (ev.event_type === "vote") {
    speakerLabel = `${actor.name} → ${p.target_name} に投票`;
    badgeText = "VOTE";
    mainText = p.reason;
  } else if (ev.event_type === "exile") {
    speakerLabel = `追放決定: ${p.exiled_name}`;
    badgeText = "EXILE";
    mainText = `得票内訳: ${JSON.stringify(p.vote_counts)}`;
  } else if (ev.event_type === "last_words") {
    speakerLabel = `最後の遺言: ${actor.name}`;
    badgeText = "LAST WORDS";
    mainText = p.message;
  } else if (ev.event_type === "wolf_chat") {
    speakerLabel = `[人狼密談] ${actor.name}`;
    badgeText = "NIGHT";
    mainText = showSecrets ? `${priv.message}（襲撃案: ${priv.target_name}）` : "（夜の行動中…）";
  } else if (ev.event_type === "divine") {
    speakerLabel = `[占い] ${actor.name}`;
    badgeText = "SEER";
    mainText = showSecrets ? `${priv.target_name} を占い → ${priv.result_ja}` : "（夜の行動中…）";
  } else if (ev.event_type === "night_victim") {
    speakerLabel = `夜の襲撃: ${p.victim_name}`;
    badgeText = "NIGHT RESULT";
    mainText = `${p.victim_name} が人狼に襲撃され脱落しました。`;
  } else if (ev.event_type === "match_end") {
    speakerLabel = `MATCH END — 勝者: ${p.winner_ja}`;
    badgeText = "FINAL";
    mainText = `全役職: ${JSON.stringify(p.all_roles)}`;
  }

  document.getElementById("speakerName").textContent = speakerLabel;
  const badgeEl = document.getElementById("stanceBadge");
  badgeEl.textContent = badgeText;
  badgeEl.style.display = badgeText ? "inline-block" : "none";
  document.getElementById("speechText").textContent = mainText;

  const thoughtBox = document.getElementById("thoughtBox");
  if (showSecrets && priv.thought) {
    thoughtBox.style.display = "block";
    document.getElementById("thoughtText").textContent = priv.thought;
  } else {
    thoughtBox.style.display = "none";
  }
}

function handleResize() {
  const rect = viewport.getBoundingClientRect();
  studio.resize(rect.width, rect.height);
}
window.addEventListener("resize", handleResize);

// Controls
document.getElementById("prevBtn").onclick = () => {
  if (matchData && cursor > 0) { cursor--; applyCursor(); }
};
document.getElementById("nextBtn").onclick = () => {
  if (matchData && cursor < matchData.events.length - 1) { cursor++; applyCursor(); }
};
document.getElementById("playBtn").onclick = (e) => {
  if (playTimer) {
    clearInterval(playTimer);
    playTimer = null;
    e.target.textContent = "▶ 再生";
  } else {
    e.target.textContent = "⏸ 停止";
    playTimer = setInterval(() => {
      if (matchData && cursor < matchData.events.length - 1) {
        cursor++;
        applyCursor();
      } else {
        clearInterval(playTimer);
        playTimer = null;
        e.target.textContent = "▶ 再生";
      }
    }, 2400);
  }
};
document.getElementById("secretBtn").onclick = (e) => {
  showSecrets = !showSecrets;
  e.target.textContent = `役職・本音: ${showSecrets ? "ON" : "OFF"}`;
  applyCursor();
};
document.getElementById("aspectBtn").onclick = (e) => {
  aspectMode = aspectMode === "16:9" ? "9:16" : "16:9";
  viewport.className = aspectMode === "9:16" ? "viewport shorts" : "viewport";
  e.target.textContent = `画面比: ${aspectMode}`;
  setTimeout(handleResize, 20);
};
document.getElementById("fileInput").onchange = async (e) => {
  const f = e.target.files?.[0];
  if (!f) return;
  loadMatch(JSON.parse(await f.text()));
};

// Auto-load latest match JSON when served from repo root
async function init() {
  handleResize();
  try {
    const res = await fetch("../matches/agl_werewolf_s2027.json");
    if (res.ok) loadMatch(await res.json());
  } catch (_) {}

  const clock = new THREE.Clock();
  function animate() {
    requestAnimationFrame(animate);
    const dt = Math.min(clock.getDelta(), 0.05);
    const t = clock.elapsedTime;
    for (const av of avatarList) av.update(t, dt);
    studio.update(dt);
  }
  animate();
}
init();

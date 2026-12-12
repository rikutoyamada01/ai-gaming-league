const PORTRAIT_MAP = {
  Kestrel: "./assets/kestrel.jpg",
  Vega: "./assets/vega.jpg",
  Orion: "./assets/orion.jpg",
  Lyra: "./assets/lyra.jpg",
  Cygni: "./assets/cygni.jpg",
  Draco: "./assets/draco.jpg",
};

const PHASE_LABELS = {
  SETUP: "試合開始・配役確認",
  DAY_DISCUSSION: "昼の議論",
  DAY_VOTE: "投票フェーズ",
  DAY_RESULT: "追放・遺言",
  NIGHT_ACTION: "夜の行動",
  NIGHT_RESULT: "夜明け・襲撃結果",
  GAME_OVER: "試合決着",
};

let matchData = null;
let cursor = 0;
let showSecrets = true;
let playTimer = null;

function esc(s) {
  return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function loadMatch(data) {
  matchData = data;
  cursor = 0;
  document.getElementById("matchTitle").textContent = `${data.match_id} // SHORT WEREWOLF`;
  render();
}

function computeSnapshot(idx) {
  const players = matchData.metadata.players;
  const state = {};
  for (const p of players) {
    state[p.agent_id] = { ...p, alive: true, deathReason: "", votedFor: null, votesReceived: 0 };
  }
  const ev = matchData.events[idx];
  for (let i = 0; i <= idx; i++) {
    const e = matchData.events[i];
    if (e.event_type === "exile" && e.public_payload.exiled_id) {
      const id = e.public_payload.exiled_id;
      state[id].alive = false;
      state[id].deathReason = "追放";
    } else if (e.event_type === "night_victim" && e.public_payload.victim_id) {
      const id = e.public_payload.victim_id;
      state[id].alive = false;
      state[id].deathReason = "襲撃";
    }
    if ((ev.phase === "DAY_VOTE" || ev.event_type === "exile") && e.day === ev.day && e.event_type === "vote") {
      if (state[e.actor_id]) state[e.actor_id].votedFor = e.public_payload.target_name;
      if (state[e.public_payload.target_id]) state[e.public_payload.target_id].votesReceived++;
    }
  }
  return { state, ev };
}

function renderCard(p, ev) {
  const isSpeaking = p.agent_id === ev.actor_id;
  const isSuspected = ev.event_type === "speak" && ev.public_payload.suspect_id === p.agent_id;
  const img = PORTRAIT_MAP[p.name] || "./assets/kestrel.jpg";
  const roleTag = showSecrets
    ? `<span class="role-tag ${p.role}">${esc(p.role_ja)}</span>`
    : `<span class="role-tag hidden">???</span>`;

  let badge = "";
  if (isSuspected) {
    badge = `<span class="char-status-badge suspect-mark">疑念ターゲット</span>`;
  } else if (p.votedFor) {
    badge = `<span class="char-status-badge vote-mark">投票 → ${esc(p.votedFor)}</span>`;
  } else if (p.votesReceived > 0) {
    badge = `<span class="char-status-badge suspect-mark">${p.votesReceived} 票</span>`;
  }

  const stamp = !p.alive ? `<span class="dead-stamp">${esc(p.deathReason)}</span>` : "";
  return `
    <div class="char-card ${isSpeaking ? "speaking" : ""} ${isSuspected ? "suspected" : ""} ${p.alive ? "" : "dead"}">
      <div class="avatar-wrap"><img src="${img}" alt="${esc(p.name)}" /></div>
      <div class="char-info">
        <div class="char-name-row">
          <span class="char-name">${esc(p.name)}</span>
          ${roleTag}
        </div>
        <div class="char-sub">${esc(p.model)}</div>
        ${badge}
      </div>
      ${stamp}
    </div>`;
}

function render() {
  if (!matchData) return;
  const { state, ev } = computeSnapshot(cursor);
  const players = matchData.metadata.players.map((p) => state[p.agent_id]);
  const aliveCount = players.filter((p) => p.alive).length;

  document.getElementById("dayNum").textContent = `DAY ${ev.day}`;
  const roundSuffix = ev.event_type === "speak" && ev.public_payload.round ? ` 第${ev.public_payload.round}巡` : "";
  document.getElementById("phaseName").textContent = (PHASE_LABELS[ev.phase] || ev.phase) + roundSuffix;
  document.getElementById("aliveStat").textContent = `生存: ${aliveCount} / ${players.length}`;
  document.getElementById("stepStat").textContent = `${cursor + 1} / ${matchData.events.length}`;

  // Screen lighting mood
  const screen = document.getElementById("gameScreen");
  screen.className = "game-screen";
  if (ev.event_type === "wolf_chat" || ev.event_type === "night_victim") screen.classList.add("night-wolf");
  else if (ev.event_type === "divine") screen.classList.add("night-seer");
  else if (ev.event_type === "last_words" || ev.event_type === "exile") screen.classList.add("spotlight");

  // Left 3 & Right 3 character cards
  document.getElementById("leftCol").innerHTML = players.slice(0, 3).map((p) => renderCard(p, ev)).join("");
  document.getElementById("rightCol").innerHTML = players.slice(3, 6).map((p) => renderCard(p, ev)).join("");

  // Center Spotlight Portrait & Cut-in Banner
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const actor = ev.actor_id ? state[ev.actor_id] : null;
  const spotlightBox = document.getElementById("spotlightBox");
  const spotlightImg = document.getElementById("spotlightImg");
  const cutin = document.getElementById("cutinBanner");

  if (actor) {
    spotlightBox.style.display = "block";
    spotlightImg.src = PORTRAIT_MAP[actor.name] || "./assets/kestrel.jpg";
    spotlightBox.className = "spotlight-portrait" + (p.stance === "ACCUSE" || ev.event_type === "wolf_chat" ? " danger" : "");
  } else if (ev.event_type === "exile" && p.exiled_id && state[p.exiled_id]) {
    spotlightBox.style.display = "block";
    spotlightImg.src = PORTRAIT_MAP[state[p.exiled_id].name];
    spotlightBox.className = "spotlight-portrait danger";
  } else if (ev.event_type === "night_victim" && p.victim_id && state[p.victim_id]) {
    spotlightBox.style.display = "block";
    spotlightImg.src = PORTRAIT_MAP[state[p.victim_id].name];
    spotlightBox.className = "spotlight-portrait danger";
  } else {
    spotlightBox.style.display = "none";
  }

  let cutinText = "";
  let cutinDanger = false;
  if (ev.event_type === "speak" && p.stance === "CO_SEER") cutinText = "占い師カミングアウト！";
  else if (ev.event_type === "exile") { cutinText = `追放決定 — ${p.exiled_name}`; cutinDanger = true; }
  else if (ev.event_type === "last_words") { cutinText = "最後の遺言"; cutinDanger = true; }
  else if (ev.event_type === "wolf_chat") { cutinText = "夜・人狼の密談"; cutinDanger = true; }
  else if (ev.event_type === "divine") { cutinText = "夜・占い師の透視"; }
  else if (ev.event_type === "night_victim") { cutinText = `昨夜の犠牲者 — ${p.victim_name}`; cutinDanger = true; }
  else if (ev.event_type === "match_end") { cutinText = `MATCH END — ${p.winner_ja} 勝利！`; }

  if (cutinText) {
    cutin.style.display = "block";
    cutin.textContent = cutinText;
    cutin.className = "cutin-banner" + (cutinDanger ? " danger" : "");
  } else {
    cutin.style.display = "none";
  }

  // Bottom Dialogue & Inner Thought
  let speaker = "SYSTEM";
  let stance = "";
  let body = "";
  let suspectText = "";

  if (ev.event_type === "match_start") {
    speaker = "AGL SHORT WEREWOLF";
    stance = "START";
    body = p.rule_summary;
  } else if (ev.event_type === "speak") {
    speaker = actor.name;
    stance = p.stance_ja || "";
    body = p.message;
    if (p.suspect_name) suspectText = `疑念先: ${p.suspect_name}`;
  } else if (ev.event_type === "vote") {
    speaker = `${actor.name} の投票`;
    stance = `→ ${p.target_name}`;
    body = p.reason;
  } else if (ev.event_type === "exile") {
    speaker = "投票結果";
    stance = "追放";
    body = `最多票により ${p.exiled_name} が追放されました。（得票: ${JSON.stringify(p.vote_counts)}）`;
  } else if (ev.event_type === "last_words") {
    speaker = `${actor.name}（遺言）`;
    stance = "LAST WORDS";
    body = p.message;
  } else if (ev.event_type === "wolf_chat") {
    speaker = `[人狼密談] ${actor.name}`;
    stance = "SECRET";
    body = showSecrets ? `${priv.message}（襲撃案: ${priv.target_name}）` : "（夜の行動中…）";
  } else if (ev.event_type === "divine") {
    speaker = `[占い結果] ${actor.name}`;
    stance = "SEER";
    body = showSecrets ? `${priv.target_name} を占った結果 → 「${priv.result_ja}」` : "（夜の行動中…）";
  } else if (ev.event_type === "night_victim") {
    speaker = "朝になりました";
    stance = "襲撃";
    body = `昨夜、${p.victim_name} が人狼に襲撃され脱落しました。`;
  } else if (ev.event_type === "match_end") {
    speaker = `勝者: ${p.winner_ja}`;
    stance = "FINAL";
    body = `全役職公開: ${Object.entries(p.all_roles || {}).map(([k, v]) => `${k}(${v})`).join(" / ")}`;
  }

  document.getElementById("speakerName").textContent = speaker;
  const sp = document.getElementById("stancePill");
  sp.textContent = stance;
  sp.style.display = stance ? "inline-block" : "none";
  sp.className = "stance-pill" + (p.stance === "ACCUSE" || ev.event_type === "exile" || ev.event_type === "wolf_chat" ? " accuse" : "");

  const susEl = document.getElementById("suspectPill");
  susEl.textContent = suspectText;
  susEl.style.display = suspectText ? "inline-block" : "none";

  document.getElementById("speechBody").textContent = body;

  const tb = document.getElementById("thoughtBar");
  if (showSecrets && priv.thought) {
    tb.style.display = "flex";
    document.getElementById("thoughtText").textContent = priv.thought;
  } else {
    tb.style.display = "none";
  }
}

document.getElementById("prevBtn").onclick = () => { if (matchData && cursor > 0) { cursor--; render(); } };
document.getElementById("nextBtn").onclick = () => { if (matchData && cursor < matchData.events.length - 1) { cursor++; render(); } };
document.getElementById("secretBtn").onclick = (e) => {
  showSecrets = !showSecrets;
  e.target.textContent = `役職・本音: ${showSecrets ? "ON" : "OFF"}`;
  render();
};
document.getElementById("recBtn").onclick = () => document.body.classList.add("rec-mode");
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") document.body.classList.remove("rec-mode");
  else if (e.key === "ArrowRight") document.getElementById("nextBtn").click();
  else if (e.key === "ArrowLeft") document.getElementById("prevBtn").click();
});
document.getElementById("playBtn").onclick = (e) => {
  if (playTimer) {
    clearInterval(playTimer); playTimer = null; e.target.textContent = "▶ 自動再生";
  } else {
    e.target.textContent = "⏸ 停止";
    playTimer = setInterval(() => {
      if (matchData && cursor < matchData.events.length - 1) { cursor++; render(); }
      else { clearInterval(playTimer); playTimer = null; e.target.textContent = "▶ 自動再生"; }
    }, 2800);
  }
};
document.getElementById("fileInput").onchange = async (e) => {
  const f = e.target.files?.[0];
  if (f) loadMatch(JSON.parse(await f.text()));
};

fetch("../matches/agl_werewolf_s2027.json").then((r) => r.ok ? r.json() : null).then((d) => { if (d) loadMatch(d); });

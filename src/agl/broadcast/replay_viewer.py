"""Layer 3: Broadcast static HTML replay generator for AGL match logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AGL Replay — __MATCH_ID__</title>
<style>
  :root {
    --bg: #0b0e14;
    --panel: #121722;
    --panel-2: #181f2e;
    --border: #252f44;
    --text: #e6edf7;
    --muted: #8b9bb4;
    --accent: #38bdf8;
    --thought-bg: #1c152b;
    --thought-border: #7c3aed;
    --thought-text: #ddd6fe;
    --wolf: #ef4444;
    --seer: #38bdf8;
    --villager: #22c55e;
    --dead: #475569;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Inter", "Noto Sans JP", system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 24px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
    font-weight: 800;
    letter-spacing: 0.08em;
    font-size: 15px;
  }
  .brand .tag {
    background: var(--accent);
    color: #06101a;
    padding: 3px 8px;
    border-radius: 4px;
    font-size: 12px;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  button {
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    padding: 7px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: 0.15s;
  }
  button:hover { border-color: var(--accent); color: var(--accent); }
  button.primary { background: var(--accent); color: #06101a; border-color: var(--accent); }
  button.primary:hover { opacity: 0.9; color: #06101a; }
  main {
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 18px;
    padding: 18px 24px;
    flex: 1;
    max-width: 1440px;
    width: 100%;
    margin: 0 auto;
  }
  .roster {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .section-title {
    font-size: 11px;
    letter-spacing: 0.12em;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 4px;
  }
  .player-card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px 14px;
    transition: 0.2s;
  }
  .player-card.active { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
  .player-card.dead { opacity: 0.45; }
  .player-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
  }
  .player-name { font-weight: 700; font-size: 15px; }
  .badge {
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 4px;
    font-weight: 700;
  }
  .badge.werewolf { background: rgba(239,68,68,0.18); color: #fca5a5; border: 1px solid rgba(239,68,68,0.4); }
  .badge.seer { background: rgba(56,189,248,0.18); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.4); }
  .badge.villager { background: rgba(34,197,94,0.18); color: #86efac; border: 1px solid rgba(34,197,94,0.4); }
  .badge.hidden { background: var(--panel-2); color: var(--muted); border: 1px solid var(--border); }
  .player-meta { font-size: 12px; color: var(--muted); display: flex; justify-content: space-between; }
  .stage {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .status-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px 16px;
    font-size: 13px;
  }
  .feed {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 18px;
    flex: 1;
    overflow-y: auto;
    max-height: 74vh;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .event-card {
    background: var(--panel-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px 16px;
  }
  .event-card.system { border-left: 3px solid var(--accent); }
  .event-card.danger { border-left: 3px solid var(--wolf); }
  .event-header {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 8px;
  }
  .event-actor { font-weight: 700; color: var(--text); font-size: 14px; }
  .speech { font-size: 15px; line-height: 1.65; margin-bottom: 10px; }
  .thought {
    background: var(--thought-bg);
    border-left: 3px solid var(--thought-border);
    color: var(--thought-text);
    padding: 8px 12px;
    border-radius: 0 6px 6px 0;
    font-size: 13px;
    line-height: 1.5;
  }
  .thought-label {
    font-size: 10px;
    letter-spacing: 0.1em;
    color: #a78bfa;
    font-weight: 700;
    display: block;
    margin-bottom: 2px;
  }
  .suspect-pill {
    display: inline-block;
    margin-top: 8px;
    font-size: 11px;
    color: #fbbf24;
    background: rgba(251,191,36,0.12);
    border: 1px solid rgba(251,191,36,0.35);
    padding: 2px 8px;
    border-radius: 999px;
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <span class="tag">AGL</span>
    <span>AI GAMING LEAGUE // SHORT WEREWOLF</span>
  </div>
  <div class="controls">
    <button id="toggleRole">役職・本音: ON</button>
    <button id="prevBtn">◀ 前へ</button>
    <button id="playBtn" class="primary">▶ 自動再生</button>
    <button id="nextBtn">次へ ▶</button>
    <button id="allBtn">全表示</button>
  </div>
</header>

<main>
  <aside class="roster">
    <div class="section-title">Competitors (6)</div>
    <div id="rosterList"></div>
  </aside>
  <section class="stage">
    <div class="status-bar">
      <div id="phaseLabel">SETUP</div>
      <div id="progressLabel">0 / 0</div>
    </div>
    <div class="feed" id="feed"></div>
  </section>
</main>

<script>
const MATCH_DATA = __MATCH_JSON__;
let cursor = 1;
let showSecrets = true;
let timer = null;

const players = {};
for (const p of MATCH_DATA.metadata.players) {
  players[p.agent_id] = { ...p, alive: true, suspect: null };
}

function computeStateUpTo(index) {
  for (const pid in players) {
    players[pid].alive = true;
    players[pid].suspect = null;
  }
  let activeActor = null;
  const slice = MATCH_DATA.events.slice(0, index);
  for (const ev of slice) {
    activeActor = ev.actor_id;
    if (ev.event_type === "speak" && ev.actor_id) {
      players[ev.actor_id].suspect = ev.public_payload.suspect_name || null;
    } else if (ev.event_type === "exile" && ev.public_payload.exiled_id) {
      players[ev.public_payload.exiled_id].alive = false;
    } else if (ev.event_type === "night_victim" && ev.public_payload.victim_id) {
      players[ev.public_payload.victim_id].alive = false;
    }
  }
  return { slice, activeActor };
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function render() {
  const { slice, activeActor } = computeStateUpTo(cursor);
  const current = slice[slice.length - 1];
  document.getElementById("phaseLabel").textContent = current
    ? `DAY ${current.day} // ${current.phase}`
    : "READY";
  document.getElementById("progressLabel").textContent = `${cursor} / ${MATCH_DATA.events.length}`;

  const rosterEl = document.getElementById("rosterList");
  rosterEl.innerHTML = MATCH_DATA.metadata.players.map(p => {
    const st = players[p.agent_id];
    const roleBadge = showSecrets
      ? `<span class="badge ${p.role}">${p.role_ja}</span>`
      : `<span class="badge hidden">???</span>`;
    const statusText = st.alive ? (st.suspect ? `疑念 → ${escapeHtml(st.suspect)}` : "生存") : "脱落";
    return `
      <div class="player-card ${st.alive ? "" : "dead"} ${activeActor === p.agent_id ? "active" : ""}">
        <div class="player-top">
          <span class="player-name">${escapeHtml(p.name)}</span>
          ${roleBadge}
        </div>
        <div class="player-meta">
          <span>${escapeHtml(p.model)}</span>
          <span>${statusText}</span>
        </div>
      </div>`;
  }).join("");

  const feedEl = document.getElementById("feed");
  feedEl.innerHTML = slice.map(ev => renderEvent(ev)).filter(Boolean).join("");
  feedEl.scrollTop = feedEl.scrollHeight;
}

function renderEvent(ev) {
  const p = ev.public_payload || {};
  const priv = ev.private_payload || {};
  const actor = ev.actor_id && players[ev.actor_id] ? players[ev.actor_id].name : "SYSTEM";
  const thoughtHtml = showSecrets && priv.thought
    ? `<div class="thought"><span class="thought-label">INNER THOUGHT (非公開)</span>${escapeHtml(priv.thought)}</div>`
    : "";

  if (ev.event_type === "match_start") {
    return `<div class="event-card system"><div class="event-header"><span class="event-actor">MATCH START</span><span>Day 0</span></div><div class="speech">${escapeHtml(p.rule_summary)}</div></div>`;
  }
  if (ev.event_type === "speak") {
    const stanceBadge = p.stance_ja ? `<span class="badge ${p.stance === "CO_SEER" ? "seer" : p.stance === "ACCUSE" ? "werewolf" : "hidden"}" style="margin-left:8px;">${escapeHtml(p.stance_ja)}</span>` : "";
    return `<div class="event-card"><div class="event-header"><span class="event-actor">${escapeHtml(actor)}${stanceBadge}</span><span>Day ${ev.day} / R${p.round}</span></div><div class="speech">${escapeHtml(p.message)}</div>${thoughtHtml}<div class="suspect-pill">疑念ターゲット: ${escapeHtml(p.suspect_name)}</div></div>`;
  }
  if (ev.event_type === "last_words") {
    return `<div class="event-card danger"><div class="event-header"><span class="event-actor">最後の遺言: ${escapeHtml(actor)}</span><span>Day ${ev.day} LAST WORDS</span></div><div class="speech">「${escapeHtml(p.message)}」</div>${thoughtHtml}</div>`;
  }
  if (ev.event_type === "vote") {
    return `<div class="event-card"><div class="event-header"><span class="event-actor">${escapeHtml(actor)} → 投票: ${escapeHtml(p.target_name)}</span><span>Day ${ev.day} VOTE</span></div><div class="speech">${escapeHtml(p.reason)}</div>${thoughtHtml}</div>`;
  }
  if (ev.event_type === "exile") {
    return `<div class="event-card danger"><div class="event-header"><span class="event-actor">追放決定: ${escapeHtml(p.exiled_name)}</span><span>Day ${ev.day} RESULT</span></div><div class="speech">得票内訳: ${escapeHtml(JSON.stringify(p.vote_counts))}</div></div>`;
  }
  if (ev.event_type === "wolf_chat") {
    if (!showSecrets) return "";
    return `<div class="event-card danger"><div class="event-header"><span class="event-actor">[人狼密談] ${escapeHtml(actor)}</span><span>Night ${ev.day}</span></div><div class="speech">${escapeHtml(priv.message)}（襲撃案: ${escapeHtml(priv.target_name)}）</div>${thoughtHtml}</div>`;
  }
  if (ev.event_type === "divine") {
    if (!showSecrets) return "";
    return `<div class="event-card system"><div class="event-header"><span class="event-actor">[占い実行] ${escapeHtml(actor)}</span><span>Night ${ev.day}</span></div><div class="speech">${escapeHtml(priv.target_name)} を占い → 結果: ${escapeHtml(priv.result_ja)}</div>${thoughtHtml}</div>`;
  }
  if (ev.event_type === "night_victim") {
    return `<div class="event-card danger"><div class="event-header"><span class="event-actor">夜の犠牲者: ${escapeHtml(p.victim_name)}</span><span>Day ${ev.day} NIGHT</span></div><div class="speech">${escapeHtml(p.victim_name)} が人狼に襲撃され脱落しました。</div></div>`;
  }
  if (ev.event_type === "match_end") {
    return `<div class="event-card system"><div class="event-header"><span class="event-actor">MATCH END — 勝者: ${escapeHtml(p.winner_ja)}</span><span>FINAL</span></div><div class="speech">全役職: ${escapeHtml(JSON.stringify(p.all_roles))}</div></div>`;
  }
  return "";
}

document.getElementById("toggleRole").onclick = (e) => {
  showSecrets = !showSecrets;
  e.target.textContent = `役職・本音: ${showSecrets ? "ON" : "OFF"}`;
  render();
};
document.getElementById("prevBtn").onclick = () => { if (cursor > 1) { cursor--; render(); } };
document.getElementById("nextBtn").onclick = () => { if (cursor < MATCH_DATA.events.length) { cursor++; render(); } };
document.getElementById("allBtn").onclick = () => { cursor = MATCH_DATA.events.length; render(); };
document.getElementById("playBtn").onclick = (e) => {
  if (timer) {
    clearInterval(timer); timer = null; e.target.textContent = "▶ 自動再生";
  } else {
    e.target.textContent = "⏸ 一時停止";
    timer = setInterval(() => {
      if (cursor < MATCH_DATA.events.length) { cursor++; render(); }
      else { clearInterval(timer); timer = null; e.target.textContent = "▶ 自動再生"; }
    }, 1400);
  }
};

render();
</script>
</body>
</html>
"""


def render_replay_html(match_dict: dict[str, Any], output_path: Path) -> Path:
    """Render a standalone esports-style HTML replay file from a match dict."""
    html = (
        HTML_TEMPLATE.replace("__MATCH_ID__", str(match_dict.get("match_id", "match")))
        .replace("__MATCH_JSON__", json.dumps(match_dict, ensure_ascii=False))
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path

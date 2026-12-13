"""Layer 3: Broadcast static HTML replay generator for AGL match logs (AGL Precision Chamfer Broadcast)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AGL 公式リプレイ — __MATCH_ID__</title>
<style>
  :root {
    --agl-canvas: #F5F6F8;
    --agl-surface: #FFFFFF;
    --agl-surface-subtle: #EBEEF3;
    --agl-border: rgba(17, 19, 24, 0.12);
    --agl-hairline: rgba(17, 19, 24, 0.22);
    --agl-ink: #111318;
    --agl-ink-muted: #5A6270;
    --agl-crimson: #D92D3E;
    --agl-cobalt: #1D5BFF;
    --agl-stage-dark: #14161D;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Noto Sans JP", "Inter", "Hiragino Kaku Gothic ProN", "Yu Gothic", system-ui, sans-serif;
    background: var(--agl-canvas);
    color: var(--agl-ink);
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 24px;
    background: var(--agl-surface);
    border-bottom: 1px solid var(--agl-border);
    gap: 14px;
    flex-wrap: wrap;
    position: sticky;
    top: 0;
    z-index: 20;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
    font-weight: 800;
    font-size: 14px;
    color: var(--agl-ink);
  }
  .brand-mark {
    display: block;
    height: 24px;
    width: auto;
    flex-shrink: 0;
  }
  .brand-divider {
    width: 1px;
    height: 20px;
    background: var(--agl-hairline);
  }
  .brand-sub {
    color: var(--agl-ink-muted);
    font-weight: 700;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  button {
    background: var(--agl-surface);
    color: var(--agl-ink);
    border: 1px solid var(--agl-hairline);
    padding: 6px 13px;
    border-radius: 0;
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
  }
  button:hover {
    background: var(--agl-surface-subtle);
    border-color: var(--agl-ink);
  }
  button.primary {
    background: var(--agl-stage-dark);
    color: #F5F6F8;
    border-color: var(--agl-stage-dark);
  }
  button.primary:hover {
    background: var(--agl-cobalt);
    border-color: var(--agl-cobalt);
  }
  main {
    display: grid;
    grid-template-columns: 300px 1fr;
    gap: 20px;
    padding: 20px 24px;
    flex: 1;
    max-width: 1360px;
    width: 100%;
    margin: 0 auto;
  }
  .roster {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .section-title {
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.1em;
    color: var(--agl-ink-muted);
    margin-bottom: 4px;
  }
  /* AGL Signature: 2-Tone Split-Band Player Tile (Zero left accent bars, zero rounded SaaS boxes) */
  .player-card {
    background: var(--agl-surface);
    border: 1px solid var(--agl-border);
    clip-path: polygon(0 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%);
    transition: opacity 0.15s ease;
  }
  .player-card.dead {
    opacity: 0.42;
  }
  .player-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    background: var(--agl-surface-subtle);
    border-bottom: 1px solid var(--agl-border);
    gap: 8px;
  }
  .player-card.active .player-top {
    background: var(--agl-stage-dark);
    color: #F5F6F8;
  }
  .player-name {
    font-weight: 900;
    font-size: 14px;
  }
  .badge {
    font-size: 10.5px;
    padding: 2px 7px;
    font-weight: 800;
    letter-spacing: 0.04em;
    clip-path: polygon(4px 0, 100% 0, calc(100% - 4px) 100%, 0 100%);
  }
  .badge.werewolf {
    background: var(--agl-crimson);
    color: #FFFFFF;
  }
  .badge.seer {
    background: var(--agl-stage-dark);
    color: #F5F6F8;
  }
  .player-card.active .badge.seer {
    background: var(--agl-cobalt);
  }
  .badge.villager,
  .badge.hidden {
    background: var(--agl-surface);
    color: var(--agl-ink-muted);
  }
  .player-meta {
    font-size: 11.5px;
    color: var(--agl-ink-muted);
    display: flex;
    justify-content: space-between;
    padding: 8px 12px;
    gap: 8px;
  }
  .stage {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }
  .status-bar {
    display: flex;
    justify-content: space-between;
    align-items: stretch;
    background: var(--agl-surface);
    border: 1px solid var(--agl-border);
    font-variant-numeric: tabular-nums;
    clip-path: polygon(0 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%);
  }
  #phaseLabel {
    background: var(--agl-stage-dark);
    color: #F5F6F8;
    font-size: 12.5px;
    font-weight: 900;
    letter-spacing: 0.06em;
    padding: 10px 18px;
    display: flex;
    align-items: center;
  }
  .status-meta {
    display: flex;
    align-items: center;
    gap: 14px;
    color: var(--agl-ink-muted);
    font-size: 12px;
    font-weight: 700;
    padding: 10px 18px;
  }
  .kbd-hint {
    font-size: 11px;
    color: var(--agl-ink-muted);
  }
  .feed {
    background: var(--agl-surface);
    border: 1px solid var(--agl-border);
    flex: 1;
    overflow-y: auto;
    max-height: 75vh;
    display: flex;
    flex-direction: column;
  }
  /* Clean Swiss Broadcast Log Row (Zero left accent bar, zero inner-thought box) */
  .event-row {
    border-bottom: 1px solid var(--agl-border);
    padding: 16px 20px;
  }
  .event-row:last-child {
    border-bottom: none;
  }
  .event-row.decisive {
    background: var(--agl-canvas);
  }
  .event-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11.5px;
    color: var(--agl-ink-muted);
    margin-bottom: 8px;
    font-variant-numeric: tabular-nums;
  }
  .event-actor {
    font-weight: 900;
    color: var(--agl-ink);
    font-size: 14.5px;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .event-tag {
    font-size: 10.5px;
    font-weight: 800;
    padding: 2px 8px;
    background: var(--agl-stage-dark);
    color: #F5F6F8;
    clip-path: polygon(4px 0, 100% 0, calc(100% - 4px) 100%, 0 100%);
  }
  .event-tag.crimson {
    background: var(--agl-crimson);
    color: #FFFFFF;
  }
  .speech {
    font-size: 15px;
    line-height: 1.68;
    color: var(--agl-ink);
  }
  .suspect-tag {
    display: inline-block;
    margin-top: 8px;
    font-size: 11.5px;
    font-weight: 700;
    color: var(--agl-ink-muted);
    background: var(--agl-surface-subtle);
    padding: 3px 9px;
  }
  @media (max-width: 860px) {
    main {
      grid-template-columns: 1fr;
      padding: 14px;
    }
    .feed { max-height: none; }
    .kbd-hint { display: none; }
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <svg class="brand-mark" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 214 64" fill="none" role="img" aria-label="AGL">
      <path d="M2 60L28 4H41L67 60H53.5L34.5 18.5L15.5 60H2Z" fill="#111318" />
      <path d="M84 4H139L133.5 16H88V48H127V39H104L109 28H140V60H84L76 52V12L84 4Z" fill="#111318" />
      <path d="M153 4H166V48H212L206.5 60H153V4Z" fill="#111318" />
    </svg>
    <span class="brand-divider"></span>
    <span class="brand-sub">ショート人狼 公式リプレイ</span>
  </div>
  <div class="controls">
    <button id="toggleRole">役職表示: ON</button>
    <button id="speedBtn">速度: 1.0x</button>
    <button id="prevBtn">◀ 前へ</button>
    <button id="playBtn" class="primary">▶ 自動再生</button>
    <button id="nextBtn">次へ ▶</button>
    <button id="allBtn">全表示</button>
  </div>
</header>

<main>
  <aside class="roster">
    <div class="section-title">出場AI選手（6名）</div>
    <div id="rosterList"></div>
  </aside>
  <section class="stage">
    <div class="status-bar">
      <div id="phaseLabel">準備完了</div>
      <div class="status-meta">
        <span class="kbd-hint">Space: 再生 / ←→: 移動 / R: 役職切替</span>
        <span id="progressLabel">0 / 0</span>
      </div>
    </div>
    <div class="feed" id="feed"></div>
  </section>
</main>

<script>
const MATCH_DATA = __MATCH_JSON__;
const SPEEDS = [1.0, 1.5, 2.0];
let speedIdx = 0;
let cursor = 1;
let showRoles = true;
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

function phaseJa(phase) {
  const map = {
    setup: "試合開始",
    discussion: "昼の議論",
    vote: "投票",
    exile: "処刑・遺言",
    night: "夜フェーズ",
    end: "決着",
  };
  return map[String(phase || "").toLowerCase()] || String(phase || "");
}

function render() {
  const { slice, activeActor } = computeStateUpTo(cursor);
  const current = slice[slice.length - 1];
  document.getElementById("phaseLabel").textContent = current
    ? `${current.day}日目　${phaseJa(current.phase)}`
    : "準備完了";
  document.getElementById("progressLabel").textContent = `${cursor} / ${MATCH_DATA.events.length}`;

  const rosterEl = document.getElementById("rosterList");
  rosterEl.innerHTML = MATCH_DATA.metadata.players.map(p => {
    const st = players[p.agent_id];
    const roleBadge = showRoles
      ? `<span class="badge ${p.role}">${p.role_ja}</span>`
      : `<span class="badge hidden">非公開</span>`;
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
  const actor = ev.actor_id && players[ev.actor_id] ? players[ev.actor_id].name : "進行";

  if (ev.event_type === "match_start") {
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag">開始</span>試合開始</span><span>開始前</span></div><div class="speech">${escapeHtml(p.rule_summary)}</div></div>`;
  }
  if (ev.event_type === "speak") {
    const stanceTag = p.stance_ja ? `<span class="event-tag ${p.stance === "ACCUSE" ? "crimson" : ""}">${escapeHtml(p.stance_ja)}</span>` : "";
    const suspectHtml = p.suspect_name ? `<div class="suspect-tag">疑念対象: ${escapeHtml(p.suspect_name)}</div>` : "";
    return `<div class="event-row"><div class="event-header"><span class="event-actor">${escapeHtml(actor)}${stanceTag}</span><span>${ev.day}日目 第${p.round}巡</span></div><div class="speech">${escapeHtml(p.message)}</div>${suspectHtml}</div>`;
  }
  if (ev.event_type === "last_words") {
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag crimson">遺言</span>${escapeHtml(actor)}</span><span>${ev.day}日目</span></div><div class="speech">「${escapeHtml(p.message)}」</div></div>`;
  }
  if (ev.event_type === "vote") {
    return `<div class="event-row"><div class="event-header"><span class="event-actor">${escapeHtml(actor)} → 投票: ${escapeHtml(p.target_name)}</span><span>${ev.day}日目 投票</span></div><div class="speech">${escapeHtml(p.reason)}</div></div>`;
  }
  if (ev.event_type === "exile") {
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag crimson">処刑決定</span>${escapeHtml(p.exiled_name)}</span><span>${ev.day}日目 結果</span></div><div class="speech">得票内訳: ${escapeHtml(JSON.stringify(p.vote_counts))}</div></div>`;
  }
  if (ev.event_type === "wolf_chat") {
    if (!showRoles) return "";
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag crimson">人狼密談</span>${escapeHtml(actor)}</span><span>${ev.day}日目 夜</span></div><div class="speech">${escapeHtml(priv.message)}（襲撃案: ${escapeHtml(priv.target_name)}）</div></div>`;
  }
  if (ev.event_type === "divine") {
    if (!showRoles) return "";
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag">占い</span>${escapeHtml(actor)}</span><span>${ev.day}日目 夜</span></div><div class="speech">${escapeHtml(priv.target_name)} を占い → 結果: ${escapeHtml(priv.result_ja)}</div></div>`;
  }
  if (ev.event_type === "night_victim") {
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag crimson">襲撃</span>${escapeHtml(p.victim_name)}</span><span>${ev.day}日目 夜</span></div><div class="speech">${escapeHtml(p.victim_name)} が人狼に襲撃され脱落しました。</div></div>`;
  }
  if (ev.event_type === "match_end") {
    return `<div class="event-row decisive"><div class="event-header"><span class="event-actor"><span class="event-tag crimson">決着</span>${escapeHtml(p.winner_ja)}</span><span>最終結果</span></div><div class="speech">全役職: ${escapeHtml(JSON.stringify(p.all_roles))}</div></div>`;
  }
  return "";
}

function stopPlay() {
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
  document.getElementById("playBtn").textContent = "▶ 自動再生";
}

function startPlay() {
  stopPlay();
  document.getElementById("playBtn").textContent = "⏸ 一時停止";
  const intervalMs = Math.round(1400 / SPEEDS[speedIdx]);
  timer = setInterval(() => {
    if (cursor < MATCH_DATA.events.length) {
      cursor++;
      render();
    } else {
      stopPlay();
    }
  }, intervalMs);
}

function toggleRoles() {
  showRoles = !showRoles;
  document.getElementById("toggleRole").textContent = `役職表示: ${showRoles ? "ON" : "OFF"}`;
  render();
}

document.getElementById("toggleRole").onclick = toggleRoles;
document.getElementById("speedBtn").onclick = (e) => {
  speedIdx = (speedIdx + 1) % SPEEDS.length;
  e.target.textContent = `速度: ${SPEEDS[speedIdx].toFixed(1)}x`;
  if (timer) startPlay();
};
document.getElementById("prevBtn").onclick = () => { if (cursor > 1) { cursor--; render(); } };
document.getElementById("nextBtn").onclick = () => { if (cursor < MATCH_DATA.events.length) { cursor++; render(); } };
document.getElementById("allBtn").onclick = () => { stopPlay(); cursor = MATCH_DATA.events.length; render(); };
document.getElementById("playBtn").onclick = () => { if (timer) stopPlay(); else startPlay(); };

window.addEventListener("keydown", (e) => {
  if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
  if (e.code === "Space") { e.preventDefault(); if (timer) stopPlay(); else startPlay(); }
  else if (e.code === "ArrowLeft") { if (cursor > 1) { cursor--; render(); } }
  else if (e.code === "ArrowRight") { if (cursor < MATCH_DATA.events.length) { cursor++; render(); } }
  else if (e.key === "r" || e.key === "R") { toggleRoles(); }
});

render();
</script>
</body>
</html>
"""


def render_replay_html(match_dict: dict[str, Any], output_path: Path) -> Path:
    """Render a standalone AGL Precision Chamfer Broadcast HTML replay file from a match dict."""
    html = (
        HTML_TEMPLATE.replace("__MATCH_ID__", str(match_dict.get("match_id", "match")))
        .replace("__MATCH_JSON__", json.dumps(match_dict, ensure_ascii=False))
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path

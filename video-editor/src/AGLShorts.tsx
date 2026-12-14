import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadDefaultJapaneseParser } from "budoux";
import rawTimeline from "./timeline.json";

export interface WordTiming {
  text: string;
  startSec: number;
  endSec: number;
  highlight: boolean;
}

export interface PokerDuelistHud {
  name: string;
  holeCards: string[];
  equityPct: number;
  handRankJa: string;
  stack: number;
  bet: number;
  actionLabel: string;
  isAllIn: boolean;
}

export interface PokerHudData {
  street: string;
  pot: number;
  board: string[];
  duelists: PokerDuelistHud[];
}

export interface TimelineCut {
  id: string;
  startFrame: number;
  durationInFrames: number;
  preFrames: number;
  voiceLeadFrames: number;
  voiceDurationFrames: number;
  bgmSilenceBreak: boolean;
  bgmBreakFrames: number;
  layoutMode: "wide_16_9" | "closeup_9_16";
  transition: "cut" | "flash" | "wipe" | "zoom" | "slide" | string;
  phaseBadge: string;
  topContextTitle: string;
  topContextSub: string;
  statusStrip: string;
  speaker: string;
  roleBadge: string;
  modelTag: string;
  headline: string;
  subline: string;
  style: string;
  thoughtReveal: string;
  thoughtSpeaker: string;
  freezeFrame: boolean;
  clipSrc: string;
  voiceSrc: string;
  sfxSrc: string;
  sfxVolume: number;
  portraitSrc: string;
  words: WordTiming[];
  pokerHud?: PokerHudData;
}

export interface TimelineData {
  fps: number;
  width: number;
  height: number;
  bpm: number;
  totalFrames: number;
  title: string;
  seriesTag: string;
  bgmSrc: string;
  cuts: TimelineCut[];
}

const timeline = rawTimeline as unknown as TimelineData;

/**
 * Light-Mode Editorial Broadcast Palette (60-30-10)
 * - No pure #FFFFFF canvas glare, no pure #000000 contrast vibration
 * - Strictly 2 restrained accents on off-white
 * - Bottom YouTube UI safe zone (y >= 1445) uses calm dark charcoal for white UI legibility
 */
const PALETTE = {
  // Base (60%)
  canvas: "#F5F6F8",
  card: "#FFFFFF",
  cardTranslucent: "rgba(245, 246, 248, 0.96)",
  surfaceSubtle: "#EBEEF3",
  border: "rgba(17, 19, 24, 0.10)",
  hairline: "rgba(17, 19, 24, 0.18)",

  // Text / Structure (30%)
  ink: "#111318",
  inkMuted: "#5A6270",
  inkInverse: "#F5F6F8",

  // Accent (10%)
  crimson: "#D92D3E",
  cobalt: "#1D5BFF",

  // Stage & YouTube Bottom UI Safe Zone
  youtubeSafeDark: "#14161D",
  stageBacking: "#14161D",
} as const;

const TONE_COLOR = {
  base: PALETTE.ink,
  danger: PALETTE.crimson,
  gold: PALETTE.cobalt,
} as const;

type HighlightTone = keyof typeof TONE_COLOR;

const FONT_SANS = "'Noto Sans JP', 'Yu Gothic', 'Hiragino Kaku Gothic ProN', sans-serif";
const FONT_LATIN = "'Inter', 'Noto Sans JP', sans-serif";

/**
 * Custom geometric AGL wordmark (matches public/brand/agl-logo.svg).
 * Pure monochrome typographic mark — no motifs, no gradients, no glow.
 */
const AGLWordmark: React.FC<{ color?: string; height?: number }> = ({
  color = PALETTE.ink,
  height = 46,
}) => {
  const width = Math.round((height * 214) / 64);
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 214 64"
      width={width}
      height={height}
      fill="none"
      role="img"
      aria-label="AGL"
      style={{ display: "block", flexShrink: 0 }}
    >
      <path d="M2 60L28 4H41L67 60H53.5L34.5 18.5L15.5 60H2Z" fill={color} />
      <path
        d="M84 4H139L133.5 16H88V48H127V39H104L109 28H140V60H84L76 52V12L84 4Z"
        fill={color}
      />
      <path d="M153 4H166V48H212L206.5 60H153V4Z" fill={color} />
    </svg>
  );
};

/**
 * Restrained semantic speaker accent (replaces rainbow 10+ speaker colors).
 * Commentators: charcoal / slate. Players: faction-aligned crimson or cobalt.
 */
function resolveSpeakerAccent(cut: TimelineCut): string {
  if (
    cut.speaker === "zundamon" ||
    cut.speaker === "host_a" ||
    cut.speaker === "metan" ||
    cut.speaker === "host_b"
  ) {
    return cut.style === "hook" || cut.style === "finale" || cut.style === "twist"
      ? PALETTE.crimson
      : PALETTE.ink;
  }
  const role = cut.roleBadge || "";
  if (role.includes("人狼") || role.includes("狂人")) {
    return PALETTE.crimson;
  }
  if (role.includes("占い") || role.includes("霊媒") || role.includes("騎士") || role.includes("市民")) {
    return PALETTE.cobalt;
  }
  return PALETTE.inkMuted;
}

interface StyledChunk {
  text: string;
  tone: HighlightTone;
  charStart: number;
  charEnd: number;
}

const jpParser = loadDefaultJapaneseParser();

function parseStyledChunks(raw: string): { chunks: StyledChunk[]; totalChars: number } {
  const re = /\[\[(danger|gold):([^\]]+)\]\]/g;
  const segments: Array<{ text: string; tone: HighlightTone }> = [];
  let last = 0;
  for (const m of raw.matchAll(re)) {
    const idx = m.index ?? 0;
    if (idx > last) {
      segments.push({ text: raw.slice(last, idx), tone: "base" });
    }
    segments.push({ text: m[2], tone: m[1] as HighlightTone });
    last = idx + m[0].length;
  }
  if (last < raw.length) {
    segments.push({ text: raw.slice(last), tone: "base" });
  }

  const chunks: StyledChunk[] = [];
  let cursor = 0;
  for (const seg of segments) {
    const parts = jpParser.parse(seg.text);
    for (const part of parts) {
      if (!part) continue;
      chunks.push({
        text: part,
        tone: seg.tone,
        charStart: cursor,
        charEnd: cursor + part.length,
      });
      cursor += part.length;
    }
  }
  return { chunks, totalChars: Math.max(1, cursor) };
}

/** Split BudouX chunks cleanly into at most 2 balanced lines (<= maxCharsPerLine). */
function balanceTwoLines(chunks: StyledChunk[], maxCharsPerLine: number): StyledChunk[][] {
  const totalLen = chunks.reduce((acc, c) => acc + c.text.length, 0);
  if (totalLen <= maxCharsPerLine || chunks.length <= 1) {
    return [chunks];
  }
  const target = totalLen / 2;
  let bestIdx = 1;
  let bestDiff = Infinity;
  let running = 0;
  for (let i = 0; i < chunks.length - 1; i++) {
    running += chunks[i].text.length;
    const diff = Math.abs(running - target);
    if (diff < bestDiff) {
      bestDiff = diff;
      bestIdx = i + 1;
    }
  }
  return [chunks.slice(0, bestIdx), chunks.slice(bestIdx)];
}

/** Compute active speech progress [0..1] using VOICEVOX mora phrase timings. */
function getActiveWordRatio(words: WordTiming[], localVoiceSec: number): {
  ratio: number;
  active: boolean;
  isHighlightWord: boolean;
} {
  if (!words || words.length === 0 || localVoiceSec < 0) {
    return { ratio: -1, active: false, isHighlightWord: false };
  }
  const totalWordChars = Math.max(
    1,
    words.reduce((acc, w) => acc + Math.max(1, w.text.length), 0)
  );
  let accChars = 0;
  for (const w of words) {
    const wLen = Math.max(1, w.text.length);
    if (localVoiceSec >= w.startSec && localVoiceSec <= w.endSec + 0.05) {
      const span = Math.max(0.04, w.endSec - w.startSec);
      const frac = Math.min(1, Math.max(0, (localVoiceSec - w.startSec) / span));
      return {
        ratio: (accChars + wLen * frac) / totalWordChars,
        active: true,
        isHighlightWord: Boolean(w.highlight),
      };
    }
    accChars += wLen;
  }
  const lastEnd = words[words.length - 1]?.endSec ?? 0;
  if (localVoiceSec > lastEnd) {
    return { ratio: 1.05, active: false, isHighlightWord: false };
  }
  return { ratio: 0, active: false, isHighlightWord: false };
}

/**
 * Clean editorial typography on light surfaces.
 * Zero thick dark outline, zero neon text-shadow, crisp BudouX line breaks,
 * and subtle underline accent on the currently spoken mora phrase.
 */
const EditorialHeadline: React.FC<{
  text: string;
  maxCharsPerLine: number;
  fontSize: number;
  words?: WordTiming[];
  localVoiceSec?: number;
  baseColor?: string;
}> = ({
  text,
  maxCharsPerLine,
  fontSize,
  words,
  localVoiceSec = -1,
  baseColor = PALETTE.ink,
}) => {
  const { chunks, totalChars } = useMemo(() => parseStyledChunks(text), [text]);
  const lines = useMemo(
    () => balanceTwoLines(chunks, maxCharsPerLine),
    [chunks, maxCharsPerLine]
  );

  const speech = useMemo(
    () =>
      words
        ? getActiveWordRatio(words, localVoiceSec)
        : { ratio: -1, active: false, isHighlightWord: false },
    [words, localVoiceSec]
  );

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 6,
        width: "100%",
      }}
    >
      {lines.map((line, li) => (
        <div
          key={li}
          style={{
            display: "inline-flex",
            flexWrap: "nowrap",
            justifyContent: "center",
            alignItems: "baseline",
            whiteSpace: "nowrap",
            fontFamily: FONT_SANS,
            fontSize,
            fontWeight: 900,
            lineHeight: 1.24,
            letterSpacing: "-0.015em",
          }}
        >
          {line.map((chunk, ci) => {
            const cMid = (chunk.charStart + chunk.charEnd) / (2 * totalChars);
            const isSpeakingThis =
              speech.active &&
              Math.abs(cMid - speech.ratio) <= Math.max(0.14, chunk.text.length / totalChars);
            const color = chunk.tone === "base" ? baseColor : TONE_COLOR[chunk.tone];
            const underlineColor =
              chunk.tone === "danger"
                ? "rgba(217, 45, 62, 0.45)"
                : chunk.tone === "gold"
                ? "rgba(29, 91, 255, 0.45)"
                : "rgba(17, 19, 24, 0.24)";
            return (
              <span
                key={`fg-${li}-${ci}`}
                style={{
                  color,
                  borderBottom: isSpeakingThis
                    ? `3px solid ${underlineColor}`
                    : "3px solid transparent",
                  paddingBottom: 1,
                }}
              >
                {chunk.text}
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
};

const CHAMFER_14 =
  "polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px)";
const CHAMFER_8 =
  "polygon(8px 0, 100% 0, 100% calc(100% - 8px), calc(100% - 8px) 100%, 0 100%, 0 8px)";

const SUIT_GLYPH: Record<string, string> = {
  s: "♠",
  h: "♥",
  d: "♦",
  c: "♣",
};

const PokerCardTile: React.FC<{ card: string; compact?: boolean }> = ({
  card,
  compact = false,
}) => {
  const rank = card.slice(0, -1).toUpperCase();
  const suitKey = card.slice(-1).toLowerCase();
  const glyph = SUIT_GLYPH[suitKey] ?? "";
  const isRedSuit = suitKey === "h" || suitKey === "d";
  const ink = isRedSuit ? PALETTE.crimson : PALETTE.stageBacking;

  return (
    <div
      style={{
        width: compact ? 52 : 62,
        height: compact ? 68 : 82,
        backgroundColor: PALETTE.canvas,
        border: `1px solid ${PALETTE.hairline}`,
        clipPath: CHAMFER_8,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 2,
        fontFamily: FONT_LATIN,
        fontVariantNumeric: "tabular-nums",
        flexShrink: 0,
      }}
    >
      <span
        style={{
          fontSize: compact ? 23 : 27,
          fontWeight: 900,
          lineHeight: 1,
          color: ink,
          letterSpacing: "-0.02em",
        }}
      >
        {rank || "?"}
      </span>
      <span
        style={{
          fontSize: compact ? 18 : 21,
          lineHeight: 1,
          color: ink,
        }}
      >
        {glyph}
      </span>
    </div>
  );
};

/**
 * Precision Chamfer Broadcast Poker HUD (AGL 2-Tone #14161D x #F5F6F8).
 * Signal Crimson (#D92D3E) is reserved strictly for isAllIn emphasis and red card suits.
 * Rendered inside 9:16 safe zone (y = 196..1148, well above y = 1445).
 */
const PokerBroadcastOverlay: React.FC<{ hud: PokerHudData }> = ({ hud }) => {
  const d0 = hud.duelists[0];
  const d1 = hud.duelists[1];
  const eq0 = d0 ? Math.max(0, Math.min(100, d0.equityPct)) : 50;
  const eq1 = d1 ? Math.max(0, Math.min(100, d1.equityPct)) : 50;
  const eqSum = Math.max(1, eq0 + eq1);
  const leftBarPct = (eq0 / eqSum) * 100;

  return (
    <>
      {/* Upper Board & POT Broadcast Strip (y = 196..328) */}
      <div
        style={{
          position: "absolute",
          top: 196,
          left: 48,
          right: 48,
          zIndex: 24,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 940,
            clipPath: CHAMFER_14,
            display: "flex",
            alignItems: "stretch",
            backgroundColor: PALETTE.canvas,
            boxShadow: "0 10px 28px rgba(20, 22, 29, 0.28)",
          }}
        >
          {/* Dark 2-Tone Left Block: Street + POT */}
          <div
            style={{
              backgroundColor: PALETTE.stageBacking,
              color: PALETTE.inkInverse,
              padding: "16px 26px",
              minWidth: 260,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              gap: 4,
            }}
          >
            <span
              style={{
                fontFamily: FONT_LATIN,
                fontSize: 15,
                fontWeight: 800,
                letterSpacing: "0.14em",
                color: "rgba(245, 246, 248, 0.68)",
                textTransform: "uppercase",
              }}
            >
              {hud.street}
            </span>
            <div
              style={{
                display: "flex",
                alignItems: "baseline",
                gap: 10,
                fontVariantNumeric: "tabular-nums",
              }}
            >
              <span
                style={{
                  fontFamily: FONT_LATIN,
                  fontSize: 16,
                  fontWeight: 800,
                  letterSpacing: "0.08em",
                  color: "rgba(245, 246, 248, 0.72)",
                }}
              >
                POT
              </span>
              <span
                style={{
                  fontFamily: FONT_LATIN,
                  fontSize: 34,
                  fontWeight: 900,
                  color: PALETTE.inkInverse,
                  lineHeight: 1.05,
                }}
              >
                {hud.pot.toLocaleString("en-US")}
              </span>
            </div>
          </div>

          {/* Light 2-Tone Right Block: 5-Card Board */}
          <div
            style={{
              flex: 1,
              backgroundColor: PALETTE.canvas,
              padding: "14px 22px",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 12,
            }}
          >
            {[0, 1, 2, 3, 4].map((slotIdx) => {
              const card = hud.board[slotIdx];
              if (card) {
                return <PokerCardTile key={`${card}-${slotIdx}`} card={card} />;
              }
              return (
                <div
                  key={`empty-${slotIdx}`}
                  style={{
                    width: 62,
                    height: 82,
                    backgroundColor: PALETTE.surfaceSubtle,
                    border: `1px solid ${PALETTE.border}`,
                    clipPath: CHAMFER_8,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    color: PALETTE.inkMuted,
                    fontFamily: FONT_LATIN,
                    fontSize: 16,
                    fontWeight: 700,
                    opacity: 0.45,
                  }}
                >
                  —
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Lower Duelists & Equity Split Panel (y = 892..1146, safely above caption y = 1172) */}
      <div
        style={{
          position: "absolute",
          top: 892,
          left: 48,
          right: 48,
          zIndex: 24,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 940,
            clipPath: CHAMFER_14,
            backgroundColor: PALETTE.canvas,
            boxShadow: "0 12px 30px rgba(20, 22, 29, 0.30)",
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
          }}
        >
          {/* Dark 2-Tone Equity Split Header Band */}
          <div
            style={{
              backgroundColor: PALETTE.stageBacking,
              padding: "10px 22px 12px",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                fontFamily: FONT_LATIN,
                fontVariantNumeric: "tabular-nums",
              }}
            >
              <span
                style={{
                  fontSize: 20,
                  fontWeight: 900,
                  color: d0?.isAllIn ? PALETTE.crimson : PALETTE.inkInverse,
                }}
              >
                {d0 ? `${d0.name} ${d0.equityPct.toFixed(1)}%` : ""}
              </span>
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 800,
                  letterSpacing: "0.14em",
                  color: "rgba(245, 246, 248, 0.62)",
                }}
              >
                WIN EQUITY
              </span>
              <span
                style={{
                  fontSize: 20,
                  fontWeight: 900,
                  color: d1?.isAllIn ? PALETTE.crimson : PALETTE.inkInverse,
                }}
              >
                {d1 ? `${d1.equityPct.toFixed(1)}% ${d1.name}` : ""}
              </span>
            </div>

            {/* Crisp Equity Split Bar */}
            <div
              style={{
                width: "100%",
                height: 10,
                backgroundColor: "rgba(245, 246, 248, 0.16)",
                display: "flex",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${leftBarPct}%`,
                  height: "100%",
                  backgroundColor: d0?.isAllIn ? PALETTE.crimson : PALETTE.canvas,
                }}
              />
              <div
                style={{
                  flex: 1,
                  height: "100%",
                  backgroundColor: d1?.isAllIn ? PALETTE.crimson : PALETTE.inkMuted,
                }}
              />
            </div>
          </div>

          {/* Light 2-Tone Duelist Columns */}
          <div
            style={{
              display: "flex",
              alignItems: "stretch",
              backgroundColor: PALETTE.canvas,
            }}
          >
            {hud.duelists.slice(0, 2).map((duelist, idx) => (
              <div
                key={`${duelist.name}-${idx}`}
                style={{
                  flex: 1,
                  padding: "14px 20px 16px",
                  borderRight: idx === 0 ? `1px solid ${PALETTE.hairline}` : "none",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 14,
                }}
              >
                {/* Hole Cards */}
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  {duelist.holeCards.slice(0, 2).map((c, cIdx) => (
                    <PokerCardTile key={`${c}-${cIdx}`} card={c} compact />
                  ))}
                </div>

                {/* Stats & Action */}
                <div
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: idx === 0 ? "flex-start" : "flex-end",
                    gap: 4,
                    minWidth: 0,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span
                      style={{
                        fontFamily: FONT_LATIN,
                        fontSize: 22,
                        fontWeight: 900,
                        color: PALETTE.ink,
                        lineHeight: 1.1,
                      }}
                    >
                      {duelist.name}
                    </span>
                    {(duelist.isAllIn || duelist.actionLabel) && (
                      <span
                        style={{
                          backgroundColor: duelist.isAllIn
                            ? PALETTE.crimson
                            : PALETTE.stageBacking,
                          color: PALETTE.inkInverse,
                          fontFamily: FONT_LATIN,
                          fontSize: 13,
                          fontWeight: 900,
                          letterSpacing: "0.06em",
                          padding: "3px 8px",
                          clipPath: CHAMFER_8,
                          fontVariantNumeric: "tabular-nums",
                        }}
                      >
                        {duelist.isAllIn ? "ALL-IN" : duelist.actionLabel}
                      </span>
                    )}
                  </div>

                  <span
                    style={{
                      fontFamily: FONT_SANS,
                      fontSize: 18,
                      fontWeight: 800,
                      color: PALETTE.ink,
                      lineHeight: 1.2,
                    }}
                  >
                    {duelist.handRankJa || "—"}
                  </span>

                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 10,
                      fontFamily: FONT_LATIN,
                      fontSize: 15,
                      fontWeight: 700,
                      color: PALETTE.inkMuted,
                      fontVariantNumeric: "tabular-nums",
                    }}
                  >
                    <span>STACK {duelist.stack.toLocaleString("en-US")}</span>
                    {duelist.bet > 0 && (
                      <span>BET {duelist.bet.toLocaleString("en-US")}</span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
};

const CutScene: React.FC<{ cut: TimelineCut }> = ({ cut }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const accent = resolveSpeakerAccent(cut);
  const isWide = cut.layoutMode === "wide_16_9";
  const hasPokerHud = Boolean(cut.pokerHud);
  const hasThought = !hasPokerHud && Boolean(cut.thoughtReveal && cut.thoughtReveal.trim().length > 0);
  const isHookOrFinale = cut.style === "hook" || cut.style === "finale";
  const isDangerPhase =
    cut.style === "hook" ||
    cut.style === "finale" ||
    cut.style === "twist" ||
    cut.phaseBadge.includes("処刑") ||
    cut.phaseBadge.includes("決着") ||
    cut.phaseBadge.includes("襲撃");

  // Crisp editorial cut transitions (zero white flashbang!)
  const transZoom =
    cut.transition === "zoom"
      ? interpolate(frame, [0, 5], [1.09, 1.0], { extrapolateRight: "clamp" })
      : cut.transition === "flash"
      ? interpolate(frame, [0, 4], [1.055, 1.0], { extrapolateRight: "clamp" })
      : 1.0;

  const transSlideY =
    cut.transition === "flash" || cut.transition === "slide"
      ? interpolate(frame, [0, 4], [10, 0], { extrapolateRight: "clamp" })
      : 0;

  const wipePct =
    cut.transition === "wipe"
      ? interpolate(frame, [0, 4], [100, 0], { extrapolateRight: "clamp" })
      : 0;

  // Continuous subtle kinetic camera motion
  const motionScale = hasThought
    ? interpolate(frame, [0, cut.durationInFrames], [1.0, 1.065], { extrapolateRight: "clamp" })
    : isHookOrFinale
    ? interpolate(frame, [0, cut.durationInFrames], [1.01, 1.055], { extrapolateRight: "clamp" })
    : interpolate(frame, [0, cut.durationInFrames], [1.0, 1.032], { extrapolateRight: "clamp" });

  // Editorial caption slide-in
  const capSpring = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 280, mass: 0.6 },
  });
  const capY = interpolate(capSpring, [0, 1], [14, 0]);
  const capOpacity = interpolate(frame, [0, 3], [0, 1], { extrapolateRight: "clamp" });

  // Editorial thought-card entrance
  const thoughtSpring = spring({
    frame: Math.max(0, frame - 2),
    fps,
    config: { damping: 18, stiffness: 240, mass: 0.65 },
  });
  const thoughtY = interpolate(thoughtSpring, [0, 1], [12, 0]);
  const thoughtOpacity = interpolate(frame, [1, 5], [0, 1], { extrapolateRight: "clamp" });

  // Local speech time in seconds for mora-synced caption highlight
  const voiceOffsetFrames = cut.preFrames - cut.voiceLeadFrames;
  const localVoiceSec = (frame - voiceOffsetFrames) / fps;

  // Clean speaker display without decorative symbols
  const isAnnouncer = cut.speaker === "announcer";
  const isHostA = cut.speaker === "zundamon" || cut.speaker === "host_a";
  const isHostB = cut.speaker === "metan" || cut.speaker === "host_b";
  const speakerName = isAnnouncer
    ? "AGL公式実況"
    : isHostA
    ? "ずんだもん解説"
    : isHostB
    ? "四国めたん分析"
    : cut.speaker;
  const speakerMeta =
    !isAnnouncer && !isHostA && !isHostB
      ? [cut.roleBadge, cut.modelTag].filter(Boolean).join("　")
      : "";

  // Dynamic font size to enforce <= 2 crisp lines inside maxWidth=780
  const plainHeadlineLen = cut.headline.replace(/\[\[(danger|gold):([^\]]+)\]\]/g, "$2").length;
  const captionFontSize = plainHeadlineLen > 20 ? 42 : plainHeadlineLen > 15 ? 46 : 50;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: isWide ? PALETTE.canvas : PALETTE.stageBacking,
        overflow: "hidden",
        clipPath: wipePct > 0 ? `inset(0 ${wipePct}% 0 0)` : undefined,
      }}
    >
      {/* ===================== VISUAL STAGE (MODE A vs MODE B) ===================== */}
      {isWide ? (
        <>
          {/* Mode A Clean Off-White Editorial Upper Frame (y = 172..574) */}
          <div
            style={{
              position: "absolute",
              top: 174,
              left: 0,
              right: 0,
              height: 400,
              backgroundColor: PALETTE.canvas,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              padding: "0 76px",
              gap: 16,
              transform: `translateY(${transSlideY}px)`,
            }}
          >
            <div style={{ width: "100%", maxWidth: 940 }}>
              <EditorialHeadline
                text={cut.topContextTitle}
                maxCharsPerLine={17}
                fontSize={48}
              />
            </div>

            {cut.topContextSub && (
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 25,
                  fontWeight: 700,
                  color: PALETTE.inkMuted,
                  textAlign: "center",
                  lineHeight: 1.4,
                  maxWidth: 860,
                }}
              >
                {cut.topContextSub}
              </div>
            )}

            {/* Clean Editorial Status Strip (sharp 4px card, 1px hairline border) */}
            {cut.statusStrip && (
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 12,
                  padding: "8px 18px",
                  borderRadius: 4,
                  backgroundColor: PALETTE.card,
                  border: `1px solid ${PALETTE.border}`,
                  borderLeft: `4px solid ${isDangerPhase ? PALETTE.crimson : PALETTE.cobalt}`,
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 21,
                    fontWeight: 800,
                    letterSpacing: "0.02em",
                    color: PALETTE.ink,
                  }}
                >
                  {cut.statusStrip}
                </span>
              </div>
            )}
          </div>

          {/* Mode A Crisp 16:9 3D Studio Stage (1080x608 at y = 574..1182) */}
          <div
            style={{
              position: "absolute",
              top: 574,
              left: 0,
              width: 1080,
              height: 608,
              overflow: "hidden",
              borderTop: `1px solid ${PALETTE.hairline}`,
              borderBottom: `1px solid ${PALETTE.hairline}`,
              backgroundColor: PALETTE.stageBacking,
            }}
          >
            <div
              style={{
                width: "100%",
                height: "100%",
                transform: `scale(${motionScale * transZoom})`,
                transformOrigin: "center center",
              }}
            >
              {cut.clipSrc ? (
                <OffthreadVideo
                  src={staticFile(cut.clipSrc)}
                  style={{ width: "100%", height: "100%", objectFit: "cover" }}
                  muted
                />
              ) : null}
            </div>
          </div>

          {/* Mode A Light Caption Band Backdrop (y = 1182..1445) */}
          <div
            style={{
              position: "absolute",
              top: 1182,
              left: 0,
              right: 0,
              height: 264,
              backgroundColor: PALETTE.canvas,
            }}
          />
        </>
      ) : (
        <>
          {/* Mode B Full-Bleed 9:16 3D Character Close-Up */}
          <AbsoluteFill
            style={{
              transform: `scale(${motionScale * transZoom})`,
              transformOrigin: "50% 42%",
            }}
          >
            {cut.clipSrc ? (
              <OffthreadVideo
                src={staticFile(cut.clipSrc)}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
                muted
              />
            ) : null}
          </AbsoluteFill>
        </>
      )}

      {/* ===================== TOP EDITORIAL BRAND HEADER (y = 0..174) ===================== */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 174,
          backgroundColor: PALETTE.canvas,
          borderBottom: `1px solid ${PALETTE.border}`,
          boxShadow: isWide ? "none" : "0 4px 16px rgba(17, 19, 24, 0.08)",
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "center",
          padding: "76px 64px 18px",
          zIndex: 30,
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 940,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 24,
          }}
        >
          {/* Left: Prominent Custom AGL Wordmark + 1px Hairline + Program Name */}
          <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
            <AGLWordmark color={PALETTE.ink} height={46} />
            <div
              style={{
                width: 1,
                height: 36,
                backgroundColor: PALETTE.hairline,
              }}
            />
            <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 21,
                  fontWeight: 900,
                  color: PALETTE.ink,
                  letterSpacing: "0.02em",
                  lineHeight: 1.15,
                }}
              >
                {timeline.title}
              </span>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 16,
                  fontWeight: 700,
                  color: PALETTE.inkMuted,
                  letterSpacing: "0.03em",
                  lineHeight: 1.15,
                }}
              >
                {timeline.seriesTag}
              </span>
            </div>
          </div>

          {/* Right: Crisp Rectangular Phase Tag (borderRadius: 4, zero pills) */}
          <div
            style={{
              backgroundColor: isDangerPhase ? PALETTE.crimson : PALETTE.ink,
              color: PALETTE.inkInverse,
              fontFamily: FONT_SANS,
              fontSize: 18,
              fontWeight: 800,
              letterSpacing: "0.04em",
              padding: "7px 14px",
              borderRadius: 4,
              whiteSpace: "nowrap",
              flexShrink: 0,
            }}
          >
            {cut.phaseBadge}
          </div>
        </div>
      </div>

      {/* ===================== POKER BROADCAST HUD OVERLAY (Precision Chamfer) ===================== */}
      {cut.pokerHud && <PokerBroadcastOverlay hud={cut.pokerHud} />}

      {/* ===================== THOUGHT REVEAL EDITORIAL CARD (y = 975..1128) ===================== */}
      {hasThought && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: 962,
            display: "flex",
            justifyContent: "center",
            opacity: thoughtOpacity,
            transform: `translateY(${thoughtY}px)`,
            zIndex: 22,
          }}
        >
          <div
            style={{
              width: "100%",
              maxWidth: 820,
              backgroundColor: PALETTE.cardTranslucent,
              border: `1px solid ${PALETTE.border}`,
              borderLeft: `4px solid ${PALETTE.crimson}`,
              borderRadius: 6,
              padding: "12px 22px 14px",
              boxShadow: "0 8px 24px rgba(17, 19, 24, 0.14)",
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
              }}
            >
              <span
                style={{
                  backgroundColor: PALETTE.crimson,
                  color: PALETTE.inkInverse,
                  fontFamily: FONT_SANS,
                  fontSize: 15,
                  fontWeight: 800,
                  padding: "3px 9px",
                  borderRadius: 4,
                  letterSpacing: "0.04em",
                }}
              >
                非公開の思考ログ
              </span>
              <div
                style={{
                  width: 1,
                  height: 14,
                  backgroundColor: PALETTE.hairline,
                }}
              />
              <span
                style={{
                  fontFamily: FONT_LATIN,
                  fontSize: 17,
                  fontWeight: 700,
                  color: PALETTE.inkMuted,
                  letterSpacing: "0.02em",
                }}
              >
                {cut.thoughtSpeaker || cut.speaker}
              </span>
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 25,
                fontWeight: 800,
                lineHeight: 1.35,
                color: PALETTE.ink,
                wordBreak: "keep-all",
              }}
            >
              「{cut.thoughtReveal}」
            </div>
          </div>
        </div>
      )}

      {/* ===================== OPTICAL CENTER x=540 CAPTIONS (y = 1188..1435) ===================== */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: isWide ? 1196 : 1172,
          height: 248,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          opacity: capOpacity,
          transform: `translateY(${capY}px)`,
          zIndex: 25,
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: isWide ? 780 : 820,
            backgroundColor: isWide ? "transparent" : PALETTE.cardTranslucent,
            border: isWide ? "none" : `1px solid ${PALETTE.border}`,
            borderTop: isWide ? "none" : `4px solid ${accent}`,
            borderRadius: isWide ? 0 : 8,
            boxShadow: isWide ? "none" : "0 8px 24px rgba(17, 19, 24, 0.14)",
            padding: isWide ? "0" : "18px 26px 20px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 12,
          }}
        >
          {/* Speaker Identity & Context Row (zero pills, 1px hairline dividers) */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 14,
              flexWrap: "wrap",
            }}
          >
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 10,
                backgroundColor: isWide ? PALETTE.card : PALETTE.surfaceSubtle,
                border: `1px solid ${PALETTE.border}`,
                borderLeft: `4px solid ${accent}`,
                borderRadius: 4,
                padding: cut.portraitSrc ? "4px 14px 4px 6px" : "5px 14px",
              }}
            >
              {cut.portraitSrc && (
                <Img
                  src={staticFile(cut.portraitSrc)}
                  style={{
                    width: 28,
                    height: 28,
                    borderRadius: 4,
                    objectFit: "cover",
                    border: `1px solid ${PALETTE.border}`,
                  }}
                />
              )}
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 19,
                  fontWeight: 900,
                  color: PALETTE.ink,
                  letterSpacing: "0.02em",
                }}
              >
                {speakerName}
              </span>
              {speakerMeta && (
                <>
                  <div
                    style={{
                      width: 1,
                      height: 15,
                      backgroundColor: PALETTE.hairline,
                    }}
                  />
                  <span
                    style={{
                      fontFamily: FONT_LATIN,
                      fontSize: 16,
                      fontWeight: 700,
                      color: PALETTE.inkMuted,
                    }}
                  >
                    {speakerMeta}
                  </span>
                </>
              )}
            </div>

            {cut.subline && (
              <>
                <div
                  style={{
                    width: 1,
                    height: 18,
                    backgroundColor: PALETTE.hairline,
                  }}
                />
                <span
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 19,
                    fontWeight: 800,
                    color: PALETTE.inkMuted,
                    letterSpacing: "0.02em",
                  }}
                >
                  {cut.subline}
                </span>
              </>
            )}
          </div>

          {/* Crisp Editorial BudouX Mora-Synced Caption (<= 2 lines) */}
          <EditorialHeadline
            text={cut.headline}
            maxCharsPerLine={12}
            fontSize={captionFontSize}
            words={cut.words}
            localVoiceSec={localVoiceSec}
            baseColor={PALETTE.ink}
          />
        </div>
      </div>

      {/* ===================== BOTTOM YOUTUBE UI SAFE ZONE (y >= 1445 calm dark charcoal) ===================== */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: isWide ? 1445 : 1420,
          bottom: 0,
          background: isWide
            ? PALETTE.youtubeSafeDark
            : `linear-gradient(180deg, rgba(20, 22, 29, 0) 0%, rgba(20, 22, 29, 0.90) 10%, ${PALETTE.youtubeSafeDark} 22%, ${PALETTE.youtubeSafeDark} 100%)`,
          borderTop: isWide ? `1px solid ${PALETTE.hairline}` : "none",
          zIndex: 20,
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

/** Compute frame-accurate BGM volume with -8 dB speech ducking and 0.15s total silence breaks. */
function computeBgmVolume(globalFrame: number): number {
  const IDLE_VOL = 0.34;
  const DUCK_VOL = 0.13; // ~ -8.3 dB under speech

  // 1. Check deliberate pre-twist total silence breaks
  for (const cut of timeline.cuts) {
    if (cut.bgmSilenceBreak && cut.bgmBreakFrames > 0) {
      const bStart = cut.startFrame;
      const bEnd = cut.startFrame + cut.bgmBreakFrames;
      if (globalFrame >= bStart && globalFrame < bEnd) {
        return 0.0;
      }
    }
  }

  // 2. Smooth fade-out only on the very last 2 frames (seamless loop handoff)
  const loopEdge = timeline.totalFrames - 2;
  if (globalFrame >= loopEdge) {
    return interpolate(globalFrame, [loopEdge, timeline.totalFrames], [DUCK_VOL, 0.08], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  }

  // 3. Check speech intervals with 3-frame attack / 5-frame release ducking envelope
  let minDuckFactor = 1.0;
  for (const cut of timeline.cuts) {
    if (!cut.voiceSrc || cut.voiceDurationFrames <= 0) continue;
    const vStart = Math.max(0, cut.startFrame + cut.preFrames - cut.voiceLeadFrames);
    const vEnd = vStart + cut.voiceDurationFrames;

    if (globalFrame >= vStart - 3 && globalFrame <= vEnd + 5) {
      let factor = 0.0;
      if (globalFrame < vStart) {
        factor = (vStart - globalFrame) / 3.0;
      } else if (globalFrame > vEnd) {
        factor = (globalFrame - vEnd) / 5.0;
      }
      minDuckFactor = Math.min(minDuckFactor, factor);
    }
  }

  return DUCK_VOL + (IDLE_VOL - DUCK_VOL) * minDuckFactor;
}

export const AGLShorts: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.canvas }}>
      {/* Studio-Grade 128 BPM Esports BGM with Dynamic Ducking & Pre-Twist Silence Breaks */}
      <Audio src={staticFile(timeline.bgmSrc)} volume={computeBgmVolume} />

      {/* Visual Cut Sequences */}
      {timeline.cuts.map((cut) => (
        <Sequence
          key={`vis-${cut.id}`}
          from={cut.startFrame}
          durationInFrames={cut.durationInFrames}
        >
          <CutScene cut={cut} />
        </Sequence>
      ))}

      {/* Top-Level Audio Track for Expressive VOICEVOX (supports -2f J-cut lead across cut boundaries!) */}
      {timeline.cuts.map((cut) => {
        if (!cut.voiceSrc) return null;
        const audioStart = Math.max(0, cut.startFrame + cut.preFrames - cut.voiceLeadFrames);
        return (
          <Sequence key={`vox-${cut.id}`} from={audioStart}>
            <Audio src={staticFile(cut.voiceSrc)} volume={1.0} />
          </Sequence>
        );
      })}

      {/* Top-Level Curated Studio SFX Track (fires right on beat or right after 0.15s silence break!) */}
      {timeline.cuts.map((cut) => {
        if (!cut.sfxSrc) return null;
        const sfxStart = cut.bgmSilenceBreak
          ? cut.startFrame + cut.bgmBreakFrames
          : cut.startFrame;
        return (
          <Sequence key={`sfx-${cut.id}`} from={sfxStart}>
            <Audio src={staticFile(cut.sfxSrc)} volume={cut.sfxVolume ?? 0.78} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

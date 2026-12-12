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
  transition: "cut" | "flash" | "wipe" | "zoom" | string;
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

const SPEAKER_ACCENT: Record<string, string> = {
  zundamon: "#22c55e",
  host_a: "#22c55e",
  metan: "#ec4899",
  host_b: "#ec4899",
  Orion: "#f59e0b",
  Lyra: "#10b981",
  Vega: "#f43f5e",
  Draco: "#8b5cf6",
  Kestrel: "#eab308",
  Cygni: "#06b6d4",
  Sirius: "#0ea5e9",
  Altair: "#f97316",
};

const TONE_COLOR = {
  base: "#ffffff",
  danger: "#FF3B5C",
  gold: "#FFD43B",
} as const;

type HighlightTone = keyof typeof TONE_COLOR;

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

const HighlightedText: React.FC<{
  text: string;
  maxCharsPerLine: number;
  fontSize: number;
  accent: string;
  words?: WordTiming[];
  localVoiceSec?: number;
  baseColor?: string;
}> = ({
  text,
  maxCharsPerLine,
  fontSize,
  accent,
  words,
  localVoiceSec = -1,
  baseColor = TONE_COLOR.base,
}) => {
  const { chunks, totalChars } = useMemo(() => parseStyledChunks(text), [text]);
  const lines = useMemo(
    () => balanceTwoLines(chunks, maxCharsPerLine),
    [chunks, maxCharsPerLine]
  );

  const speech = useMemo(
    () => (words ? getActiveWordRatio(words, localVoiceSec) : { ratio: -1, active: false, isHighlightWord: false }),
    [words, localVoiceSec]
  );

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 4,
        width: "100%",
      }}
    >
      {lines.map((line, li) => (
        <div
          key={li}
          style={{
            position: "relative",
            display: "inline-flex",
            justifyContent: "center",
            alignItems: "baseline",
            whiteSpace: "nowrap",
          }}
        >
          {/* Back Layer: Unified thick dark outline + drop shadow (zero inter-character stroke overlap!) */}
          <div
            aria-hidden
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              flexWrap: "nowrap",
              justifyContent: "center",
              alignItems: "baseline",
              whiteSpace: "nowrap",
              fontFamily: "'Noto Sans JP', 'Yu Gothic', 'Meiryo', sans-serif",
              fontSize,
              fontWeight: 900,
              lineHeight: 1.22,
              color: "#090A0F",
              WebkitTextStroke: "11px #090A0F",
              filter: `drop-shadow(0 0 3px ${accent}aa) drop-shadow(0 5px 0 rgba(7,10,18,0.98)) drop-shadow(0 10px 18px rgba(0,0,0,0.82))`,
              pointerEvents: "none",
              userSelect: "none",
            }}
          >
            {line.map((chunk, ci) => (
              <span key={`bg-${li}-${ci}`}>{chunk.text}</span>
            ))}
          </div>

          {/* Front Layer: Crisp unstroked vivid fill colors + mora-synced active glow */}
          <div
            style={{
              position: "relative",
              display: "flex",
              flexWrap: "nowrap",
              justifyContent: "center",
              alignItems: "baseline",
              whiteSpace: "nowrap",
              fontFamily: "'Noto Sans JP', 'Yu Gothic', 'Meiryo', sans-serif",
              fontSize,
              fontWeight: 900,
              lineHeight: 1.22,
            }}
          >
            {line.map((chunk, ci) => {
              const cMid = (chunk.charStart + chunk.charEnd) / (2 * totalChars);
              const isSpeakingThis =
                speech.active &&
                Math.abs(cMid - speech.ratio) <= Math.max(0.14, chunk.text.length / totalChars);
              const color = chunk.tone === "base" ? baseColor : TONE_COLOR[chunk.tone];
              return (
                <span
                  key={`fg-${li}-${ci}`}
                  style={{
                    color,
                    WebkitTextStroke: "0px transparent",
                    textShadow:
                      chunk.tone !== "base"
                        ? `0 0 12px ${color}99`
                        : isSpeakingThis
                        ? `0 0 14px rgba(255,255,255,0.75)`
                        : "none",
                    filter: isSpeakingThis ? "brightness(1.12)" : "none",
                  }}
                >
                  {chunk.text}
                </span>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
};

const CutScene: React.FC<{ cut: TimelineCut }> = ({ cut }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const accent = SPEAKER_ACCENT[cut.speaker] ?? "#38bdf8";
  const isWide = cut.layoutMode === "wide_16_9";
  const hasThought = Boolean(cut.thoughtReveal && cut.thoughtReveal.trim().length > 0);
  const isHookOrFinale = cut.style === "hook" || cut.style === "finale";

  // Crisp entry transition effects (3-4 frame wipe / zoom-punch / flash)
  const transZoom =
    cut.transition === "zoom"
      ? interpolate(frame, [0, 5], [1.11, 1.0], { extrapolateRight: "clamp" })
      : cut.transition === "flash"
      ? interpolate(frame, [0, 4], [1.06, 1.0], { extrapolateRight: "clamp" })
      : 1.0;

  const flashAlpha =
    cut.transition === "flash"
      ? interpolate(frame, [0, 4], [0.58, 0], { extrapolateRight: "clamp" })
      : 0;

  const wipePct =
    cut.transition === "wipe"
      ? interpolate(frame, [0, 4], [100, 0], { extrapolateRight: "clamp" })
      : 0;

  // Continuous kinetic camera motion (eliminates stagnant frozen clips)
  const motionScale = hasThought
    ? interpolate(frame, [0, cut.durationInFrames], [1.0, 1.075], { extrapolateRight: "clamp" })
    : isHookOrFinale
    ? interpolate(frame, [0, cut.durationInFrames], [1.01, 1.065], { extrapolateRight: "clamp" })
    : interpolate(frame, [0, cut.durationInFrames], [1.0, 1.038], { extrapolateRight: "clamp" });

  // Caption spring pop-in
  const capSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 260, mass: 0.65 },
  });
  const capScale = interpolate(capSpring, [0, 1], [0.88, 1.0]);
  const capY = interpolate(capSpring, [0, 1], [18, 0]);
  const capOpacity = interpolate(frame, [0, 3], [0, 1], { extrapolateRight: "clamp" });

  // Thought-reveal card spring entrance
  const thoughtSpring = spring({
    frame: Math.max(0, frame - 2),
    fps,
    config: { damping: 14, stiffness: 220, mass: 0.72 },
  });
  const thoughtScale = interpolate(thoughtSpring, [0, 1], [0.9, 1.0]);
  const thoughtOpacity = interpolate(frame, [1, 6], [0, 1], { extrapolateRight: "clamp" });

  // Local speech time in seconds for mora-synced caption highlight
  const voiceOffsetFrames = cut.preFrames - cut.voiceLeadFrames;
  const localVoiceSec = (frame - voiceOffsetFrames) / fps;

  // Speaker badge text
  const speakerLabel =
    cut.speaker === "zundamon" || cut.speaker === "host_a"
      ? "ずんだもん解説"
      : cut.speaker === "metan" || cut.speaker === "host_b"
      ? "四国めたん分析"
      : `${cut.speaker}${cut.roleBadge ? ` (${cut.roleBadge})` : ""}${cut.modelTag ? ` · ${cut.modelTag}` : ""}`;

  // Dynamic font size to enforce <= 2 crisp lines inside maxWidth=780
  const plainHeadlineLen = cut.headline.replace(/\[\[(danger|gold):([^\]]+)\]\]/g, "$2").length;
  const captionFontSize = plainHeadlineLen > 22 ? 44 : plainHeadlineLen > 16 ? 48 : 52;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#070a12",
        overflow: "hidden",
        clipPath: wipePct > 0 ? `inset(0 ${wipePct}% 0 0)` : undefined,
      }}
    >
      {/* ===================== VISUAL STAGE (MODE A vs MODE B) ===================== */}
      {isWide ? (
        <>
          {/* Mode A Ambient Darkened Blurred Fill */}
          <AbsoluteFill
            style={{
              transform: "scale(1.22)",
              filter: "blur(28px) brightness(0.26) saturate(1.15)",
            }}
          >
            <OffthreadVideo
              src={staticFile(cut.clipSrc)}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
              muted
            />
          </AbsoluteFill>

          {/* Subtle esports vertical vignette over ambient fill */}
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(7,10,18,0.88) 0%, rgba(7,10,18,0.52) 28%, rgba(7,10,18,0.22) 55%, rgba(7,10,18,0.88) 80%, #070a12 100%)",
            }}
          />

          {/* Mode A Persistent Upper Context Headline (y = 200..548, centered x = 540) */}
          <div
            style={{
              position: "absolute",
              top: 204,
              left: 0,
              right: 0,
              height: 342,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              padding: "0 68px",
              gap: 14,
            }}
          >
            <div style={{ width: "100%", maxWidth: 920 }}>
              <HighlightedText
                text={cut.topContextTitle}
                maxCharsPerLine={14}
                fontSize={46}
                accent="#38bdf8"
              />
            </div>

            {cut.topContextSub && (
              <div
                style={{
                  fontFamily: "'Noto Sans JP', 'Yu Gothic', sans-serif",
                  fontSize: 27,
                  fontWeight: 800,
                  color: "#e2e8f0",
                  textAlign: "center",
                  textShadow: "0 3px 12px rgba(0,0,0,0.9)",
                  maxWidth: 880,
                }}
              >
                {cut.topContextSub}
              </div>
            )}

            {/* Alive Counter / CO Clash Strip */}
            {cut.statusStrip && (
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 10,
                  padding: "7px 22px",
                  borderRadius: 999,
                  backgroundColor: "rgba(15, 23, 42, 0.88)",
                  border: `2px solid ${accent}bb`,
                  boxShadow: `0 0 18px ${accent}33`,
                }}
              >
                <div
                  style={{
                    width: 10,
                    height: 10,
                    borderRadius: "50%",
                    backgroundColor: accent,
                    boxShadow: `0 0 10px ${accent}`,
                  }}
                />
                <span
                  style={{
                    fontFamily: "'Noto Sans JP', 'Inter', sans-serif",
                    fontSize: 22,
                    fontWeight: 800,
                    letterSpacing: "0.04em",
                    color: "#f8fafc",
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
              borderTop: `2.5px solid ${accent}cc`,
              borderBottom: `2.5px solid ${accent}cc`,
              boxShadow: `0 0 36px rgba(0,0,0,0.85), 0 0 24px ${accent}33`,
              backgroundColor: "#0b101d",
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
              <OffthreadVideo
                src={staticFile(cut.clipSrc)}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
                muted
              />
            </div>
          </div>
        </>
      ) : (
        <>
          {/* Mode B Full-Bleed 9:16 3D Character Close-Up (character framed in y = 200..1120) */}
          <AbsoluteFill
            style={{
              transform: `scale(${motionScale * transZoom})`,
              transformOrigin: "50% 42%",
            }}
          >
            <OffthreadVideo
              src={staticFile(cut.clipSrc)}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
              muted
            />
          </AbsoluteFill>

          {/* Subtle lower fade to guarantee caption readability without blocking character face */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: 1060,
              height: 410,
              background:
                "linear-gradient(180deg, rgba(7,10,18,0) 0%, rgba(7,10,18,0.72) 34%, rgba(7,10,18,0.96) 92%, #070a12 100%)",
            }}
          />
        </>
      )}

      {/* Dramatic Crimson/Purple Vignette on Thought Reveal */}
      {hasThought && (
        <AbsoluteFill
          style={{
            background:
              "radial-gradient(circle at 50% 38%, rgba(28, 8, 52, 0.14) 0%, rgba(36, 7, 46, 0.56) 72%, rgba(12, 4, 24, 0.82) 100%)",
            pointerEvents: "none",
          }}
        />
      )}

      {/* ===================== THOUGHT REVEAL CARD (y = 985..1120, inside 880..1130) ===================== */}
      {hasThought && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: 985,
            display: "flex",
            justifyContent: "center",
            opacity: thoughtOpacity,
            transform: `scale(${thoughtScale})`,
            zIndex: 18,
          }}
        >
          <div
            style={{
              width: "100%",
              maxWidth: 820,
              background:
                "linear-gradient(135deg, rgba(36, 10, 68, 0.95) 0%, rgba(72, 12, 54, 0.94) 100%)",
              border: "3px solid #c084fc",
              borderRadius: 16,
              padding: "11px 22px 13px",
              boxShadow:
                "0 14px 36px rgba(0,0,0,0.75), 0 0 26px rgba(192,132,252,0.38)",
              display: "flex",
              flexDirection: "column",
              gap: 5,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
              }}
            >
              <span
                style={{
                  backgroundColor: "#FF3B5C",
                  color: "#ffffff",
                  fontFamily: "'Noto Sans JP', 'Inter', sans-serif",
                  fontSize: 16,
                  fontWeight: 900,
                  padding: "2px 10px",
                  borderRadius: 6,
                  letterSpacing: "0.06em",
                }}
              >
                非公開の思考ログ
              </span>
              <span
                style={{
                  fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
                  fontSize: 18,
                  fontWeight: 800,
                  color: "#e9d5ff",
                  letterSpacing: "0.04em",
                }}
              >
                // {cut.thoughtSpeaker || cut.speaker}
              </span>
            </div>
            <div
              style={{
                fontFamily: "'Noto Sans JP', 'Yu Gothic', sans-serif",
                fontSize: 27,
                fontWeight: 900,
                lineHeight: 1.3,
                color: "#ffffff",
                textShadow: "0 2px 8px rgba(0,0,0,0.7)",
                wordBreak: "keep-all",
              }}
            >
              「{cut.thoughtReveal}」
            </div>
          </div>
        </div>
      )}

      {/* ===================== SOLID OPAQUE TOP BRAND MASK (y = 0..165) ===================== */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 178,
          background:
            "linear-gradient(180deg, #070a12 0%, #070a12 88%, rgba(7,10,18,0) 100%)",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "flex-start",
          paddingTop: 76,
          gap: 8,
          zIndex: 30,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div
            style={{
              width: 6,
              height: 24,
              borderRadius: 2,
              backgroundColor: "#38bdf8",
              boxShadow: "0 0 10px #38bdf8",
            }}
          />
          <span
            style={{
              fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
              fontSize: 24,
              fontWeight: 900,
              letterSpacing: "0.1em",
              color: "#ffffff",
            }}
          >
            {timeline.title}
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span
            style={{
              fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
              fontSize: 17,
              fontWeight: 800,
              color: "#090a0f",
              backgroundColor: "#38bdf8",
              padding: "3px 12px",
              borderRadius: 999,
              letterSpacing: "0.06em",
            }}
          >
            {cut.phaseBadge}
          </span>
          <span
            style={{
              fontFamily: "'Noto Sans JP', 'Inter', sans-serif",
              fontSize: 17,
              fontWeight: 800,
              color: "#cbd5e1",
              backgroundColor: "rgba(30, 41, 59, 0.9)",
              border: "1px solid rgba(148, 163, 184, 0.35)",
              padding: "3px 12px",
              borderRadius: 999,
              letterSpacing: "0.04em",
            }}
          >
            {timeline.seriesTag}
          </span>
        </div>
      </div>

      {/* ===================== OPTICAL CENTER x=540 CAPTIONS (y = 1190..1435) ===================== */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 1188,
          height: 252,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "flex-start",
          opacity: capOpacity,
          transform: `translateY(${capY}px) scale(${capScale})`,
          zIndex: 25,
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 780,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 10,
          }}
        >
          {/* Speaker Badge + Subline Context Tag */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 10,
              flexWrap: "wrap",
            }}
          >
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 9,
                backgroundColor: "rgba(9, 10, 15, 0.94)",
                border: `2.5px solid ${accent}`,
                borderRadius: 999,
                padding: cut.portraitSrc ? "4px 16px 4px 5px" : "5px 16px",
                boxShadow: `0 6px 18px rgba(0,0,0,0.6), 0 0 12px ${accent}44`,
              }}
            >
              {cut.portraitSrc ? (
                <Img
                  src={staticFile(cut.portraitSrc)}
                  style={{
                    width: 30,
                    height: 30,
                    borderRadius: "50%",
                    objectFit: "cover",
                    border: "1.5px solid rgba(255,255,255,0.45)",
                  }}
                />
              ) : (
                <div
                  style={{
                    width: 11,
                    height: 11,
                    borderRadius: "50%",
                    backgroundColor: accent,
                    boxShadow: `0 0 8px ${accent}`,
                  }}
                />
              )}
              <span
                style={{
                  fontFamily: "'Noto Sans JP', 'Yu Gothic UI', sans-serif",
                  fontSize: 20,
                  fontWeight: 800,
                  color: "#f8fafc",
                  letterSpacing: "0.03em",
                }}
              >
                {speakerLabel}
              </span>
            </div>

            {cut.subline && (
              <div
                style={{
                  backgroundColor: "rgba(15, 23, 42, 0.92)",
                  border: "1.5px solid rgba(255, 212, 59, 0.55)",
                  borderRadius: 999,
                  padding: "5px 14px",
                  fontFamily: "'Noto Sans JP', sans-serif",
                  fontSize: 18,
                  fontWeight: 800,
                  color: "#FFD43B",
                  letterSpacing: "0.03em",
                  boxShadow: "0 4px 12px rgba(0,0,0,0.45)",
                }}
              >
                {cut.subline}
              </div>
            )}
          </div>

          {/* Double-Stroke BudouX Mora-Synced Caption (<= 2 lines) */}
          <HighlightedText
            text={cut.headline}
            maxCharsPerLine={12}
            fontSize={captionFontSize}
            accent={accent}
            words={cut.words}
            localVoiceSec={localVoiceSec}
            baseColor={cut.style === "hook" || cut.style === "finale" ? "#FFF7CC" : "#ffffff"}
          />
        </div>
      </div>

      {/* ===================== BOTTOM YOUTUBE SAFE ZONE (y >= 1450 strictly empty) ===================== */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 1444,
          bottom: 0,
          background:
            "linear-gradient(180deg, rgba(7,10,18,0) 0%, #070a12 7%, #070a12 100%)",
          zIndex: 20,
          pointerEvents: "none",
        }}
      />

      {/* Snappy Impact Flash Overlay */}
      {flashAlpha > 0.01 && (
        <AbsoluteFill
          style={{
            backgroundColor: `rgba(255, 255, 255, ${flashAlpha})`,
            zIndex: 40,
            pointerEvents: "none",
          }}
        />
      )}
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
    <AbsoluteFill style={{ backgroundColor: "#070a12" }}>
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

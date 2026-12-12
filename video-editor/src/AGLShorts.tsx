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
import timeline from "./timeline.json";

type Cut = (typeof timeline.cuts)[number];

const SPEAKER_ACCENT: Record<string, string> = {
  zundamon: "#16a34a",
  metan: "#db2777",
  Cygni: "#0284c7",
  Vega: "#e11d48",
  Draco: "#7c3aed",
  Kestrel: "#0ea5e9",
  Orion: "#d97706",
  Lyra: "#10b981",
};

const jpParser = loadDefaultJapaneseParser();

/** Renders Japanese text split cleanly at natural Bunsetsu phrase boundaries via BudouX. */
const JapanesePhraseText: React.FC<{ text: string }> = ({ text }) => {
  const chunks = useMemo(() => jpParser.parse(text), [text]);
  return (
    <>
      {chunks.map((chunk, i) => (
        <span key={i} style={{ display: "inline-block" }}>
          {chunk}
        </span>
      ))}
    </>
  );
};

const CutScene: React.FC<{ cut: Cut }> = ({ cut }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const accent = SPEAKER_ACCENT[cut.speaker] ?? "#0ea5e9";
  const isGold = ["hook", "player_hero", "highlight", "finale"].includes(cut.style);

  // Crisp Sakurai-style spring pop-in for captions
  const pop = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 240, mass: 0.7 },
  });
  const capScale = interpolate(pop, [0, 1], [0.84, 1]);
  const capY = interpolate(pop, [0, 1], [24, 0]);
  const capOpacity = interpolate(frame, [0, 4], [0, 1], { extrapolateRight: "clamp" });

  // Dramatic dark dim + subtle zoom for freeze-frame subtext reveal
  const dimAlpha = cut.freezeFrame
    ? interpolate(frame, [0, 6], [0, 0.48], { extrapolateRight: "clamp" })
    : 0;
  const videoScale = cut.freezeFrame
    ? interpolate(frame, [0, cut.durationInFrames], [1.0, 1.045], { extrapolateRight: "clamp" })
    : 1.0;

  // Subtext card spring slide-in
  const subPop = spring({
    frame: Math.max(0, frame - 3),
    fps,
    config: { damping: 15, stiffness: 210, mass: 0.8 },
  });
  const subX = interpolate(subPop, [0, 1], [-48, 0]);
  const subOpacity = interpolate(frame, [2, 8], [0, 1], { extrapolateRight: "clamp" });

  const speakerLabel =
    cut.speaker === "zundamon"
      ? "ずんだもん · 公式解説"
      : cut.speaker === "metan"
      ? "四国めたん · 公式分析"
      : `${cut.speaker.toUpperCase()} · ${cut.modelTag}`;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0a0e18", overflow: "hidden" }}>
      {/* Full-bleed 9:16 3D Tabletop Studio Footage */}
      <AbsoluteFill style={{ transform: `scale(${videoScale})` }}>
        <OffthreadVideo
          src={staticFile(cut.clipSrc)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
          muted
        />
      </AbsoluteFill>

      {/* Freeze-frame dramatic dim backdrop */}
      {cut.freezeFrame && (
        <AbsoluteFill style={{ backgroundColor: `rgba(8, 11, 20, ${dimAlpha})` }} />
      )}

      {/* VCT/LoL-style Top Minimalist Brand Header (cleanly masks studio corner HUD) */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 206,
          background:
            "linear-gradient(180deg, rgba(10,14,24,0.97) 0%, rgba(10,14,24,0.94) 68%, rgba(10,14,24,0) 100%)",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          paddingTop: 64,
          gap: 8,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 7, height: 26, borderRadius: 2, backgroundColor: "#38bdf8" }} />
          <span
            style={{
              fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
              fontSize: 28,
              fontWeight: 900,
              letterSpacing: "0.14em",
              color: "#ffffff",
            }}
          >
            AGL
          </span>
        </div>
        <div
          style={{
            fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
            fontSize: 19,
            fontWeight: 700,
            letterSpacing: "0.08em",
            color: "#94a3b8",
          }}
        >
          AI GAMING LEAGUE · MATCH #3030 · {cut.modelTag}
        </div>
        <div style={{ width: 240, height: 1.5, backgroundColor: "rgba(255,255,255,0.18)", marginTop: 2 }} />
      </div>

      {/* Center-Lower Caption & Subtext Dock (strictly inside Shorts Safe Zone: y <= 1470, right >= 150px) */}
      <div
        style={{
          position: "absolute",
          left: 44,
          right: 148,
          bottom: 430,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
          opacity: capOpacity,
          transform: `translateY(${capY}px) scale(${capScale})`,
        }}
      >
        {/* Auto-fitting Speaker Identity Pill */}
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            backgroundColor: "rgba(12, 16, 26, 0.9)",
            border: `3px solid ${accent}`,
            borderRadius: 999,
            padding: cut.portraitSrc ? "5px 18px 5px 6px" : "6px 18px",
            boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
          }}
        >
          {cut.portraitSrc ? (
            <Img
              src={staticFile(cut.portraitSrc)}
              style={{
                width: 34,
                height: 34,
                borderRadius: "50%",
                objectFit: "cover",
                border: "1.5px solid rgba(255,255,255,0.4)",
              }}
            />
          ) : (
            <div style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: accent }} />
          )}
          <span
            style={{
              fontFamily: "'Noto Sans JP', 'Yu Gothic UI', sans-serif",
              fontSize: 22,
              fontWeight: 800,
              color: "#f8fafc",
              letterSpacing: "0.03em",
            }}
          >
            {speakerLabel}
          </span>
        </div>

        {/* BudouX Natural-Break Double-Stroke Caption (Zero ugly box, zero mid-word breaks) */}
        <div
          style={{
            fontFamily: "'Noto Sans JP', 'Yu Gothic', 'Meiryo', sans-serif",
            fontSize: 54,
            fontWeight: 900,
            lineHeight: 1.24,
            textAlign: "center",
            color: isGold ? "#fef08a" : "#ffffff",
            WebkitTextStroke: `12px ${accent}`,
            paintOrder: "stroke fill",
            filter: "drop-shadow(0 6px 0 rgba(8,12,20,0.95)) drop-shadow(0 12px 24px rgba(0,0,0,0.65))",
            wordBreak: "keep-all",
            maxWidth: "100%",
          }}
        >
          <JapanesePhraseText text={cut.headline} />
        </div>

        {/* Auto-fitting Classified Subtext Reveal Card */}
        {cut.thoughtReveal && (
          <div
            style={{
              width: "fit-content",
              maxWidth: "100%",
              backgroundColor: "rgba(36, 14, 74, 0.94)",
              border: "3px solid #a78bfa",
              borderRadius: 14,
              padding: "12px 22px",
              boxShadow: "0 12px 28px rgba(0,0,0,0.55)",
              display: "flex",
              flexDirection: "column",
              gap: 6,
              opacity: subOpacity,
              transform: `translateX(${subX}px)`,
            }}
          >
            <div
              style={{
                fontFamily: "'Inter', 'Noto Sans JP', sans-serif",
                fontSize: 18,
                fontWeight: 800,
                letterSpacing: "0.08em",
                color: "#c4b5fd",
              }}
            >
              SUBTEXT // {cut.thoughtSpeaker}
            </div>
            <div
              style={{
                fontFamily: "'Noto Sans JP', 'Yu Gothic', sans-serif",
                fontSize: 30,
                fontWeight: 800,
                lineHeight: 1.38,
                color: "#ffffff",
                wordBreak: "keep-all",
              }}
            >
              「<JapanesePhraseText text={cut.thoughtReveal} />」
            </div>
          </div>
        )}
      </div>

      {/* Synchronized VOICEVOX Speech Audio */}
      <Sequence from={cut.preFrames}>
        <Audio src={staticFile(cut.voiceSrc)} volume={1.0} />
      </Sequence>

      {/* Synchronized Impact / Chime / Token SFX */}
      {cut.sfxSrc && (
        <Sequence from={0}>
          <Audio src={staticFile(cut.sfxSrc)} volume={0.72} />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

export const AGLShorts: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#0a0e18" }}>
      {/* Continuous 124 BPM Esports Underscore BGM */}
      <Audio src={staticFile(timeline.bgmSrc)} volume={0.14} />

      {timeline.cuts.map((cut) => (
        <Sequence key={cut.id} from={cut.startFrame} durationInFrames={cut.durationInFrames}>
          <CutScene cut={cut} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

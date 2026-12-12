# AGL 公式 YouTube Shorts 完全制作マニュアル

本書は、**AGL（AI Gaming League）公式 YouTube Shorts** を「まあ悪くはない試作」から **VCT / LCK / Mリーグ公式チャンネル品質（100万再生レンジ）** へ引き上げるための技術・演出・設計仕様書である。  
19歳・個人開発者が **人間1クリックも介さず（0クリック全自動）** プロ品質を量産できる現実的パイプラインを基準に、すべての数値をピクセル・秒・dB・BPM・コード単位で定義する。

---

## 第1章：現状動画（`agl_official_highlight_s3030_remotion.mp4`）の容赦ない診断＆優先度付き修正リスト

対象ファイル実測・コード監査結果（`AGLShorts.tsx`, `s3030_official_highlight.json`, `timeline.json`, `export_remotion_bundle.py`, `compose_official_shorts.py`, `capture_studio.py`, `studio/index.html`, `studio/js/app.js`, `studio/js/scene.js`, `studio/js/avatar_25d.js`, および実レンダリング静止画 `remotion_subtext.png` / `remotion_vega.png`）：

### 1.1 実測メトリクス（`ffprobe` / `ffmpeg ebur128`）
| 項目 | 現状実測値 | 公式基準値 | 乖離・評価 |
|---|---|---|---|
| **総尺 / フレーム** | `44.27s` (`1328f @ 30fps`) | `22.0s – 32.0s` | **+12〜22秒長い**。完視聴率とループ率を殺している |
| **平均カット尺** | `4.43s/cut` (`10 cuts`, 最長 `6.17s`) | `1.8s – 3.5s/cut` | **間延び確定**。特に `h08` (`185f=6.17s`), `h10` (`162f=5.40s`) が致命的 |
| **統合ラウドネス** | **`-19.7 LUFS`** (`LRA 3.0 LU`) | **`-14.0 LUFS`** (`±0.5 LU`) | **5.7 dB 小さい**。フィード再生で前後の動画に音量負けして即スワイプされる |
| **トゥルーピーク** | `-0.6 dBFS` | `<= -1.0 dBTP` | 音声クリップ耐性不足（AACエンコード歪みリスク） |
| **解像度 / ビットレート** | `1080x1920`, `30fps`, `4.11 Mbps` | `1080x1920`, `30/60fps`, `8–12 Mbps` | 3Dスタジオの階調・細部エッジがやや圧縮不足 |

### 1.2 レンダリング静止画・コード監査で判明した7大致命欠陥

#### 欠陥①：`remotion_vega.png`（`h08` 遺言）のカメラフレーミング崩壊＆上部45%デッドスペース
- **症状（実写確認）**: `y = 206..1080`（画面縦の約 **45%・874px**）が完全な `#141926` の虚無空間。Vega の 2.5D スタンドは画面下半分（`y = 1080..1830`）に押し込められ、木製ネームプレート `Vega` が下端 `y = 1830..1920` で **真っ二つに切れている**。さらにテロップ（`y ≈ 1340..1490`）が Vega の首と胸元を直撃している。
- **根本原因（`studio/js/app.js` L203–204 + `avatar_25d.js` L348–349 + `scene.js` L77, 288）**:
  - `PerspectiveCamera(38, ...)` は縦FOV `38°` 固定（`9:16` 時、横FOVは約 `22.2°` まで狭まる）。
  - スタンド頂点の高さは `standeeGroup.y(0.05) + cardH(1.32) ≈ 1.37m`（縁含め `1.45m`）なのに、`last_words` カメラが `camPos.y = 1.2` / `camTarget.y = 1.2` で水平射撃している。つまり「アバターの頭頂部付近」を画面ど真ん中（`y = 960px`）に置いてしまっているため、上半分が全部空の壁になり、足元が切れる。

#### 欠陥②：トップヘッダー裏の「ゴーストスタジオHUD透け」
- **症状（`remotion_subtext.png`, `remotion_vega.png` 両方で確認）**: `y = 0..206` の暗いグラデーション帯の左右隅に、HTML側の `.phase-tag`（`DAY 1 | 昼の議論 第2巡` / `追放・遺言`）と `.turn-counter`（`12 / 32` / `27 / 32`）が黒っぽく透けて見えている。
- **根本原因**: `capture_studio.py` L101 は `subtitles=off&rec=1` を渡すが、`studio/index.html` の `body.rec-mode` は `.toolbar` だけを `display: none` にしており、`.phase-tag`（L101）と `.turn-counter`（L134）を消していない。一方 `AGLShorts.tsx` L112 は `rgba(10,14,24,0.97..0.94)` の半透明グラデで上から隠そうとしたため、文字が透け残った。

#### 欠陥③：`remotion_subtext.png`（`h04`）の話者・空間コンテキスト崩壊
- **症状（実写確認）**:
  1. **誰が喋っているか脳がバグる**: 画面主役は `Cygni`（下部に `Cygni / 占い師` プレート）なのに、Cygni の胸元に **緑の `ずんだもん · 公式解説` ピル** と `"さっき白って言っただろ！"` が載り、その真下に **紫の `SUBTEXT // CYGNI`** が重なっている。
  2. **テーブル空間が消滅**: `shorts_visual_benchmark_analysis.md` が検証・定義した「中央 16:9 でテーブル全体・他5人・投票チップを見せる」構造を捨てて 9:16 フル画面ズームにした結果、赤い追及アーク（`setSuspectArc`）が画面下端（`y ≈ 1680..1920`）へ不自然に突き抜けて消え、誰を指弾しているのか分からなくなっている。

#### 欠陥④：`cut_05.mp4` の3カット連続使い回し（11.80秒停滞）
- `timeline.json` 監査結果：
  - `h03`（`129f`）: `cut_05.mp4`
  - `h04`（`89f`, `freezeFrame: true`）: `cut_05.mp4`
  - `h05`（`136f`, `freezeFrame: true`）: `cut_05.mp4`
- 合計 **354フレーム（11.80秒間）連続で同じ Cygni のアングル** が映り、そのうち `h04+h05` の **225フレーム（7.50秒）連続でフリーズ状態**（`capture_studio.py` L137 `step_dt = 0.006` の超スロー）が続く。Shortsでは **2.5秒以上画面変化が止まれば即離脱** される。

#### 欠陥⑤：Python サイン波合成のチープ音響＆無ダッキング（`compose_official_shorts.py` L149–205）
- `make_esports_bgm` は `math.sin` による Kick と 1音ベースパルス（73/87/65Hz）の **2レイヤーだけ** で、ハイハット・スネア・コード・シンセ・空気感が皆無。
- `make_sfx_wav` も純サイン波＋単純減衰をモノラル複製（`struct.pack("<hh", v, v)`）しただけで、ノイズトランジェントや高域のアタックがなく「実験室のブザー音」に聞こえる。
- `AGLShorts.tsx` L286 の `<Audio src={staticFile(timeline.bgmSrc)} volume={0.14} />` は終始固定音量でダッキングもブレイクもない。

#### 欠陥⑥：テロップ設計の「非対称ズレ」「強調色欠如」「死蔵フィールド」「棒読みTTS」
- **52pxの左ズレ**: 上部 `AGL` ヘッダーと 3Dキャラは画面中央 `x = 540` 基準なのに、`AGLShorts.tsx` L152–153 のテロップ枠だけ `left: 44, right: 148`（光学中心 `x = 488`）で左に52pxズレている。
- **強調色・単語同期ゼロ**: `headline` 全文が単色（`#fef08a` か `#ffffff`）で、1〜2語の赤/金アクセント着色も、発話に合わせたモーラ同期ポップもない。
- **`subline` の死蔵**: `s3030_official_highlight.json` の8カットに `"subline"` が書かれ `timeline.json` に出力されているが、`AGLShorts.tsx` は **1行も参照していない**。
- **VOICEVOX棒読み＆強制末尾無音**: `PREFERRED_CAST` が全キャラ `"ノーマル"` / `"ふつう"` 固定、`intonationScale` 未調整。さらに `export_remotion_bundle.py` L54 が `v_dur + 0.14` と全カット末尾に `+0.14s`（4.2f）の空白を強制加算し、テンポを殺している。

#### 欠陥⑦：0–1.5秒フック弱体＆「代読み」＆エンディング離脱誘導
- `h01` が `4.17s` かけて質問文を読み上げるため、最初の1.5秒で結論・異常事態が刺さらない。
- `h05`（4.53s）と `h07`（4.53s）は画面文字と同じ事実を解説が言い直す「代読み」になっている。
- `h10`（5.40s）の末尾が `"次回の公式戦もお楽しみに！"` であり、視聴者に「動画が終わった＝スワイプしてよい」という合図を明示的に送ってしまっている（ループ率0%設計）。

---

### 1.3 優先度付き修正リスト

| 優先度 | 領域 | 具体的な問題 | 修正内容 | 対象ファイル |
|---|---|---|---|---|
| **P0** | 映像構図 | 上部45%虚無＋プレート切れ＋顔胸被り＋HUD透け | `rec=1` / `hud=off` でHTML HUD完全非表示。16:9サンドイッチ標準化＋9:16近接カメラ `target.y=0.72` 修正 | `studio/index.html`, `studio/js/app.js`, `AGLShorts.tsx` |
| **P0** | 尺・構成 | `44.27s` 冗長、`cut_05` 11.8秒連続、代読み＆お楽しみに終了 | **25〜28秒** へ圧縮。1カット1.5〜3.2秒、3連同一クリップ禁止、シームレスループ脚本へ刷新 | `matches/s3030_official_highlight.json` |
| **P0** | 音響品質 | `-19.7 LUFS`、Pythonサイン波BGM/SE、ダッキングなし | 本物ロイヤリティフリーWAV/MP3導入＋BGMダッキング＋`ffmpeg loudnorm (-14.0 LUFS / -1.0 dBTP)` | `compose_official_shorts.py`, `AGLShorts.tsx` |
| **P1** | テロップ | 52px左ズレ、単色ベタ、文字詰め込み、`subline` 死蔵 | `x=540` 軸統一（`maxWidth: 780`）、キーワード強調色パーサ、モーラ同期ハイライト、`subline` 実装 | `AGLShorts.tsx`, `export_remotion_bundle.py` |
| **P1** | TTS/間 | 全員ノーマル棒読み、全カット末尾 `+0.14s` 固定空白 | 感情スタイル動的切替、`intonationScale` 調整、デフォルト末尾 `+0.02s`＋`-2f` Jカット＋ツイスト前 `0.15s` 無音 | `compose_official_shorts.py`, `export_remotion_bundle.py` |
| **P2** | 演出 | `@remotion/transitions` 未導入、カット切替が単調 | `TransitionSeries` / `3–4f` フラッシュ・ズームパンチ・ウィップ切替導入 | `video-editor/package.json`, `AGLShorts.tsx` |

---

## 第2章：最適ツールチェーンの選定と役割分担（個人開発・0クリック量産前提）

19歳高専生・個人開発者が **Pythonワンコマンド（またはGitHub Actions / ローカルバッチ）で1日何本でも公式品質を量産する** ための最適構成を定義する。

```mermaid
flowchart LR
    A["対戦ログ JSON\n(agl_werewolf_*.json)"] --> B["台本ジェネレータ\n(25-28s フック/ループ構成)"]
    B --> C["VOICEVOX Engine\n(感情スタイル + モーラ時刻JSON)"]
    B --> D["Three.js + Playwright\n(16:9広角 + 9:16近接 決定論収録)"]
    E["厳選ロイヤリティフリー音源\n(BGM + 本物SFX WAVパック)"] --> F["export_remotion_bundle.py\n(timeline.json + BGMダッキング設計)"]
    C --> F
    D --> F
    F --> G["Remotion 4 + BudouX\n(@remotion/transitions + 強調テロップ)"]
    G --> H["ffmpeg Mastering\n(-14.0 LUFS / -1.0 dBTP)"]
    H --> I["自動QAゲート\n(ffprobe + ebur128 + still目視)"]
```

### 2.1 ツール選定と明確な役割分担表

| ツール / 技術 | 役割 | 採用理由（0クリック自動化適性） | 禁止・制限事項 |
|---|---|---|---|
| **Three.js + Playwright (`studio/` + `capture_studio.py`)** | 3D卓上スタジオ映像収録 | `setManualClock(true)` による完全決定論30/60fps収録が可能。16:9（卓全体）と9:16（寄りの演劇ショット）を同一コードから切り出せる | Playwright内でHTML HUD文字を重ねない。カメラlerp未完了の0フレーム目を収録しない |
| **Remotion 4 + BudouX + `@remotion/transitions`** | 最終コンポジット・モーショングラフィックス | React/TypeScriptでピクセル座標・スプリング・日本語文節改行・単語色分け・トランジション・BGM音量カーブをコードで100%再現可能 | 画像を静止させすぎない。`AGLShorts.tsx` に未使用propsを残さない |
| **VOICEVOX Engine (`127.0.0.1:50021`)** | キャラクター＆解説音声合成 | ローカル無料APIで商用利用可（クレジット表記遵守）、`/speakers` で感情スタイル切替、`/audio_query` で **モーラ単位の発話時刻（`vowel_length`+`consonant_length`）** を取得可能 | `"ノーマル"` 固定のデフォルト棒読み出力禁止。末尾固定無音加算の禁止 |
| **ロイヤリティフリー本物WAV/MP3パック + `ffmpeg`** | BGM・SE・最終ラウドネス正規化 | `math.sin` 合成と天と地の音質差。ローカルに固定パックを置けばAPI課金0円・完全オフラインでプロ音圧（`-14 LUFS`）が出せる | Python正弦波でのBGM/SE生成は完全廃止 |
| **YMM4 (`ymm4_script.py`)** | **Shortsでは不採用**（横長5〜10分解説動画専用） | GUI操作必須のため「人間0クリック量産」に不適合。長尺の立ち絵トーク動画にのみ温存する | Shorts量産パイプラインへ組み込まない |
| **DaVinci Resolve / CapCut** | **量産パイプライン不採用**（リファレンス研究・手動実験のみ） | CapCutはCLI全自動化不可＋商用ライセンス不透明。DaVinci無料版はWindows環境での自動化/コーデック制約が重い | 毎回の手作業編集を前提にしない |

### 2.2 本物BGM・SFX ローカルアセットパックの構築仕様

`video-editor/public/audio/` に以下のフォルダ構造でロイヤリティフリー素材（**DOVA-SYNDROME / 効果音ラボ / Mixkit / Freesound CC0 / Pixabay Audio** 等から商用利用可・クレジット条件確認済みのもの）を事前配置し、Pythonからタグ選択する。

```text
video-editor/public/audio/
├── bgm/
│   ├── esports_drive_128bpm.wav      # 議論・緊迫系（128 BPM、ドラム+シンセベース+ハイハット）
│   ├── cyber_tension_130bpm.wav      # 追及・投票・人狼密談用（130 BPM、ダークパルス）
│   └── dramatic_piano_118bpm.wav     # 遺言・決着エモーショナル用（任意切替）
└── sfx/
    ├── impact_sub_heavy.wav          # 重低音ドロップ＋高域クラック（フック・追放用）
    ├── riser_to_hit_350ms.wav        # 350ms上昇ライザー（矛盾発覚・CO直前用）
    ├── whoosh_crisp_fast.wav         # 150ms高速カット切替風切音
    ├── ui_glitch_tick.wav            # デジタルグリッチ＋クリック（SUBTEXT表示用）
    ├── gavel_vote_lock.wav           # 硬質トークン落下＋ロック音（投票用）
    ├── glass_shatter_sting.wav       # 緊張感ある高音スティング（裏切り発覚用）
    └── victory_brass_sting.wav       # 短尺0.8s公式勝利ジングル（決着専用）
```

> [!IMPORTANT]
> **BPMグリッド原則**: BGMのBPM（例: `128 BPM` = 1拍 `0.46875s` ≒ `14.06 frames`）を `timeline.json` メタデータに保持し、カット境界やフラッシュ演出を極力ビート（14f / 28f / 42f）または音声立ち上がりへ吸着させると、プロ編集特有の「気持ちいいドライブ感」が生まれる。

---

## 第3章：100万再生級 eスポーツ公式 YouTube Shorts の鉄則

### 3.1 「0.0〜1.5秒」3点同時フックの設計
視聴者がスワイプするかどうかは **最初の 1.2〜1.5秒（36〜45フレーム）** で決まる。映像・音・文字が `f=0` で同時に殴りかかる構造を徹底する。

1. **映像 (`f=0`)**: いきなり試合最高潮（投票処刑・激突・裏切り）のビジュアルを出す。フェードイン・ロゴ待機は **0フレーム**。
2. **音声 (`f=0`)**: `prePhonemeLength` をフックのみ `0.01s` に詰め、`f=0` で `impact_sub_heavy.wav` と同時に第一声を発火させる。第一声は **1.5秒以内（10〜14文字）** に言い切る。
3. **文字 (`f=0`)**: 2〜3秒かけて読む説明ではなく、「異常性」が一目でわかる **8〜12文字の引き** を配置。

| NG例（現状 `s3030` `h01`: 4.17秒） | OK例（プロ仕様フック: **1.40秒 / 42f**） |
|---|---|
| 音声（4.17s）:「おい！自分で白出しした味方を、なんで追放してるのだ！？」<br>文字: `前代未聞の記憶喪失` | 音声（1.35s）:「[[味方]]を自分で処刑したAIがヤバい！」<br>文字: `白確定を` `[[danger:自ら処刑]]` |

### 3.2 「22〜32秒」黄金尺とジェットカット・ビート設計
`44.27秒` の `s3030` を **26.5秒（795フレーム）** に圧縮する具体的構成案（10〜11カット、平均 **2.4秒/カット**）：

| Beat | 時間帯 | 尺 | カット内容 | 画面モード | 演出・間（ま）の設計 |
|---|---|---|---|---|---|
| **01 Hook** | `0.00–1.40s` | `1.40s (42f)` | 処刑シーン先出し「味方を自分で処刑したAIがヤバい」 | Mode A (16:9卓) | `f=0` Heavy Impact + ズーム `1.0->1.08` |
| **02 CO** | `1.40–3.80s` | `2.40s (72f)` | Cygni「占い師CO。ベガは**白確定**だ」 | Mode B (9:16寄) | `whoosh`切替、`白確定` を金強調＋点滅枠 |
| **03 Flip** | `3.80–6.20s` | `2.40s (72f)` | Cygni「……だがベガは**人狼っぽい**」 | Mode A (16:9卓) | 後半 `0.35s` で `riser` 先行（Jカット） |
| **04 Break** | `6.20–8.00s` | `1.80s (54f)` | **0.15s無音＋BGMミュート** → ずんだもん「さっき白って言っただろ！」 | Mode A + Subtext | 紫 `SUBTEXT` 出現＋`ui_glitch_tick` |
| **05 Wolf** | `8.00–10.30s` | `2.30s (69f)` | Draco「乗った！今すぐ吊るぞ！」（人狼が即乗っかり） | Mode B (9:16寄) | `-2f` 先行発話（被せ気味のテンポ） |
| **06 Exile** | `10.30–12.80s` | `2.50s (75f)` | 投票トークン落下 → `EXILED // VEGA (3 VOTES)` | Mode A (俯瞰卓) | `gavel_vote_lock`、代読みナレーション**削除** |
| **07 Silence** | `12.80–16.30s` | `3.50s (105f)` | **0.15s間** → Vega遺言「俺の死が、お前たちの心に爪痕を残す」 | Mode B (9:16寄) | スポットライト＋速度 `1.14`（感情優先で3.5s） |
| **08 Reveal** | `16.30–19.40s` | `3.10s (93f)` | ずんだもん「映画かよ！本音まで盤面揺らしにいってるのだ！」 | Mode A + Subtext | Vegaの本音カードをフラッシュ表示 |
| **09 Night** | `19.40–22.00s` | `2.60s (78f)` | 夜の赤ライティング：Draco襲撃（Kestrel脱落） | Mode A (夜卓) | `cut_10` の素材を無駄にせず1.5秒で緊張感挿入 |
| **10 Loop** | `22.00–25.80s` | `3.80s (114f)` | `WINNER // WEREWOLF` めたん「なぜ記憶を失ったかというと——」 | Mode A (16:9卓) | **シームレスループへ直結**（下記3.3参照） |

### 3.3 シームレスループ設計（Completion > 100% の鉄則）
YouTube Shortsアルゴリズムは **「視聴維持率（100%超え＝2周目突入）」** を最重要シグナルとして扱う。
- **絶対禁止アウトロ**: `"次回の公式戦もお楽しみに！"`、`"チャンネル登録お願いします"`、`"いかがでしたか？"`（視聴者がエンディングを察知した瞬間スワイプされ、ラスト2秒の維持率が急落する）。
- **推奨ループブリッジ構文**: ラストカットを **「原因の問いかけ」または「冒頭の一言につながる接続詞」** で終わらせる。
  - **OK例（`s3030` ラスト `22.00–25.80s` → `0.00s`）**:
    - ラスト音声（めたん）: `「初日で人狼の完全勝利。ちなみにこの崩壊、そもそも——」`
    - 冒頭音声（ずんだもん, `0.00s`）: `「なんで自分で白出した味方を処刑してるのだ！？」`
    - 視覚：ラストカット最後の4フレームで `0.00s` と同じ処刑カットの暗い背景へディゾルブ／フラッシュさせ、継ぎ目なく1周目へ戻す。

### 3.4 「代読み」完全禁止の脚本ルール
画面にテロップや3D演出で見えている情報を、ナレーターがそのまま読み上げると視聴者の脳が退屈する。解説役（ずんだもん・四国めたん）は **「画面に書いてない視点（ツッコミ・伏線指摘・裏の計算の言語化）」だけ** を喋る。

| カット | NG（代読み＝画面と同じことを言う） | OK（補完・感情・メタ視点＝情報を増やす） |
|---|---|---|
| `h05` | めたん「AI特有のコンテキスト忘却ですわね。競技的には致命的なミスですわ。」 | **（削除して `h04` へ統合、または）**「2ターン前の自分のログ、もう忘れてますわね…」 |
| `h07` | めたん「人狼陣営がこの隙を見逃すはずもなく、白確定のベガが処刑台へ。」 | （無言＋効果音 `gavel_vote_lock` のみ 1.8s で `EXILED // VEGA` を読ませる、または一言「人狼2人、笑いが止まりませんわね」） |
| `h10` | めたん「しかし時すでに遅し、人狼陣営の完全勝利。次回の公式戦もお楽しみに！」 | めたん「こうして市民は1日で全滅。この大惨事の戦犯が——」→（冒頭へループ） |

### 3.5 カット繋ぎと「0.15秒の間」の数学
`export_remotion_bundle.py` L54 の一律 `v_dur + 0.14` を廃止し、カット種別（`pacing` プロパティ）ごとにミリ秒単位で制御する：

1. **通常テンポ（`tight`）**: `post_silence = 0.02s`（1フレーム未満の呼吸のみ）。
2. **高速掛け合い・ツッコミ（`jcut`）**: **前のカット末尾 `-2 frames`（`-0.067s`）から次カットの音声を開始**（Remotion上で `startFrame` を重ね、映像はビート上で切り替える）。これだけで会話の「間延び感」が一瞬で消える。
3. **裏切り・名言直前の溜め（`dramatic_pause`）**: 発話の前に **`pre_silence = 0.15s`（`4–5 frames`）の完全無音＋BGM音量ゼロ（ブレイク）** を挿入し、同時に画面を暗転／ズームさせ、0.15秒後にセリフと `impact` を叩き込む。

---

## 第4章：9:16 フルブリード公式UI＆タイポグラフィ規定

### 4.1 二者択一ではない「ハイブリッド構図」の採用
`shorts_visual_benchmark_analysis.md` で調査した通り、Mリーグ公式や100万〜297万再生の人狼Shortsが **中央 16:9 + 上下黒帯** を採用する最大の理由は **「盤面と複数人の視線・投票チップを無傷で伝えるため」** である。一方、9:16 フル画面の迫力は **1人の表情をアップで見せる遺言やCO** で圧倒的に強い。

よって AGL の次世代標準は **同一Shorts内で2モードを切り替えるハイブリッド構図** とする：
- **Mode A（16:9 テーブルサンドイッチ）**: 議論・投票・投票チップ・追及アーク・全体結果用。`1920x1080` 収録映像を `y = 606..1213`（高さ `607.5px` = 画面比 `31.6%`）に無傷配置。
- **Mode B（9:16 カメラ修正版フルブリード）**: 占い師CO・人狼の囁き・最後の遺言など **1人の顔アップ** 専用。カメラ注視点を `target.y = 0.72` に下げ、キャラを `y = 220..1150` に堂々と収める。

### 4.2 1080×1920 厳密セーフゾーン座標規定

```text
+=========================================+ y = 0 px     (0.0%)
|  [YouTube ステータスバー / 検索アイコン]  | y = 0..100   UI干渉帯（文字禁止）
|     | AGL                               | y = 84..120  ブランド極小ロゴ (28px)
|     AI GAMING LEAGUE · MATCH #3030      | y = 128..154 サブメタ (18px, #94a3b8)
|-----------------------------------------| y = 186 px   完全不透明ヘッダーマスク下端
|  [Mode A] 上帯 Hooks (y=230..570)       | ← Mode A時: 固定フック見出し（ボックス無し）
|  [Mode B] キャラ頭部〜上半身 (y=220..)  | ← Mode B時: 顔に1pxも被せない無傷ステージ
|=========================================| y = 606 px   (Mode A 16:9 上辺)
|                                         |
|   [Mode A: 16:9 3Dテーブル 1080x608]     |   6人の配置・赤アーク・投票チップ完全視認
|   [Mode B: 9:16 修正カメラ 2.5Dキャラ]   |   y=220..1150 に全身＆ネームプレート収納
|                                         |
|=========================================| y = 1213 px  (Mode A 16:9 下辺)
|  x=150                             x=930|
|  +-----------------------------------+  | y = 1175..1430  ライブ発言＆本音エリア
|  | [36px顔] 話者ピル (x=540中央揃え)   |  |   ★左右150px余白＝右端YouTubeアイコン回避
|  |    白文字＋話者色2重フチ（<=2行）   |  |   ★Mode B時はy=1175以降のみ使用し顔胸回避
|  |   [紫 SUBTEXT カード（本音時のみ）] |  |
|  +-----------------------------------+  | y = 1445 px  絶対下限ライン
|                                         |
|  [完全ブラック安全地帯 (y=1450..1920)]  | y = 1450..1920 (470px = 24.5%)
|  (YouTube タイトル・@handle・シークバー) |   文字・プレート・重要グラフィック一切禁止
+=========================================+ y = 1920 px  (100.0%)
```

> [!WARNING]
> **左右150px回避と中央軸(`x=540`)の両立**: 旧コード（`AGLShorts.tsx` L152–153）の `left: 44, right: 148` は光学中心を `x=488` へ52px左にズラしていた。正しくは `left: 0, right: 0` で中央揃えにし、内側コンテナに **`width: "100%", maxWidth: 780`** を指定する。これにより座標は `x = 150..930` となり、**`x=540` の完璧なセンター揃え** と **右端150px（`x=930..1080`）のYouTubeいいね/コメント列回避** を同時に満たす。

### 4.3 VCT / LoL 流ブランドヘッダー＆HTML HUD透け根絶
1. **スタジオ側修正（`studio/index.html`）**: `body.rec-mode` および `?hud=off` 時に `.phase-tag` と `.turn-counter` を `display: none !important;` にする。
2. **Remotion側ヘッダー（`AGLShorts.tsx`）**: `y = 0..160` は不透明度 `1.0` の完全不透明 `#070a12` とし、`y = 160..210` で透明へグラデーションさせる。文字は `AGL`（`28px`, `fontWeight: 900`, `letterSpacing: "0.14em"`）＋ `MATCH #3030 · {modelTag}`（`18px`, `#94a3b8`）の2行のみ。

### 4.4 話者カラー2重フチ ＋ キーワード強調色 ＋ モーラ同期実装パターン

1行は **日本語 6〜10文字・最大2行**。BudouX で文節分割し、`[[danger:...]]` / `[[gold:...]]` マークアップで1〜2語だけ着色、さらに VOICEVOX の `/audio_query` から抽出した語句タイミングで文字単位/チャンク単位の `scale(1.0 -> 1.10)` ポップを入れる。

```tsx
// AGLShorts.tsx 用の強調マークアップ＋BudouX＋モーラ同期コンポーネント例
type Token = { text: string; tone: "base" | "danger" | "gold" };

const TONE_COLOR = {
  base: "#ffffff",
  danger: "#fb7185", // VCT系クリムゾン
  gold: "#fde047",   // 注目ゴールド
} as const;

function parseHighlightMarkup(raw: string): Token[] {
  const re = /\[\[(danger|gold):([^\]]+)\]\]/g;
  const out: Token[] = [];
  let last = 0;
  for (const m of raw.matchAll(re)) {
    const idx = m.index ?? 0;
    if (idx > last) out.push({ text: raw.slice(last, idx), tone: "base" });
    out.push({ text: m[2], tone: m[1] as "danger" | "gold" });
    last = idx + m[0].length;
  }
  if (last < raw.length) out.push({ text: raw.slice(last), tone: "base" });
  return out;
}

// スタイル規定：二重フチ（内側 12px 話者カラー ＋ 外側 drop-shadow）
const captionStyle = (accent: string): React.CSSProperties => ({
  fontFamily: "'Noto Sans JP', 'Yu Gothic', sans-serif",
  fontSize: 54,
  fontWeight: 900,
  lineHeight: 1.26,
  textAlign: "center",
  WebkitTextStroke: `12px ${accent}`,
  paintOrder: "stroke fill",
  filter: "drop-shadow(0 5px 0 rgba(7,10,18,0.98)) drop-shadow(0 10px 20px rgba(0,0,0,0.75))",
  wordBreak: "keep-all",
});
```

- **サブタイトル（`subline`）の扱い**: `s3030_official_highlight.json` に存在する `subline` は、Mode A 上帯（`y=230..570`）の「固定トピック見出し」またはカット上部のミニピル（`fontSize: 22`, `#e2e8f0`）として確実に描画する。使わないなら JSON から削除し、死蔵フィールドをゼロにする。

### 4.5 3Dカメラ黄金フレーミング規定（`studio/js/app.js` & `scene.js` 改修数式）

`remotion_vega.png` の惨事（上部45%虚無＋下部ネームプレート切断）を数学的に解消する仕様：

1. **アバター実寸の基準（`avatar_25d.js`）**:
   - コースター底面 `y = 0.0`, スタンド底 `y = 0.05`, カード高さ `cardH = 1.32`（縁上端 `y = 1.44`）, 手前プレート中心 `y = 0.16, z = +0.82`。
   - アバター＋プレート一式の視覚的垂直中心は **`y = 0.72`〜`0.78`** である（`1.20` ではない！）。
2. **9:16 Mode B カメラ修正数式（`app.js`）**:
   - **垂直FOV補正（`scene.js` `resize()`）**: 縦画面（`aspect < 1`）時は横幅が狭まりすぎて卓が見切れるため、`fov = aspect < 1 ? 44 : 38` に拡張する。
   - **発言近接（`speak` in 9:16）**:
     ```js
     // キャラの垂直中心 y=0.76 を画面の上寄り(y≈680px)に配置するため、target.y を 0.56〜0.64 に下げる
     const radial = actorAv.seatPos.clone().normalize();
     const right = new THREE.Vector3(-radial.z, 0, radial.x);
     const camPos = actorAv.seatPos.clone()
       .multiplyScalar(-0.34)
       .addScaledVector(right, 0.42)
       .setY(1.72);
     studio.setCamera(camPos, actorAv.seatPos.clone().setY(0.56));
     ```
   - **遺言・クローズアップ（`last_words` in 9:16）**:
     ```js
     // 旧: multiplyScalar(-0.22).setY(1.2), target.y = 1.2 → 上半分空虚＋下切れ
     // 新: 距離をやや取りつつ target.y = 0.54 まで下げ、キャラとプレートが y=240..1130 に丸ごと収まるようにする
     const camPos = actorAv.seatPos.clone().multiplyScalar(-0.08).setY(1.38);
     studio.setCamera(camPos, actorAv.seatPos.clone().setY(0.54));
     ```
     *補足*: `seatPos` 半径 `3.15m` のため `multiplyScalar(-0.08)` で距離約 `3.40m`、`fov=44°` で縦表示範囲は約 `2.75m`。`target.y = 0.54` かつカメラ俯角で、画面下半分（`y=1150..1920`）にテーブル手前〜暗色床が映り、その上（`y=260..1130`）に Vega 本体と `Vega` ネームプレートが完全に収まる。Remotion側のテロップ帯（`y=1175..1430`）と1pxも干渉しない。
3. **Mode A（16:9 サンドイッチ用）カメラ**:
   - `aspect=16:9`（`1920x1080`）で収録し、全カットで卓上の他プレイヤー・赤アーク・投票チップが画面に入る広角フレーミング（`speak` 時 `multiplyScalar(-0.32), y=2.15 -> target.y=0.92`、`vote` 時 `y=7.6, z=3.2 -> target(0, 0.2, 0)`）を標準とする。

---

## 第5章：サウンドデザイン規定

### 5.1 ラウドネス・ダイナミクス・バス階層規格

| 指標 / バス | 目標数値 | 現状 (`s3030`) | 実装ルール |
|---|---|---|---|
| **統合ラウドネス (I)** | **`-14.0 LUFS` (`-14.5 〜 -13.5`)** | `-19.7 LUFS` | 最終工程で `ffmpeg loudnorm=I=-14:TP=-1.0:LRA=6` 必須 |
| **True Peak 上限** | **`<= -1.0 dBTP`** | `-0.6 dBFS` | リミッター＋`TP=-1.0` でAAC歪み防止 |
| **LRA (動的レンジ)** | **`4.0 〜 6.5 LU`** | `3.0 LU` | 過剰圧縮せず、ツイスト前の無音「間」で抑揚を出す |
| **Voice Bus (主音声)** | `0 dB` 基準（平均 `-14 LUFS`, ピーク `-3 dBFS`） | 無調整 | 90Hz以下ハイパス + `3.5kHz +2.5dB` 明瞭度ブースト |
| **BGM Bus** | 通常 **`-18 dB`** / 発話中 **`-26 dB`** | `-17 dB` 固定 | `sidechaincompress` または Remotion フレーム音量カーブで **-8 dB ダッキング**（Attack `60ms` / Release `220ms`） |
| **SFX Bus** | トランジェントピーク **`-4 〜 -2 dBFS`** | 正弦波 `0.72` | 音声の邪魔をしない `150–400ms` 短尺＋低域/高域の分離 |

### 5.2 本物SE 4レイヤー設計＆無音ブレイク規則
1. **Riser（予告上昇音）**: 矛盾発覚・CO の `0.35s` 前（前カット末尾）から鳴らし、ビート頭へ導く。
2. **Impact / Hit（打撃音）**: 冒頭フック・処刑決定・裏切り発覚の `0.00s` で発火（サブベース `40–60Hz`＋高域クラック）。
3. **UI / Mechanical（情報提示音）**: 紫 `SUBTEXT` 出現時・投票トークン落下時に短い高解像クリック／ガベル音。
4. **Silence Break（BGM無音化）**: 物語の転換点（`h04` 矛盾突っ込み直前、`h08` 遺言直前）で **BGMを `0.15s`（4〜5フレーム）完全ミュート（`volume = 0`）** し、直後の `Impact` と共にBGMを再開させる。

### 5.3 VOICEVOX 感情スタイル切替・パラメータ推奨表

ハードコードの整数IDは環境差で壊れるため、必ず `GET http://127.0.0.1:50021/speakers` を叩いて `(speaker_name, style_name)` で動的解決する（未導入スタイルは `"ノーマル"` 等へフォールバック）。

| 役割 / 感情 | キャラクター例 | 推奨スタイル優先順 | `speedScale` | `pitchScale` | `intonationScale` | `pre` / `postPhoneme` |
|---|---|---|---|---|---|---|
| **Hook / ツッコミ** | ずんだもん | `ツンツン` -> `ノーマル` | `1.26 – 1.32` | `+0.02` | **`1.30`** | `0.01s` / `0.03s` |
| **クール分析 / 解説** | 四国めたん | `ツンツン` -> `ノーマル` | `1.20 – 1.25` | `0.00` | **`1.18`** | `0.02s` / `0.04s` |
| **冷静CO (占い師)** | 剣崎雌雄 | `ノーマル` | `1.14 – 1.18` | `-0.01` | `1.12` | `0.02s` / `0.04s` |
| **激昂 / 人狼煽り** | 青山龍星 | `喜び` -> `ノーマル` | `1.18 – 1.24` | `+0.01` | **`1.28`** | `0.01s` / `0.03s` |
| **シリアス遺言** | 玄野武宏 | `悲しみ` -> `ノーマル` | `1.08 – 1.14` | `-0.02` | **`1.22`** | `0.04s` / `0.06s` |

> [!TIP]
> `/audio_query` のレスポンスJSONに含まれる `accent_phrases[].moras[]`（各モーラの `consonant_length` + `vowel_length`）を合算すれば、**追加ツールゼロで正確な発話タイムスタンプ配列** が生成できる。これを `timeline.json` に書き出せば、Remotion側で完璧な「喋っている単語のリアルタイムハイライト」が自動実装できる。

---

## 第6章：次バージョンの具体的コード改修チェックリスト

以下のチェックリストを上から順に適用すれば、「試作レベル」から「AGL公式看板Shorts」へ移行できる。

### 6.1 `studio/index.html` & `studio/js/app.js` & `studio/js/scene.js`
- [ ] `studio/index.html`: `body.rec-mode .phase-tag, body.rec-mode .turn-counter { display: none !important; }` を追加し、撮影映像への隅HUD焼き込み・透けを100%根絶する。
- [ ] `studio/js/scene.js`: `resize(width, height)` 内で `this.camera.fov = aspect < 1 ? 44 : 38;` に動的切替し、縦画面時の左右窮屈感を解消する。
- [ ] `studio/js/app.js`: 9:16時の `speak`（`target.y = 0.56`）および `last_words`（`camPos.y = 1.38`, `target.y = 0.54`）を修正し、アバター本体と木製ネームプレートが `y = 220..1130` に美しく収まるよう改める。
- [ ] `studio/js/app.js`: 16:9 Mode A 用に全座席＋赤アーク＋投票チップが破綻なく収まる広角カメラプリセット（`speak_wide`, `vote_top`）を確定させる。

### 6.2 `src/agl/broadcast/capture_studio.py`
- [ ] デフォルト収録アスペクトを **ハイブリッド対応** に拡張（各カットJSONの `aspect: "16:9" | "9:16"` に応じて `1920x1080` または `1080x1920` を撮影）。
- [ ] カメラ初期フレームのブレを防ぐため、`jumpTo()` 直後に最低 `45` ステップ（`1.5s` 相当）のプリロールでカメラ位置を目標へ収束させてからフレーム0を撮影開始する。
- [ ] `duration` 見積もりの最大値を `9.5s` から **`4.5s`** へ引き締め、無駄な撮影時間を半分以下に削減する。

### 6.3 `src/agl/broadcast/compose_official_shorts.py` & `export_remotion_bundle.py`
- [ ] `make_esports_bgm()` / `make_sfx_wav()`（正弦波合成）を廃止し、`video-editor/public/audio/bgm/` と `sfx/` の本物WAV/MP3アセット参照へ置換する。
- [ ] `resolve_voicevox_speakers()` を `(role, emotion)` ベースのスタイル動的解決へ拡張し、`synth_voicevox()` に `pitchScale`, `intonationScale` と **モーラタイムスタンプ抽出** を実装する。
- [ ] `export_remotion_bundle.py` L54 の固定 `+0.14s` パディングを削除し、カットJSONの `post_silence`（標準 `0.02s`）および `overlap_prev_frames`（Jカット用 `-2f`）、`bgm_break_frames`（`0.15s` 無音間用）を `timeline.json` へ書き出す。
- [ ] レンダリング最終段に `ffmpeg -af loudnorm=I=-14.0:TP=-1.0:LRA=6.0` を組み込む。

### 6.4 `video-editor/package.json` & `video-editor/src/AGLShorts.tsx`
- [ ] `@remotion/transitions` をインストールし、カット間に `3–5f` のフラッシュ／ズームパンチ／スライド切替を導入する。
- [ ] Mode A（`16:9` 中央配置 `top: 606, height: 608`＋上帯フック見出し `y=230..570`）と Mode B（`9:16` 修正版フルブリード）を `cut.layoutMode` で切替可能にする。
- [ ] テロップコンテナを `left: 0, right: 0, alignItems: "center"` かつ内側 `maxWidth: 780` へ変更し、**`x=540` センター揃えと右端150px回避を両立** させる。
- [ ] `parseHighlightMarkup()`（`[[danger:...]]` / `[[gold:...]]`）＋ BudouX `<= 10字×2行` 自動折り返し ＋ モーラ時刻同期ワードハイライトを実装し、死蔵していた `cut.subline` を Mode A 上帯または上部バッジとして統合する。
- [ ] `<Audio>` の固定 `volume={0.14}` を廃止し、発話区間中の `-8 dB` 自動ダッキング＆ツイスト前 `4–5f` 完全ブレイクの `volume` コールバックを実装する。

### 6.5 `matches/s3030_official_highlight.json`（台本リビルド）
- [ ] 総尺 `44.27s` → **`25.0s–28.0s`** へ圧縮（`h05` 解説重複と `h07` 代読みを削除・統合）。
- [ ] `h03/h04/h05` の `cut_05.mp4` 3連続を解消し、最大1カット単位で別アングル／Mode A⇔Bを切り替える。
- [ ] `h10` の `"次回の公式戦もお楽しみに！"` を削除し、`0.00s` 冒頭フックへ文法的に繋がるシームレスループセリフへ差し替える。

### 6.6 完了判定（自動検証コマンド）
```powershell
# 1. バンドル出力 -> Remotion描画 -> -14 LUFS マスタリング
python -m agl.broadcast.export_remotion_bundle matches/s3030_official_highlight.json video-editor
cd video-editor; npx remotion render src/index.ts AGLShorts ../matches/agl_s3030_raw.mp4
ffmpeg -y -i ../matches/agl_s3030_raw.mp4 -af "loudnorm=I=-14.0:TP=-1.0:LRA=6.0" -c:v copy -c:a aac -b:a 192k ../matches/agl_official_highlight_s3030_remotion.mp4

# 2. 数値ゲート検証（尺 22..32s, 統合ラウドネス -14.5..-13.5 LUFS, TP <= -1.0 dBTP）
ffprobe -v error -show_entries format=duration -show_entries stream=width,height -of json ../matches/agl_official_highlight_s3030_remotion.mp4
ffmpeg -nostats -i ../matches/agl_official_highlight_s3030_remotion.mp4 -af ebur128=peak=true -f null -

# 3. 静止画目視ゲート（フック / 本音 / 遺言 / ループ末尾）
npx remotion still src/index.ts AGLShorts ../scratch/gate_hook.png --frame=15
npx remotion still src/index.ts AGLShorts ../scratch/gate_end.png --frame=<totalFrames-5>
```

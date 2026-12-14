# AGL Quality Stability Standards (`docs/QUALITY_STANDARDS.md`)

**AI Gaming League (AGL) の品質を「たまたま良い1本」ではなく「誰が・どのAIエージェントが改修しても常に公式基準を満たす状態」へ固定するための品質安定化ドキュメント。**

> **参考文献・思想基盤**
> - [DESIGN.md](../DESIGN.md) — プロジェクト全体の視覚・UI・3D・音響デザイン正本
> - [docs/ARCHITECTURE.md](ARCHITECTURE.md) — 4層アーキテクチャ・権限境界・Phase 0 Kill Switch
> - [.agents/skills/agl-shorts-director/SKILL.md](../.agents/skills/agl-shorts-director/SKILL.md) — Shorts定量・目視QAゲート
> - [kociden/sakurai-skill](https://github.com/kociden/sakurai-skill)（桜井政博『ゲーム作るには』原則）— パラメーター外出し、数値の言語化、デバッグの急所、画像ベースの監修、即決と「切る仕事」

---

## 0. 切り離し検証の原則＆ワークフロー別専用ツールチェーン

**モデル・ゲーム盤面・動画・Colab試合エンジンを「全部つなげた本番画面の中で一気にデバッグする」ことを禁止する。**  
各パイプラインに専用の単体インスペクターおよび自動QAゲートを置き、前工程が100%合格してから次工程へ流す。

| ワークフロー / 工程 | 単体確認専用ツール（内蔵 / 外部導入） | 自動QAコマンド（`scripts/qa_audit.py`） | 検証目的 |
|---|---|---|---|
| **2D VTuber 多層リグ** | [studio/tools/avatar_inspector.html](../studio/tools/avatar_inspector.html)（専用インスペクター） | `python scripts/qa_audit.py avatar studio/assets/vtuber/<id>` | 表情・首振り・視線・前後髪物理・透過エッジ・レイヤー個別表示をゲーム外で単体確認 |
| **3Dモデル（glTF / VRM / Live2D）** | **外部導入ツール**: [Three.js glTF Viewer](https://gltf-viewer.donmccurdy.com/) / [Three.js Editor](https://threejs.org/editor/) / `VRM Viewer` / `Live2D Cubism Viewer` | （同上・アセット格納前チェック） | ボーン・マテリアル・ライティング・ウェイト破綻をスタジオ投入前に単体確認 |
| **ゲーム全体・3Dスタジオ・HTML UI** | `studio/arena.html`（`CAMERA` / `16:9⇔9:16` / `REC` 切替）＋ ブラウザ目視 | `python scripts/qa_audit.py design` | 盤面視認性・カメラフレーミング・AIスロップ禁止規約（左赤枠・紫思考等）の自動リント |
| **動画（YouTube Shorts）** | **Remotion Studio**（`cd video-editor; npx remotion studio`）＋ `remotion still` | `python scripts/qa_audit.py video <mp4> --timeline video-editor/src/timeline.json` | 1フレーム単位のタイムライン・テロップ・尺（22–32s）・音圧（`-14 LUFS` / `-1 dBTP`）検証 |
| **Colab / 試合エンジン** | `notebooks/run_agl_colab.ipynb`（単体実行・シード固定） | `python scripts/qa_audit.py match matches/<match>.json` | 試合ログJSONスキーマ・選手ID整合性・空発言ゼロ・決着ライフサイクルの自動検証 |

---

## 1. パラメーター外出し原則（桜井流「プログラムが骨格、パラメーターが筋肉」）

見た目やテンポの品質ブレが起きる最大の原因は、**色・座標・尺・音量・ルール定数がコード各所にマジックナンバーとして散らばること**である。

1. **デザイントークンの単一化**
   - HTML / CSS / Remotion / Three.js で使うカラーコード・角丸・フォントは [DESIGN.md](../DESIGN.md) のトークンと1対1対応させ、ファイルごとに独自の青や紫をアドホックに定義しない。
2. **演出・カメラ・音響パラメーターの外出し**
   - カメラ位置・注視点（`camPos`, `camTarget`, `fov`）、カット尺・無音間（`post_silence`, `pre_silence`, `bgm_break_frames`）、TTS感情パラメーター（VOICEVOX / AivisSpeech：`speedScale`, `pitchScale`, `intonationScale`, `tempoDynamicsScale`）、音量バランスは定数テーブルまたはJSON設定へ外出しし、ロジック変更なしで微調整・即時確認できるようにする。
3. **仕様書における【パラメーター名】記法**
   - 新規の演出・ゲームルール・UI仕様を書く際は、後から調整すべき数値を `【パラメーター名】` と仮値（例: `【決定打前の無音時間】= 0.15s`）で明示し、ロジックと調整値を分離する。

---

## 2. 決定論・再現性・データ契約の安定性

AGLは **Event Sourcing（不変イベントログ）＋ 0クリック自動レンダリング** を中核とする。再現性が崩れると品質監査が不可能になる。

1. **決定論的シミュレーションと収録**
   - **ゲームエンジン (`src/agl/engine/`)**: 乱数シードを必ず記録し、同一シード・同一アクション列で100%同一の状態遷移を再現できること。
   - **3Dスタジオ収録 (`studio/` + `capture_studio.py`)**: `setManualClock(true)` による固定ステップ駆動を必須とし、フレーム0収録前に `>= 45` ステップのカメラプリロールを実行してカメラlerpを完全収束させる。
2. **Zero Dead Fields（死蔵フィールド禁止）**
   - イベントログや `timeline.json` に出力したフィールド（例: `subline`, `thoughtReveal`, `pot`, `actionTag`）は、描画側で **100%使用するか、不要ならスキーマから削除する**。使われないデータが残る状態は仕様ドリフトとバグの温床になる。
3. **バグの急所を重点検証（桜井原則：デバッグ）**
   - 総当たりは不可能なため、以下4つの「壊れやすい境界」を優先的にチェックする:
     1. **状態遷移・シーン切替**（昼→投票→追放→夜、プリフロップ→フロップ→ショーダウン、カット境界の音声/映像ズレ）
     2. **強制制御・例外系**（全員フォールド、同票決選、オールイン時のサイドポット、違法アクションの拒否）
     3. **パラメーター境界**（極端に長い発言テキスト、極端に短いセリフ、`pot = 0` や巨大チップ数でのレイアウト崩れ）
     4. **収録モード境界**（`rec=1` / `hud=off` 時のHUD消し忘れ、アスペクト比 `16:9` ⇔ `9:16` 切替時の見切れ）

---

## 3. サーフェス別・必須QAゲート（Definition of Done）

**コードを読んで「直した」と宣言することを禁止する。**  
すべての変更は、該当するサーフェスの自動チェック＋実画面/静止画の目視確認（桜井原則：口頭ではなく実画像で監修する）を通過して初めて完了とする。

### 3.1 静的 HTML リプレイ (`src/agl/broadcast/replay_viewer.py` 等)
- [ ] **デザイン準拠**: `#F5F6F8` / `#FFFFFF` / `#111318` + `#D92D3E` & `#1D5BFF` の60-30-10ライトモードになっているか（漆黒背景・シアン・紫思考ボックスがゼロか）。
- [ ] **コピー・ロゴ**: モノクロ `AGL` SVG が正しく描画され、`//` や不要な英語スタンプが存在しないか。
- [ ] **数値・レイアウト**: ターン数・勝率・チップ数に `tabular-nums` が効き、デスクトップ幅（`1280px`）およびモバイル幅（`390px`）で横溢れ・文字潰れがないか。
- [ ] **操作性**: 再生/一時停止（`Space`）、前後ステップ（`←/→`）、本音トグル（`T`）が遅延なく動作するか。
- [ ] **実画面目視**: ブラウザ（またはPlaywrightスクリーンショット）で初期状態・本音表示状態・勝敗確定状態のスクリーンショットを確認したか。

### 3.2 3D スタジオ（人狼 `studio/index.html` / ポーカー `studio/arena.html`）
- [ ] **脱AIスロップ**: 発光シアンリング・発光柱・紫本音ストリップ・カートゥーン厚影・斜め傾きカットインがゼロか。
- [ ] **主役の視認性**: アバターの顔・ネームプレート・カード数値/スート・チップ/投票トークンが他要素に1pxも被らず、上部デッドスペースが `<= 20%` に収まっているか。
- [ ] **収録クリーン保証**: `?hud=off&rec=1` で全HTML HUD（ツールバー・フェーズタグ・カウンター・ドック・カットイン）が100%非表示になるか。
- [ ] **カメラ決定論**: `jumpTo()` 後にプリロールでカメラが収束し、冒頭フレームでカクつき・急旋回が起きないか。
- [ ] **実画面目視**: `16:9`（1920×1080）と `9:16`（1080×1920）の両モードで静止画を撮影し、目視確認したか。

### 3.3 YouTube Shorts (`video-editor/src/AGLShorts.tsx`, `export_remotion_bundle.py`)
- [ ] **ストリーム＆音圧ゲート（`ffprobe` / `ffmpeg ebur128`）**:
  - `1080×1920`, `30fps` または `60fps`, `yuv420p`
  - 総尺 `22.0s – 32.0s`（ハード上限 `34.0s`）
  - 統合ラウドネス **`-14.0 LUFS`（`-14.5 〜 -13.5`）**、`True Peak <= -1.0 dBTP`
- [ ] **タイムライン整合性**:
  - 連続同一クリップのフリーズ禁止、1カット上限 `4.0s`（演出付きクライマックスのみ `4.5s`）
  - 死蔵フィールドゼロ
- [ ] **4枚静止画目視（`remotion still` + `read_file`）**:
  - Hook / Subtext / Climax / End の4枚で、上部 `#F5F6F8` ヘッダー、下部 `#14161D` 安全帯、`x=540` 中央テロップ、顔・盤面の無傷性を確認。

### 3.4 ゲームエンジン・AIエージェント (`src/agl/engine/`, `src/agl/agents/`)
- [ ] **ルール整合性**: 合法アクションのみ受理し、違法手・スキーマ逸脱時は安全にフォールバック/拒否すること。
- [ ] **コスト・権限境界**: LLM API 呼び出しに上限（トークン・予算キャップ）が効いており、YouTube投稿等の書き込み操作は人間の明示承認を必須としていること（[docs/ARCHITECTURE.md](ARCHITECTURE.md) 第5章）。

---

## 4. レビュー・改修・意思決定プロトコル（桜井流ディレクション）

品質が劣化する最大要因は「曖昧なダメ出し」「先送り」「無難な折衷案」「検証なしの思い込み」である。

1. **ダメ出しは必ず「違反原則 → 具体的修正案」のセットで出す**
   - 悪い例:「ポーカー画面がなんか安っぽい」
   - 良い例:「[DESIGN.md](../DESIGN.md) §5.3 違反（シアン発光リングと紫思考ボックスがAIスロップ）。`arena_core.js` の `stageRing` を撤去して `#14161D` マット床にし、`arena.html` の `.thought-strip` を `#FFFFFF`＋左 `4px #D92D3E` バーへ置換する」
2. **修正は小さく縮めず、意図が伝わる幅で振る**
   - 桜井原則にある通り、視覚修正は期待の半分しか効いて見えないことが多い。コントラスト・余白・情報削減は中途半端にせず明確に振り、実画像を見て微調整する。
3. **最終出力環境での確認を怠らない**
   - 開発者の大型高精細モニターだけで合格判定しない。スマートフォン縦画面サイズ（文字・トランプの判読性）、白黒変換（色覚・明度差）、安価なスピーカー/スマホ音量（声とBGMの分離）を意識して監査する。
4. **「切る仕事」とスコープ規律**
   - [docs/ARCHITECTURE.md](ARCHITECTURE.md) の Phase 0 方針に従い、観戦エンタメの面白さに直結しない過剰な装飾・複雑なプラットフォーム機能は容赦なく削る。**まず1本の試合・1画面の体験をプロ品質に仕上げる**ことを最優先する。

---

## 5. ドキュメント・スキル参照マップ

タスクに着手する前に、該当する正本ドキュメントを必ず確認すること。

| タスク領域 | 必読ドキュメント / スキル |
|---|---|
| 事業方針・ポーカー第1弾戦略・P0〜P2全改修仕様・TTS導入仕様 | [docs/MASTER_PLAN_AND_REFACTOR_SPEC.md](MASTER_PLAN_AND_REFACTOR_SPEC.md) |
| UI・HTML・3Dスタジオ・カラー・ロゴ・コピー・音声規定全般 | [DESIGN.md](../DESIGN.md) |
| 品質基準・QAゲート・パラメーター設計・レビュー手順 | [docs/QUALITY_STANDARDS.md](QUALITY_STANDARDS.md)（本書） |
| 全体アーキテクチャ・競技仕様・権限境界・Phase 0 目標 | [docs/ARCHITECTURE.md](ARCHITECTURE.md) |
| YouTube Shorts 制作・Remotion・AivisSpeech / VOICEVOX・音響マスタリング | [.agents/skills/agl-shorts-director/SKILL.md](../.agents/skills/agl-shorts-director/SKILL.md) / [docs/SHORTS_PRODUCTION_MANUAL.md](SHORTS_PRODUCTION_MANUAL.md) |
| 2D VTuber パーツ生成（Nano Banana 3）＆多層リグ素材 | [docs/VTUBER_PARTS_PROMPTS.md](VTUBER_PARTS_PROMPTS.md) |

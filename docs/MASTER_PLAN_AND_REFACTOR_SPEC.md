# AI Gaming League (AGL) マスター方針書＆全改修仕様書

最終更新日: 2026年12月13日  
対象リポジトリ: [rikutoyamada01/ai-gaming-league](https://github.com/rikutoyamada01/ai-gaming-league)  
位置づけ: ソロプレナー起業・YouTube Shorts先行検証に向けた事業方針・クリエイティブ基準・全コード改修案・TTS導入仕様の統合正本

## 1. 北極星と確定した事業・検証方針

AI Gaming League（AGL）は、**「1%のブリーダー（AI育成者）× 99%の観戦者（一般視聴者）」**が成立する次世代AI eスポーツプラットフォームを目指すソロプレナー事業である。資本制約のある個人起業の定石として、**「まずゲーム映像＋SNS（YouTube Shorts）で需要と集客力を証明し、チャンネル登録者が伸びてから本番インフラを整備する」**順序を厳守する。

### 確定した4つの戦略原則

1. **第1弾種目のピボット（人狼 → No-Limit Texas Hold'em ポーカー）**
   - 7人制人狼エンジンは資産として保持しつつ、**最初のYouTube公開・需要検証はポーカーへ一点集中**する。
   - **理由**: ポーカーはAI選手が喋る必要がなく、アクションが `CHECK / CALL / BET / RAISE / ALL-IN / FOLD` に限定されるため、30秒のShortsで情報量が爆発しない。また、弱い手札でのオールイン（ブラフ）がテキストゼロで伝わり、将来的に英語実況へ差し替えるだけでグローバル展開できる。
2. **「1本目MVQ（Minimum Viable Quality）」原則**
   - バグや見た目の粗さが残った状態で拙速に公開しない。品質不足でスワイプされた場合、「企画に需要がない」のか「見た目が未完成だから見られなかった」のか判別できず、需要検証自体が無効化されるためである。
   - 「切りのない細部改善」は排除しつつ、**バグゼロかつプロ中継（WSOP / PokerGO / VCT / Mリーグ）と並べて遜色ない見た目**を1本目の出荷条件とする。
3. **2027年3月末 Kill Switch（残り約15週間）**
   - `docs/ARCHITECTURE.md` の継続基準を維持する。8〜10本公開時点で ①平均視聴維持率45%以上（Shorts完了率70%超）、②1本以上の1万再生超え、③「次も見たい／自分のAIを出したい」自発コメント計50件以上を達成すればPhase 1へ移行する。未達なら市場検証完了として凍結し、2027年4月以降は大学編入試験へ集中する。
4. **権限分離とYouTube規約対策（非真正コンテンツ回避）**
   - YouTubeは2025年7月より「Inauthentic content（非真正コンテンツ）」ポリシーを明確化し、汎用テンプレートによるAI量産動画を収益化対象外としている（[YouTube Help](https://support.google.com/youtube/answer/1311392?hl=en)）。
   - 一方で、各動画に固有の展開・演出・クリエイターの視点があればシリーズ企画でも収益化は認められる（[Exemplary AI](https://exemplary.ai/blog/youtube-inauthentic-content-policy)）。AGLでは**「試合生成〜素材バンドル出力まで自動化、フック選定・最終編集・公開切替（Public）は人間が実施」**する現行の権限境界を徹底する。

## 2. クリエイティブ・音声・UI/UXの確定仕様

### 情報設計の引き算ルール（実戦検証の反映）

人狼Shortsの試作で「表の発言＋裏の思考（SUBTEXT）＋解説」の3レイヤーを同時表示した結果、情報量が爆発して視認性が崩壊した教訓を全サーフェスへ反映する。

- **画面上の情報軸は「盤面アクション＋実況」の1軸に絞る**。常時表示の思考ログ（SUBTEXT）は観戦UI・Shortsともに廃止する。
- **心理戦（嘘・迷い・ブラフ）はテキストではなく4つの視覚・聴覚要素で伝える**:
  1. **神視点の手札公開**: 冒頭から対戦中の手札を視聴者に見せる。
  2. **リアルタイム勝率（Equity %）の激変**: カードがめくれるたびに勝率バーが逆転するカタルシスを主役にする。
  3. **Live2Dアバターの表情差分**: 強気ベット時の `confident`、追い詰められた時の `sweat`、一瞬の視線移動で心理を語る。
  4. **音響の「間」**: オールイン・ショーダウン直前に `bgmSilenceBreak`（無音0.15秒）と重いSE（`gavel_boom.wav` / `twist_riser.wav`）を差し込む。

### ナレーション・実況・解説の音声戦略（VOICEVOX × AivisSpeech）

2026年12月時点で、人間同等の合成音声（TTS）は「ナレーション」「解説」ではプロの人間と遜色ないレベルに達しており、「Mリーグ／PokerGO調の知的で緊張感のある実況」にも十分実用可能である（絶叫系シャウトは合成臭が出やすいため、無音ブレイク＋SE＋緊迫トーンで熱量を演出する）。

AGLでは「日本の視聴者の親しみやすさ（VOICEVOX：四国めたん）」と「公式中継の格（人間系TTS：AivisSpeech）」の両方を同一パイプラインで切り替え・A/Bテストできる構成を採用する。

| 軸 | VOICEVOX（四国めたん） | AivisSpeech（無料・ローカル人間系TTS） |
| :--- | :--- | :--- |
| **強み** | 冒頭0.5秒の聴覚的フリクションが極小。日本Shorts視聴者の親しみやすさが最強 | Style-BERT-VITS2系の日本語特化で人間級の自然さ。CPU動作・VOICEVOX互換API・ユーザー辞書対応 |
| **向く役割** | ツッコミ・合いの手・解説（丁寧な実況7〜8割＋めたん節2〜3割） | 公式アナウンサー風の盤面実況・長尺解説・緊迫したナレーション |
| **視覚とのルール** | **立ち絵は出さず**「親しみやすい声 × 超精密3Dポーカー中継」のギャップで格を保つ | 画面デザイン（Precision Chamfer）と完全にトーンを統一 |
| **商用規約** | 商用可。概要欄・エンドカードに `VOICEVOX:四国めたん` 表記必須 | 商用可（基本クレジット不要だが、導入モデルの個別ライセンスを事前確認） |

- **推奨運用パターン**: 最初のポーカー1ハンドで **①四国めたん単独版、②AivisSpeech（人間系アナウンサー風）単独版、③実況＝AivisSpeech × ツッコミ解説＝四国めたんの2人体制** を比較試聴し、最も維持率とブランド感が両立する構成を公式フォーマットに確定する。
- *(参考：将来の有料・多言語展開)* 英語実況へ横展開するPhase 1以降は、自然文で演技指示ができ5分あたり$0.1未満の **Gemini 3.8 Flash TTS** や、100以上の感情タグを持つ **ElevenLabs（v3/v4）** をクラウドAPI候補とする。

### ポーカー中継デザインの作り込み基準

`DESIGN.md` の **Precision Chamfer（45°面取り・2トーン・スプリット構造・60-30-10配色）** をポーカー3DスタジオおよびRemotion Shortsへ完全貫徹する。

- **AIスロップ発光の完全排除**: テーブル下のシアン/紫LED発光を撤去し、マットな暗色金属・フェルト質感へ統一する。アクセント色 **Signal Crimson（`#D92D3E`）** はオールイン・決着の瞬間のみ一点投入する。
- **「勝率バー（Equity %）」と「手札2枚・成立役」のスコアバグ化**: 対戦中の2選手について、手札2枚（視認性の高い大サイズ）・現在勝率（`tabular-nums` + 2色分割ゲージ）・成立役またはドロー名（例：`フラッシュドロー` / `ツーペア`）を常時0.5秒で読める位置に固定する。
- **9:16 縦画面専用のヘッズアップ構図**: 6人テーブル全体を引くのではなく、Shortsでは「中央にボード5枚＋ポット額、上下（または左右）に対決中の2選手のLive2D表情＋手札＋勝率」を大きく寄せる専用カメラプリセットを標準化する。

## 3. コードベース全改修案（優先度順・ファイル別実装仕様）

2026年12月13日時点のクローン実測（主要コード14,866行・総容量156MB・ユニットテスト0件）に基づき、改修作業を **P0（1本目MVQ必須）／P1（品質安定化・負債解消）／P2（軽量化・整備）** の3段階に分けて実行する。

### P0：1本目のポーカーShorts公開（MVQ達成）に必須の改修

| 対象ファイル | 現状の課題・バグ | 具体的な改修内容 |
| :--- | :--- | :--- |
| `studio/js/arena/poker_table.js` | 346〜349行・428〜430行に `DESIGN.md` 禁止色のシアン（`0x0ea5e9`）・紫（`0x818cf8`）のLED発光ストリップが残存 | LED発光をマットなダークメタル・トリムへ変更。通常時は無彩色（`#1E222B`）、`all_in` 時のみ `#D92D3E`、`winner` 時のみ控えめなゴールドへ遷移させる |
| `studio/js/arena/arena_app.js` | 禁止色 `#38bdf8`・`#818cf8` を使用中。廃止済みの `thoughtStrip` / `thoughtBtn` 参照が残存。手札データがハードコードのデモ固定 | 選手アクセントを `DESIGN.md` 準拠色へ置換。不要な思考ログDOM参照を削除し、外部ポーカー試合JSONをそのまま再生できるようスキーマ接続を実装 |
| `studio/arena.html` | HUDが `PREFLOP` と `POT` のみで、ポーカー観戦の核である勝率（Equity %）・手札拡大・成立役表示がない。9:16時の視認性が弱い | Precision Chamfer スタイルの **対戦2選手用スコアバグ（手札2枚・勝率バー・成立役名・スタック/ベット額）** を追加。9:16用のヘッズアップ寄りカメラプリセットを実装 |
| `src/agl/engine/nlhe_poker.py` *(新規)* | ポーカーのバックエンド試合エンジンが未実装（フロントのデモ手札のみ） | 決定論的 6-Max / Heads-Up No-Limit Texas Hold'em カーネルを新規実装。Event Sourcingログ出力、プリフロップ〜リバー状態遷移、サイドポット計算、モンテカルロまたは厳密計算による各ストリート勝率（Equity %）記録、Typed Tool Schema（`fold`/`check`/`call`/`bet`/`raise`/`all_in`）を提供 |
| `src/agl/__main__.py` | `--game` の選択肢が `short_werewolf` 固定 | `--game nlhe_poker` を追加し、異種マルチLLM（`--mixed`）によるポーカー試合ログJSONの自動生成に対応 |
| `src/agl/broadcast/compose_official_shorts.py` | VOICEVOX URLが `50021` 固定。AivisSpeechのモーラ長 `0.0` 返却時にテロップ同期が崩れる | `AGL_TTS_URL` 環境変数化、`EMOTION_CAST` への AivisSpeech 話者追加、モーラ長ゼロ時の文字数按分フォールバックを実装（詳細は第4章） |
| `src/agl/broadcast/export_remotion_bundle.py` ＆ `video-editor/src/AGLShorts.tsx` | 人狼Shorts専用のスキーマ・テロップ構成になっている | ポーカー試合JSONから「見どころハンド（ブラフ・オールイン・逆転）」を抽出し、実況台本＋音声（AivisSpeech / VOICEVOX）＋9:16スタジオ映像を統合するRemotion 4タイムライン生成へ対応 |

### P1：品質安定化と技術的負債の解消（2週間以内）

| 対象ファイル | 現状の課題 | 具体的な改修内容 |
| :--- | :--- | :--- |
| `scripts/qa_audit.py` | `design` 監査が `arena_app.js`・`AGLShorts.tsx`・`studio/index.html` を対象外にしており、禁止色を見逃して `6/6 passed` になる | 監査対象に `studio/js/arena/arena_app.js`・`video-editor/src/AGLShorts.tsx` 等を追加。`match` 監査にポーカー試合JSONスキーマ検証（チップ保存則・勝率範囲・アクション合法性）を追加 |
| `pyproject.toml` | `dependencies = []` のまま、実コードが `PIL`・`numpy`・`scipy`・`playwright`・`edge_tts` を外部参照している | コア依存（標準ライブラリ中心）と `[project.optional-dependencies]`（`broadcast`, `studio`, `dev`）を明記し、`pip install -e ".[broadcast,dev]"` で完全再現可能にする |
| `src/agl/broadcast/capture_studio.py` 他1件 | `capture_studio.py` と `export_remotion_bundle.py` の先頭に UTF-8 BOM（`U+FEFF`）が混入し、`ast.parse` 等が失敗する | 2ファイルのエンコーディングを BOM なし UTF-8 へ修正し、リポジトリ全体で統一する |
| `tests/` *(新規)* | 自動ユニットテストが 0件。今後の改修で回帰バグを検知できない | `pytest` による最小テストスイートを構築（ポーカー役判定、引き分け・サイドポット、オールイン境界、違法アクション拒否、人狼エンジンのシード決定論テスト） |

### P2：リポジトリ軽量化とドキュメント整備（1本目公開と並行）

| 対象領域 | 現状の課題 | 具体的な改修内容 |
| :--- | :--- | :--- |
| バイナリアセット（156MB肥大化） | `studio/assets/vtuber/lyra/parts/` の1枚5MB超PNG群（計71MB）と `bgm_tense.wav`（7.9MB非圧縮WAV）がGit直下に存在 | 未加工の巨大PNGは生成元・中間素材として `.gitignore` または Git LFS へ分離し、実行用アセットは最適化PNG/WebP・高音質MP3/OGGへ圧縮する |
| レガシー・重複コード | `compose_shorts.py`（1,239行）や旧アバター実装（`avatar.js` / `avatar_25d.js`）など、移行前のコードが混在し保守コストが高い | Remotion 4 ＋ Live2D/3Dポーカーへ主軸を一本化。旧スクリプトは `archive/` へ退避または削除し、現行稼働パイプラインの見通しを良くする |
| `README.md`・`DESIGN.md`・GitHub設定 | READMEが「6人制ショート人狼」の初期記述のまま。GitHubのAbout・トピックが未設定 | READMEをポーカー第1弾＋人狼資産の構成へ更新。`DESIGN.md` に音声規定（AivisSpeech / 四国めたん）とポーカー勝率スコアバグ規定を追記。GitHub Aboutとトピック（`ai-agents`, `llm`, `poker`, `remotion`, `esports`）を設定 |

## 4. 無料・人間同等TTS（AivisSpeech）の導入手順とコード改修仕様

既存の音声合成パイプラインは VOICEVOX HTTP API（`/speakers`, `/audio_query`, `/synthesis`）を採用しているため、互換APIを持つ **AivisSpeech** を以下の手順で最小改修導入できる。

### ステップ1：AivisSpeech の起動とモデル確認

1. **ローカル起動**: [Aivis Project 公式](https://aivis-project.com/) から AivisSpeech をインストールして起動すると、`http://127.0.0.1:10101` でAPIサーバーが立ち上がる（`http://127.0.0.1:10101/docs` でSwagger UIを確認可能）。
2. **Docker起動（自動化・サーバー運用時）**:
   ```bash
   # CPU版
   docker run -p 10101:10101 ghcr.io/aivis-project/aivisspeech-engine:cpu-latest
   # NVIDIA GPU版
   docker run --gpus all -p 10101:10101 ghcr.io/aivis-project/aivisspeech-engine:nvidia-latest
   ```
3. **モデル追加とID確認**: AivisHub から実況・ナレーション向きモデルを追加（商用ライセンス要確認）し、以下でキャラクター名・スタイル名を確認する。
   ```bash
   curl -s http://127.0.0.1:10101/speakers | python3 -m json.tool
   ```

### ステップ2：`src/agl/broadcast/compose_official_shorts.py` の3箇所改修

`export_remotion_bundle.py` は `compose_official_shorts.py` の関数を呼び出しているため、以下の3箇所を修正するだけで両方に反映される。

1. **接続先URLの環境変数化（27行目）**:
   ```python
   import os

   VOICEVOX_URL = os.environ.get("AGL_TTS_URL", "http://127.0.0.1:50021")
   ```
2. **`EMOTION_CAST` への AivisSpeech 話者登録（32行目付近）**:
   ```python
   EMOTION_CAST["announcer"] = {
       "normal": [("<AivisSpeechモデル名>", "ノーマル")],
       "excited": [("<AivisSpeechモデル名>", "ハイテンション"), ("<AivisSpeechモデル名>", "ノーマル")],
       "shocked": [("<AivisSpeechモデル名>", "驚き"), ("<AivisSpeechモデル名>", "ノーマル")],
   }
   ```
   ※ AivisSpeech 固有の緩急パラメータ `tempoDynamicsScale`（デフォルト `1.0`）を `query` に渡すと抑揚をさらに調整できる。
3. **【必須】モーラ長ゼロ時のフォールバック実装（222〜276行目）**:
   AivisSpeech の `/audio_query` は `consonant_length` / `vowel_length` が `0.0` で返る仕様があるため、そのままでは Remotion のモーラ同期テロップが冒頭0秒に固まる。`cursor` が進まない場合に文字数比率で `actual_dur` を按分する処理を追加する。
   ```python
   if raw_items and (cursor - pre) <= 0.01:
       total_chars = max(1, sum(len(it["text"]) for it in raw_items))
       t = 0.0
       words = []
       for item in raw_items:
           seg = actual_dur * (len(item["text"]) / total_chars)
           words.append({
               "text": item["text"],
               "startSec": round(t, 4),
               "endSec": round(min(actual_dur, t + seg), 4),
               "highlight": bool(item["highlight"]),
           })
           t += seg
       return words
   ```

### ステップ3：専門用語の辞書登録とA/Bテスト実行

- **ユーザー辞書登録**: AivisSpeech のユーザー辞書にポーカー用語（`オールイン`、`リバー`、`ショーダウン`、`フラッシュドロー`）およびAI選手名（`Lyra` → `ライラ`、`Orion` → `オリオン`）を登録し、誤読・アクセント崩れを防ぐ。
- **切替実行コマンド**:
  ```bash
  # AivisSpeech（人間系TTS）でバンドル生成
  AGL_TTS_URL=http://127.0.0.1:10101 PYTHONPATH=src python3 -m agl.broadcast.export_remotion_bundle ...

  # VOICEVOX（四国めたん）で比較生成
  PYTHONPATH=src python3 -m agl.broadcast.export_remotion_bundle ...
  ```

## 5. ソロプレナー起業へ至る3段階スケールロードマップ

インフラ整備（Webプラットフォーム・認証・DB・課金・クラウド自動実行）は、**SNSでの需要と再現性あるヒットを確認してから投資する**。Shorts単体の広告RPMは低いため、Shortsは「獲得単価（CAC）ほぼゼロの集客装置」と位置づけ、Phase 1以降で高単価の収益軸へ接続する。

| フェーズ | 期間・登録者目安 | 注力すること | 意図的にやらないこと | インフラ・収益モデル | 次フェーズ移行ゲート |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Phase 0：需要検証** | 2026年12月〜2027年3月末（登録0→1,000人） | ポーカーShorts 8〜10本を妥協なき品質で制作・公開。実在LLM対決（例：Gemini vs GPT vs Claude vs ローカルLLM）等の企画フック検証 | Webアプリ・認証・DB構築、人狼の新規開発、追加種目展開、一般ブリーダー受付 | ローカル＋Colab手動実行。API月額上限（例：5,000円以内）を厳守 | 完了率70%超、1万再生×1本以上、自発コメント50件以上 |
| **Phase 1：ファン化・初期収益化** | 登録1,000〜5,000人 | 5〜10分の長尺ハイライト解説導入、AI選手間の「長期因縁記憶」と戦績スタッツ実装、Discordコミュニティ開設、英語実況版の横展開 | 外部ユーザーからの任意コード実行（セキュリティ隔離コスト大） | Cloud Run Jobs等で夜間試合バッチを自動化。YPP収益化（長尺＋Shorts）・メンバーシップ（裏ログ閲覧・命名権）開始 | YPP通過、長尺の安定再生、熱狂的なコア視聴者層の形成 |
| **Phase 2：インフラ整備＆事業化** | 登録5,000人超〜起業 | 無料ポイント予想Web、馬柱/ELOデータベース、ブリーダー参戦（プロンプト/MCP提出）、人狼・その他競技のリーグ拡張 | 現金ベッティング（賭博法リスク回避のため完全合法な無料予想＋スポンサー型を厳守） | 本番クラウド基盤（Supabase / Cloud Run / LLM Proxy課金）、AI企業・開発ツール企業の冠スポンサー大会 | 継続的な月次売上・スポンサー獲得・法人化判断 |

## 6. 1本目公開までの出荷チェックリスト（Definition of Done）

最初の1本を公開する前に、以下すべてを満たすことを完了基準とする。

- [ ] **ポーカーエンジン稼働**: `python -m agl --game nlhe_poker --mode live --mixed` で異種LLM同士の試合ログJSON（各ストリートの勝率・スタック・アクション完備）がエラーなく生成される。
- [ ] **デザイン品質（AIスロップゼロ）**: `poker_table.js` と `arena_app.js` からシアン/紫の発光・禁止色が完全に消え、`qa_audit.py design` が全対象ファイルで PASS する。
- [ ] **0.5秒視認性（9:16スマホ基準）**: 対戦2選手の手札2枚・勝率バー・成立役・ポット額・Live2D表情が、1080×1920のセーフゾーン内で1pxも重ならず視認できる。
- [ ] **音声＆テンポ**: AivisSpeech（人間系TTS）または四国めたんの実況（あるいは2人体制）と無音ブレイク・SEが噛み合い、音圧ゲート（`-14 LUFS` 前後 / `-1 dBTP` 以下）・尺（22〜32秒）を通過する。
- [ ] **規約＆クレジット**: 利用モデルの商用ライセンスを確認済みで、必要なクレジット表記（例：`VOICEVOX:四国めたん`）を概要欄・エンドカードへ記載し、人間による最終目視確認を経て公開（Public）へ切り替える。

## 7. 参照ソース・規約リンク

1. [rikutoyamada01/ai-gaming-league](https://github.com/rikutoyamada01/ai-gaming-league) — 2026年12月13日時点のリポジトリ実測・コード監査結果。
2. [YouTube channel monetization policies — Google Help](https://support.google.com/youtube/answer/1311392?hl=en) — Inauthentic content（旧Repetitious content）およびAI生成コンテンツの収益化基準。
3. [YouTube AI Content Monetization Policy 2026 — TubeChef](https://tubechef.ai/blog/is-ai-youtube-content-allowed) — YPP加入条件（登録者1,000人＋長尺4,000時間またはShorts 90日1,000万再生）とAI開示ポリシー。
4. [YouTube Inauthentic Content Policy: Repurpose Safely — Exemplary AI](https://exemplary.ai/blog/youtube-inauthentic-content-policy) — シリーズ企画で収益化が認められる条件とテンプレート量産の境界。
5. [Advancing AI benchmarking with Game Arena — Google Blog](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/kaggle-game-arena-updates/) — Google DeepMindによるLLMゲームベンチマーク（Chess / Werewolf）の最新動向。
6. [Aivis Project 公式](https://aivis-project.com/) / [PythonでAivisSpeechのAPIを使う方法 — Aivis Project (note)](https://note.com/aivis_project/n/n5731d8ec16c7) — AivisSpeech Engine（ポート `10101`・VOICEVOX互換API・ユーザー辞書）の公式仕様。
7. [音声生成AIおすすめ12選を比較【2026年12月】 — AITECH](https://aitech-japan.co.jp/coachai/column/ai-voice-generation/) — ElevenLabs v4・Gemini 3.8 Flash TTS・AivisSpeech・OpenAI旧TTS終了予定等の2026年12月時点比較。
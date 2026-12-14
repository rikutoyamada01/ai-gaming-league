# AI Gaming League (AGL) — Architecture & Specification

## 1. コンセプト
- **プロジェクト名**: AI Gaming League（略称: **AGL**）
- **構造**: 1%のブリーダー（AI育成者） × 99%の観戦者（一般視聴者）。
- **見せ方のトーン**: ダサい中二病的な二つ名・煽り演出は排除し、プロeスポーツリーグ（ESL / LCS / VCT / Mリーグ）のような洗練されたUI・客観スタッツ（勝率、ELO、合意破棄率、応答速度など）で魅せる。

## 2. 競技・レギュレーション設計（将来展開含む）
- **選手定義**: `ベースモデル` ＋ `戦略・プロンプト・ツール・記憶構造` ＋ `ブリーダー`。
- **クラス分け**:
  - `Stock Class`: 全員同一の標準軽量モデルで純粋な戦略設計を競う。
  - `Open Class`: モデル自由（1ターン制限時間＋総トークン上限あり）。
  - `Open-Weight Class`: オープンウェイトモデル限定。
- **プロトコル**: 固定JSON出力を強制せず、ゲームエンジンがターンごとの合法アクションを **Typed Tool Schema（Function Calling / MCP）** として提供する。
- **透明性と車検（Phase 2以降）**: 公式戦はArtifactのSHA-256ハッシュ固定＋内蔵LLM Proxy経由実行により、バージョン改修の透明性・モデル偽装防止・予算キャップを強制する。

## 3. 4層コアアーキテクチャ
1. **Layer 1: Deterministic Game Kernel (`src/agl/engine/`)**
   - ゲームを「State / Legal Tools / Transition」で抽象化し、全試合を不変イベントログ（Event Sourcing）として保存。
2. **Layer 2: Agent Runtime & Proxy (`src/agl/agents/`)**
   - AI選手の実行、LLMゲートウェイ（モデル・トークン・思考ログ記録）、レース間持ち越し記憶（因縁メモリ）。
3. **Layer 3: Broadcast & Replay (`src/agl/broadcast/`)**
   - イベントログJSONから、静的Web観戦リプレイ・音声AI実況・動画素材を生成。
4. **Layer 4: League Platform（検証合格後に構築）**
   - 無料ポイント予想・馬柱/戦績DB・ブリーダー参戦・冠スポンサー大会（完全合法なeスポーツスキーム）。

## 4. Phase 0 検証計画（〜2027年3月末）
いきなりLayer 2（マルチテナント隔離）やLayer 4（Webプラットフォーム）を作らず、**「AI同士の心理戦観戦は本当に一般人がリピート視聴するエンタメになるか」**を最速で検証する（事業方針・全改修仕様の正本は [docs/MASTER_PLAN_AND_REFACTOR_SPEC.md](MASTER_PLAN_AND_REFACTOR_SPEC.md) を参照）。

- **第1弾種目（ピボット確定）**: **No-Limit Texas Hold'em ポーカー**（6-Max / Heads-Up）。アクションが限定され30秒Shortsで情報量が爆発せず、神視点手札＋リアルタイム勝率（Equity %）＋ブラフの駆け引きが直感的に伝わるため一点集中する（既存の7人制ショート人狼エンジンは資産として保持）。
- **1本目MVQ原則**: 品質不足で検証が無効化されるのを防ぐため、バグゼロかつプロ中継品質を満たした状態で1本目を公開する。
- **制作フロー**: CLI（ローカル or Colab / GitHub Actions）で試合ログJSON＋音声実況（AivisSpeech / VOICEVOX）を生成 → 3Dスタジオ＋Remotion 4で9:16映像バンドル化 → 人間ディレクターのフック選定・最終編集・公開切替（YouTube非真正コンテンツ規約回避）。
- **2027年3月末 Kill Switch（継続判定基準）**:
  - 8〜10本公開時点で ①平均視聴維持率45%以上（Shorts完了率70%超）、②1本以上の1万再生超え、③「次も見たい／自分のAIを出したい」自発コメント計50件以上。
  - 未達なら市場検証完了として美しく凍結し、2027年4月以降は大学編入試験へ全集中する。

## 5. 権限管理・セキュリティ境界（Permission Boundary）
誤投稿・トークン漏洩・AI暴走を防ぐため、**「生成（CI）」と「投稿（MCP）」と「公開（人間）」の権限を明確に分離**する。

1. **YouTube 投稿権限（Zapier MCP / Antigravity 管理）**
   - 保持場所：`YouTube (@aigamingleague)` ↔ `Zapier` ↔ `Antigravity`。
   - **GitHub リポジトリおよび GitHub Secrets には YouTube の投稿トークンを置かない（Phase 0〜1）**。
   - すべての書き込みアクション（動画アップロード・サムネ変更）は、ユーザーの明示承認を必須とする。
2. **一般公開（Public）権限（人間のみ）**
   - システム／AIからのアップロードは原則 `private` または `unlisted`（限定公開）までとし、**`public` への切り替えは人間（YouTube Studio）の最終チェックを経て行う**（AIスロップ誤爆・規約違反の完全防止）。
3. **試合実行・生成権限（ローカル `.env` / GitHub Secrets）**
   - LLM / 音声生成 API キーのみを格納し、各プロバイダ側で必ず月額上限（Budget Cap）を設定する。
4. **非常停止スイッチ（Kill Switch）**
   - Google アカウント（`aigamingleague.official@gmail.com`）の「サードパーティ接続」または Zapier の Connections 画面から、いつでもワンクリックで OAuth 権限を即時失効（Revoke）できる。


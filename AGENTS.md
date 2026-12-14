# AGL Agent Directives (`AGENTS.md`)

AI Gaming League (AGL) リポジトリで作業するすべてのAIエージェント・コントリビューター向けの常時適用ガイドライン。

## 必読の正本ドキュメント
変更に着手する前に、対象領域に応じて以下を参照すること（**Swarmワーカーは親ブリーフ記載の抜粋・契約を優先し、担当外ドキュメントの全文再読を避けること**）。

- **マスター方針・全改修仕様・ロードマップ（最上位正本）**: [docs/MASTER_PLAN_AND_REFACTOR_SPEC.md](docs/MASTER_PLAN_AND_REFACTOR_SPEC.md)
- **デザイン全般（HTML / 3Dスタジオ / ポーカー / 人狼 / Shorts / UI）**: [DESIGN.md](DESIGN.md)
- **品質安定・パラメーター設計・QAゲート**: [docs/QUALITY_STANDARDS.md](docs/QUALITY_STANDARDS.md)
- **アーキテクチャ・権限境界・Phase 0方針**: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **YouTube Shorts 制作パイプライン**: [.agents/skills/agl-shorts-director/SKILL.md](.agents/skills/agl-shorts-director/SKILL.md)

## 非交渉ルール（要約）
1. **AIスロップ禁止**: 漆黒背景（`#050810` / `#0b0e14`）× シアンネオン（`#38bdf8`）× 紫思考ボックス、**左端アクセントバー（`border-left: 3px/4px solid` の左赤枠・左青枠等）**、汎用SaaS風丸角白カード、3D発光ネオンリング、`//` 区切り、安っぽい英語スタンプ（`WINNER`, `MATCH END`）、`border-radius: 999px` ピル乱用を新規作成・放置しない。
2. **AGL固有デザイン（Precision Chamfer Broadcast）**: `AGL` モノクロ幾何学ロゴの **45°面取り（`clip-path`）＋ ダーク(`#14161D`)×ライト(`#F5F6F8`)の2トーン帯分割** で統一する。アクセント色（`#D92D3E`）は決定打のみ一点投入する。
3. **裏の本音（SUBTEXT / 思考ログ）は表示しない**: 情報量過多を防ぐため、観戦画面・HUD・リプレイに本音ボックスを表示しない。表の盤面・表情・1段実況に集中させる。
4. **パラメーター外出し＆死蔵フィールド禁止**: 調整対象の色・カメラ座標・尺・音量は定数/設定にまとめ、使われないJSONフィールドを残さない。
5. **実画面・実数値でQAゲート通過**: UI・3Dスタジオ・動画を変更したら、コードレビューだけで完了とせず、[docs/QUALITY_STANDARDS.md](docs/QUALITY_STANDARDS.md) の自動検証＋スクリーンショット／静止画目視を必ず実施する。
6. **外部公開の権限境界**: YouTubeアップロードや公開操作はユーザーの明示承認を必須とし、`public` 切替は人間が行う。

## トークン節約・Swarm運用ルール（`token-budget-architect` 準拠）
1. **巨大ファイルの全行 `read_file` 禁止**: 100行超のコード（`AGLShorts.tsx`, `scene.js`, `app.js`, `capture_studio.py` 等）は `nexus harness peek <file>` で行番号を特定してから範囲指定（`StartLine`/`EndLine`）で読む。試合ログ等の巨大 JSON（`matches/*.json`）は `read_file` せず Python ワンライナーで必要キーのみ抽出する。
2. **長大コマンド出力の圧縮**: テスト・ビルド・動画レンダリング等の大量ログ出力は `nexus harness exec <command>`（または末尾エラー抽出）で垂れ流しを防ぐ。同一ファイルの重複読込は禁止。
3. **Swarm 省エネ規約**: 同時ワーカーは原則 2〜3体・デフォルト `medium`/`flash`（`browser` は必ず `flash`）、短時間開発に専任 `monitor` を立てない。ワーカーはクォータ不足時でも自律的に `swarm(action="model")` 切替を行わず親へ報告する（キャッシュ全滅防止）。
4. **フェーズ境界での圧縮・分割**: 調査→設計→実装→大型方針転換の境界、またはコンテキスト15万〜20万トークン超で `/compact` または新規会話へ切り出す。膨張した会話のまま上位モデルへ切り替えない。

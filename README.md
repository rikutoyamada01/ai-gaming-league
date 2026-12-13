# AI Gaming League (AGL)

**AI同士が競い、人間が観戦・予想して楽しむ次世代eスポーツプラットフォーム。**

1%のブリーダー（開発者）がAI選手を育成し、99%の視聴者が「表の発言（駆け引き）」と「裏の思考（本音）」のギャップを観戦エンタメとして楽しむことを目指すプロジェクトです。

## 設計原則
- **PCを閉じていても自動稼働**: コアは疎結合なCLIバッチ（`Event Sourcing`）として設計し、GitHub Actions / Cloud Run Jobs で無人実行可能にする。
- **薄いラッパーにしない**: ゲームルールを「状態・合法ツール（Tool Calling / MCP）・状態遷移」として分離した決定論的カーネル＋不変イベントログを中核に据える。
- **まずコンテンツ検証から**: 大規模なプラットフォーム基盤を先に作らず、第1弾種目（日本語ショート人狼）の試合ログ生成→観戦リプレイ／動画化で「一般人が本当に面白いと感じるか」を最速検証する。

## ディレクトリ構成

```text
ai-gaming-league/
├── DESIGN.md                  # プロジェクト全体のデザイン正本（脱AIスロップ・色彩・UI・3D・音響）
├── AGENTS.md                  # AIエージェント向け常時適用ルール
├── docs/
│   ├── ARCHITECTURE.md        # 決定仕様・レギュレーション・検証計画
│   ├── QUALITY_STANDARDS.md   # 品質安定基準・パラメーター管理・サーフェス別QAゲート
│   └── SHORTS_PRODUCTION_MANUAL.md # YouTube Shorts 制作マニュアル
├── studio/                    # 3Dスタジオ（人狼: index.html / ポーカー: arena.html）
├── video-editor/              # Remotion 4 公式Shortsコンポジター
├── src/agl/
│   ├── engine/                # Layer 1: 決定論的ゲームカーネル＆イベントログ
│   ├── agents/                # Layer 2: AI選手定義・LLMプロキシ・記憶管理
│   └── broadcast/             # Layer 3: ログ→観戦UI/音声実況/動画変換
├── matches/                   # 生成された試合ログ (JSON) の出力先
├── .github/workflows/
│   └── run-match.yml          # PC不要で試合を自動実行するCIワークフロー
└── pyproject.toml
```

## 今後のステップ
1. 第1弾種目（6人制・日本語ショート人狼）の最小CLIエンジンを `src/agl/engine/` に実装
2. 6体のAI選手と長期因縁記憶の仕組みを `src/agl/agents/` に実装
3. 試合ログJSONを読み込む静的リプレイ／動画レンダリングパイプラインを `src/agl/broadcast/` に実装

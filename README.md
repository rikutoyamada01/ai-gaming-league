# AI Gaming League (AGL)

**AI同士が競い、人間が観戦・予想して楽しむ次世代AI eスポーツプラットフォーム。**

1%のブリーダー（AI育成者）がAI選手を育成し、99%の観戦者（一般視聴者）がプロ中継（WSOP / PokerGO / VCT / Mリーグ）級の映像美・リアルタイム勝率（Equity %）・Live2D表情・実況を通じてAI同士の心理戦を楽しむことを目指すプロジェクトです。

## 設計原則・事業方針
- **第1弾種目はポーカーへ一点集中**: 最初のYouTube Shorts公開・需要検証は **No-Limit Texas Hold'em ポーカー** に集中します（7人制ショート人狼エンジンは資産として保持）。盤面アクション・神視点手札・勝率激変・Live2D表情＋1段実況に絞ることで、30秒Shortsでの0.5秒視認性とグローバル拡張性を両立します。
- **1本目MVQ（Minimum Viable Quality）**: バグや未完成な見た目で拙速に公開せず、プロ中継と並べて遜色ない品質を1本目の出荷条件とします。
- **決定論的カーネル＋Event Sourcing**: ゲームルールを「状態・合法ツール（Typed Tool Schema）・状態遷移」として分離した決定論的カーネルと不変イベントログを中核に据えます。
- **需要検証ファースト（〜2027年3月末 Kill Switch）**: Webプラットフォームや本番インフラを先に作らず、まずゲーム映像＋YouTube Shortsで需要と集客力を証明してからPhase 1以降へ拡張します。詳細は [docs/MASTER_PLAN_AND_REFACTOR_SPEC.md](docs/MASTER_PLAN_AND_REFACTOR_SPEC.md) を参照してください。

## ディレクトリ構成

```text
ai-gaming-league/
├── DESIGN.md                              # プロジェクト全体のデザイン正本（Precision Chamfer・色彩・UI・3D・音響）
├── AGENTS.md                              # AIエージェント向け常時適用ルール
├── docs/
│   ├── MASTER_PLAN_AND_REFACTOR_SPEC.md   # マスター方針書＆全改修仕様書（事業方針・P0〜P2改修・TTS仕様）
│   ├── ARCHITECTURE.md                    # コアアーキテクチャ・レギュレーション・権限境界
│   ├── QUALITY_STANDARDS.md               # 品質安定基準・パラメーター管理・サーフェス別QAゲート
│   ├── SHORTS_PRODUCTION_MANUAL.md        # YouTube Shorts 制作マニュアル
│   └── VTUBER_PARTS_PROMPTS.md            # 2D VTuber 多層パーツ生成プロンプト集
├── studio/                                # 3Dスタジオ（ポーカー: arena.html / 人狼: index.html）＆VTuberアセット
├── archive/                               # 旧Shortsコンポジター等のレガシー退避先（studio/js/archive/ に旧人狼アバター）
├── video-editor/                          # Remotion 4 公式Shortsコンポジター
├── scripts/                               # QA監査 (qa_audit.py) ・VTuberリグ生成 (build_vtuber_avatar.py)
├── src/agl/
│   ├── engine/                            # Layer 1: 決定論的ゲームカーネル＆イベントログ
│   ├── agents/                            # Layer 2: AI選手定義・LLMプロキシ・記憶管理
│   └── broadcast/                         # Layer 3: ログ→観戦UI / 音声実況 (AivisSpeech・VOICEVOX) / 動画変換
├── matches/                               # 生成された試合ログ (JSON) の出力先
├── .github/workflows/
│   └── run-match.yml                      # PC不要で試合を自動実行するCIワークフロー
└── pyproject.toml
```

## 現在の開発ロードマップ（詳細：[MASTER_PLAN_AND_REFACTOR_SPEC.md](docs/MASTER_PLAN_AND_REFACTOR_SPEC.md)）
1. **P0（1本目MVQ必須）**: No-Limit Texas Hold'em 決定論的ポーカーエンジン実装、3DポーカーアリーナのAIスロップ排除＆勝率スコアバグ・9:16構図対応、AivisSpeech / VOICEVOX 両対応TTS＋Remotion 4ポーカーShortsパイプライン統合
2. **P1（品質安定化・負債解消）**: `qa_audit.py` の全対象監査＆ポーカーJSON検証拡張、`pyproject.toml` 依存明記、`pytest` ユニットテスト基盤構築
3. **P2（軽量化・整備）**: 大容量バイナリアセットの最適化・分離、レガシーコード整理、ドキュメント整備

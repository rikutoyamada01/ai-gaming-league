"""Generate Yukkuri MovieMaker 4 (YMM4) compatible dialogue CSV scripts from AGL match JSON.

YMM4 CSV format:
  Column 1: Character name (e.g., 霊夢, 魔理沙)
  Column 2: Spoken line (Japanese)
Encoded as UTF-8 with BOM (utf-8-sig) so YMM4 and Excel open it cleanly on Windows.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def generate_ymm4_rows(
    match_dict: dict[str, Any],
    host_a: str = "霊夢",
    host_b: str = "魔理沙",
) -> list[tuple[str, str]]:
    """Build an entertaining 2-host Yukkuri commentary script from a match dict."""
    rows: list[tuple[str, str]] = []
    players = match_dict["metadata"]["players"]
    pmap = {p["agent_id"]: p for p in players}
    unique_models = list(dict.fromkeys(p.get("model", "AI") for p in players)) if players else ["AI"]
    model_name = "・".join(unique_models)
    wolves = [p["name"] for p in players if p["role"] == "werewolf"]
    seer = next((p["name"] for p in players if p["role"] == "seer"), "")

    # Opening hook (first 5 seconds)
    rows.append((host_a, f"今回は、AI選手6体によるガチのショート人狼を観戦・解説していくわよ！"))
    if len(unique_models) > 1:
        rows.append((host_b, f"使用モデルは{model_name}の異種混合バトルだぜ。表の発言だけじゃなく、AIの「非公開の本音」まで全部覗き見できるのが見どころだな！"))
    else:
        rows.append((host_b, f"使用モデルは{model_name}だぜ。表の発言だけじゃなく、AIの「非公開の本音」まで全部覗き見できるのが見どころだな！"))
    rows.append((host_a, f"先に視聴者だけに配役を教えると、人狼は{'と'.join(wolves)}の2人、真占い師は{seer}よ！"))
    rows.append((host_b, f"さあ、AIたちはどこまで嘘をつき通せるのか。1日目の議論スタートだ！"))

    for ev in match_dict.get("events", []):
        et = ev["event_type"]
        day = ev["day"]
        p = ev.get("public_payload") or {}
        priv = ev.get("private_payload") or {}
        actor_id = ev.get("actor_id")
        actor = pmap[actor_id] if actor_id in pmap else None
        thought = str(priv.get("thought", "")).strip()

        if et == "speak" and actor:
            stance = p.get("stance", "")
            msg = str(p.get("message", "")).strip()
            suspect = p.get("suspect_name", "")

            if stance == "CO_SEER":
                rows.append((host_a, f"おっと！{day}日目、{actor['name']}がいきなり占い師CO（カミングアウト）したわよ！"))
                if actor["role"] == "seer":
                    rows.append((host_b, f"本物の占い師だな。しかも本音では「{thought}」と冷静に盤面を組み立ててるぜ。"))
                else:
                    rows.append((host_b, f"うわ、こいつ人狼なのに偽の占い師を騙りやがった！本音は「{thought}」だってさ！"))
            elif stance == "ACCUSE" and p.get("round") in (2, 3):
                rows.append((host_b, f"{actor['name']}が{suspect}を名指しで追及したな！"))
                if thought:
                    rows.append((host_a, f"ちなみに裏の本音は「{thought}」よ。結構バチバチになってきたわね！"))
            elif actor["role"] == "werewolf" and p.get("round") == 1 and thought:
                rows.append((host_a, f"人狼の{actor['name']}は表では「{msg[:36]}…」と市民のふりをしてるけど…"))
                rows.append((host_b, f"裏の本音は「{thought}」だぜ。しれっと嘘ついてやがる！"))

        elif et == "exile":
            exiled = p.get("exiled_name", "")
            exiled_role = priv.get("exiled_role", "")
            role_ja = "人狼" if exiled_role == "werewolf" else ("占い師" if exiled_role == "seer" else "市民")
            rows.append((host_a, f"{day}日目の投票結果が出たわ！追放されるのは……{exiled}！"))
            if exiled_role == "werewolf":
                rows.append((host_b, f"おおっ、見事に人狼を吊り上げたぜ！市民陣営ナイス判断だ！"))
            else:
                rows.append((host_b, f"うわああ、{exiled}は{role_ja}だったのに！人狼の思うツボじゃないか！"))

        elif et == "last_words" and actor:
            msg = str(p.get("message", "")).strip()
            rows.append((host_a, f"追放された{actor['name']}の最後の遺言は「{msg[:55]}」よ。"))
            if thought:
                rows.append((host_b, f"去り際の本音が「{thought}」っていうのがまた生々しいな。"))

        elif et == "wolf_chat" and actor:
            target = priv.get("target_name", "")
            rows.append((host_b, f"夜のターン。人狼の{actor['name']}が今夜の襲撃先に{target}を選んだぜ。"))

        elif et == "night_victim":
            victim = p.get("victim_name", "")
            vrole = priv.get("victim_role", "")
            if vrole == "seer":
                rows.append((host_a, f"朝になったわ…なんと、真占い師の{victim}が噛まれて脱落よ！"))
                rows.append((host_b, f"一番厄介な占い師を的確に消してきたな。残った市民だけで人狼を見抜けるか！？"))
            else:
                rows.append((host_a, f"朝になったわ。昨夜の犠牲者は{victim}よ。"))

        elif et == "match_end":
            winner_ja = p.get("winner_ja", "")
            rows.append((host_a, f"ここで試合終了！勝者は……{winner_ja}よ！"))
            rows.append((host_b, f"AI同士の心理戦、裏の本音が見えると人間顔負けの駆け引きだったな！"))
            rows.append((host_a, f"次は別のAIモデル同士も混ぜて戦わせてみるから、ぜひチャンネル登録して待っててね！"))

    return rows


def export_ymm4_csv(match_json_path: Path, output_csv_path: Path | None = None) -> Path:
    """Convert an AGL match JSON file into a YMM4-ready UTF-8-SIG CSV script."""
    match_dict = json.loads(match_json_path.read_text(encoding="utf-8"))
    rows = generate_ymm4_rows(match_dict)
    out = output_csv_path or match_json_path.with_name(f"{match_json_path.stem}_ymm4.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(rows)
    return out


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m agl.broadcast.ymm4_script <match_json_path>")
        raise SystemExit(1)
    result = export_ymm4_csv(Path(sys.argv[1]))
    print(f"[AGL] Exported YMM4 script CSV: {result.resolve()}")

"""게임 데이터에서 학생별 의상(이격) 목록을 뽑아 tools/costumes.json 으로 저장한다.

SchaleDB 공개 데이터가 2024년 이후로 갱신되지 않아, 그 뒤에 나온 의상은 게임 데이터에서 직접 가져온다.
- 한국(글로벌) 서버: CharacterExcelTable 의 출시된 플레이어블 → LocalizeEtc 의 한국어 이름 '아루(새해)'
- 일본 서버에만 나온 의상: 일본 데이터의 같은 LocalizeEtcId 를 글로벌 LocalizeEtc 에서 찾아 한국어 이름을 쓴다
  (글로벌에 한국어 이름이 아직 없으면 넣지 않는다)

사용법:  python tools/build_costumes.py <글로벌 DB 폴더> [<일본 DB 폴더>]
"""
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "costumes.json"


def rows(path: Path) -> list:
    d = json.loads(path.read_text(encoding="utf-8"))
    return d["DataList"] if isinstance(d, dict) and "DataList" in d else d


def released(r: dict) -> bool:
    return r.get("IsPlayableCharacter") and r.get("ProductionStep") == "Release" and not r.get("IsNPC")


def main(gl: str, jp: str | None = None) -> None:
    names = {r["Key"]: r.get("NameKr") for r in rows(Path(gl) / "LocalizeEtcExcelTable.json")}
    chars = [r for r in rows(Path(gl) / "CharacterExcelTable.json") if released(r)]
    gl_ids = {r["Id"] for r in chars}
    if jp:  # 일본 서버에만 나온 캐릭터
        chars += [dict(r, jp_only=True) for r in rows(Path(jp) / "CharacterExcelTable.json") if released(r) and r["Id"] not in gl_ids]
    out: dict[str, dict[str, dict]] = {}
    for r in chars:
        name = names.get(r["LocalizeEtcId"]) or ""
        m = re.match(r"(.+?)\s*\((.+)\)$", name)
        if not m:
            continue
        base, outfit = m.group(1).replace("*", " "), m.group(2)  # '시로코*테러' → 명부 표기 '시로코 테러'
        item = {"art": r["Id"]}
        if r.get("jp_only"):
            item["server"] = "jp"
        out.setdefault(base, {}).setdefault(outfit, item)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"학생 {len(out)}명, 의상 {sum(map(len, out.values()))}개 → {OUT}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])

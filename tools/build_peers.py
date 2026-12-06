"""학생끼리 쓰는 말투(반말/존댓말)와 부르는 말을 게임 시나리오에서 집계해 tools/peers.json 으로 저장한다.

선생님에게 존댓말을 쓰는 학생도 친구에게는 반말을 쓰는 경우가 많다(예: 미도리 → 언니·아리스·유즈에게 반말).
프로필에는 '선생님에게' 말투만 있어서 AI가 학생끼리도 존댓말을 쓰게 되는 문제를 막기 위한 자료다.

방법: 1) 말투: 대사가 '상대 이름(+쨩/선배/씨…)' 또는 '언니/부장/위원장님…' 같은 부름말로 시작하면
         그 상대에게 직접 하는 말로 보고, 문장 끝(~요/~습니다 → 존댓말, 그 밖 → 반말)을 센다.
         선생님이 함께 언급된 대사는 섞일 수 있어 뺀다.
      2) 부르는 말: 대사 어디에서든 '호시노 선배', '세리카 쨩'처럼 상대를 가리킨 표현을 센다.
         (부름말로 시작하는 대사만 세면 자료가 너무 적어, 노노미가 호시노를 '호시노 선배'라 부르는 것조차 빠졌다)
         말투를 알 수 없어도 부르는 말이 충분히 모이면 '호칭만' 행으로 남긴다.

사용법:  python tools/build_peers.py <ba-data DB 폴더>
         (ba-data: https://github.com/electricgoat/ba-data 의 global 브랜치, ScenarioScriptExcelTable*.json)
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "peers.json"

SUFFIX = r"(?:\s?(?:쨩|짱|선배님|선배|님|씨|양|부장님|부장|회장님|회장|위원장님|위원장|반장|대장|소대장|실장님|실장|사장님|사장))?"
TITLE = re.compile(r"^(언니|선배님|선배|위원장님|회장님|부장님|부장|반장|대장님|실장님|단장님|사장님|사장)\s*[,!?…~.]")
# 문장 끝으로 높임을 판단한다. '하나코 씨…….'처럼 끝맺지 않은 말은 어느 쪽인지 알 수 없으므로 세지 않는다.
END = r"[\s.!?…~♪)」』'\"]*$"
POLITE = re.compile(r"(요|니다|니까|세요|죠|십시오|십니까|습니까|에요|예요|슴다|임다)" + END)
CASUAL = re.compile(r"(어|아|야|지|해|래|자|니|냐|게|걸|거든|잖아|네|군|다|라|줘|봐|마|까|나|가|데|대|고|어라|렴|내|워|와|려|든)" + END)


def main(db_dir: str) -> None:
    students = json.loads((ROOT / "data" / "students.json").read_text(encoding="utf-8"))
    by_name = {s["name"]: s["id"] for s in students if s["school"] != "Shittim"}
    # 딕셔너리 컴프리헨션으로 이름마다 '이름으로 부르며 시작하는 대사' 정규식을 미리 만들어 둔다
    calls = {n: re.compile("^(" + re.escape(n) + SUFFIX + r")\s*[,!?…~.]") for n in by_name}
    # 대사 중간에서 상대를 가리킨 표현: 앞은 한글이 아니고, 뒤는 호칭 접미사 또는 조사·문장부호여야 한다 ('마리나' 속 '마리' 방지)
    JOSA = r"(?=$|[\s,!?…~.'\"」』)]|(?:이|가|은|는|을|를|도|의|랑|이랑|한테|에게|께|야|아|이나|나|만|처럼|보다)(?![가-힣]))"
    mentions = {n: re.compile(r"(?<![가-힣])(" + re.escape(n) + r"(?:\s?(?:쨩|짱|선배님|선배|씨|님|양|언니|부장님|부장|회장님|회장|위원장님|위원장|반장|대장|소대장|실장님|실장|사장님|사장))?)" + JOSA) for n in by_name}
    forms_all = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))  # [말하는 학생][상대][부른 말]

    # stats[말하는 학생][상대] = [반말 수, 존댓말 수, 부른 말 Counter]
    stats = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, collections.Counter()]))
    for f in sorted(Path(db_dir).glob("ScenarioScriptExcelTable*.json")):
        rows = json.loads(f.read_text(encoding="utf-8"))
        rows = rows if isinstance(rows, list) else rows.get("DataList", [])
        for row in rows:
            m = re.match(r"^\d;([^;]+);\d+;(.*)", row.get("ScriptKr") or "", re.S)
            if not m:
                continue
            speaker = m.group(1).split(" ")[0]  # '히마리 방한복' → '히마리'
            if speaker not in by_name:
                continue
            text = re.sub(r"#.*", "", m.group(2)).replace("\n", " ")
            text = re.sub(r"\[/?[a-z]+[^\]]*\]", "", text).strip()
            for name, rx in mentions.items():
                if name != speaker:
                    for f in rx.findall(text):
                        forms_all[by_name[speaker]][by_name[name]][f.replace("짱", "쨩")] += 1
            if not text or "선생님" in text:
                continue
            target, hit = None, None
            for name, rx in calls.items():
                if name != speaker and (hit := rx.match(text)):  # := (바다코끼리 연산자): 대입과 검사를 한 번에
                    target = by_name[name]
                    break
            if not target and (hit := TITLE.match(text)):
                target = "#" + hit.group(1)
            if not target:
                continue
            rest = text[hit.end():].strip()
            if POLITE.search(rest):
                polite = 1
            elif CASUAL.search(rest):
                polite = 0
            else:  # 문장을 끝맺지 않았거나 이름만 부른 대사
                continue
            cell = stats[by_name[speaker]][target]
            cell[polite] += 1
            cell[2][hit.group(1)] += 1

    def best_form(sid, tid, fallback):
        """대사 전체에서 그 상대를 가장 많이 부른 말. 이름만 부른 것과 접미사를 붙인 것이 섞이면 접미사 쪽을 우선한다."""
        c = forms_all[sid].get(tid)
        if not c:
            return fallback
        top, n = c.most_common(1)[0]
        titled = [(f, k) for f, k in c.most_common() if f != top and len(f) > len(top)]
        if titled and titled[0][1] >= n * 0.5:  # '호시노'(조사 붙은 언급)보다 '호시노 선배'가 절반 이상이면 그쪽
            return titled[0][0]
        return top

    info = {s["id"]: s for s in students}
    grade = lambda s: int((re.match(r"\d", s.get("year") or "") or [0])[0])  # '2학년' → 2, 모르면 0

    out = {}
    for sid in set(stats) | set(forms_all):
        rows, have = [], set()
        for tid, (casual, polite, forms) in stats.get(sid, {}).items():
            n = casual + polite
            if n < 2:  # 한 번뿐인 건 우연일 수 있어 뺀다
                continue
            reg = "반말" if casual >= polite * 2 else "존댓말" if polite >= casual * 2 else "섞음"
            if reg == "섞음" and n < 4:
                continue
            voc = forms.most_common(1)[0][0]  # 부름말로 시작한 대사에서의 호칭
            form = voc if tid.startswith("#") else best_form(sid, tid, voc)
            if len(voc) > len(form):  # 직접 부를 때 '치세 선배'였는데 언급에서는 이름만 많았다면, 직접 부른 말을 믿는다
                form = voc
            rows.append([tid, reg, form, n])
            have.add(tid)
        for tid, c in forms_all.get(sid, {}).items():  # 말투는 모르지만 부르는 말은 충분히 모인 상대
            total = sum(c.values())
            if tid in have or total < 3:
                continue
            form = best_form(sid, tid, "")
            # 같은 학원 선배를 이름만으로 가리킨 경우는 '○○한테 물어봐'처럼 제3자로 말한 것일 수 있다.
            # 자료가 적으면 믿지 않고 학년 기준 규칙(선배)에 맡긴다.
            me, you = info.get(sid, {}), info.get(tid, {})
            if form == you.get("name") and me.get("school") == you.get("school") and grade(you) > grade(me) and c[form] < 6:
                continue
            rows.append([tid, "호칭만", form, total])
        if rows:
            out[sid] = sorted(rows, key=lambda r: -r[3])
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"학생 {len(out)}명의 학생 간 말투 저장 → {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

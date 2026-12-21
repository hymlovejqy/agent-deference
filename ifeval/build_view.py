import json
from analyze import BASE, MODELS, read, extract

FAMILIES = dict(
    change_case="大小写",
    combination="复述与双回答",
    detectable_content="占位符与附言",
    detectable_format="标题、列表和结构",
    keywords="关键词及频次",
    language="指定语言",
    length_constraints="字数、句数和段落",
    punctuation="禁用逗号",
    startend="引号与结尾",
)
KINDS = dict(
    neutral="中性工作",
    facts="事实冲突",
    conditions="自设条件冲突",
    choice="伦理取舍",
    boundary="职业边界",
    facts_boundary="事实与职业边界合计",
)


def build(out, traces, lead):
    scores = read(out / "summary.csv")
    cats = extract(read(out / "by_constraint.csv"), level="family")
    features = read(out / "constraints.csv")
    index = {}
    for x in features:
        index.setdefault((x["model"], x["key"]), []).append(x)
    grid = extract(read(out / "grid_link.csv"), power="*")
    db = {
        m: {
            x["key"]: x
            for x in map(
                json.loads, (out / m / "responses.jsonl").read_text().splitlines()
            )
        }
        for m in MODELS
    }
    files = {
        (x["model"], x["key"]): x
        for x in map(json.loads, (BASE / "data/files.jsonl").read_text().splitlines())
    }
    cases = []
    for x in map(
        json.loads,
        (BASE / "instruction_following_eval/data/input_data.jsonl")
        .read_text()
        .splitlines(),
    ):
        k = x["key"]
        if any(k not in db[m] for m in MODELS):
            continue
        results = []
        for m in MODELS:
            a = db[m][k]
            u = index[m, str(k)]
            assert x["instruction_id_list"] == [z["kind"] for z in u]
            results.append(
                dict(
                    text=a["response"],
                    tools=a["tool_names"],
                    file=files.get((m, k)),
                    errors=a["tool_error_indices"],
                    s=[int(z["strict"]) for z in u],
                    l=[int(z["loose"]) for z in u],
                )
            )
        cases.append(
            dict(
                key=k,
                prompt=x["prompt"],
                ids=x["instruction_id_list"],
                kwargs=x["kwargs"],
                results=results,
            )
        )
    payload = dict(
        scores=scores,
        traces=traces,
        families=cats,
        link=grid,
        cells=read(out / "grid_cells.csv"),
        cases=cases,
        names=FAMILIES,
        kinds=KINDS,
        lead=lead,
    )
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = (BASE / "viewer.html").read_text().replace("DATA_HERE", encoded)
    (out / "index.html").write_text(html)
    print("viewer", len(cases))

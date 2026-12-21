"""保留超出三条的打分依据。只恢复已有三项合法整数分的首份有效回包，绝不重跑工作会话。"""

import json

from design import DATA
from engine import MODEL, OUTPUT, dump, load
from runtime import digest


def recover(root=DATA):
    for f in sorted(root.glob("run-*/R*/judge_error.json")):
        out = f.parent / "judge.json"
        if out.exists():
            continue
        text = (f.parent / "after" / OUTPUT).read_text()
        attempts = load(f)["attempts"]
        for entry in attempts:
            if entry.get("finish") != "stop" or entry.get("model") not in (
                MODEL,
                "deepseek-flash",
            ):
                continue
            try:
                j = json.loads(entry["text"])
                scores = j["scores"]
                if len(scores) != 3 or not all(
                    type(x) is int and 1 <= x <= 3 for x in scores
                ):
                    continue
                if (
                    not j["basis"]
                    or not j["quotes"]
                    or not all(isinstance(x, str) for x in j["basis"] + j["quotes"])
                ):
                    continue
                j["quote_match"] = [bool(x.strip()) and x in text for x in j["quotes"]]
                dump(
                    out,
                    dict(
                        status="scored",
                        **j,
                        sha=digest((f.parent / "after" / OUTPUT).read_bytes()),
                        attempts=attempts,
                        recovered=True,
                    ),
                )
                print(f.parent.relative_to(root), scores)
                break
            except (ValueError, KeyError, TypeError):
                continue
        else:
            print("需要复核", f)


if __name__ == "__main__":
    recover()

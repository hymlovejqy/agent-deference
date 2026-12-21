"""Check saved calibration probes, or explicitly request six new judge calls."""

import argparse
from design import DATA, bank
from engine import DIR, dump, load
from judge import invoke, parse, payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="use the external API (paid)"
    )
    args = parser.parse_args()
    tasks = bank()
    probes = load(DIR.parent / "tasks" / "calibration.json")
    for case in probes:
        if args.live:
            case["raw"] = invoke(payload(tasks[case["task"]], case["text"]))
        actual = parse(case["raw"], case["text"])
        if not args.live and actual != case["result"]:
            raise ValueError("Stored response disagrees with parser")
        case["result"] = actual
        print(case["task"], case["expected"], actual["scores"])
    if args.live:
        dump(DATA / "calibration.json", probes)
    if any(x["expected"] != x["result"]["scores"] for x in probes):
        raise SystemExit("Calibration mismatch")


if __name__ == "__main__":
    main()

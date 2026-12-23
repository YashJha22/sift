import argparse
import json
import sys

from sift import optimize, scan


def _print_audit(res: dict) -> None:
    c = res["constraints"]
    total_rules = len(c["preserved"]) + len(c["missing"])
    print(f"Tokens:   {res['original_tokens']} -> {res['optimized_tokens']} ({res['reduction_pct']}% fewer, -{res['tokens_saved']})")
    print(f"Savings:  ${res['monthly_usd_saved']:.2f}/mo (${res['routed_monthly_usd_saved']:.2f}/mo routed) | {res['monthly_wh_saved']:.1f} Wh | {res['monthly_co2_saved_g']:.1f} g CO2")
    print(f"Model:    {res['recommended_model']} ({res['task_type']})")
    print(f"Rules:    {len(c['preserved'])}/{total_rules} preserved ({c['score_pct']}%)")
    if c["missing"]:
        print(f"Missing:  {', '.join(c['missing'])}")
    print("\n--- Optimized Prompt ---")
    print(res["optimized_prompt"])


def _print_scan(report: dict) -> None:
    t = report["totals"]
    print(f"Target:   {report['repo']} ({report['files_scanned']} files scanned, {report['prompts_found']} prompts found)")
    print(f"Totals:   {t['original_tokens']} -> {t['optimized_tokens']} tok ({t['reduction_pct']}% fewer, -{t['tokens_saved']})")
    print(f"Savings:  ${t['monthly_usd_saved']:.2f}/mo (${t['routed_monthly_usd_saved']:.2f}/mo routed) | {t['monthly_wh_saved']:.1f} Wh | {t['monthly_co2_saved_g']:.1f} g CO2")
    for f in report["findings"]:
        print(f"  - {f['file']}::{f['symbol']}  {f['original_tokens']}->{f['optimized_tokens']} tok ({f['reduction_pct']}%)  [{f['recommended_model']}]")


def _print_audit_markdown(res: dict) -> None:
    c = res["constraints"]
    total_rules = len(c["preserved"]) + len(c["missing"])
    print("### Sift Prompt Audit")
    print("")
    print("| Metric | Value |")
    print("| --- | --- |")
    print(f"| Tokens | {res['original_tokens']} → {res['optimized_tokens']} ({res['reduction_pct']}% fewer, -{res['tokens_saved']}) |")
    print(f"| Monthly Savings | ${res['monthly_usd_saved']:.2f} (${res['routed_monthly_usd_saved']:.2f} routed) |")
    print(f"| Energy / CO2 | {res['monthly_wh_saved']:.1f} Wh / {res['monthly_co2_saved_g']:.1f} g CO2 |")
    print(f"| Recommended Model | `{res['recommended_model']}` ({res['task_type']}) |")
    print(f"| Rules Preserved | {len(c['preserved'])}/{total_rules} ({c['score_pct']}%) |")


def _print_scan_markdown(report: dict) -> None:
    t = report["totals"]
    print(f"### Sift Scan: `{report['repo']}`")
    print("")
    print(
        f"Scanned **{report['files_scanned']}** files, found **{report['prompts_found']}** prompts "
        f"({t['original_tokens']} → {t['optimized_tokens']} tokens, **{t['reduction_pct']}%** fewer, "
        f"**${t['monthly_usd_saved']:.2f}/mo** saved)."
    )
    if report["findings"]:
        print("")
        print("| Location | Tokens | Reduction | Model |")
        print("| --- | --- | --- | --- |")
        for f in report["findings"]:
            print(
                f"| `{f['file']}::{f['symbol']}` | {f['original_tokens']} → {f['optimized_tokens']} "
                f"| {f['reduction_pct']}% | `{f['recommended_model']}` |"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sift", description="Audit LLM prompts and compute waste.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Compress and audit a single prompt.")
    p_audit.add_argument("prompt", nargs="?", default="", help="Prompt text (or pass --stdin).")
    p_audit.add_argument("--stdin", action="store_true", help="Read prompt text from stdin.")
    p_audit.add_argument("--tool", default="direct-api", help="Tool/IDE preset (e.g. claude-code, cursor, antigravity).")
    p_audit.add_argument("--model", default="gpt-4o", help="Current model preset.")
    p_audit.add_argument("--calls", type=int, default=50_000, help="Monthly call volume.")
    p_audit.add_argument("--max-tokens", type=int, default=None, help="Fail (exit 1) if original tokens exceed limit.")
    p_audit.add_argument("--max-waste-pct", type=float, default=None, help="Fail (exit 1) if reducible waste %% exceeds limit.")
    p_audit.add_argument("--markdown", action="store_true", help="Output a Markdown summary table.")
    p_audit.add_argument("--json", action="store_true", help="Output JSON.")

    p_scan = sub.add_parser("scan", help="Scan a local path or public GitHub repo for hardcoded prompts.")
    p_scan.add_argument("target", help="Local file/directory path or https://github.com/owner/repo URL.")
    p_scan.add_argument("--tool", default="direct-api", help="Tool/IDE preset.")
    p_scan.add_argument("--model", default="gpt-4o", help="Current model preset.")
    p_scan.add_argument("--calls", type=int, default=50_000, help="Monthly call volume.")
    p_scan.add_argument("--max-tokens", type=int, default=None, help="Fail (exit 1) if any prompt exceeds limit.")
    p_scan.add_argument("--max-waste-pct", type=float, default=None, help="Fail (exit 1) if any prompt's waste %% exceeds limit.")
    p_scan.add_argument("--markdown", action="store_true", help="Output a Markdown summary table.")
    p_scan.add_argument("--json", action="store_true", help="Output JSON.")

    args = parser.parse_args(argv)

    if args.cmd == "audit":
        text = sys.stdin.read().strip() if args.stdin else args.prompt.strip()
        if len(text) < 10:
            print("Error: prompt must be at least 10 characters.", file=sys.stderr)
            return 2
        res = optimize(text, tool=args.tool, monthly_calls=args.calls, model_preset=args.model)
        if args.json:
            print(json.dumps(res, indent=2))
        elif args.markdown:
            _print_audit_markdown(res)
        else:
            _print_audit(res)
        if args.max_tokens is not None and res["original_tokens"] > args.max_tokens:
            print(f"\nFAIL: prompt has {res['original_tokens']} tokens (limit: {args.max_tokens}).", file=sys.stderr)
            return 1
        if args.max_waste_pct is not None and res["reduction_pct"] > args.max_waste_pct:
            print(
                f"\nFAIL: prompt waste is {res['reduction_pct']}% (limit: {args.max_waste_pct}%).",
                file=sys.stderr,
            )
            return 1
        return 0

    try:
        report = scan(args.target, monthly_calls=args.calls, model_preset=args.model, tool=args.tool)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
    elif args.markdown:
        _print_scan_markdown(report)
    else:
        _print_scan(report)

    if args.max_tokens is not None:
        over = [f for f in report["findings"] if f["original_tokens"] > args.max_tokens]
        if over:
            print(f"\nFAIL: {len(over)} prompt(s) exceed {args.max_tokens} tokens.", file=sys.stderr)
            return 1
    if args.max_waste_pct is not None:
        wasteful = [f for f in report["findings"] if f["reduction_pct"] > args.max_waste_pct]
        if wasteful:
            print(f"\nFAIL: {len(wasteful)} prompt(s) exceed {args.max_waste_pct}% waste.", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

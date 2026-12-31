"""Render benchmark JSON files as Markdown. Pass a results directory."""
import json
from pathlib import Path
import sys


def render(folder):
    records = [(p.name, json.loads(p.read_text())) for p in folder.glob("*.json")]
    if not records:
        raise SystemExit("No benchmark results found")
    records.sort(key=lambda pair: (pair[1]["rows"], pair[1]["dim"], pair[1]["mode"], pair[1]["backend"]))
    print("## Query measurements\n")
    print("All latency values are milliseconds. Each result links to raw timings.\n")
    print("| Backend | Data | Rows × dim | Queries | Method | Clients | Recall@10 | p50 | p95 | p99 | QPS |")
    print("|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|")
    for name, rec in records:
        for method, stats in rec["results"].items():
            print(f"| [{rec['backend']}]({name}) | {rec['mode']} | {rec['rows']:,} × {rec['dim']} "
                  f"| {rec['queries']} | {method.rsplit('_c', 1)[0]} | {stats['clients']} "
                  f"| {stats['recall_at_10']:.2%} | {stats['p50_ms']:.3f} | {stats['p95_ms']:.3f} "
                  f"| {stats['p99_ms']:.3f} | {stats['qps']:,.2f} |")
    print("\n## BloodVector resource use\n")
    print("| Data | Rows × dim | Load (s) | Rows/s | Graph build (s) | Worker peak MiB | Total peak MiB | WAL MiB |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in records:
        if r["backend"] == "bloodvector":
            print(f"| {r['mode']} | {r['rows']:,} × {r['dim']} | {r['ingest_s']:.2f} "
                  f"| {r['rows_per_s']:,.0f} | {r.get('build_s', '—')} | {r['child_peak_mib']:.2f} "
                  f"| {r['peak_rss_mib']:.2f} | {r['wal_bytes'] / 2**20:.2f} |")


if __name__ == "__main__":
    render(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "results")

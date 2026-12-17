"""Step 5: run every fixture through the graph and write the report."""

import pytest

from evals.checks import grade
from evals.harness import run_scenario
from evals.report import build_report, format_summary, write_report, write_trace
from evals.schema import load_scenarios


@pytest.mark.eval_suite
def test_incident_eval_suite(monkeypatch):
    results = []
    for scenario in load_scenarios():
        run = run_scenario(scenario, monkeypatch)
        if run["uncaught"]:
            run["trace"]["uncaught"] = run["uncaught"]
        write_trace(run["trace"])
        results.append(
            grade(
                scenario,
                run["trace"],
                run["final_state"],
                interrupted=run["interrupted"],
                uncaught=run["uncaught"],
            )
        )

    report = build_report(results)
    path = write_report(report)
    summary = format_summary(report)
    failed = [
        f"{item['scenario_id']} {name}"
        for item in results
        for name, stage in item["stages"].items()
        if not stage["pass"]
    ]
    assert not failed, f"report written to {path}\n{summary}"

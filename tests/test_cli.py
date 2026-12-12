import json

import pc_health_check


def test_cli_saves_all_formats(tmp_path, capsys):
    code = pc_health_check.main(
        ["--quick", "--no-prompt", "--save-txt", "--save-json", "--save-html", "-o", str(tmp_path)]
    )
    assert code == 0
    assert "PC HEALTH CHECK REPORT" in capsys.readouterr().out
    assert json.loads((tmp_path / "pc_health_report.json").read_text(encoding="utf-8"))["cpu_info"]
    assert (tmp_path / "pc_health_report.txt").read_text(encoding="utf-8").strip()
    assert "<html" in (tmp_path / "pc_health_report.html").read_text(encoding="utf-8")


def test_cli_json_output(capsys):
    pc_health_check.main(["--quick", "--json"])
    assert "memory_info" in json.loads(capsys.readouterr().out)


def test_cli_fail_on_issues(capsys):
    # Memory use is always above 0%, so a 0% threshold guarantees an issue.
    code = pc_health_check.main(["--quick", "--no-prompt", "--fail-on-issues", "--memory-threshold", "0"])
    assert code == 1


def test_cli_json_stdout_stays_valid_when_saving(tmp_path, capsys):
    pc_health_check.main(["--quick", "--json", "--save-json", "-o", str(tmp_path)])
    out = capsys.readouterr()
    assert "memory_info" in json.loads(out.out)
    assert "Report saved" in out.err

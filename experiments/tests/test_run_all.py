import sys

import pytest

import run_all

RUN = "s1_normal-fixed-seed1"


@pytest.fixture
def results(tmp_path, monkeypatch):
    monkeypatch.setattr(run_all, "RESULTS", tmp_path)
    monkeypatch.setattr(sys, "argv",
                        ["run_all.py", "--scenarios", "s1_normal", "--seeds", "1", "--skip-existing"])
    return tmp_path


def write_outputs(folder):
    (folder / "tripinfo.xml").write_text("<tripinfos/>", encoding="utf-8")
    (folder / "summary.xml").write_text("<summary/>", encoding="utf-8")


def test_interrupted_run_is_repeated(results, monkeypatch):
    calls = []

    def interrupted(scenario, seed, out):
        calls.append(seed)
        write_outputs(out)
        raise KeyboardInterrupt

    monkeypatch.setattr(run_all, "run_fixed", interrupted)
    for _ in range(2):
        with pytest.raises(KeyboardInterrupt):
            run_all.main()

    assert len(calls) == 2
    assert not (results / RUN).exists()


def test_completed_run_is_skipped(results, monkeypatch):
    calls = []

    def completed(scenario, seed, out):
        calls.append(seed)
        write_outputs(out)

    monkeypatch.setattr(run_all, "run_fixed", completed)
    run_all.main()
    run_all.main()

    assert len(calls) == 1
    assert (results / RUN / "tripinfo.xml").exists()

import pytest

from andaaz import main


def test_entrypoint(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.argv", ["andaaz"])
    assert main() is None
    assert "Build a local cooking lesson" in capsys.readouterr().out
    with pytest.raises(SystemExit) as invalid:
        main(["run-anything"])
    assert invalid.value.code == 2

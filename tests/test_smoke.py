from andaaz import main


def test_entrypoint() -> None:
    assert main() is None

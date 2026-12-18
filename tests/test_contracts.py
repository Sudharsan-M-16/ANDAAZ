import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from andaaz.contracts import MediaRequest


@settings(derandomize=True, max_examples=50)
@given(st.integers(min_value=0, max_value=2**32 - 1))
def test_contract_roundtrip(seed: int) -> None:
    request = MediaRequest(request_id="test_1", prompt="A scene", seed=seed)
    assert MediaRequest.model_validate_json(request.model_dump_json()) == request


@pytest.mark.parametrize(
    "changes",
    [
        {"seed": -1},
        {"seed": "1"},
        {"seed": True},
        {"seed": 2**32},
        {"prompt": ""},
        {"request_id": "../bad"},
        {"extra": 1},
    ],
)
def test_invalid_contract(changes: dict[str, object]) -> None:
    payload: dict[str, object] = {"request_id": "test", "prompt": "A scene", "seed": 0}
    payload.update(changes)
    with pytest.raises(ValidationError):
        MediaRequest.model_validate(payload)

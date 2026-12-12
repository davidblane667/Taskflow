import pytest

from taskflow.utils import check_request_id_header


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("abc", True, id="correct value"),
        pytest.param("abc\n", False, id="incorrect with newline"),
        pytest.param("abc-123@#%$$!@#", False, id="incorrect with wrong symbols"),
        pytest.param("a" * 65, False, id="incorrect too long"),
        pytest.param("a" * 64, True, id="correct length"),
    ],
)
def test_check_request_id_header(value: str, expected: bool) -> None:
    result = check_request_id_header(value)
    assert result == expected

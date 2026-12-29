import pytest

from main import parse_chat_ids


@pytest.mark.parametrize(
    ("configured_ids", "expected_ids"),
    [
        (None, []),
        ("", []),
        (" , , ", []),
        ("12345", ["12345"]),
        ("12345, 67890 ,, -24680", ["12345", "67890", "-24680"]),
    ],
)
def test_parse_comma_separated_chat_ids(
    configured_ids: str | None, expected_ids: list[str]
) -> None:
    assert parse_chat_ids(configured_ids) == expected_ids

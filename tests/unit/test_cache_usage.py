import pytest
from pydantic import ValidationError

from daily_brew.chatbot.provider import Usage


@pytest.mark.parametrize(
    "details",
    [
        {},
        {"prompt_tokens_details": None},
        {"prompt_tokens_details": {}},
        {"prompt_tokens_details": {"cached_tokens": None}},
    ],
)
def test_missing_cache_counter(details):
    usage = Usage(prompt_tokens=4, completion_tokens=2, total_tokens=6, **details)
    assert usage.cached_input_tokens is None


@pytest.mark.parametrize("count", [-1, 5, True])
def test_invalid_cache_counter(count):
    with pytest.raises(ValidationError):
        Usage(
            prompt_tokens=4,
            completion_tokens=2,
            total_tokens=6,
            prompt_tokens_details={"cached_tokens": count},
        )

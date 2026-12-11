import json
import logging

from daily_brew.core.logging import JsonFormatter


def test_log_message_stays_on_one_line():
    record = logging.LogRecord("daily_brew", logging.INFO, "", 0, "a\nb", (), None)
    output = JsonFormatter().format(record)
    assert len(output.splitlines()) == 1
    assert json.loads(output)["message"] == "a\nb"

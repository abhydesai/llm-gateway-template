"""The usage recorder: one usage record is one JSON log line."""

import json
import logging

import pytest

from llm_gateway.gateway_types import UsageRecord
from llm_gateway.json_log_usage_recorder import JsonLogUsageRecorder


async def test_one_usage_record_is_one_json_log_line_with_every_field(
    caplog: pytest.LogCaptureFixture,
) -> None:
    record = UsageRecord(
        at="2026-12-04T10:30:00Z",
        caller_name="app-one",
        model="default",
        provider_name="first-provider",
        upstream_model="model-a",
        input_tokens=7,
        output_tokens=3,
        outcome="ok",
        targets_tried=1,
    )

    with caplog.at_level(logging.INFO):
        await JsonLogUsageRecorder().record(record)

    assert len(caplog.records) == 1
    line = caplog.records[0].getMessage()
    assert "\n" not in line
    assert json.loads(line) == {
        "at": "2026-12-04T10:30:00Z",
        "caller_name": "app-one",
        "model": "default",
        "provider_name": "first-provider",
        "upstream_model": "model-a",
        "input_tokens": 7,
        "output_tokens": 3,
        "outcome": "ok",
        "targets_tried": 1,
    }

"""A usage recorder that writes each record as one JSON line through Python's logger."""

import dataclasses
import json
import logging
import sys

from llm_gateway.gateway_types import UsageRecord

usage_logger = logging.getLogger("llm_gateway.usage")


class JsonLogUsageRecorder:
    """Logs one line per usage record, with the record's fields as a JSON object."""

    async def record(self, usage: UsageRecord) -> None:
        usage_logger.info(json.dumps(dataclasses.asdict(usage)))


def print_usage_records_to_stdout() -> None:
    """Make the usage logger print each line, as it is, to standard output."""
    # Python drops an INFO line from a logger that nobody has set up. Not propagated,
    # so a root logger that is set up does not print each record a second time.
    usage_logger.setLevel(logging.INFO)
    usage_logger.propagate = False
    if not usage_logger.handlers:
        usage_logger.addHandler(logging.StreamHandler(sys.stdout))

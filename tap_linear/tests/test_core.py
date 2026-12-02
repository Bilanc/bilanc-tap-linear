"""Tests standard tap features using the built-in SDK tests library."""

import datetime
import os

import pytest
from singer_sdk.testing import get_tap_test_class

from tap_linear.tap import TapLinear

LINEAR_AUTH_TOKEN = os.environ.get("LINEAR_AUTH_TOKEN")

if LINEAR_AUTH_TOKEN:
    TestTapLinear = get_tap_test_class(
        TapLinear,
        config={
            "start_date": datetime.datetime.now(datetime.timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "auth_token": LINEAR_AUTH_TOKEN,
        },
    )
else:

    @pytest.mark.skip(reason="LINEAR_AUTH_TOKEN is not set")
    def test_standard_tap_tests():
        pass

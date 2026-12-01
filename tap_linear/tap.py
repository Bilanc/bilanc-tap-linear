"""Linear tap class."""

from typing import List

from singer_sdk import Stream, Tap
from singer_sdk import typing as th

from tap_linear.streams import (
    CommentsStream,
    IssuesStream,
    ProjectsStream,
    TeamsStream,
    UsersStream,
    LabelsStream,
)

STREAM_TYPES = [
    IssuesStream,
    ProjectsStream,
    UsersStream,
    TeamsStream,
    CommentsStream,
    LabelsStream,
]


class TapLinear(Tap):
    """Linear tap class."""

    name = "tap-linear"

    config_jsonschema = th.PropertiesList(
        th.Property(
            "auth_token",
            th.StringType,
            description="The token to authenticate against the API service",
        ),
        th.Property(
            "access_token",
            th.StringType,
            description="An OAuth access token, sent as a bearer token",
        ),
        th.Property(
            "nango_secret_key",
            th.StringType,
            description="Nango secret key; with nango_connection_id, the token is fetched from Nango",
        ),
        th.Property(
            "nango_connection_id",
            th.StringType,
            description="The Nango connection holding the Linear OAuth token",
        ),
        th.Property(
            "nango_provider_config_key",
            th.StringType,
            default="linear",
            description="The Nango integration of the connection",
        ),
        th.Property(
            "api_url",
            th.StringType,
            default="https://api.linear.app/graphql",
            description="The URL for the API service",
        ),
        th.Property(
            "start_date",
            th.DateTimeType,
            description="The earliest record date to sync",
            default="2010-01-01T00:00:00.000Z",
        ),
    ).to_dict()

    def discover_streams(self) -> List[Stream]:
        """Return a list of discovered streams."""
        return [stream_class(tap=self) for stream_class in STREAM_TYPES]


if __name__ == "__main__":
    TapLinear.cli()

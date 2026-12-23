"""What the coach is told about climbing: two figures, and which one to quote."""

import pytest
from fastmcp import Client

from training_mcp.main import mcp


@pytest.mark.parametrize(
    ("tool", "said"),
    [
        ("get_workout_detail", ("watchElevationGainM", "far too low", "approximate")),
        ("get_workout_splits", ("estimates", "under 2 m", "not the sum of these")),
    ],
)
async def test_the_tools_say_what_a_climb_is_worth(tool, said):
    async with Client(mcp) as client:
        described = {t.name: t.description for t in await client.list_tools()}[tool]
    text = " ".join(described.split())
    for words in said:
        assert words in text

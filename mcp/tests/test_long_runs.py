"""The goal modules' long runs win over the share of the week (decided
2026-12-23). A marathon plan on 50 to 65 km a week asks for 32 km, which the
playbook's own "at most 30%" ruled out, so a coach could not follow both."""

from training_mcp.coaching import load_playbook


def test_the_share_is_no_cap_and_the_time_is():
    text = " ".join(str(load_playbook("marathon", "beginner")["playbook"]).split())
    assert "10 → 32 km" in text
    assert "is where to start, not a limit" in text
    assert "The long-run distances in the goal module win over it" in text
    assert "~3 h" in text
    assert "≤30%" not in text and "≤25–30%" not in text

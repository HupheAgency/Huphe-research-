"""
Security tests: verify that Local Mode enforces no internet egress.
These tests verify the configuration and policy settings.
In production, egress is enforced by Docker network `internal: true`.
"""
import os
import pytest


def test_local_mode_env_flag():
    """ALLOW_EGRESS must be false in local mode."""
    allow = os.environ.get("ALLOW_EGRESS", "false").lower()
    assert allow == "false", "Local mode must have ALLOW_EGRESS=false"


def test_research_worker_has_no_db_connection_string():
    """
    Research worker container should NOT have DATABASE_URL set.
    Verified by the absence of the variable in research worker context.
    """
    # In the research_worker Docker container, DATABASE_URL is intentionally absent.
    # This test verifies the configuration declares no such variable.
    import yaml
    with open("docker-compose.yml") as f:
        compose = yaml.safe_load(f)

    research_env = compose["services"].get("research_worker", {}).get("environment", {})
    # Must not have any DB URL
    env_keys = list(research_env.keys()) if isinstance(research_env, dict) else []
    db_vars = [k for k in env_keys if "DATABASE" in k.upper() or "POSTGRES" in k.upper()]
    assert len(db_vars) == 0, f"Research worker must not have DB vars: {db_vars}"


def test_research_worker_not_on_db_net():
    """Research worker must not be on db_net."""
    import yaml
    with open("docker-compose.yml") as f:
        compose = yaml.safe_load(f)

    rw_networks = compose["services"]["research_worker"].get("networks", [])
    assert "db_net" not in rw_networks, "Research worker must NOT be on db_net"


def test_ingest_worker_not_on_research_net():
    """Ingest worker must not be on research_net (internet)."""
    import yaml
    with open("docker-compose.yml") as f:
        compose = yaml.safe_load(f)

    iw_networks = compose["services"]["ingest_worker"].get("networks", [])
    assert "research_net" not in iw_networks, "Ingest worker must NOT be on research_net"


def test_local_net_is_internal():
    """local_net must have internal: true (no internet egress)."""
    import yaml
    with open("docker-compose.yml") as f:
        compose = yaml.safe_load(f)

    local_net = compose["networks"]["local_net"]
    assert local_net.get("internal") is True, "local_net must have internal: true"


def test_api_not_on_research_net():
    """API must not be on research_net."""
    import yaml
    with open("docker-compose.yml") as f:
        compose = yaml.safe_load(f)

    api_networks = compose["services"]["api"].get("networks", [])
    assert "research_net" not in api_networks, "API must NOT be on research_net"

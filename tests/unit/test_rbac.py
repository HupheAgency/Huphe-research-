"""
Unit tests for RBAC enforcement.
"""
import pytest
from fastapi import HTTPException
from api.auth.rbac import require_team_access
from api.models.db_models import User, UserRole


def _make_user(role: UserRole, team: str | None) -> User:
    u = User()
    u.role = role
    u.team = team
    return u


def test_admin_bypasses_team_check():
    admin = _make_user(UserRole.admin, team="team_a")
    # Should not raise even with different team
    require_team_access(resource_team="team_b", user=admin)


def test_matching_team_allowed():
    user = _make_user(UserRole.strateeg, team="team_a")
    require_team_access(resource_team="team_a", user=user)  # no exception


def test_mismatched_team_raises():
    user = _make_user(UserRole.strateeg, team="team_a")
    with pytest.raises(HTTPException) as exc_info:
        require_team_access(resource_team="team_b", user=user)
    assert exc_info.value.status_code == 403


def test_none_resource_team_accessible():
    user = _make_user(UserRole.account, team="team_a")
    # Global resource (no team) should be accessible
    require_team_access(resource_team=None, user=user)


def test_user_without_team_can_access_global():
    user = _make_user(UserRole.researcher, team=None)
    require_team_access(resource_team=None, user=user)

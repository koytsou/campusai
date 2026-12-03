import pytest
from types import SimpleNamespace

from app.core.roles import require_role


class DummyUser(SimpleNamespace):
    pass


def test_require_role_allows_authorized_user():
    checker = require_role("admin", "student")
    user = DummyUser(role="admin")
    assert checker(user) is user


def test_require_role_blocks_unauthorized_user():
    checker = require_role("admin")
    user = DummyUser(role="student")

    with pytest.raises(Exception) as exc:
        checker(user)

    assert hasattr(exc.value, "status_code")
    assert exc.value.status_code == 403

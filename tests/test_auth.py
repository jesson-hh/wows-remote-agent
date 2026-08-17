from wows_remote_agent.auth import is_valid_bearer


def test_bearer_validation() -> None:
    token = "a" * 32
    assert is_valid_bearer(f"Bearer {token}", token)
    assert is_valid_bearer(f"bearer {token}", token)
    assert not is_valid_bearer(None, token)
    assert not is_valid_bearer("Basic abc", token)
    assert not is_valid_bearer("Bearer wrong", token)

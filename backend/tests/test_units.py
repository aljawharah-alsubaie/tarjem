import io

import fakeredis
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_api_key,
    hash_password,
    verify_password,
)
from app.services.rate_limit import InMemoryRateLimiter, RedisRateLimiter
from app.services.storage import LocalStorage


def test_password_hash_roundtrip():
    stored = hash_password("secret-password", iterations=1000)
    assert stored.startswith("pbkdf2_sha256$1000$")
    assert verify_password("secret-password", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("x", "garbage")


def test_same_password_gets_different_hashes():
    assert hash_password("p", 1000) != hash_password("p", 1000)  # random salt


def test_token_roundtrip_and_tampering():
    token = create_access_token("user-1", "k" * 32, minutes=5)
    assert decode_access_token(token, "k" * 32) == "user-1"
    assert decode_access_token(token, "another-key-another-key-another-key") is None
    assert decode_access_token(token + "x", "k" * 32) is None


def test_expired_token():
    token = create_access_token("user-1", "k" * 32, minutes=-1)
    assert decode_access_token(token, "k" * 32) is None


def test_api_key_hash_is_stable():
    assert hash_api_key("trj_abc") == hash_api_key("trj_abc")
    assert len(hash_api_key("trj_abc")) == 64


@pytest.mark.parametrize(
    "limiter", [InMemoryRateLimiter(), RedisRateLimiter(fakeredis.FakeRedis())]
)
def test_rate_limiters(limiter):
    results = [limiter.hit("user", limit=2, window_seconds=60).allowed for _ in range(3)]
    assert results == [True, True, False]


def test_local_storage_blocks_path_traversal(tmp_path):
    storage = LocalStorage(str(tmp_path))
    with pytest.raises(ValueError):
        storage.save("../outside.txt", io.BytesIO(b"x"))


def test_local_storage_roundtrip(tmp_path):
    storage = LocalStorage(str(tmp_path))
    assert storage.save("a/b.wav", io.BytesIO(b"abc")) == 3
    with storage.open_stream("a/b.wav") as stream:
        assert stream.read() == b"abc"
    storage.delete("a/b.wav")
    assert not (tmp_path / "a" / "b.wav").exists()

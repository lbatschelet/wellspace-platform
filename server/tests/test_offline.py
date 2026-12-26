import socket

import pytest


def test_tests_cannot_reach_the_internet() -> None:
    with pytest.raises(UserWarning, match=r"connect\(\) .*192\.0\.2\.1"):
        socket.create_connection(("192.0.2.1", 443), timeout=1)

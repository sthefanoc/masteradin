from unittest.mock import patch

from fastapi import Response

from apps.api.main import ready


def test_unready() -> None:
    with patch("apps.api.main.storage_ready", return_value=False):
        response = Response()
        assert ready(response) == {"ready": False}
        assert response.status_code == 503

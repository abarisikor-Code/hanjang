"""google-genai가 사용하는 HTTP 클라이언트(httpx2 또는 httpx)에 맞춰 테스트를 연결한다."""
from unittest.mock import patch

try:
    from google.genai import _api_client
    _backend = _api_client._get_http_client_backend()
except Exception:
    _backend = None

if _backend == 'httpx2':
    import httpx2 as httpx
elif _backend == 'httpx':
    import httpx
else:
    try:
        import httpx
    except ImportError:
        import httpx2 as httpx


def patch_send(**kwargs):
    return patch.object(httpx.Client, 'send', **kwargs)

from __future__ import annotations

import json

from cc_chatgpt_shim.app import models, require_auth


async def test_rejects_missing_auth():
    response = await require_auth(authorization=None, x_api_key=None)

    assert response.status_code == 401
    assert json.loads(response.body)["error"]["type"] == "authentication_error"


async def test_accepts_local_bearer_token(settings):
    auth = await require_auth(authorization="Bearer test-token", x_api_key=None, settings=settings)
    response = await models(auth=auth)

    ids = [item["id"] for item in response["data"]]
    assert "claude-sonnet-4-20250514" in ids

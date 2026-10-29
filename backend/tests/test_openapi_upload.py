# backend/tests/test_openapi_upload.py
"""The upload form must be documented so Swagger UI shows a file chooser."""

import json


def test_upload_files_are_documented_as_binary(client):
    schema = client.get("/openapi.json").json()
    schemas = schema["components"]["schemas"]
    name = next(key for key in schemas if key.startswith("Body_upload_documents"))
    items = schemas[name]["properties"]["files"]["items"]
    assert items["type"] == "string"
    assert items["format"] == "binary"
    assert "contentMediaType" not in json.dumps(schema)
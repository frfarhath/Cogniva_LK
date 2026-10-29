# backend/app/core/openapi.py
"""OpenAPI post-processing so Swagger UI offers a file chooser for uploads.

Newer FastAPI/Pydantic versions describe a file field as
{"type": "string", "contentMediaType": "application/octet-stream"}. Swagger UI only draws a
"Choose File" button for {"type": "string", "format": "binary"} and otherwise shows a text box.
This rewrites the first form to the second. It changes the documentation only; request handling
is untouched.
"""

from typing import Any

from fastapi import FastAPI

_OCTET_STREAM = "application/octet-stream"


def _use_binary_format(node: Any) -> None:
    if isinstance(node, dict):
        if node.get("type") == "string" and node.get("contentMediaType") == _OCTET_STREAM:
            del node["contentMediaType"]
            node["format"] = "binary"
        for value in node.values():
            _use_binary_format(value)
    elif isinstance(node, list):
        for value in node:
            _use_binary_format(value)


def use_binary_file_format(app: FastAPI) -> None:
    """Patch the generated OpenAPI document once, on first use, and cache it."""
    original = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            _use_binary_format(original())  # original() stores its result in app.openapi_schema
        return app.openapi_schema  # type: ignore[return-value]

    app.openapi = openapi  # type: ignore[method-assign]
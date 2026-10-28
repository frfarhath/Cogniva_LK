# backend/app/ingestion/errors.py
"""Expected ingestion failures. The message is safe to show to the document's owner."""


class IngestionError(Exception):
    def __init__(self, stage: str, code: str, message: str) -> None:
        super().__init__(f"{stage}:{code}")
        self.stage = stage
        self.code = code
        self.message = message
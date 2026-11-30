import os
import logging
from pathlib import Path

from fastapi.responses import FileResponse


logger = logging.getLogger(__name__)


class GeneratedArtifactResponse(FileResponse):
    """Serve a generated file and remove it if cleanup is enabled (e.g. in test runs)."""

    def __init__(self, path: str | Path, **kwargs):
        self._artifact_path = Path(path)
        super().__init__(self._artifact_path, **kwargs)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            if os.environ.get("ADCS_CLEANUP_DECOYS", "0").lower() in ("1", "true") or os.environ.get("ADCS_ENV") == "test":
                try:
                    self._artifact_path.unlink(missing_ok=True)
                except OSError:
                    # The OS can still refuse deletion; make that failure observable
                    # while preserving the original response/send exception.
                    logger.exception("Could not remove a generated ADCS response artifact")

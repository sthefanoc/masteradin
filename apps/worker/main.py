"""Internal worker process. Queue consumption starts with MA-103."""

import time
from pathlib import Path

from apps.api.main import storage_ready

if __name__ == "__main__":
    while True:
        if storage_ready():
            Path("/tmp/heartbeat").touch()
        time.sleep(2)

"""Create local-only settings once. Keep credentials out of the build context."""

import os
from pathlib import Path
from secrets import token_hex

if not Path(".env").exists():
    password = token_hex(24)
    settings = Path(".env.example").read_text()
    settings = settings.replace("POSTGRES_PASSWORD=", f"POSTGRES_PASSWORD={password}")
    settings = settings.replace(
        "DATABASE_URL=",
        f"DATABASE_URL=postgresql://masteradin:{password}@db/masteradin",
    )
    settings = settings.replace("SESSION_SECRET=", f"SESSION_SECRET={token_hex(32)}")
    with os.fdopen(
        os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as file:
        file.write(settings)

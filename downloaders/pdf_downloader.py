import os
import tempfile
from pathlib import Path

import requests


def download_pdf(url, save_path):
    destination = Path(save_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, timeout=60)
    response.raise_for_status()

    content = response.content
    if b"%PDF" not in content[:1024]:
        raise ValueError(f"The response from {url} does not look like a PDF file")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}_", suffix=".pdf", dir=destination.parent
    )
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_name, destination)
    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)
    return destination

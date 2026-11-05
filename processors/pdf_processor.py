from pathlib import Path

from app_paths import project_dir
from extractor import extract_vessel_data
from downloaders.pdf_downloader import download_pdf


PROJECT_DIR = project_dir()


def process_pdf(source):
    """
    Process a PDF source and return a DataFrame.

    Supports:
    - Local PDF path
    - PDF URL (downloads automatically)
    """

    # New architecture uses URL.
    if "url" in source:

        download_dir = PROJECT_DIR / "downloads"
        download_dir.mkdir(exist_ok=True)

        pdf_path = download_dir / f"{source['name']}.pdf"

        pdf_path = download_pdf(
            source["url"],
            str(pdf_path)
        )

    else:
        pdf_path = Path(source["path"])
        if not pdf_path.is_absolute():
            pdf_path = PROJECT_DIR / pdf_path

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    return extract_vessel_data(str(pdf_path))

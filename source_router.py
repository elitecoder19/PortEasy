from processors.pdf_processor import process_pdf
from processors.web_processor import process_web
from processors.playwright_processor import process_playwright


def process_source(source):

    source_type = source["type"]

    if source_type == "pdf":
        return process_pdf(source)

    elif source_type == "web":
        return process_web(source)

    elif source_type == "playwright":
        return process_playwright(source)

    raise ValueError(f"Unknown source type: {source_type}")
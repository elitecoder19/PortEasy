import requests
from datetime import datetime
from config import PDF_URL, PDF_FOLDER


def download_pdf():
    try:
        print("Starting download...")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = f"{PDF_FOLDER}/schedule_{timestamp}.pdf"

        print("Sending request...")

        response = requests.get(PDF_URL, timeout=20)

        print("Response received:", response.status_code)

        response.raise_for_status()

        with open(file_path, "wb") as file:
            file.write(response.content)

        print("File saved")

        return file_path

    except Exception as e:
        print("ERROR:", e)
        return None
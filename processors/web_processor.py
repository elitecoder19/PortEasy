from io import StringIO

import certifi
import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

# Hide only the warning generated when verify=False is used
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def process_web(source):

    url = source["url"]

    try:
        response = requests.get(
            url,
            timeout=60,
            verify=certifi.where()
        )

    except requests.exceptions.SSLError:

        print(f"SSL issue detected for {source['name']}. Retrying...")

        response = requests.get(
            url,
            timeout=60,
            verify=False
        )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    try:
        tables = pd.read_html(StringIO(str(soup)))
    except ValueError as exc:
        raise ValueError(
            f"No HTML tables found at {url}. The page may load its data dynamically."
        ) from exc

    if len(tables) == 0:
        return pd.DataFrame()

    return tables[0]

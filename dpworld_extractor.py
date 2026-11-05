import requests
import pandas as pd

URL = "https://www.dpworld.com/api/webhook/bu/table"


def extract_dpworld():

    headers = {
        "access-token": "dev-test",
        "authorization": "Bearer dev-test",
        "origin": "https://www.dpworld.com",
        "referer": "https://www.dpworld.com/en/ports-terminals/canada/vancouver/tools-resources/vessel-berth-schedule",
        "content-type": "application/json",
        "user-agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/149.0.0.0 Safari/537.36"
        )
    }

    payload = {
        "apiName": "vesselschedulevan|Canada",
        "pageSize": 1000,
        "pageNumber": 0,
        "Enable_Cache": False,
        "Cache_Time": None,
        "tableTitle": ""
    }

    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=30
    )

    print("Status:", response.status_code)

    data = response.json()

    print("\nJSON Keys:")
    print(data.keys())

    print("\nFirst Row:")
    print(data["table"]["rows"][0])

    rows = data["table"]["rows"]

    df = pd.DataFrame.from_records(rows)

    return df


if __name__ == "__main__":

    df = extract_dpworld()

    print("\nFirst 5 Rows:")
    print(df.head())

    print("\nRows:", len(df))

    print("\nColumns:")
    print(df.columns.tolist())
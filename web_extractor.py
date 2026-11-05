import pandas as pd


def extract_web_table(url):

    tables = pd.read_html(url)

    df = tables[8]

    # Remove duplicate header row
    df = df[df["Vessel"] != "Vessel"]

    df = df.reset_index(drop=True)

    return df
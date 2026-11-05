import camelot
import pandas as pd


def clean_columns(df):

    df.columns = [
        str(col)
        .replace("\n", " ")
        .replace("*", "")
        .strip()
        for col in df.columns
    ]

    rename_map = {
        "Vessel name": "Vessel Name",
        "Truck ERD": "Truck ERD",
        "Reefer ERD": "Reefer ERD",
        "Truck Cutoff": "Truck Cutoff",
        "Reefer Cutoff": "Reefer Cutoff",
        "Rail Freetime": "Rail Freetime",
        "Vessel Code": "Vessel Code",
        "Line": "Line",
        "Service": "Service",
        "Gate": "Gate",
        "ETA": "ETA",
        "STRT": "Start",
        "ETD": "ETD",
        "Finish": "Finish"
    }

    df.rename(
        columns=rename_map,
        inplace=True
    )

    return df


def extract_vessel_data(pdf_path):

    tables = camelot.read_pdf(
        pdf_path,
        pages="all"
    )

    all_data = []

    for table in tables:

        df = table.df

        if df.empty:
            continue

        # First row contains headers
        df.columns = df.iloc[0]

        # Remove header row
        df = df[1:]

        all_data.append(df)

    if not all_data:
        raise ValueError(f"No readable tables found in PDF: {pdf_path}")

    # Merge all pages
    final_df = pd.concat(
        all_data,
        ignore_index=True
    )

    # Clean column names
    final_df = clean_columns(final_df)

    return final_df

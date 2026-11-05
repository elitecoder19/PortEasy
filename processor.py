"""Validation, column normalization, and safe merging of schedule data."""

import pandas as pd


ALIASES = {
    "name": "Vessel Name",
    "vessel": "Vessel Name",
    "vesselname": "Vessel Name",
    "vesselcode": "Vessel Code",
    "line": "Line",
    "service": "Service",
    "gate": "Gate",
    "truckerd": "Truck ERD",
    "reefererd": "Reefer ERD",
    "truckcutoff": "Truck Cutoff",
    "reefercutoff": "Reefer Cutoff",
    "railfreetime": "Rail Freetime",
    "eta": "ETA",
    "estimatedtimeofarrivaleta": "ETA",
    "ata": "ATA",
    "actualtimeofarrivalata": "ATA",
    "start": "Start",
    "strt": "Start",
    "etd": "ETD",
    "estimatedtimeofdepartureetd": "ETD",
    "atd": "ATD",
    "actualtimeofdepartureatd": "ATD",
    "finish": "Finish",
    "status": "Status",
    "firstavailableday": "First Available Day",
    "lastfreeday": "Last Free Day",
}


def _header_key(value):
    return "".join(char.lower() for char in str(value) if char.isalnum())


def _clean_value(value):
    return value.strip() if isinstance(value, str) else value


def _is_blank(value):
    if value is None:
        return True
    try:
        return bool(pd.isna(value)) or not str(value).strip()
    except (TypeError, ValueError):
        return not str(value).strip()


def normalize_schedule(df, source_name="schedule"):
    """Normalize common vessel columns while retaining source-specific fields."""
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"{source_name}: extractor did not return a DataFrame")
    if df.empty or len(df.columns) == 0:
        raise ValueError(f"{source_name}: no schedule data was extracted")

    result = df.copy()
    normalized_columns = []
    for column in result.columns:
        label = " ".join(str(column).replace("\n", " ").replace("*", "").split())
        normalized_columns.append(ALIASES.get(_header_key(label), label))
    result.columns = normalized_columns

    # Combine duplicate aliases (for example Vessel and Vessel Name) without
    # losing values from either column.
    deduplicated = pd.DataFrame(index=result.index)
    for column in dict.fromkeys(result.columns):
        matching = result.loc[:, result.columns == column]
        combined = matching.iloc[:, 0]
        for position in range(1, matching.shape[1]):
            combined = combined.combine_first(matching.iloc[:, position])
        deduplicated[column] = combined
    result = deduplicated

    for column in result.columns:
        if result[column].dtype == object:
            result[column] = result[column].map(_clean_value)

    result = result.dropna(how="all")
    if result.empty:
        raise ValueError(f"{source_name}: extracted schedule contains no populated rows")

    vessel_columns = [name for name in ("Vessel Code", "Vessel Name") if name in result]
    if not vessel_columns:
        raise ValueError(
            f"{source_name}: schedule has no recognizable vessel name or vessel code column"
        )

    has_identity = pd.Series(False, index=result.index)
    for column in vessel_columns:
        values = result[column].fillna("").astype(str).str.strip()
        has_identity |= values.ne("")
    result = result.loc[has_identity].copy()
    if result.empty:
        raise ValueError(f"{source_name}: no rows contain a vessel name or vessel code")

    if "Vessel Code" in result.columns:
        code = result["Vessel Code"].fillna("").astype(str).str.strip()
        has_code = code.ne("")
        coded = result.loc[has_code].copy()
        uncoded = result.loc[~has_code].drop_duplicates(keep="last")
        code_key = code.loc[has_code].str.casefold()
        coded = coded.loc[
            ~code_key.duplicated(keep="last").to_numpy()
        ]
        result = pd.concat([coded, uncoded]).sort_index(kind="stable")
    else:
        result = result.drop_duplicates(keep="last")

    return result.reset_index(drop=True)


def merge_source_records(existing, incoming):
    """Upsert by vessel code; retain old fields when a new scrape is blank."""
    if existing is None or existing.empty:
        existing = pd.DataFrame(columns=incoming.columns)
    columns = list(dict.fromkeys([*existing.columns, *incoming.columns]))
    old_rows = existing.reindex(columns=columns).to_dict(orient="records")
    new_rows = incoming.reindex(columns=columns).to_dict(orient="records")
    merged = {}

    def record_key(row):
        raw_code = row.get("Vessel Code")
        code = "" if _is_blank(raw_code) else str(raw_code).strip().casefold()
        if code:
            return ("code", code)
        name = row.get("Vessel Name")
        if not _is_blank(name):
            schedule_fields = ("ETA", "ETD", "Service")
            schedule_identity = tuple(
                "" if _is_blank(row.get(column)) else str(row[column]).strip().casefold()
                for column in schedule_fields
            )
            if schedule_identity[0] or schedule_identity[1]:
                return ("name", str(name).strip().casefold(), schedule_identity)
        # Last resort for rows with no vessel code or usable schedule dates.
        return (
            "row",
            tuple(
                "" if _is_blank(row.get(column)) else str(row[column]).strip().casefold()
                for column in columns
            ),
        )

    for row in old_rows + new_rows:
        key = record_key(row)
        if key not in merged:
            merged[key] = row
            continue
        current = merged[key]
        for column, value in row.items():
            if not _is_blank(value):
                current[column] = value

    return pd.DataFrame(merged.values(), columns=columns).reset_index(drop=True)


def remove_duplicates(df):
    """Backward-compatible helper: keep the newest row per nonempty vessel code."""
    if "Vessel Code" not in df.columns:
        return df.drop_duplicates(keep="last")
    code = df["Vessel Code"].fillna("").astype(str).str.strip()
    coded = df.loc[code.ne("")].copy()
    coded["__vessel_code_key"] = code.loc[code.ne("")].str.casefold().to_numpy()
    coded = coded.drop_duplicates(subset=["__vessel_code_key"], keep="last")
    coded = coded.drop(columns="__vessel_code_key")
    uncoded = df.loc[code.eq("")].drop_duplicates(keep="last")
    return pd.concat([coded, uncoded]).sort_index(kind="stable").reset_index(drop=True)


def normalize_schema(df):
    """Backward-compatible wrapper for the standard schedule schema."""
    normalized = normalize_schedule(df)
    required_columns = [
        "Vessel Code", "Vessel Name", "Line", "Service", "Gate",
        "Truck ERD", "Reefer ERD", "Truck Cutoff", "Reefer Cutoff",
        "Rail Freetime", "ETA", "Start", "ETD", "Finish",
    ]
    for column in required_columns:
        if column not in normalized.columns:
            normalized[column] = ""
    return normalized[required_columns + [
        column for column in normalized.columns if column not in required_columns
    ]]

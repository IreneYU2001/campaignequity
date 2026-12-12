"""File upload validation, ad platform header mapping, and PII stripping."""

from typing import Dict, List, Tuple
import pandas as pd
import numpy as np

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB limit

PII_KEYWORDS = {
    "name",
    "first_name",
    "last_name",
    "full_name",
    "customer_name",
    "donor_name",
    "email",
    "email_address",
    "phone",
    "phone_number",
    "mobile",
    "address",
    "street",
    "street_address",
    "ssn",
}

HEADER_MAPPINGS: Dict[str, Dict[str, str]] = {
    "campaigns": {
        "reporting starts": "date",
        "day": "date",
        "platform": "channel",
        "source": "channel",
        "campaign": "campaign_name",
        "amount spent": "spend",
        "amount spent (usd)": "spend",
        "cost": "spend",
        "link clicks": "clicks",
        "results": "conversions",
        "purchases": "conversions",
        "conv. value": "revenue",
        "conversion value": "revenue",
        "purchase conversion value": "revenue",
    },
    "expenses": {
        "expense_date": "date",
        "category": "channel",
        "cost": "amount",
        "total": "amount",
    },
    "conversions": {
        "order_date": "date",
        "order_id": "order_or_signup_id",
        "id": "order_or_signup_id",
        "revenue": "value",
        "amount": "value",
        "utm_source": "source_reported",
        "channel": "source_reported",
        "customer_type": "new_or_returning",
        "zip_code": "zip",
        "zip code": "zip",
        "postal code": "zip",
        "postal_code": "zip",
    },
    "survey": {
        "timestamp": "response_date",
        "date": "response_date",
        "source": "heard_about_us",
        "referral_source": "heard_about_us",
        "age": "age_band",
        "zip_code": "zip",
        "zip code": "zip",
        "postal code": "zip",
        "would return": "would_return",
        "postal_code": "zip",
    },
}

REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "campaigns": ["date", "channel", "campaign_name", "spend", "impressions", "clicks", "conversions"],
    "expenses": ["date", "channel", "vendor", "description", "amount"],
    "conversions": ["date", "order_or_signup_id", "value", "source_reported", "new_or_returning"],
    "survey": ["response_date", "heard_about_us", "language", "age_band", "zip", "would_return"],
}


def read_uploaded_file(uploaded_file) -> pd.DataFrame:
    """Read an uploaded CSV or XLSX file strictly in memory with size and type checks."""
    if uploaded_file is None:
        raise ValueError("No file provided.")

    file_size = getattr(uploaded_file, "size", None)
    if file_size is not None and file_size > MAX_FILE_SIZE_BYTES:
        raise ValueError("File exceeds the 10 MB size limit.")

    filename = uploaded_file.name.lower()
    if filename.endswith(".csv"):
        df = pd.read_csv(uploaded_file, dtype=str)
    elif filename.endswith(".xlsx"):
        df = pd.read_excel(uploaded_file, dtype=str)
    else:
        raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")

    if df.empty:
        raise ValueError("The uploaded file contains no rows.")
    return df


def strip_pii_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Detect and drop columns that appear to contain personally identifiable information."""
    dropped_cols = []
    for col in df.columns:
        normalized = str(col).strip().lower().replace(" ", "_")
        if normalized in PII_KEYWORDS or any(k in normalized for k in ("email", "phone", "street", "full_name")):
            dropped_cols.append(col)

    cleaned_df = df.drop(columns=dropped_cols) if dropped_cols else df.copy()
    return cleaned_df, dropped_cols


def deduplicate_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Remove repeated transactions and reject conflicting IDs."""
    cleaned = df.copy()

    id_col = "order_or_signup_id"
    ids = cleaned[id_col].astype("string").str.strip()

    if ids.isna().any() or ids.eq("").any():
        raise ValueError("Transaction IDs cannot be missing or empty.")

    cleaned[id_col] = ids

    fields = [
        "order_or_signup_id",
        "date",
        "value",
        "source_reported",
        "new_or_returning",
    ]

    if "zip" in cleaned.columns:
        fields.append("zip")

    cleaned = cleaned.drop_duplicates(subset=fields)

    if cleaned[id_col].duplicated().any():
        raise ValueError(
            "Conflicting records share the same transaction ID. "
            "Please correct the conversion file before continuing."
        )

    return cleaned.reset_index(drop=True)


def validate_and_normalize(df: pd.DataFrame, table_type: str) -> Tuple[pd.DataFrame, List[str]]:
    """Strip PII, normalize headers, validate required columns, and enforce strict numeric/date parsing."""
    if table_type not in REQUIRED_COLUMNS:
        raise ValueError(f"Unknown table type: {table_type}")

    cleaned_df, dropped_pii = strip_pii_columns(df)

    cleaned_df.columns = [str(c).strip().lower() for c in cleaned_df.columns]
    mapping = HEADER_MAPPINGS.get(table_type, {})
    cleaned_df = cleaned_df.rename(columns=mapping)

    if cleaned_df.columns.duplicated().any():
        raise ValueError(
            "Multiple columns map to the same field. "
            "Please remove duplicate columns."
        )

    allowed = set(REQUIRED_COLUMNS[table_type])
    if table_type == "campaigns":
        allowed.add("revenue")
    if table_type == "conversions":
        allowed.add("zip")

    unexpected = [
        col for col in cleaned_df.columns
        if col not in allowed
    ]

    cleaned_df = cleaned_df.drop(columns=unexpected)
    dropped_pii.extend(unexpected)

    missing = [col for col in REQUIRED_COLUMNS[table_type] if col not in cleaned_df.columns]
    if missing:
        raise ValueError(f"Missing required columns for {table_type}: {', '.join(missing)}")

    if table_type == "campaigns" and "revenue" not in cleaned_df.columns:
        cleaned_df["revenue"] = 0.0

    numeric_cols_map = {
        "campaigns": ["spend", "impressions", "clicks", "conversions", "revenue"],
        "expenses": ["amount"],
        "conversions": ["value"],
        "survey": ["would_return"],
    }
    for col in numeric_cols_map.get(table_type, []):
        if col in cleaned_df.columns:
            if col != "revenue":
                values = cleaned_df[col].astype("string")
                if values.isna().any() or values.str.strip().eq("").any():
                    raise ValueError(
                        f"Missing numeric values in '{table_type}.{col}'."
                    )

            raw_series = cleaned_df[col].fillna(0).astype(str).str.replace(r"[$,\s]", "", regex=True)
            raw_series = raw_series.replace({"": "0", "nan": "0", "None": "0"})
            parsed = pd.to_numeric(raw_series, errors="coerce")
            if parsed.isna().any():
                raise ValueError(f"Invalid non-numeric values detected in '{table_type}.{col}'.")
            if (parsed < 0).any():
                raise ValueError(f"Negative values are not allowed in '{table_type}.{col}'.")
            if not np.isfinite(parsed).all():
                raise ValueError("Numeric values must be finite.")

            if col in {"impressions", "clicks", "conversions", "would_return"}:
                if (parsed % 1 != 0).any():
                    raise ValueError(f"Whole numbers required in '{col}'.")

            if col == "would_return" and not parsed.between(1, 5).all():
                raise ValueError("would_return must be between 1 and 5.")

            cleaned_df[col] = parsed

    date_col = "response_date" if table_type == "survey" else "date"
    parsed_dates = pd.to_datetime(cleaned_df[date_col], errors="coerce")
    if parsed_dates.isna().any():
        raise ValueError(f"Invalid date values found in '{table_type}.{date_col}'. Use YYYY-MM-DD format.")
    cleaned_df[date_col] = parsed_dates.dt.strftime("%Y-%m-%d")

    # Detect common personal identifiers inside retained text fields.
    pii_pattern = (
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
        r"|\b\d{3}-\d{2}-\d{4}\b"
        r"|(?:\(\d{3}\)|\b\d{3})[ .-]+\d{3}[ .-]+\d{4}\b"
    )

    for col in cleaned_df.columns:
        if col in numeric_cols_map.get(table_type, []):
            continue

        values = cleaned_df[col].astype("string")

        if values.str.contains(pii_pattern, regex=True, na=False).any():
            raise ValueError(
                "Possible personal identifiers detected. "
                "Anonymize the file before uploading."
            )

    if "zip" in cleaned_df.columns:
        zips = cleaned_df["zip"].astype("string").str.strip()
        valid = zips.str.fullmatch(r"[0-9]{5}", na=False)

        if ((zips.notna() & zips.ne("")) & ~valid).any():
            raise ValueError("ZIP codes must contain five digits.")

        cleaned_df["zip"] = zips

    if table_type == "conversions":
        cleaned_df = deduplicate_transactions(cleaned_df)

    return cleaned_df, dropped_pii

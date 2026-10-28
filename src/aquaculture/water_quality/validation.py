"""
Water Quality Input Validation and Sanitization Module.

Validates user input, CSV files, units, and ranges for the 5 key parameters:
1. Temperature (°C)
2. pH
3. Dissolved Oxygen (mg/L)
4. Ammonia (mg/L)
5. Turbidity (NTU or cm depth)
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import pandas as pd
from aquaculture.config import WATER_QUALITY_THRESHOLDS

# Permissible physical instrument ranges for validation sanity check
PHYSICAL_INSTRUMENT_LIMITS = {
    "temperature": (0.0, 50.0, "°C"),
    "ph": (0.0, 14.0, "pH"),
    "dissolved_oxygen": (0.0, 25.0, "mg/L"),
    "ammonia": (0.0, 10.0, "mg/L"),
    "turbidity": (0.0, 1000.0, "NTU / cm")
}

def validate_single_reading(
    temperature: Optional[float],
    ph: Optional[float],
    dissolved_oxygen: Optional[float],
    ammonia: Optional[float],
    turbidity: Optional[float],
    timestamp: Optional[str] = None,
    pond_id: str = "pond_1"
) -> Dict[str, Any]:
    """
    Validates a single set of water readings entered manually or received via API.
    Identifies out-of-range, missing, and physiologically critical values.
    """
    validated = {}
    errors = []
    warnings = []
    missing_params = []

    # Check timestamp
    if timestamp:
        try:
            # Parse ISO or standard formats
            dt = pd.to_datetime(timestamp)
            validated["timestamp"] = dt.isoformat()
        except Exception:
            errors.append(f"Invalid timestamp format: '{timestamp}'. Expected ISO (YYYY-MM-DD HH:MM:SS).")
            validated["timestamp"] = datetime.utcnow().isoformat()
    else:
        validated["timestamp"] = datetime.utcnow().isoformat()

    validated["pond_id"] = pond_id

    # Validate parameters
    params_dict = {
        "temperature": temperature,
        "ph": ph,
        "dissolved_oxygen": dissolved_oxygen,
        "ammonia": ammonia,
        "turbidity": turbidity
    }

    for param, val in params_dict.items():
        if val is None:
            missing_params.append(param)
            validated[param] = None
            continue

        try:
            fval = float(val)
        except (ValueError, TypeError):
            errors.append(f"Parameter '{param}' must be a numeric value, got '{val}'.")
            validated[param] = None
            continue

        min_lim, max_lim, unit = PHYSICAL_INSTRUMENT_LIMITS[param]
        if fval < min_lim or fval > max_lim:
            errors.append(
                f"Physically impossible reading for {param}: {fval} {unit}. Valid sensor range: [{min_lim}, {max_lim}]."
            )
            validated[param] = None
            continue

        validated[param] = round(fval, 3)

        # Check against agronomic aquaculture thresholds
        thr = WATER_QUALITY_THRESHOLDS[param]
        if param == "dissolved_oxygen":
            if fval < thr["lethal_low"]:
                warnings.append(f"CRITICAL: Dissolved Oxygen is {fval} mg/L (below lethal threshold of {thr['lethal_low']} mg/L).")
            elif fval < thr["critical_low"]:
                warnings.append(f"CRITICAL: Dissolved Oxygen is {fval} mg/L (below critical threshold of {thr['critical_low']} mg/L).")
            elif fval < thr["optimal_min"]:
                warnings.append(f"WARNING: Dissolved Oxygen is {fval} mg/L (below optimal threshold of {thr['optimal_min']} mg/L).")
        elif param == "ammonia":
            if fval >= thr["critical_high"]:
                warnings.append(f"CRITICAL: Ammonia is {fval} mg/L (exceeds critical toxic threshold of {thr['critical_high']} mg/L).")
            elif fval >= thr["warning_high"]:
                warnings.append(f"WARNING: Ammonia is {fval} mg/L (elevated, optimal is < {thr['optimal_max']} mg/L).")
        elif param == "ph":
            if fval < thr["critical_low"] or fval > thr["critical_high"]:
                warnings.append(f"WARNING: pH is {fval} (outside safe aquaculture range of {thr['critical_low']} - {thr['critical_high']}).")
        elif param == "temperature":
            if fval < thr["critical_low"] or fval > thr["critical_high"]:
                warnings.append(f"WARNING: Temperature is {fval}°C (outside optimal growth range of {thr['optimal_min']} - {thr['optimal_max']}°C).")

    is_valid = len(errors) == 0
    return {
        "is_valid": is_valid,
        "validated_readings": validated,
        "errors": errors,
        "warnings": warnings,
        "missing_parameters": missing_params,
        "has_missing": len(missing_params) > 0
    }

def validate_water_csv(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Validates and standardizes a historical water-quality DataFrame uploaded via CSV.
    Matches column synonyms (e.g. 'DO (mg/L)', 'Temp (in °C)', 'dissolved_oxygen').
    """
    report = {
        "total_rows": len(df),
        "valid_rows": 0,
        "dropped_rows": 0,
        "column_mapping": {},
        "missing_columns": [],
        "warnings": []
    }

    # Normalize column names
    col_map = {}
    timestamp_mapped = False
    for col in df.columns:
        norm = col.lower().strip()
        # Skip QC and flag columns from primary parameter mapping
        if "qc" in norm or "flag" in norm:
            continue
        
        if ("time" in norm or "date" in norm) and not timestamp_mapped:
            col_map[col] = "timestamp"
            timestamp_mapped = True
        elif "temp" in norm and "temperature" not in col_map.values():
            col_map[col] = "temperature"
        elif norm == "ph" and "ph" not in col_map.values():
            col_map[col] = "ph"
        elif ("do" in norm or "oxygen" in norm) and "dissolved_oxygen" not in col_map.values():
            col_map[col] = "dissolved_oxygen"
        elif ("ammonia" in norm or "tan" in norm) and "ammonia" not in col_map.values():
            col_map[col] = "ammonia"
        elif "turbid" in norm and "turbidity" not in col_map.values():
            col_map[col] = "turbidity"
        elif "pond" in norm and "pond_id" not in col_map.values():
            col_map[col] = "pond_id"

    report["column_mapping"] = col_map
    clean_df = df.rename(columns=col_map).copy()

    # Verify required timestamp
    if "timestamp" not in clean_df.columns:
        clean_df["timestamp"] = pd.date_range(end=datetime.utcnow(), periods=len(clean_df), freq="15min")
        report["warnings"].append("No timestamp column detected. Generated synthetic sequential timestamps for trend inspection.")
    else:
        clean_df["timestamp"] = pd.to_datetime(clean_df["timestamp"], errors="coerce")

    # Check for required parameters
    target_params = ["temperature", "ph", "dissolved_oxygen", "ammonia", "turbidity"]
    for p in target_params:
        if p not in clean_df.columns:
            clean_df[p] = None
            report["missing_columns"].append(p)
        else:
            clean_df[p] = pd.to_numeric(clean_df[p], errors="coerce")
            min_l, max_l, _ = PHYSICAL_INSTRUMENT_LIMITS[p]
            clean_df.loc[(clean_df[p] < min_l) | (clean_df[p] > max_l), p] = None

    if "pond_id" not in clean_df.columns:
        clean_df["pond_id"] = "Pond_1"

    report["valid_rows"] = len(clean_df.dropna(subset=["timestamp"]))
    return clean_df, report

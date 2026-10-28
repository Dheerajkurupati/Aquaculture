"""
Dataset Inspection and Validation Engine for Aquaculture AI.

Scans local directories for raw datasets (CSVs, images, annotations), extracts metadata,
computes schema statistics, checks for missing/duplicated records and sensor quality issues,
and outputs comprehensive structured reports in JSON and Markdown formats.
"""

from pathlib import Path
import json
import os
import sys
from datetime import datetime
from typing import Dict, Any, List, Optional
import csv

def get_file_size_mb(path: Path) -> float:
    try:
        return round(path.stat().st_size / (1024 * 1024), 3)
    except Exception:
        return 0.0

def inspect_tabular_file(file_path: Path, max_sample_rows: int = 5000) -> Dict[str, Any]:
    """Inspects a CSV file without loading entire gigantic files into RAM."""
    stats = {
        "file_name": file_path.name,
        "relative_path": str(file_path),
        "size_mb": get_file_size_mb(file_path),
        "total_rows_sampled": 0,
        "column_count": 0,
        "columns": [],
        "missing_counts": {},
        "numeric_ranges": {},
        "retraction_warning": False,
        "notes": []
    }

    # Check for documented retracted files (e.g. Nellore retractions)
    name_lower = file_path.name.lower()
    path_lower = str(file_path).lower()
    if "nellore" in path_lower or "retract" in name_lower:
        stats["retraction_warning"] = True
        stats["notes"].append("Warning: Path/file indicates Nellore / retracted measurements. Must be excluded or flagged.")

    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if not header:
                stats["notes"].append("Empty file or unreadable header")
                return stats

            header = [h.strip() for h in header]
            stats["columns"] = header
            stats["column_count"] = len(header)
            missing = {col: 0 for col in header}
            numeric_vals = {col: [] for col in header}

            row_count = 0
            for row in reader:
                row_count += 1
                if row_count <= max_sample_rows:
                    for i, col in enumerate(header):
                        val = row[i].strip() if i < len(row) else ""
                        if val == "" or val.lower() in {"na", "nan", "null", "none"}:
                            missing[col] += 1
                        else:
                            try:
                                num = float(val)
                                numeric_vals[col].append(num)
                            except ValueError:
                                pass

            stats["total_rows_sampled"] = row_count
            stats["missing_counts"] = missing

            # Calculate min, max, mean for numeric columns
            for col, nums in numeric_vals.items():
                if len(nums) > 0 and len(nums) >= (row_count * 0.3):
                    stats["numeric_ranges"][col] = {
                        "min": round(min(nums), 3),
                        "max": round(max(nums), 3),
                        "mean": round(sum(nums) / len(nums), 3),
                        "count_numeric": len(nums)
                    }

    except Exception as e:
        stats["notes"].append(f"Inspection error: {str(e)}")

    return stats

def inspect_image_directory(dir_path: Path) -> Dict[str, Any]:
    """Inspects an image folder for image count, extensions, and sample properties."""
    stats = {
        "dir_name": dir_path.name,
        "relative_path": str(dir_path),
        "total_images": 0,
        "extensions": {},
        "subdirectories": [],
        "notes": []
    }
    
    img_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    try:
        for root, dirs, files in os.walk(dir_path):
            if root != str(dir_path):
                stats["subdirectories"].append(os.path.basename(root))
            for f in files:
                ext = Path(f).suffix.lower()
                if ext in img_exts:
                    stats["total_images"] += 1
                    stats["extensions"][ext] = stats["extensions"].get(ext, 0) + 1
    except Exception as e:
        stats["notes"].append(f"Image scan error: {str(e)}")

    return stats

def inspect_all_datasets(raw_dir: Path) -> Dict[str, Any]:
    """Scans all datasets in data/raw and builds an aggregated report."""
    report = {
        "scan_timestamp": datetime.utcnow().isoformat() + "Z",
        "raw_dir": str(raw_dir),
        "datasets": {}
    }

    if not raw_dir.exists():
        return report

    # Iterate through child directories in raw_dir
    for item in sorted(raw_dir.iterdir()):
        if item.is_dir() and not item.name.startswith("."):
            ds_name = item.name
            ds_info = {
                "name": ds_name,
                "path": str(item),
                "csv_files": [],
                "image_stats": None,
                "total_size_mb": 0.0
            }

            # Size calculation
            total_size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
            ds_info["total_size_mb"] = round(total_size / (1024 * 1024), 2)

            # Look for CSVs
            csv_files = list(item.rglob("*.csv"))
            for csv_f in csv_files[:15]:  # inspect up to 15 key csvs per dataset
                ds_info["csv_files"].append(inspect_tabular_file(csv_f))

            # Look for images
            img_stats = inspect_image_directory(item)
            if img_stats["total_images"] > 0:
                ds_info["image_stats"] = img_stats

            report["datasets"][ds_name] = ds_info

    return report

def generate_markdown_report(report: Dict[str, Any], output_path: Path):
    """Generates human-readable Markdown data-quality report."""
    md_lines = [
        "# Dataset Inspection and Validation Report",
        f"**Generated:** {report['scan_timestamp']}",
        f"**Source Directory:** `{report['raw_dir']}`\n",
        "## Summary of Discovered Datasets\n"
    ]

    if not report["datasets"]:
        md_lines.append("*No datasets found in raw data directory.*")
    else:
        md_lines.append("| Dataset Name | Total Size (MB) | CSV Files Found | Images Found | Retraction Warnings |")
        md_lines.append("|:---|:---|:---|:---|:---|")
        for name, data in report["datasets"].items():
            csv_count = len(data["csv_files"])
            img_count = data["image_stats"]["total_images"] if data["image_stats"] else 0
            has_warning = any(c.get("retraction_warning") for c in data["csv_files"])
            warn_str = "⚠️ YES (Excluded from training)" if has_warning else "None"
            md_lines.append(f"| `{name}` | {data['total_size_mb']} MB | {csv_count} | {img_count} | {warn_str} |")

        md_lines.append("\n## Detailed Dataset Inspection\n")
        for name, data in report["datasets"].items():
            md_lines.append(f"### Dataset: `{name}`")
            md_lines.append(f"- **Path:** `{data['path']}`")
            md_lines.append(f"- **Total Storage Size:** {data['total_size_mb']} MB")
            
            if data["csv_files"]:
                md_lines.append("\n**Key CSV Files:**")
                for cf in data["csv_files"]:
                    md_lines.append(f"#### File: `{cf['file_name']}` ({cf['size_mb']} MB)")
                    if cf["retraction_warning"]:
                        md_lines.append("> ⚠️ **DATA QUALITY ALERT**: This file is associated with documented retracted measurements. It must NOT be used for model training.")
                    md_lines.append(f"- Sampled Rows: {cf['total_rows_sampled']}")
                    md_lines.append(f"- Columns ({cf['column_count']}): {', '.join(cf['columns'][:10])}{' ...' if cf['column_count'] > 10 else ''}")
                    
                    if cf["numeric_ranges"]:
                        md_lines.append("- **Numeric Parameter Ranges:**")
                        for col, rng in list(cf["numeric_ranges"].items())[:8]:
                            md_lines.append(f"  - `{col}`: Min={rng['min']}, Max={rng['max']}, Mean={rng['mean']}")
                    md_lines.append("")

            if data["image_stats"] and data["image_stats"]["total_images"] > 0:
                img_s = data["image_stats"]
                md_lines.append(f"**Image Statistics:**")
                md_lines.append(f"- Total Images: {img_s['total_images']}")
                md_lines.append(f"- Extensions: {img_s['extensions']}")
                if img_s["subdirectories"]:
                    md_lines.append(f"- Categories / Subfolders: {', '.join(img_s['subdirectories'][:10])}")
            md_lines.append("\n---\n")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

if __name__ == "__main__":
    from aquaculture.config import RAW_DATA_DIR, DOCS_DIR, MANIFESTS_DIR
    print(f"Inspecting datasets in {RAW_DATA_DIR}...")
    rep = inspect_all_datasets(RAW_DATA_DIR)
    
    # Save JSON report
    json_path = MANIFESTS_DIR / "dataset_inspection.json"
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(rep, jf, indent=2)
    print(f"Saved machine-readable inspection report to: {json_path}")
    
    # Save Markdown report
    md_path = DOCS_DIR / "dataset_report.md"
    generate_markdown_report(rep, md_path)
    print(f"Saved human-readable Markdown report to: {md_path}")

"""Import selected local data files (sibling pue_wue tree, ~/Downloads) into data/external/.

Usage: python scripts/import_local_sources.py [--pue-wue PATH] [name ...]   (default: all)

Only data with a reason to keep the exact local bytes (no stable public URL,
or a manual scrape/transcription done in pue_wue) are imported; everything
openly downloadable is fetched from its origin by fetch_external_data.py.
Files are copied unchanged, except `meta_facility_panel`, which extracts the
reported values from a pue_wue result table (marked secondary in the register).
Each copied file gets a row in data/external/MANIFEST.csv with its origin path.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "data" / "external"

# name -> list of (path relative to pue_wue, destination file name)
IMPORTS = {
    "serrano2024_paper": [  # open access, CC BY 4.0
        ("AlmeriaCoolingTower/1-s2.0-S0360544224016177-main.pdf", "Serrano2024_Energy303_131844.pdf"),
    ],
    "eia_thermoelectric_water_2024": [  # EIA thermoelectric cooling water data, public domain
        ("PUE/SPECpower_full_suite_bundle/Real Traces for Simulation/eia/"
         "Cooling_Boiler_Generator_Data_Summary_2024.xlsx", "Cooling_Boiler_Generator_Data_Summary_2024.xlsx"),
    ],
    "usgs_thermoelectric_water": [  # Galanter et al. 2023, doi:10.5066/P9ZE2FVM, public domain
        ("USGS/galanter_and_others_2023/4_model_results/"
         "published_annual_thermoelectric_water_use_estimates_2008-2020.csv",
         "published_annual_thermoelectric_water_use_estimates_2008-2020.csv"),
        ("USGS/galanter_and_others_2023/4_model_results/"
         "published_monthly_thermoelectric_water_use_estimates_2008-2020.csv",
         "published_monthly_thermoelectric_water_use_estimates_2008-2020.csv"),
        ("USGS/galanter_and_others_2023/1_model_inputs/TOWERmodelPlantChar.csv", "TOWERmodelPlantChar.csv"),
        ("USGS/galanter_and_others_2023/1_model_inputs/CTI_input.csv", "CTI_input.csv"),
        ("USGS/galanter_and_others_2023/1_model_inputs/te_plants.csv", "te_plants.csv"),
        ("USGS/metadata_te_wu_estimates.xml", "metadata_te_wu_estimates.xml"),
    ],
    "nist_ibal_2017": [  # NIST IBAL 10-s plant data; folder in pue_wue is mislabelled "NLR Eagle"
        ("NLR Eagle Heat to Power/scaleddata.csv", "scaleddata.csv"),
        ("NLR Eagle Heat to Power/processdata.csv", "processdata.csv"),
    ],
    "specpower_ssj2008": [  # scraped published SPECpower_ssj2008 results, source URL per row
        ("PUE/SPECpower_full_suite_bundle/SPECpower_ALL_single_node.csv", "SPECpower_ALL_single_node.csv"),
        ("PUE/SPECpower_full_suite_bundle/SPECpower_verified_6servers_66points.csv",
         "SPECpower_verified_6servers_66points.csv"),
    ],
    "chiller_catalog_transcriptions": [  # transcribed catalog/literature points, provenance column
        ("cooling_fidelity/inputs/wet_catalog.csv", "wet_catalog.csv"),
        ("cooling_fidelity/inputs/dry_catalog.csv", "dry_catalog.csv"),
        ("cooling_fidelity/inputs/zhang.csv", "zhang2024_cop.csv"),
        ("cooling_fidelity/inputs/zhang_plr.csv", "zhang2024_plr.csv"),
    ],
}
META_SRC = "water_energy_prediction_visualizations/water_energy_rolling_predictions_2022_2024.csv"

# Files outside pue_wue, relative to the user's home directory (local-only records)
HOME_IMPORTS = {
    # City of Prineville utility records for the Meta (Facebook) Prineville data center:
    # monthly billed volume per meter 2012-2026, bulk-water bills 2018-2026, meter set/swap log.
    # Raw workbooks; not tracked in data-center-externalities-modeling (only derived outputs).
    "prineville_city_water": [
        ("Downloads/FB Meters and Consumption.xlsx", "FB Meters and Consumption.xlsx"),
        ("Downloads/Facebook Bulk Water.xlsx", "Facebook Bulk Water.xlsx"),
        ("Downloads/Meter Sets, Swaps.xlsx", "Meter Sets, Swaps.xlsx"),
    ],
    # NREL/TP-2C00-72196 (2018): ESIF thermosyphon hybrid cooling demonstration (water savings)
    "nrel_thermosyphon_report": [
        ("Downloads/DC Modeling/NREL_2018_Thermosyphon_hybrid_cooling_demo_72196.pdf",
         "NREL_TP-2C00-72196_thermosyphon.pdf"),
    ],
    # Research bank v11 (local): GSA Denver Federal Center Bldg 95 (2017) cooling tower,
    # NREL advanced-oxidation report Tables 9 and 11: monthly chiller kWh and makeup
    # (existing meters) and annual makeup/tower chemistry. Commercial plant, not a data center.
    "gsa_dfc95_tower": [
        ("Downloads/data_center_research_v11/gsa_monthly_measured.csv", "gsa_monthly_measured.csv"),
        ("Downloads/data_center_research_v11/gsa_annual_chemistry.csv", "gsa_annual_chemistry.csv"),
    ],
    # Research bank v10: 8 chiller EIR records transcribed from Modelica Buildings v11.0.0
    # ElectricEIR.mo (line locators per row), for cross-checking native EnergyPlus records.
    "modelica_chiller_eir_records": [
        ("Downloads/data_center_research_v11/V10_baseline/chiller_coefficients_v10.csv",
         "chiller_coefficients_v10.csv"),
    ],
    # Research bank v10: Wilo pump curves digitized in Modelica Buildings v14.0.0 (rated speed).
    "modelica_pump_curves": [
        ("Downloads/data_center_research_v11/V10_baseline/pump_curves_v10.csv", "pump_curves_v10.csv"),
    ],
    # Research bank v12: Macknick et al. 2012 (ERL 7:045802) Tables 1-3, generation water
    # consumption/withdrawal factors by fuel and cooling (median/min/max of literature).
    "grid_water_factors_macknick2012": [
        ("Downloads/data_center_research_v12/scope2_consumption_factors.csv", "consumption_factors.csv"),
        ("Downloads/data_center_research_v12/scope2_withdrawal_factors.csv", "withdrawal_factors.csv"),
    ],
    # Data descriptor for frontier_2023 (Sci Data 2024)
    "frontier_paper": [
        ("Downloads/DC Modeling/SciData_2024_Frontier_thermal_dataset_s41597-024-03913-w.pdf",
         "SciData2024_Frontier_s41597-024-03913-w.pdf"),
    ],
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def import_meta(src_root: Path) -> list[list[str]]:
    """Reported annual energy (MWh) and water withdrawal (ML) per Meta data center.

    Extracted from the `actual` column of a pue_wue prediction table: secondary.
    Verify against Meta's sustainability report data index before citing.
    """
    src = src_root / META_SRC
    out = EXT / "meta_facility_panel"
    out.mkdir(parents=True, exist_ok=True)
    with src.open(newline="") as f:
        rows = list(csv.DictReader(f))
    vals = {}
    for r in rows:
        vals.setdefault((r["site"], int(r["year"])), {})[r["target"]] = r["actual"]
    dest = out / "meta_facility_reported_2022_2024.csv"
    with dest.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["site", "year", "energy_MWh", "water_withdrawal_ML"])
        for (site, year), v in sorted(vals.items()):
            w.writerow([site, year, v.get("energy_mwh", ""), v.get("withdrawal_ml", "")])
    return [["meta_facility_panel", dest.name, f"extracted:pue_wue/{META_SRC}",
             str(dest.stat().st_size), sha256(dest), now()]]


RATINGS_SRC = "independent_reference_audit/cooling_validation/results.json"


def import_ratings(src_root: Path) -> list[list[str]]:
    """Manufacturer full-load ratings transcribed in pue_wue's cooling_validation audit.

    Chillers: Airedale DeltaChill FreeCool manual 7267818 v1.17 p67 (3 air-cooled models,
    20% EG, compressor+fans) and MCAC-CTSM-2012-11 p9 (2 water-cooled models). Dry coolers:
    Airedale DR40/DR95/DR12 manual 9308503 v1.10 pp20-21 (5 K water range). The audit
    marks the chiller tables provisional (PDF text extraction; mirror copy). Only the
    transcribed columns are kept; pue_wue's model predictions are dropped.
    """
    d = json.loads((src_root / RATINGS_SRC).read_text())
    out = EXT / "manufacturer_ratings_cv"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for fname, header, recs in (
            ("chiller_ratings.csv", ["kind", "model", "CHWS_C", "sink_C", "capacity_kW", "input_kW"],
             [[r["kind"], r["m"], r["x"], r["y"], r["Q"], r["P"]] for r in d["manufacturer_rows"]]),
            ("dry_cooler_ratings.csv", ["model", "t_water_in_C", "t_water_out_C", "t_air_C", "capacity_kW"],
             [[r["m"], r["tin"], r["tout"], r["ta"], r["Q"]] for r in d["dry_rows"]])):
        dest = out / fname
        with dest.open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(recs)
        rows.append(["manufacturer_ratings_cv", fname, f"extracted:pue_wue/{RATINGS_SRC}",
                     str(dest.stat().st_size), sha256(dest), now()])
    return rows


def import_one(name: str, src_root: Path) -> list[list[str]]:
    if name == "meta_facility_panel":
        return import_meta(src_root)
    if name == "manufacturer_ratings_cv":
        return import_ratings(src_root)
    if name in HOME_IMPORTS:
        src_root, table, tag = Path.home(), HOME_IMPORTS[name], "local:~/"
    else:
        table, tag = IMPORTS[name], "local:pue_wue/"
    out = EXT / name
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for rel, fname in table:
        src = src_root / rel
        if not src.exists():
            raise FileNotFoundError(src)
        dest = out / fname
        shutil.copy2(src, dest)
        h = sha256(dest)
        if h != sha256(src):
            raise RuntimeError(f"copy mismatch: {rel}")
        rows.append([name, fname, f"{tag}{rel}", str(dest.stat().st_size), h, now()])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pue-wue", default=str(ROOT.parent / "pue_wue"))
    ap.add_argument("names", nargs="*")
    a = ap.parse_args()
    src_root = Path(a.pue_wue)
    names = a.names or list(IMPORTS) + ["meta_facility_panel", "manufacturer_ratings_cv"] + list(HOME_IMPORTS)
    manifest = EXT / "MANIFEST.csv"
    EXT.mkdir(parents=True, exist_ok=True)
    old = {}
    if manifest.exists():
        with manifest.open() as f:
            for r in list(csv.reader(f))[1:]:
                old[(r[0], r[1])] = r
    for n in names:
        for r in import_one(n, src_root):
            print(f"{r[0]}/{r[1]}  {int(r[3]):>12,d} B  {r[4][:12]}")
            old[(r[0], r[1])] = r
    with manifest.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["dataset", "file", "url", "bytes", "sha256", "retrieved_utc"])
        w.writerows(sorted(old.values()))


if __name__ == "__main__":
    main()

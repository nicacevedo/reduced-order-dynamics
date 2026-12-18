"""Download external evidence datasets into data/external/ (git-ignored).

Usage: python scripts/fetch_external_data.py [name ...]   (default: all)

Each file is stored as downloaded; nothing is edited. A manifest with URL,
size, SHA-256 and retrieval time is written to data/external/MANIFEST.csv so
analyses can cite exact bytes. Licensing and use limits are in data/README.md.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data" / "external"
UA = {"User-Agent": "reduced-order-dynamics-data-fetch"}

# name -> list of (url, local file name, unzip?)
SOURCES = {
    # CIEMAT-PSA wet cooling tower pilot, 165 steady points, CC BY 4.0
    "almeria_wct": [
        ("https://zenodo.org/api/records/10806201/files/wct_pilot_plant_dataset.zip/content",
         "wct_pilot_plant_dataset.zip", True),
    ],
    # NREL ESIF HPC data center air/liquid heat removal, 1 min, Sep 2016-Aug 2017
    # (third-party repository; pinned commit)
    "esif_heat": [
        ("https://codeload.github.com/M-D-Murphy/Data-Centre-Waste-Heat/zip/"
         "f2f733afb2e788a7a8ba1145f2f4d0762ecff133", "Data-Centre-Waste-Heat.zip", True),
    ],
    # OEDI 8616: ESIF data center PUE power metrics and outdoor weather station
    # (OEDI page links data.nrel.gov, which no longer resolves; data.nlr.gov serves the same paths)
    "esif_power_weather": [
        ("https://data.nlr.gov/system/files/300/1769711385-README.md", "README.md", False),
        ("https://data.nlr.gov/system/files/300/1757103411-esif.influx.buildingData.PUE.combined.parquet",
         "PUE.combined.parquet", False),
        ("https://data.nlr.gov/system/files/300/1757105566-esif.influx.buildingData.outside.combined_2.parquet",
         "outside.combined.parquet", False),
    ],
    # CIEMAT-PSA combined cooling pilot (dry cooler + wet tower + surface condenser),
    # measured files only (*_exp.csv); model outputs (*_mod_*) deliberately excluded.
    # GitHub juan11iguel/SOLhycool, Apache-2.0, pinned commit.
    "solhycool": [
        (f"https://raw.githubusercontent.com/juan11iguel/SOLhycool/"
         f"baaff50b8d6eb7c7c55474a03b6310a4af211e62/modeling/data/{f}", f, False)
        for f in ("README.md", "cc_out_exp.csv", "dc_exp1_exp.csv", "dc_exp3_exp.csv",
                  "sc_exp1_exp.csv", "sc_out_exp.csv", "wct_exp1_exp.csv", "wct_exp2_exp.csv",
                  "wct_exp3_exp.csv", "wct_out_exp.csv")
    ],
    # EnergyPlus reference chiller EIR curve sets (catalog-derived, not measurements)
    "energyplus_chillers": [
        ("https://raw.githubusercontent.com/NREL/EnergyPlus/v25.1.0/datasets/Chillers.idf",
         "Chillers.idf", False),
    ],
    # ORNL Frontier exascale HPC facility, 2023, 10-min: coolant sub-loop flows/temps,
    # waste heat, compute/accessory power, PUE. figshare 10.6084/m9.figshare.24391240.v4
    # (data descriptor: Sci Data 2024, s41597-024-03913-w). Licence not stated on figshare.
    "frontier_2023": [
        ("https://ndownloader.figshare.com/files/47812750", "Frontier HPC & Facility Data.xlsx", False),
    ],
    # OpenStudio-Standards ASHRAE 90.1 performance curves (code-minimum equipment)
    "ashrae901_curves": [
        ("https://raw.githubusercontent.com/NREL/openstudio-standards/"
         "83b1e64c6f130f02b48c8b3ad4eeb3eb4da41663/lib/openstudio-standards/standards/"
         "ashrae_90_1/data/ashrae_90_1.curves.json", "ashrae_90_1.curves.json", False),
    ],
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(name: str) -> list[list[str]]:
    out = ROOT / name
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for url, fname, unzip in SOURCES[name]:
        dest = out / fname
        if not dest.exists():
            print(f"downloading {name}/{fname} ...", flush=True)
            req = urllib.request.Request(url, headers=UA)
            tmp = dest.with_suffix(dest.suffix + ".part")
            with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.rename(dest)
        if unzip:
            with zipfile.ZipFile(dest) as z:
                for member in z.namelist():
                    target = (out / member).resolve()
                    if not target.is_relative_to(out.resolve()):
                        raise ValueError(f"unsafe path in archive: {member}")
                z.extractall(out)
        rows.append([name, fname, url, str(dest.stat().st_size), _sha256(dest),
                     dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")])
    return rows


def main(names: list[str]) -> None:
    names = names or list(SOURCES)
    manifest = ROOT / "MANIFEST.csv"
    old = {}
    if manifest.exists():
        with manifest.open() as f:
            for r in list(csv.reader(f))[1:]:
                old[(r[0], r[1])] = r
    for n in names:
        for r in fetch(n):
            prev = old.get((r[0], r[1]))
            if prev and prev[4] != r[4]:
                print(f"WARNING: {r[0]}/{r[1]} hash changed since last fetch")
            old[(r[0], r[1])] = r
    with manifest.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["dataset", "file", "url", "bytes", "sha256", "retrieved_utc"])
        w.writerows(sorted(old.values()))
    print(f"manifest: {manifest}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Recheck the software DOI and Dryad identifiers without extracting or running any upstream code."""

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import requests

RELEASE = "https://zenodo.org/api/records/10198469/files/DUNEXMainExp-1.0.zip/content"
MIRROR = "https://datadryad.org/api/v2/versions/226240/files?per_page=100"
EXPECTED = "2874135f6a3b17db9260b728e26bf0203481c5921d8393b573184823c3a132f7"
SCRIPTS = {
    "buildIndividualMissionNC.py": "a54ddf5f2abdcfdcefbcfe241cca9d54f23b1fb4fca2810c7ae9e36e26c95683",
    "build_final_nc.py": "4f6ece01f2ea16b85e882020c1f0a0cffaa99989d807fbc3eb7e3eb7cb3b2c4d",
}


def digest(x):
    return hashlib.sha256(x).hexdigest()


def content(path, url):
    if path:
        return path.read_bytes()
    r = requests.get(url, timeout=(15, 80))
    r.raise_for_status()
    return r.content


def code(blob):
    assert len(blob) == 31504038 and digest(blob) == EXPECTED
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name, h in SCRIPTS.items():
            text = z.read("DUNEXMainExp-1.0/tools/" + name)
            assert digest(text) == h
            print(name, h)
    print("Inspect lines 295–298 of the first program and lines 376–409 of the second.")


def mirror(blob):
    manifest = json.loads(
        (Path(__file__).resolve().parent / "viewer/files.json").read_bytes()
    )
    listing = json.loads(blob)["_embedded"]["stash:files"]
    d = {r["path"]: r for r in listing}
    for item in manifest:
        r = d[item["name"]]
        assert r["size"] == item["bytes"] and r["digestType"] == "sha-256"
        assert r["digest"] == item["sha256"]
    print("Dryad v2 matches by name, byte count and SHA-256", len(manifest))


def main():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--software", type=Path, help="Inspect a local copy of the deposited software"
    )
    p.add_argument(
        "--listing", type=Path, help="Inspect a local copy of the Dryad v2 listing"
    )
    p.add_argument(
        "--online", action="store_true", help="Download missing sources for the audit"
    )
    args = p.parse_args()
    if not args.online and not (args.software and args.listing):
        p.error("Supply both local sources or request an online check with --online")
    code(content(args.software, RELEASE))
    mirror(content(args.listing, MIRROR))


if __name__ == "__main__":
    main()

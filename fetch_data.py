#!/usr/bin/env python3
"""
fetch_data.py — provenance for all inputs (written 2026-12-01, PREEXISTING).
Downloads the raw public sources and verifies SHA-256 against the values recorded
when the corpora were built. Run from the project root:  python3 fetch_data.py

Sources (all public, accessed 2026-12-01):
  1. SL5 Oscal profile          https://standard.sl5.org/sl5-profile.json
  2. NIST SP 800-53 rev5 catalog (pinned commit in usnistgov/oscal-content)
  3. SR-13 (800-161r1 upd1) catalog https://standard.sl5.org/catalogs/NIST_SP-800-161r1-upd1_sr-13_catalog.json
  4. RAND RRA2849-1 PDF via Wayback Machine (rand.org direct download is CloudFront-403 for datacenter IPs)

Built corpora (data/controls.json, data/vectors.json) are produced by build_controls.py and
build_vectors.py (also PREEXISTING) from these raw files.
"""
import hashlib, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

SOURCES = {
    "sl5-profile.json": (
        "https://standard.sl5.org/sl5-profile.json",
        "a09766b4587e65dbc7059243275e0cda0246c7e98d806ec2a219d13e04280379"),
    "NIST_SP-800-53_rev5_catalog.json": (
        "https://raw.githubusercontent.com/usnistgov/oscal-content/"
        "78650f02ad9321bb7b817846f8fbd4f2bcd620de/"
        "nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json",
        "01f37cf90ea99d92242c936cbfbdebcc338eef1f71454e2acac36cc56e9bc062"),
    "sr13_catalog.json": (
        "https://standard.sl5.org/catalogs/NIST_SP-800-161r1-upd1_sr-13_catalog.json",
        "6b9cfee274f32349a2fdb3d201f2295a78a5c6cfc17950c6c1480e9f36c5056f"),
    "RAND_wb.pdf": (
        "http://web.archive.org/web/2024id_/"
        "https://www.rand.org/content/dam/rand/pubs/research_reports/"
        "RRA2800/RRA2849-1/RAND_RRA2849-1.pdf",
        "aa3c0edcc73f5d5a81032e67721d9da799548af0ac3996d8bffd6f6042f932ec"),
}

BUILT = {  # sha256 of the built corpora (verify if present in repo)
    "controls.json": "85e9d218ecbb4ad030a9803969d90b44dd87ac9211da140e43d5b74d0974d2fb",
    "vectors.json": "989148d3d76de5e2f9956f84ae9bcf60e8e644e255d31244eda0b0918a0dde67",
    "rand_fulltext.txt": "0d5a9d3f6ee45c5fcc8dc6db97766b96d2b894fe67bf280e7ec81c8e86dfb22b",
    "rand_appendixA_full.txt": "c9b168feb7e380bd7355b08bcf08f1806d813892e1e8f7b1a8f6d1b547e37553",
}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    only = sys.argv[1:] if len(sys.argv) > 1 else list(SOURCES)
    for name in only:
        url, want = SOURCES[name]
        path = os.path.join(DATA, name)
        if os.path.exists(path):
            got = sha256(path)
            print(f"[skip] {name} present, sha256 {'OK' if got == want else 'MISMATCH: ' + got}")
            continue
        print(f"[get ] {name} <- {url[:90]}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research; apart sprint data)"})
        with urllib.request.urlopen(req, timeout=600) as r:
            blob = r.read()
        with open(path, "wb") as f:
            f.write(blob)
        got = sha256(path)
        print(f"       {len(blob)} bytes, sha256 {'OK' if got == want else 'MISMATCH: ' + got}")
    # verify built corpora if present
    for name, want in BUILT.items():
        path = os.path.join(DATA, name)
        if os.path.exists(path):
            got = sha256(path)
            print(f"[chk ] {name} sha256 {'OK' if got == want else 'MISMATCH: ' + got}")


if __name__ == "__main__":
    main()

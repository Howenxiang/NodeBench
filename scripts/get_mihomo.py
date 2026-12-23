"""Fetch the Windows x64 Mihomo dependency for local builds."""

import hashlib
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.35/mihomo-windows-amd64-compatible-v1.19.35.zip"
DIGEST = "ef7dd4dfd66a3c0f89325b6a69a946ca0962f5419c2e35df70d64647cde5dc6a"


def install(data, target):
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected Mihomo archive checksum")
    with ZipFile(BytesIO(data)) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".exe")]
        payload = archive.read(name)
    with target.open("xb") as out:
        out.write(payload)


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "src/nodebench/mihomo.exe"
    if target.exists():
        raise SystemExit("mihomo.exe already exists. Existing file kept.")
    with urlopen(URL, timeout=120) as response:
        install(response.read(), target)
    print("Installed Mihomo v1.19.35")

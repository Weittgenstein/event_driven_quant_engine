"""Read back a QFE Infra candidate from TestPyPI and verify both distributions."""
import argparse
from hashlib import sha256
from http.client import HTTPException, HTTPSConnection
import json
from pathlib import Path
import re
from time import sleep


FILES_HOST = "test-files.pythonhosted.org"
ATTEMPTS = 12
NUMBER = r"(?:0|[1-9][0-9]*)"


class Pending(Exception):
    """An uploaded file or its index entry may still be propagating."""


def get(host, path, limit):
    # Use a direct HTTPS GET. Never send credentials or follow redirects.
    connection = HTTPSConnection(host, timeout=10)
    try:
        connection.request("GET", path, headers={"User-Agent": "qfe-infra-testpypi-verifier"})
        response = connection.getresponse()
        if response.status in (404, 429, 500, 502, 503, 504):
            raise Pending(f"{host} returned HTTP {response.status}")
        if response.status != 200:
            raise ValueError(f"{host} returned HTTP {response.status}")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"Oversized response from {host}")
        return data
    finally:
        connection.close()


def candidate(report):
    version = report.get("version") if isinstance(report, dict) else None
    if not isinstance(version, str) or not re.fullmatch(rf"{NUMBER}\.{NUMBER}\.{NUMBER}rc{NUMBER}", version):
        raise ValueError("Expected a canonical X.Y.ZrcN candidate")
    stem = f"qfe_infra-{version}"
    names = {stem + "-py3-none-any.whl": "bdist_wheel", stem + ".tar.gz": "sdist"}
    digests = report.get("sha256")
    if (not isinstance(digests, dict) or set(digests) - {"release-notes.md"} != names.keys()
            or not all(isinstance(digests[n], str) and re.fullmatch("[a-f0-9]{64}", digests[n]) for n in names)):
        raise ValueError("Expected SHA-256 hashes for the QFE Infra wheel and source archive")
    return version, names, digests


def file_paths(version, names, digests):
    metadata = json.loads(get("test.pypi.org", f"/pypi/qfe-infra/{version}/json", 2**20))
    info = metadata.get("info") if isinstance(metadata, dict) else None
    if (not isinstance(info, dict) or info.get("name") != "qfe-infra"
            or info.get("version") != version or info.get("yanked")):
        raise ValueError("Unexpected or withdrawn TestPyPI release")
    if not isinstance(metadata.get("urls"), list):
        raise ValueError("Missing TestPyPI file list")
    paths = {}
    for item in metadata["urls"]:
        name = item.get("filename") if isinstance(item, dict) else None
        if (not isinstance(name, str) or name not in names or name in paths
                or item.get("packagetype") != names[name] or item.get("yanked") is not False):
            raise ValueError("Unexpected, duplicate or withdrawn TestPyPI file")
        hashes = item.get("digests")
        if not isinstance(hashes, dict) or hashes.get("sha256") != digests[name]:
            raise ValueError(f"TestPyPI metadata hash mismatch for {name}")
        url = item.get("url")
        pattern = rf"https://{re.escape(FILES_HOST)}(/packages/(?:[A-Za-z0-9_-]+/)+{re.escape(name)})"
        if not isinstance(url, str) or not (match := re.fullmatch(pattern, url)):
            raise ValueError(f"Unexpected TestPyPI download URL for {name}")
        paths[name] = match[1]
    if paths.keys() != names.keys():
        raise Pending("Incomplete TestPyPI release")
    return paths


def verify(build, output):
    if output.exists():
        raise FileExistsError(f"Use a new output directory: {output}")
    raw = build.read_bytes()
    version, names, digests = candidate(json.loads(raw))
    for attempt in range(ATTEMPTS):
        try:
            paths = file_paths(version, names, digests)
            payload = {}
            for name, path in paths.items():
                data = get(FILES_HOST, path, 32 * 2**20)
                if sha256(data).hexdigest() != digests[name]:
                    raise ValueError(f"Downloaded hash mismatch for {name}")
                payload[name] = data
            break
        except (Pending, TimeoutError, ConnectionError, HTTPException) as error:
            if attempt + 1 == ATTEMPTS:
                raise ValueError(f"TestPyPI unavailable after {ATTEMPTS} attempts") from error
            sleep(5)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in payload.items():
        (output / name).write_bytes(data)
        print(f"{digests[name]}  {name}")
    (output / "build.json").write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="Trusted build.json produced by check_release.py")
    parser.add_argument("output", type=Path, help="New directory for verified downloads")
    args = parser.parse_args()
    try:
        verify(args.build, args.output)
    except (ValueError, OSError) as error:
        parser.error(str(error))

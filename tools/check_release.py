"""Build and check local QFE Infra distributions from a trusted Git HEAD."""
import argparse
from base64 import urlsafe_b64encode
import csv
from email.parser import BytesParser
from hashlib import sha256
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib
import zipfile


ROOT = Path(__file__).resolve().parents[1]
LICENSE_FILES = ("LICENSE", "NOTICE.md")
RELEASE_FILES = (*LICENSE_FILES, "CITATION.cff", "CONTRIBUTING.md", "SECURITY.md", "tools/check_dco.py")
SOURCE = re.compile(
    r"(?:AGENTS|README|NOTICE|CONTRIBUTING|SECURITY|CHANGELOG)\.md|LICENSE|CITATION\.cff"
    r"|MANIFEST\.in|pyproject\.toml|\.env\.example|\.gitignore"
    r"|docs/(?:[\w-]+/)*[\w-]+\.md|(?:examples|tests)/\w+\.py|tools/check_(?:release|dco)\.py"
    r"|examples/data/(?:DEMO\.csv|(?:futures|instruments)\.json)"
    r"|native/(?:CMakeLists\.txt|check_(?:ticks|replay)\.cpp|(?:ticks|replay)\.(?:cpp|h))"
    r"|src/(?:quant_engine|qfe_infra)/(?:\w+/)*\w+\.py|src/qfe_infra/DEMO\.csv"
    r"|src/quant_engine/(?:datasets/migrations/\w+\.sql|lab/skills/quant-lab/SKILL\.md"
    r"|economics/julia/(?:\w+\.jl|(?:Project|Manifest)\.toml))"
)


def source_files(data, prefix=""):
    """Read regular files only. Never extract unreviewed archive members."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if member.isdir():
                continue
            name = member.name.removeprefix(prefix)
            if (not member.isfile() or not member.name.startswith(prefix) or name in files
                    or any(part in ("", ".", "..") for part in name.split("/")) or "\\" in name):
                raise ValueError(f"Unexpected archive member: {member.name}")
            files[name] = archive.extractfile(member).read()
    return files


def compare(actual, expected, generated):
    paths = set(expected) | generated
    if paths != set(actual):
        raise ValueError(f"Unexpected or missing files: {sorted(paths ^ set(actual))}")
    for name, content in expected.items():
        if actual[name] != content:
            raise ValueError(f"Content changed: {name}")


def check_project(files):
    for name in RELEASE_FILES:
        if not files.get(name, b"").strip():
            raise ValueError(f"Missing or empty release file: {name}")
    project = tomllib.loads(files["pyproject.toml"].decode())["project"]
    if (project["name"] != "qfe-infra" or project.get("license") != "Apache-2.0"
            or sorted(project.get("license-files", [])) != sorted(LICENSE_FILES)):
        raise ValueError("Unexpected project identity or license")
    return project


def check_metadata(metadata, project):
    headers = BytesParser().parsebytes(metadata)
    for key, expected in (("Name", project["name"]), ("Version", project["version"]),
                          ("License-Expression", project["license"])):
        if headers.get_all(key) != [expected]:
            raise ValueError(f"Unexpected package metadata: {key}")
    if sorted(headers.get_all("License-File", [])) != sorted(LICENSE_FILES) or "License" in headers:
        raise ValueError("Unexpected license metadata")


def check_wheel(path, reference, dist, metadata):
    with zipfile.ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
        if len(files) != len(archive.namelist()):
            raise ValueError("Duplicate wheel member")
    info = dist + ".dist-info/"
    payload = {p[4:]: data for p, data in reference.items() if p.startswith("src/")}
    payload[info + "METADATA"] = metadata
    for name in LICENSE_FILES:
        payload[info + "licenses/" + name] = reference[name]
    record = info + "RECORD"
    compare(files, payload, {record, info + "WHEEL", info + "entry_points.txt", info + "top_level.txt"})
    if b"qfe = qfe_infra.__main__:main" not in files[info + "entry_points.txt"]:
        raise ValueError("Missing qfe command")
    expected = [(record, "", "")]
    for name, content in files.items():
        if name != record:
            digest = urlsafe_b64encode(sha256(content).digest()).decode().rstrip("=")
            expected.append((name, "sha256=" + digest, str(len(content))))
    rows = csv.reader(io.StringIO(files[record].decode()))
    if sorted(map(tuple, rows)) != sorted(expected):
        raise ValueError("Wheel RECORD does not match payload")
    return len(files)


def build(source, destination, kind, epoch):
    command = f"from setuptools.build_meta import build_{kind} as build; build({str(destination)!r})"
    subprocess.run([sys.executable, "-I", "-c", command], cwd=source, check=True,
                   env=dict(os.environ, SOURCE_DATE_EPOCH=epoch), stdout=subprocess.DEVNULL)
    path, = destination.glob("*.whl" if kind == "wheel" else "*.tar.gz")
    return path


def materialize(folder, files):
    for name, data in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def check_release(output):
    """Compare a direct wheel with one rebuilt from the verified source distribution."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    commit, epoch = git("show", "-s", "--format=%H %ct", "HEAD").decode().split()
    files = source_files(git("archive", "--format=tar", commit))
    for name in files:
        if not SOURCE.fullmatch(name):
            raise ValueError(f"Review unrecognized source path: {name}")
    project = check_project(files)
    dist = "qfe_infra-" + project["version"]
    with TemporaryDirectory() as work:
        root = Path(work)
        materialize(root / "checkout", files)
        sdist = build(root / "checkout", root / "dist", "sdist", epoch)
        source = source_files(sdist.read_bytes(), dist + "/")
        egg = "src/qfe_infra.egg-info/"
        generated = {egg + n for n in ("PKG-INFO", "SOURCES.txt", "dependency_links.txt",
                                        "entry_points.txt", "requires.txt", "top_level.txt")}
        compare(source, files, generated | {"PKG-INFO", "setup.cfg"})
        metadata = source["PKG-INFO"]
        check_metadata(metadata, project)
        check_metadata(source[egg + "PKG-INFO"], project)
        materialize(root / "unpacked", source)
        wheel = build(root / "unpacked", root / "dist", "wheel", epoch)
        count = check_wheel(wheel, files, dist, metadata)
        direct = build(root / "checkout", root / "direct", "wheel", epoch)
        if wheel.read_bytes() != direct.read_bytes():
            raise ValueError("Direct wheel differs from wheel built from sdist")
        report = dict(commit=commit, version=project["version"], license=project["license"],
                      setuptools=version("setuptools"), source_files=len(files),
                      sdist_files=len(source), wheel_files=count, sha256={})
        output.mkdir(parents=True, exist_ok=False)
        for path in (sdist, wheel):
            data = path.read_bytes()
            report["sha256"][path.name] = sha256(data).hexdigest()
            (output / path.name).write_bytes(data)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for verified local builds")
    print(json.dumps(check_release(parser.parse_args().output), indent=2))

"""Local release checks must reject changed payloads and unreviewed files."""
from hashlib import sha256
import io
from pathlib import Path
import tarfile
import zipfile

import pytest
import yaml

import qfe_infra
import quant_engine
from tools.check_release import (
    LICENSE_FILES, RELEASE_FILES, SOURCE, check_metadata, check_project, check_wheel, compare, source_files,
)


@pytest.fixture
def release_files():
    root = Path(__file__).resolve().parents[1]
    return {name: (root / name).read_bytes() for name in (*RELEASE_FILES, "pyproject.toml")}


def test_license_citation_and_replay_identity(release_files):
    assert all(SOURCE.fullmatch(name) for name in release_files)
    project = check_project(release_files)
    # Pin the unmodified Apache 2.0 text, allowing for checkout line endings.
    assert sha256(release_files["LICENSE"].replace(b"\r\n", b"\n")).hexdigest() == (
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")
    citation = yaml.safe_load(release_files["CITATION.cff"])
    assert citation["cff-version"] == "1.2.0" and citation["type"] == "software"
    assert citation["title"] == "QFE Infra" and citation["message"]
    assert citation["authors"] == project["authors"] == [{"name": "Weittgenstein"}]
    assert citation["repository-code"] == project["urls"]["Repository"]
    assert citation["license"] == project["license"] == "Apache-2.0"
    config = qfe_infra.BacktestConfig(Path(qfe_infra.__file__).parent, ("DEMO",))
    result = qfe_infra.Backtest(config).simulate_trading()
    assert result.metadata["engine_version"] == qfe_infra.__version__ == quant_engine.__version__
    assert qfe_infra.__version__ == project["version"] == citation["version"]


@pytest.mark.parametrize("name", RELEASE_FILES)
def test_source_must_keep_release_files(release_files, name):
    del release_files[name]
    with pytest.raises(ValueError, match="Missing or empty"):
        check_project(release_files)


def test_metadata_requires_exact_spdx_and_file_list(release_files):
    project = check_project(release_files)
    metadata = (f"Name: qfe-infra\nVersion: {project['version']}\nLicense-Expression: Apache-2.0\n"
                "License-File: NOTICE.md\nLicense-File: LICENSE\n").encode()
    check_metadata(metadata, project)
    for invalid in (metadata.replace(b"Apache-2.0", b"MIT"), metadata + b"License: other\n",
                    metadata + b"License-Expression: Apache-2.0\n", metadata + b"License-File: LICENSE\n",
                    metadata.replace(b"License-File: LICENSE\n", b"")):
        with pytest.raises(ValueError, match="metadata"):
            check_metadata(invalid, project)


@pytest.mark.parametrize("path", [
    ".env", ".venv/bin/python", "code_reference/event.py", "outputs/results.csv",
    "market_data/snapshot.json", "src/quant_engine/weights.gguf", "examples/data/AAPL.csv",
    "src/quant_engine/__pycache__/event.pyc", "src/quant_engine/economics/julia/local.toml",
])
def test_exclude_local_material(path):
    assert not SOURCE.fullmatch(path)


def test_compare_requires_exact_source_bytes_and_file_set():
    reference = {"tests/conftest.py": b"fixtures", "NOTICE.md": b"notice"}
    archive = {**reference, "PKG-INFO": b"generated"}
    compare(archive, reference, {"PKG-INFO"})
    for change in ({"NOTICE.md": b"modified"}, {"account.sqlite": b"extra"}):
        with pytest.raises(ValueError):
            compare({**archive, **change}, reference, {"PKG-INFO"})
    del archive["tests/conftest.py"]
    with pytest.raises(ValueError, match="conftest"):
        compare(archive, reference, {"PKG-INFO"})


@pytest.mark.parametrize("name,kind", [
    ("other/file", tarfile.REGTYPE), ("dist/../outside", tarfile.REGTYPE),
    ("dist/link", tarfile.SYMTYPE), ("dist/repeated", tarfile.REGTYPE),
])
def test_reject_ambiguous_or_indirect_source_members(name, kind):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        archive.addfile(tarfile.TarInfo("dist/repeated"))
        member = tarfile.TarInfo(name)
        member.type = kind
        archive.addfile(member)
    with pytest.raises(ValueError, match="archive member"):
        source_files(data.getvalue(), "dist/")


@pytest.mark.parametrize("missing", [None, *LICENSE_FILES])
def test_reject_incomplete_wheel_licenses_or_checksums(tmp_path, missing):
    wheel = tmp_path / "example.whl"
    reference = {"NOTICE.md": b"origin", "LICENSE": b"terms"}
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, data in reference.items():
            if missing != name:
                archive.writestr("example.dist-info/licenses/" + name, data)
        archive.writestr("example.dist-info/entry_points.txt", b"qfe = qfe_infra.__main__:main")
        for key in ("METADATA", "WHEEL", "top_level.txt", "RECORD"):
            archive.writestr("example.dist-info/" + key, b"")
    with pytest.raises(ValueError, match=missing or "RECORD"):
        check_wheel(wheel, reference, "example", b"")

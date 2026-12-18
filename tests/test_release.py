"""Local release checks must reject changed payloads and unreviewed files."""
import io
import tarfile
import zipfile

import pytest

from tools.check_release import SOURCE, check_wheel, compare, source_files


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


def test_reject_incomplete_wheel_checksums(tmp_path):
    wheel = tmp_path / "example.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("example.dist-info/licenses/NOTICE.md", b"origin")
        archive.writestr("example.dist-info/entry_points.txt", b"qfe = qfe_infra.__main__:main")
        for key in ("METADATA", "WHEEL", "top_level.txt", "RECORD"):
            archive.writestr("example.dist-info/" + key, b"")
    with pytest.raises(ValueError, match="RECORD"):
        check_wheel(wheel, {"NOTICE.md": b"origin"}, "example", b"")

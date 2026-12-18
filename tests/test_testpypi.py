"""Offline TestPyPI readback checks. No package index or credentials required."""
from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace

import pytest

from tools import check_testpypi as check


WHEEL = "qfe_infra-0.2.0rc1-py3-none-any.whl"
SOURCE = "qfe_infra-0.2.0rc1.tar.gz"
INDEX = ("test.pypi.org", "/pypi/qfe-infra/0.2.0rc1/json")
CDN = "test-files.pythonhosted.org"
PREFIX = "/packages/aa/bc/deadbeef/"


@pytest.fixture
def release(tmp_path, monkeypatch):
    files = {WHEEL: b"wheel", SOURCE: b"source"}
    digests = {name: sha256(data).hexdigest() for name, data in files.items()}
    digests["release-notes.md"] = "b" * 64
    report = dict(version="0.2.0rc1", sha256=digests)
    urls = [dict(filename=name, packagetype=kind, yanked=False, digests={"sha256": digests[name]},
                 url=f"https://{CDN}{PREFIX}{name}") for name, kind in ((WHEEL, "bdist_wheel"), (SOURCE, "sdist"))]
    metadata = dict(info=dict(name="qfe-infra", version=report["version"]), urls=urls)
    build = tmp_path / "build.json"
    build.write_text(json.dumps(report))
    calls, sleeps, responses = [], [], []

    class Connection:
        def __init__(self, host, timeout):
            assert host in (INDEX[0], CDN) and 0 < timeout <= 10
            self.host = host

        def request(self, method, path, headers):
            assert method == "GET" and set(headers) == {"User-Agent"}
            calls.append((self.host, path))

        def getresponse(self):
            if responses:
                status, body = responses.pop(0)
            elif self.host == INDEX[0]:
                status, body = 200, json.dumps(metadata).encode()
            else:
                status, body = 200, files[calls[-1][1].removeprefix(PREFIX)]
            return SimpleNamespace(status=status, read=BytesIO(body).read)

        def close(self):
            pass

    monkeypatch.setattr(check, "HTTPSConnection", Connection)
    monkeypatch.setattr(check, "sleep", sleeps.append)
    return SimpleNamespace(build=build, out=tmp_path / "verified", files=files, report=report,
                           metadata=metadata, urls=urls, calls=calls, sleeps=sleeps, responses=responses)


def test_verify_after_index_and_file_delays(release):
    partial = dict(release.metadata, urls=release.urls[:1])
    release.responses.extend([(404, b""), (200, json.dumps(partial).encode()),
                              (200, json.dumps(release.metadata).encode()), (503, b"")])
    check.verify(release.build, release.out)
    assert release.sleeps == [5, 5, 5]
    assert release.calls == [INDEX, INDEX, INDEX, (CDN, PREFIX + WHEEL), INDEX,
                             (CDN, PREFIX + WHEEL), (CDN, PREFIX + SOURCE)]
    assert {p.name: p.read_bytes() for p in release.out.iterdir()} == {
        **release.files, "build.json": release.build.read_bytes()}
    with pytest.raises(FileExistsError):
        check.verify(release.build, release.out)


def test_bounded_retry_for_partial_upload(release):
    release.urls.pop()
    with pytest.raises(ValueError, match="unavailable"):
        check.verify(release.build, release.out)
    assert len(release.sleeps) == check.ATTEMPTS - 1
    assert release.calls == [INDEX] * check.ATTEMPTS
    assert not release.out.exists()


@pytest.mark.parametrize("version", ["0.2.0", "0.2.0b2", "v0.2.0rc1", "0.02.0rc1", "0.2.0rc01", "../json"])
def test_only_candidate_builds_can_query_the_index(release, version):
    release.build.write_text(json.dumps(dict(release.report, version=version)))
    with pytest.raises(ValueError, match="candidate"):
        check.verify(release.build, release.out)
    assert not release.calls


def test_build_record_must_contain_the_exact_distribution_names(release):
    release.report["sha256"]["another.whl"] = "0" * 64
    release.build.write_text(json.dumps(release.report))
    with pytest.raises(ValueError, match="SHA-256"):
        check.verify(release.build, release.out)
    assert not release.calls


@pytest.mark.parametrize("change", [
    {"filename": "../other.tar.gz"}, {"packagetype": "bdist_wheel"}, {"yanked": True},
    {"digests": {"sha256": "0" * 64}}, {"url": f"https://files.pythonhosted.org{PREFIX}{SOURCE}"},
    {"url": f"https://{CDN}@other.invalid{PREFIX}{SOURCE}"}, {"url": f"http://{CDN}{PREFIX}{SOURCE}"},
    {"url": f"https://{CDN}{PREFIX}../{SOURCE}"}, {"url": f"https://{CDN}{PREFIX}{WHEEL}"},
    {"url": f"https://{CDN}{PREFIX}{SOURCE}?token=redacted"},
])
def test_entire_metadata_must_pass_before_download(release, change):
    release.urls[1].update(change)
    with pytest.raises(ValueError, match="TestPyPI"):
        check.verify(release.build, release.out)
    assert release.calls == [INDEX] and not release.out.exists()


@pytest.mark.parametrize("change", [{"name": "other"}, {"version": "0.2.0rc2"}, {"yanked": True}])
def test_wrong_release(release, change):
    release.metadata["info"].update(change)
    with pytest.raises(ValueError, match="release"):
        check.verify(release.build, release.out)
    assert release.calls == [INDEX]


def test_reject_duplicate_distribution(release):
    release.urls.append(release.urls[0])
    with pytest.raises(ValueError, match="duplicate"):
        check.verify(release.build, release.out)
    assert release.calls == [INDEX]


@pytest.mark.parametrize("name", [WHEEL, SOURCE])
def test_download_hash_must_match_before_writing_either_file(release, name):
    release.files[name] += b"tampered"
    with pytest.raises(ValueError, match="Downloaded hash"):
        check.verify(release.build, release.out)
    assert not release.out.exists() and not release.sleeps


@pytest.mark.parametrize("response", [(302, b""), (403, b""), (200, b" " * (2**20 + 1))])
def test_no_redirects_or_oversized_metadata(release, response):
    release.responses.append(response)
    with pytest.raises(ValueError, match="test.pypi.org"):
        check.verify(release.build, release.out)
    assert release.calls == [INDEX] and not release.out.exists()

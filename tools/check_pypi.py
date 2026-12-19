"""Check a final QFE Infra version before upload or verify both files on PyPI."""
import argparse
from http.client import HTTPException
import json
from pathlib import Path
import sys

if __package__:
    from . import check_testpypi as checks
else:
    # The isolated interpreter (-I) omits the scripts directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_testpypi as checks


def check_absent(build):
    version, _, _ = checks.candidate(json.loads(build.read_bytes()), index=checks.PYPI)
    try:
        checks.release_json(checks.PYPI, version)
    except checks.NotFound:
        # A 404 does not reserve the version or prove deleted filenames can be reused.
        print(f"PyPI returned HTTP 404 for qfe-infra {version}")
        return
    except (checks.Pending, HTTPException, OSError) as error:
        raise ValueError(f"Cannot determine PyPI release status for {version}") from error
    # Any 200 blocks upload, including partial, empty or yanked releases.
    raise ValueError(f"qfe-infra {version} already exists on PyPI")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check-absent", action="store_true", help="Require HTTP 404 before upload")
    parser.add_argument("build", type=Path, help="Trusted build.json produced by check_release.py")
    parser.add_argument("output", nargs="?", type=Path, help="New directory for verified downloads")
    args = parser.parse_args(argv)
    if args.check_absent and args.output is not None:
        parser.error("--check-absent does not accept an output directory")
    if not args.check_absent and args.output is None:
        parser.error("Download verification requires an output directory")
    try:
        if args.check_absent:
            check_absent(args.build)
        else:
            checks.verify(args.build, args.output, index=checks.PYPI)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

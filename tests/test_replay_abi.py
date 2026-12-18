"""Native boundary and buffer checks independent of account behavior."""
from dataclasses import replace
from hashlib import sha256
import shutil
import subprocess
import sys

import numpy as np
import pytest

from qfe_infra import BacktestConfig
from qfe_infra._replay_abi import Inputs, NativeReplay


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    if sys.platform != "linux" or not all(shutil.which(tool) for tool in ("cmake", "c++")):
        pytest.skip("Optional Linux CMake and C++20 toolchain required")
    build = tmp_path_factory.mktemp("replay")
    subprocess.run(["cmake", "-S", "native", "-B", build, "-DCMAKE_BUILD_TYPE=Release"], check=True)
    subprocess.run(["cmake", "--build", build, "--parallel", "2"], check=True)
    subprocess.run(["ctest", "--test-dir", build, "--output-on-failure"], check=True)
    return build / "libqfe_replay.so"


@pytest.fixture
def inputs(tmp_path):
    price = np.full((3, 2), 100.)
    ratio = np.ones(price.shape, dtype=np.int64)
    return Inputs(BacktestConfig(tmp_path, ("X", "Y")), np.arange(3, dtype=np.int64),
                  price, price.copy(), np.zeros_like(price), ratio, ratio.copy(),
                  np.zeros((2, 3, 2), dtype=np.int64))


def test_explicit_library_and_mismatch(library, inputs, tmp_path):
    replay = NativeReplay(library)
    assert replay.sha256 == sha256(library.read_bytes()).hexdigest()
    inputs.open.flags.writeable = False
    replay.validate(inputs)
    with pytest.raises(FileNotFoundError):
        NativeReplay(tmp_path / "absent.so")
    with pytest.raises(ValueError, match="Missing.*ABI"):
        NativeReplay(library.with_name("libquant_ticks.so"))
    wrong = tmp_path / "wrong.so"
    subprocess.run(["c++", "-shared", "-fPIC", "-x", "c++", "-", "-o", wrong], check=True,
                   input=b'extern "C" unsigned qfe_replay_abi() { return 42; }')
    with pytest.raises(ValueError, match="Unsupported.*ABI"):
        NativeReplay(wrong)


@pytest.mark.parametrize("field,bad", [
    ("times", np.arange(2)), ("close", np.zeros((3, 2), dtype=np.float32)),
    ("numerator", np.ones((3, 4), dtype=np.int64)[:, ::2]),
    ("dividend", np.ndarray((3, 2), dtype=np.float64, buffer=bytearray(49), offset=1)),
    ("quantities", np.zeros((1, 3, 0), dtype=np.int64)),
    ("quantities", np.zeros((2, 3), dtype=np.int64)),
])
def test_reject_before_call(inputs, field, bad):
    with pytest.raises(ValueError):
        replace(inputs, **{field: bad}).layout()


def test_invalid_values(library, inputs):
    replay = NativeReplay(library)
    for name, value in (("open", np.nan), ("close", np.inf), ("times", 0),
                        ("denominator", 0), ("quantities", -(2**63))):
        array = getattr(inputs, name).copy()
        array.flat[-1] = value
        with pytest.raises(ValueError):
            replay.validate(replace(inputs, **{name: array}))

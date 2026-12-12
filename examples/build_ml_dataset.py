"""Exercise multi-horizon samples and unlabeled prediction on synthetic prices."""

from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_factors import demo
from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec, build_dataset


def main():
    with TemporaryDirectory() as directory:
        panel = demo(Path(directory))
    days = panel.sessions
    engine = FactorEngine(panel)
    spec = FeatureSpec(("MOM_20", "VOL_20", "REV_5"), scale="rank")
    data = build_dataset(engine, spec, train_end=days[359], validation_end=days[479],
                         horizons=(1, 5, 20), embargo=2)
    print(data.counts.to_string())
    for part in ("train", "validation", "test"):
        x, y = data.samples(part)
        print(part, "X", x.shape, "y", y.shape)
    x, _ = data.samples("train", as_of=days[299])
    print("截至第 300 个收盘已成熟的训练样本", len(x))
    latest = spec.predict_input(engine, as_of=days[-1])
    print("最新收盘预测输入", latest.shape)
    print(latest.head().to_string())


if __name__ == "__main__":
    main()

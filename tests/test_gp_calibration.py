"""Gaussian-process calibration of the retained 590 nm held-out benchmark predictions (#1493).

The retained values fixture holds the calibration numbers first computed on 2026-09-25,
read-only, from the same retained predictions (sha256 4032b67b…). The code that computed
them was not kept, so the generator must reproduce every one of them. Review findings
#1495-#1497 added the strict-input, rendering-identity and portability checks.
"""

import hashlib
import importlib.metadata
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from scripts.plot_gp_calibration import (
    EXCLUDED,
    INPUTS,
    PREDICTIONS,
    ROOT,
    best_sd_scale,
    build_figure,
    calibration_summary,
    gaussian_nlpd,
    interval_coverage,
    load_predictions,
    pit_histogram,
    render,
    run,
)

RETAINED = Path(__file__).parent / "fixtures/gp_calibration_retained_20260925.json"
# Log-density values may differ by a few ULPs across platform math libraries (#1497).
LOG_DENSITY_KEYS = {"gp_nlpd", "naive_nlpd", "nlpd_at_best_scale"}
# Decoded RGBA pixels of the 200-dpi PNG, which is byte-identical to the retained image
# (sha256 e07dda01...) on macOS arm64 with the locked matplotlib (#1495). Agg rasterizes
# differently on Linux x86_64 with the same versions (#1498), so the pin is per platform;
# the structural test below guards the drawing on every platform.
PINNED_RENDER = {"platform": ("Darwin", "arm64"), "matplotlib": "3.10.8", "size": (1800, 800),
                 "rgba_sha256": "5573b8f87454ab1dc12ccf15a3f15d6906212da896eb4070c58b8d605bfe9a5b"}


def assert_matches_retained(summary):
    retained = json.loads(RETAINED.read_text())
    assert list(summary) == list(retained)
    for key, value in retained.items():
        if key in LOG_DENSITY_KEYS:
            assert summary[key] == pytest.approx(value, rel=1e-12, abs=0)
        else:
            assert summary[key] == value, key


def modified_inputs(tmp_path, edit):
    """Copy the tracked inputs, rewrite the predictions and re-pin them in sources.json."""
    source = tmp_path / "source"
    shutil.copytree(INPUTS, source)
    path = source / "inputs" / PREDICTIONS
    content = edit(path.read_text()).encode()
    path.write_bytes(content)
    contract = json.loads((source / "sources.json").read_text())
    contract["inputs"][PREDICTIONS].update(sha256=hashlib.sha256(content).hexdigest(),
                                           size_bytes=len(content))
    (source / "sources.json").write_text(json.dumps(contract))
    return source


def rgba_digest(png):
    from PIL import Image

    image = Image.open(io.BytesIO(png)).convert("RGBA")
    return image.size, hashlib.sha256(image.tobytes()).hexdigest()


def test_summary_reproduces_the_retained_values():
    assert_matches_retained(calibration_summary(load_predictions(INPUTS)))


def test_coverage_counts_observations_inside_the_central_interval():
    y = np.array([0.0, 0.5, 3.0])
    mu = np.zeros(3)
    sd = np.ones(3)
    # The central 68.27% interval is mu ± 1 sd: 0 and 0.5 are inside, 3 is not.
    assert interval_coverage(y, mu, sd, [math.erf(1 / math.sqrt(2))]) == [pytest.approx(2 / 3)]
    assert interval_coverage(y, y, sd, [0.05, 0.5, 0.99]) == [1.0, 1.0, 1.0]


def test_best_scale_recovers_the_residual_spread():
    mu = np.zeros(4)
    sd = np.ones(4)
    y = np.array([2.0, -2.0, 2.0, -2.0])
    # A Gaussian NLPD in a common scale s is minimized where s equals the RMS z-score.
    scale, value = best_sd_scale(y, mu, sd)
    assert scale == 2.0
    assert value == pytest.approx(gaussian_nlpd(y, mu, 2 * sd))


def test_pit_histogram_bins_every_observation():
    y = np.array([-5.0, -0.1, 0.0, 0.1, 5.0])
    counts = pit_histogram(y, np.zeros(5), np.ones(5))
    assert sum(counts) == 5
    assert counts[0] == 1 and counts[-1] == 1 and counts[5] == 2


def test_hash_mismatch_refuses_before_output(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(INPUTS, source)
    path = source / "inputs" / PREDICTIONS
    path.write_bytes(path.read_bytes() + b"\n")
    output = tmp_path / "result"
    with pytest.raises(ValueError, match="SHA256"):
        run(source, output)
    assert not output.exists()


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        # The unused pred_RandomForest column keeps every required column present.
        pytest.param(lambda text: text.replace("\tpred_RandomForest\t", "\tobserved\t", 1),
                     "unique nonempty headers", id="duplicate-header"),
        pytest.param(lambda text: text.replace("\tpred_RandomForest\t", "\t\t", 1),
                     "unique nonempty headers", id="empty-header"),
        pytest.param(lambda text: text.replace("\t0.840581\n", "\n", 1), "ragged", id="short-row"),
        pytest.param(lambda text: text.replace("MPOB_041\t", "MPOB_008\t", 1),
                     "identities must be unique", id="duplicate-condition"),
        pytest.param(lambda text: text.replace("\t0.283462\t", "\tnan\t", 1),
                     "Nonfinite column", id="nonfinite-value"),
    ],
)
def test_malformed_inputs_are_refused_even_when_rehashed(tmp_path, edit, message):
    source = modified_inputs(tmp_path, edit)
    with pytest.raises(ValueError, match=message):
        load_predictions(source)


def test_excluded_condition_must_be_the_largest_standardized_residual(tmp_path):
    def swap_labels(text):
        return text.replace("MPOB_009\t", "SWAP\t").replace("MPOB_008\t", "MPOB_009\t").replace(
            "SWAP\t", "MPOB_008\t")

    with pytest.raises(ValueError, match="largest standardized residual"):
        calibration_summary(load_predictions(modified_inputs(tmp_path, swap_labels)))


def test_existing_output_is_refused(tmp_path):
    output = tmp_path / "result"
    output.mkdir()
    with pytest.raises(FileExistsError):
        run(INPUTS, output)
    assert list(output.iterdir()) == []


def test_rendering_ignores_the_users_matplotlib_settings():
    import matplotlib

    summary = calibration_summary(load_predictions(INPUTS))
    reference = rgba_digest(render(summary, dpi=50)[0])
    with matplotlib.rc_context({"font.size": 20, "axes.facecolor": "black"}):
        assert rgba_digest(render(summary, dpi=50)[0]) == reference


def test_figure_draws_the_summary_series():
    summary = calibration_summary(load_predictions(INPUTS))
    curves, histogram = build_figure(summary).axes
    lines = {line.get_label(): line for line in curves.get_lines()}
    gp_label = f"Gaussian process (n = {summary['n']})"
    assert list(lines) == ["ideal", gp_label, f"GP excluding {EXCLUDED}", "naive fold mean/SD"]
    for label, key in [(gp_label, "gp_coverage"), (f"GP excluding {EXCLUDED}", f"gp_coverage_excl_{EXCLUDED}"),
                       ("naive fold mean/SD", "naive_coverage")]:
        assert np.asarray(lines[label].get_xdata()).tolist() == summary["levels"]
        assert np.asarray(lines[label].get_ydata()).tolist() == summary[key]
    assert [bar.get_height() for bar in histogram.patches] == summary["pit_hist_10bins"]
    assert [round(bar.get_x(), 12) for bar in histogram.patches] == [i / 10 for i in range(10)]
    assert np.asarray(histogram.get_lines()[0].get_ydata()).tolist() == [7.0, 7.0]
    assert curves.get_title(loc="left").startswith("A") and histogram.get_title(loc="left").startswith("B")


def test_pixel_pin_tracks_the_locked_matplotlib():
    # A matplotlib bump in uv.lock must re-pin the pixels rather than silently skip (#1498).
    locked = re.search(r'name = "matplotlib"\nversion = "([^"]+)"', (ROOT / "uv.lock").read_text())
    assert locked and locked.group(1) == PINNED_RENDER["matplotlib"]


@pytest.mark.skipif(
    (platform.system(), platform.machine(), importlib.metadata.version("matplotlib"))
    != (*PINNED_RENDER["platform"], PINNED_RENDER["matplotlib"]),
    reason="rendered pixels are pinned for macOS arm64 and the locked matplotlib only",
)
def test_default_render_matches_the_retained_image_pixels():
    png, _ = render(calibration_summary(load_predictions(INPUTS)), dpi=200)
    assert rgba_digest(png) == (PINNED_RENDER["size"], PINNED_RENDER["rgba_sha256"])


def test_run_publishes_figure_numbers_and_receipt(tmp_path):
    output = tmp_path / "result"
    receipt = run(INPUTS, output, dpi=50)
    names = {path.name for path in output.iterdir()}
    assert names == {"gp_calibration.json", "gp_calibration.png", "gp_calibration.pdf", "RUN_METADATA.json"}
    assert_matches_retained(json.loads((output / "gp_calibration.json").read_text()))
    assert (output / "gp_calibration.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (output / "gp_calibration.pdf").read_bytes().startswith(b"%PDF")
    recorded = json.loads((output / "RUN_METADATA.json").read_text())
    assert recorded == receipt
    assert recorded["input"]["sha256"] == (
        "4032b67b7910d90e5b9c2ee6594e6b6a5723bab3f2525f82235b5555b6e07711")
    assert recorded["model_fitting_performed"] is False
    assert {"numpy", "scipy", "matplotlib", "pillow"} <= set(recorded["environment"]["packages"])
    assert recorded["environment"]["freetype"]
    assert set(recorded["outputs"]) == names - {"RUN_METADATA.json"}


def test_sibling_import_uses_package_name_without_scripts_on_sys_path():
    # Check in a clean interpreter so the 40+ test modules that insert scripts/ onto
    # the shared pytest process's sys.path at collection time neither fail this check
    # nor mask a bare sibling import (#1530, #1542, #1546).
    probe = (
        "from pathlib import Path\n"
        "import sys\n"
        "root = Path(sys.argv[1]).resolve()\n"
        "scripts_dir = (root / 'scripts').resolve()\n"
        "assert str(scripts_dir) not in sys.path\n"
        "assert scripts_dir not in {Path(p).resolve() for p in sys.path}\n"
        "import scripts.plot_gp_calibration\n"
        "assert 'summarize_retained_prediction_errors' not in sys.modules\n"
        "assert 'scripts.summarize_retained_prediction_errors' in sys.modules\n"
        "assert str(scripts_dir) not in sys.path\n"
        "assert scripts_dir not in {Path(p).resolve() for p in sys.path}\n"
    )
    clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    imported = subprocess.run(
        [sys.executable, "-c", probe, str(ROOT)],
        cwd=ROOT,
        env={**clean_env, "PYTHONPATH": f"{ROOT / 'src'}{os.pathsep}{ROOT}"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert imported.returncode == 0, imported.stderr
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts/plot_gp_calibration.py"), "--help"],
        cwd=ROOT,
        env={**clean_env, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    assert "gp_calibration.json" in completed.stdout

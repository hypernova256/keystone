"""Experimental relay timestamp smoother (#369)."""

from keystone.aiport_flv import _experiment_for, _load_experiment, _VideoTsSmoother


def test_bursty_arrivals_become_even_and_monotonic():
    # 20 fps camera delivering frames in bursts: five at once, then a 250 ms gap.
    arrivals = []
    t = 0
    for _ in range(40):
        arrivals.extend([t] * 5)
        t += 250
    smooth = _VideoTsSmoother()
    out = [smooth(ts) for ts in arrivals]
    deltas = [b - a for a, b in zip(out[20:-1], out[21:], strict=True)]
    assert all(d > 0 for d in deltas)
    # Each step stays within the +/-25% correction bound and averages the true 50 ms.
    assert all(37 <= d <= 63 for d in deltas)
    assert abs(sum(deltas) / len(deltas) - 50) < 1


def test_follows_a_lower_real_frame_rate():
    smooth = _VideoTsSmoother()
    out = [smooth(i * 105) for i in range(200)]  # ~9.5 fps in full dark
    assert abs((out[-1] - out[-41]) / 40 - 105) < 5


def test_reanchors_after_an_outage():
    smooth = _VideoTsSmoother()
    for i in range(50):
        smooth(i * 50)
    assert smooth(60_000) == 60_000


def test_experiment_is_off_unless_set(monkeypatch, tmp_path):
    monkeypatch.delenv("KEYSTONE_RELAY_EXPERIMENT", raising=False)
    assert _load_experiment() == {}
    monkeypatch.setenv("KEYSTONE_RELAY_EXPERIMENT", '{"video_smooth": true}')
    assert _load_experiment() == {"video_smooth": True}
    path = tmp_path / "exp.json"
    path.write_text('{"video_wallclock": true}')
    monkeypatch.setenv("KEYSTONE_RELAY_EXPERIMENT", str(path))
    assert _load_experiment() == {"video_wallclock": True}
    monkeypatch.setenv("KEYSTONE_RELAY_EXPERIMENT", "{not json")
    assert _load_experiment() == {}


def test_experiment_can_be_excluded_per_camera(monkeypatch):
    monkeypatch.setenv(
        "KEYSTONE_RELAY_EXPERIMENT",
        '{"video_smooth": true, "exclude_devices": ["aa:bb:cc:dd:ee:ff"]}',
    )
    assert _experiment_for("AABBCCDDEEFF") == {}
    assert _experiment_for("112233445566")["video_smooth"] is True

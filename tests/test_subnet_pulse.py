import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from subnet_pulse import Miner, simulate, copy_similarity, SCENARIOS, render_table


def test_weights_sum_to_one():
    r = simulate([Miner(0, 1, 0, 1), Miner(1, 0.5, 0, 1)])
    assert abs(sum(x["weight"] for x in r["miners"]) - 1) < 1e-5


def test_dead_miner_gets_zero():
    r = simulate([Miner(0, 0, 0, 0), Miner(1, 1, 0, 1)])
    assert r["miners"][0]["emission_tao"] == 0
    assert r["health"]["dead_miners"] == 1


def test_copy_detection():
    assert copy_similarity([.6, .4], [.6, .4]) > 0.98
    r = simulate([Miner(0, 1, 0, 1)], validator_weights=[[1, 0], [1, 0]])
    assert r["anomaly_flags"]


def test_demo_scenario_numbers_unchanged():
    miners, vw = SCENARIOS["demo"]
    r = simulate(miners, 10, vw)
    assert [m["emission_tao"] for m in r["miners"]] == [5.72929, 3.81707, 0.45364, 0.0]
    assert r["anomaly_flags"][0]["validators"] == [0, 1]


def test_near_copy_warns_not_flags():
    miners, vw = SCENARIOS["copy-attack"]
    r = simulate(miners, 10, vw)
    assert any(f["validators"] == [0, 1] for f in r["anomaly_flags"])
    assert any(w.get("warning") == "near_copy_weights" for w in r["warnings"])


def test_concentration_warning_and_hhi():
    miners, vw = SCENARIOS["whale"]
    r = simulate(miners, 10, vw)
    assert r["health"]["top_weight"] > 0.5
    assert any(w.get("warning") == "emission_concentration_over_50pct"
               for w in r["warnings"])
    assert 0 < r["health"]["concentration_hhi"] <= 1


def test_latency_kills_score():
    # latency >= 2000ms => latency factor 0 even with perfect quality/uptime
    assert Miner(0, 1.0, 2000, 1.0).score() == 0
    miners, vw = SCENARIOS["dead-miners"]
    r = simulate(miners, 10, vw)
    assert r["health"]["dead_miners"] == 3


def test_all_scenarios_run_and_table_renders():
    for name, (miners, vw) in SCENARIOS.items():
        r = simulate(miners, 10, vw)
        assert abs(sum(m["emission_tao"] for m in r["miners"]) - 10) < 1e-4, name
        assert "SubnetPulse" in render_table(r, name)


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"PASS {name}")
    print(f"{len(tests)}/{len(tests)} tests passed")

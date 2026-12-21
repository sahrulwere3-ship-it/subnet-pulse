# SubnetPulse — Bittensor Dev Tools

Local incentive-mechanism simulator for subnet builders: miner scoring
(quality × latency × uptime), normalized validator weights, emission split,
weight-copying anomaly flags (cosine similarity > 0.98), near-copy warnings
(0.90–0.98), dead-miner detection, and emission-concentration health
(top weight + Herfindahl index).

Built during the 2026 Bittensor Global Hackathon window (new work, disclosed).
No wallet, no TAO, no network, no dependencies — Python 3 standard library only.

## Why

Subnet builders tune incentive mechanisms blind: weight-copying, dead miners
and emission concentration are only visible after emissions leak on testnet.
SubnetPulse stress-tests the mechanism locally in seconds, before deployment,
with a scoring model that is transparent on purpose so builders can argue
with it and swap in their own parameters.

## Run

```bash
python3 src/subnet_pulse.py --emission 10                 # demo scenario, JSON
python3 src/subnet_pulse.py --emission 10 --format table  # human-readable
python3 src/subnet_pulse.py --scenario copy-attack --emission 10 --format table
python3 src/subnet_pulse.py --scenario whale --emission 10 --format table
python3 src/subnet_pulse.py --scenario dead-miners --emission 10 --format table
python3 src/subnet_pulse.py --scenario balanced --emission 10 --format table
python3 src/subnet_pulse.py --miners miners.json --emission 5 --format table
```

Custom miners file (`miners.json`):

```json
[{"uid": 0, "quality": 0.9, "latency_ms": 100, "uptime": 0.99},
 {"uid": 1, "quality": 0.5, "latency_ms": 700, "uptime": 0.90}]
```

## Demo output (`--emission 10 --format table`)

```
SubnetPulse scenario=demo emission=10.0 TAO
 uid    score   weight   emission
   0    0.884    0.573      5.729
   1    0.589    0.382      3.817
   2    0.070    0.045      0.454
   3    0.000    0.000      0.000
health: active=3 dead=1 avg_score=0.386 top_weight=0.573 hhi=0.476
FLAG possible_weight_copying: validators [0, 1] similarity 1.0
WARN zero_score_miners: {'dead_miners': [3]}
WARN emission_concentration_over_50pct: {'top_weight': 0.572929}
```

## Model

- `score = quality × max(0, 1 − latency_ms/2000) × uptime`, each input clamped to [0, 1]
- `weight = score / Σ scores` (weights sum to 1; all-zero scores → all-zero weights)
- `emission_tao = weight × total emission`
- Validator copy check: pairwise cosine similarity of weight vectors;
  `> 0.98` → `possible_weight_copying` flag, `0.90–0.98` → near-copy warning
- Health: active/dead miners, average score, top weight, concentration HHI (Σ w²)

## Test

```bash
python3 tests/test_subnet_pulse.py   # 8/8, no pytest needed
python3 -m pytest tests/ -q          # also works if pytest is installed
```

## Honest limitations

- Simulated miners, not live metagraph data (yet — see roadmap).
- Scoring weights are illustrative defaults, not any live subnet's mechanism.
- Copy detection is pairwise cosine only; it flags similarity, it does not
  prove copying (honest validators can converge on similar weights).

## Roadmap to testnet

1. Replace demo miners with metagraph reads (bittensor SDK, read-only).
2. Export weights in `set_weights` format for validator dry-runs.
3. Historical anomaly charts + alerting for subnet owners/operators.
4. Pluggable scoring functions per subnet mechanism.

## Track

Track 2: Tools and Infrastructure — testing frameworks (simulate network
conditions locally to stress-test miners, validators, edge cases) and
monitoring/analytics (subnet health, emissions, consensus anomalies).

## License

MIT — see `LICENSE`.

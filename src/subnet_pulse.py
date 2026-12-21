"""SubnetPulse - local Bittensor subnet incentive simulator (Dev Tools track).

No network, no wallet, no TAO. Simulates miner scores, validator weights,
weight-copy detection and emission split so builders can stress-test an
incentive mechanism before deploying to testnet.

Score model (transparent on purpose, so builders can argue with it):
    score = quality * latency_factor * uptime
    latency_factor = max(0, 1 - latency_ms / 2000)
Weights are scores normalized to sum to 1; emission is split by weight.
Validator weight vectors are compared pairwise with cosine similarity:
> 0.98 flags possible weight-copying, 0.90-0.98 warns as near-copy.
"""
from dataclasses import dataclass
import math, json, argparse, sys

COPY_FLAG_THRESHOLD = 0.98
NEAR_COPY_THRESHOLD = 0.90
CONCENTRATION_WARN = 0.50  # single miner taking >50% of emission


@dataclass
class Miner:
    uid: int
    quality: float
    latency_ms: float
    uptime: float

    def score(self):
        latency_factor = max(0.0, 1.0 - self.latency_ms / 2000.0)
        return round(
            max(0.0, min(1.0, self.quality))
            * latency_factor
            * max(0.0, min(1.0, self.uptime)),
            6,
        )


def normalize(scores):
    t = sum(scores)
    return [round(s / t, 6) if t else 0.0 for s in scores]


def copy_similarity(a, b):
    """Cosine similarity between two validator weight vectors; >0.98 flags copying."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return round(dot / (na * nb), 6) if na and nb else 0.0


def simulate(miners, emission=1.0, validator_weights=None):
    scores = [m.score() for m in miners]
    weights = normalize(scores)
    rows = [
        {"uid": m.uid, "score": s, "weight": w, "emission_tao": round(w * emission, 6)}
        for m, s, w in zip(miners, scores, weights)
    ]
    flags, warnings = [], []
    if validator_weights:
        for i in range(len(validator_weights)):
            for j in range(i + 1, len(validator_weights)):
                sim = copy_similarity(validator_weights[i], validator_weights[j])
                if sim > COPY_FLAG_THRESHOLD:
                    flags.append(
                        {"validators": [i, j], "similarity": sim,
                         "flag": "possible_weight_copying"}
                    )
                elif sim > NEAR_COPY_THRESHOLD:
                    warnings.append(
                        {"validators": [i, j], "similarity": sim,
                         "warning": "near_copy_weights"}
                    )
    dead = [m.uid for m, s in zip(miners, scores) if s == 0]
    if dead:
        warnings.append({"dead_miners": dead, "warning": "zero_score_miners"})
    top_weight = max(weights) if weights else 0.0
    if top_weight > CONCENTRATION_WARN:
        warnings.append(
            {"top_weight": top_weight, "warning": "emission_concentration_over_50pct"}
        )
    hhi = round(sum(w * w for w in weights), 6)  # Herfindahl concentration index
    return {
        "miners": rows,
        "total_emission_tao": emission,
        "anomaly_flags": flags,
        "warnings": warnings,
        "health": {
            "active_miners": sum(1 for s in scores if s > 0),
            "dead_miners": len(dead),
            "avg_score": round(sum(scores) / len(scores), 6) if scores else 0,
            "top_weight": top_weight,
            "concentration_hhi": hhi,
        },
    }


# Built-in stress scenarios: (miners, validator weight vectors)
SCENARIOS = {
    "demo": (
        [Miner(0, 0.95, 120, 0.99), Miner(1, 0.80, 450, 0.95),
         Miner(2, 0.40, 1500, 0.70), Miner(3, 0.0, 100, 0.0)],
        [[0.6, 0.3, 0.1, 0], [0.6, 0.3, 0.1, 0], [0.1, 0.2, 0.7, 0]],
    ),
    "balanced": (
        [Miner(i, 0.85, 200 + 50 * i, 0.98) for i in range(5)],
        [[0.2] * 5, [0.25, 0.2, 0.2, 0.2, 0.15], [0.15, 0.2, 0.25, 0.2, 0.2]],
    ),
    "copy-attack": (
        [Miner(0, 0.90, 150, 0.99), Miner(1, 0.85, 200, 0.97),
         Miner(2, 0.60, 600, 0.90), Miner(3, 0.50, 800, 0.85)],
        # validator 1 copies validator 0 exactly; validator 2 near-copies
        [[0.7, 0.2, 0.1, 0], [0.7, 0.2, 0.1, 0], [0.55, 0.35, 0.1, 0],
         [0.1, 0.2, 0.3, 0.4]],
    ),
    "dead-miners": (
        [Miner(0, 0.95, 100, 0.99), Miner(1, 0.0, 100, 0.0),
         Miner(2, 0.70, 300, 0.0), Miner(3, 0.60, 2500, 0.95)],
        [[0.8, 0, 0.1, 0.1], [0.2, 0.2, 0.3, 0.3]],
    ),
    "whale": (
        [Miner(0, 1.0, 50, 1.0), Miner(1, 0.30, 900, 0.80),
         Miner(2, 0.25, 1100, 0.75), Miner(3, 0.20, 1300, 0.70)],
        [[0.9, 0.05, 0.03, 0.02], [0.4, 0.3, 0.2, 0.1]],
    ),
}


def load_miners(path):
    """Load miners from a JSON file: [{"uid":0,"quality":0.9,"latency_ms":120,"uptime":0.99}, ...]"""
    with open(path) as f:
        data = json.load(f)
    return [Miner(int(d["uid"]), float(d["quality"]), float(d["latency_ms"]),
                  float(d["uptime"])) for d in data]


def render_table(result, scenario):
    lines = [f"SubnetPulse scenario={scenario} emission={result['total_emission_tao']} TAO",
             f"{'uid':>4} {'score':>8} {'weight':>8} {'emission':>10}"]
    for r in result["miners"]:
        lines.append(f"{r['uid']:>4} {r['score']:>8.3f} {r['weight']:>8.3f} "
                     f"{r['emission_tao']:>10.3f}")
    h = result["health"]
    lines.append(f"health: active={h['active_miners']} dead={h['dead_miners']} "
                 f"avg_score={h['avg_score']:.3f} top_weight={h['top_weight']:.3f} "
                 f"hhi={h['concentration_hhi']:.3f}")
    for f in result["anomaly_flags"]:
        lines.append(f"FLAG {f['flag']}: validators {f['validators']} "
                     f"similarity {f['similarity']}")
    for w in result["warnings"]:
        lines.append(f"WARN {w['warning']}: { {k: v for k, v in w.items() if k != 'warning'} }")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="SubnetPulse incentive simulator")
    ap.add_argument("--emission", type=float, default=1.0,
                    help="total emission to split (TAO, simulated)")
    ap.add_argument("--scenario", choices=sorted(SCENARIOS), default="demo",
                    help="built-in stress scenario (default: demo)")
    ap.add_argument("--miners", metavar="FILE",
                    help="JSON file with custom miners (overrides scenario miners)")
    ap.add_argument("--format", choices=["json", "table"], default="json")
    a = ap.parse_args()
    miners, validator_weights = SCENARIOS[a.scenario]
    if a.miners:
        miners = load_miners(a.miners)
        validator_weights = None  # scenario vectors don't match custom miners
    result = simulate(miners, a.emission, validator_weights)
    if a.format == "table":
        print(render_table(result, a.scenario if not a.miners else "custom"))
    else:
        print(json.dumps(result, indent=2))

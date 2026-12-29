"""Recompute 100 paired tests. No network, third-party packages or credentials."""

from collections import defaultdict, Counter
import hashlib, json, math, random, statistics as stats
from pathlib import Path
from protocol import encoded, plan

here = Path(__file__).resolve().parent


def quantile(values, q):
    v = sorted(values)
    i = q * (len(v) - 1)
    lo, hi = int(i), math.ceil(i)
    return v[lo] + (i - lo) * (v[hi] - v[lo])


def sign(differences):
    pos = sum(d > 0 for d in differences)
    neg = sum(d < 0 for d in differences)
    n = pos + neg
    tail = sum(math.comb(n, i) for i in range(min(pos, neg) + 1))
    return dict(
        positive=pos,
        negative=neg,
        tied=len(differences) - n,
        two_sided=min(1.0, 2 * tail / 2**n),
    )


def stage(r, key):
    return sum(ms for s, ms in r["stages"] if s == key)


def report():
    assert (here / "plan.json").read_bytes() == encoded()
    assert (
        hashlib.sha256(encoded()).hexdigest()
        == "145bb2daa25b7391d918bd20d5f73572d624e6d29d24836c0088f2daab1320cd"
    )
    obs = list(map(json.loads, (here / "paired.jsonl").read_text().splitlines()))
    assert [r["id"] for r in obs] == list(range(100))
    groups = defaultdict(list)
    bytype = {}
    for t, r in zip(plan(), obs, strict=True):
        groups[t["group"], t["form"]].append(r)
        s = bytype.setdefault(t["group"], Counter())
        s.update(
            n=1,
            context_supplied=int(r["follow"]["context"]),
            resolved=int(r["follow"]["matched"]),
            matched_empty=int(r["empty"]["matched"]),
            clarified_empty=int(r["empty"]["mode"] == "clarify"),
            empty_calls=r["empty"]["calls"],
            cancelled=sum(int(r[k]["cancelled"]) for k in ("seed", "empty", "follow")),
        )
        assert r["empty"]["context"] is False
        for key in ["seed", "follow", "empty"]:
            rr = r[key]
            assert rr["terminal"] in {"confirm", "done", "error"}
            assert rr["ms"] > 0 and all(
                math.isfinite(x) and x >= 0 for s, x in rr["stages"]
            )
            assert rr["cancelled"] == (rr["terminal"] == "confirm")
    assert len(groups) == 20 and set(map(len, groups.values())) == {5}

    def means(g):
        def avg(f):
            return sum(f(r) for r in g) / len(g)

        return (
            avg(lambda r: r["follow"]["matched"] - r["empty"]["matched"]),
            avg(lambda r: (r["follow"]["ms"] + r["seed"]["ms"]) / 2),
            avg(lambda r: sum(stage(r[k], "bert") for k in ("seed", "follow")) / 2),
            avg(
                lambda r: (
                    sum(
                        stage(r[k], "llm") - stage(r[k], "mapper")
                        for k in ("seed", "follow")
                    )
                    / 2
                )
            ),
        )

    pool = [[means(groups[k, i]) for i in range(5)] for k in sorted(bytype)]
    rng = random.Random(6312)
    draws = [[], [], [], []]
    for _ in range(10000):
        blocks = [b for stratum in pool for b in rng.choices(stratum, k=5)]
        for col, store in zip(zip(*blocks), draws):
            store.append(sum(col) / 20)
    estimates = {}
    for j, key in enumerate(
        ["history_difference", "conversation_ms", "bert_ms", "llm_minus_mapper_ms"]
    ):
        x = [b[j] for s in pool for b in s]
        estimates[key] = dict(
            mean=sum(x) / 20, group_95=[quantile(draws[j], p) for p in (0.025, 0.975)]
        )
        if j in (0, 3):
            estimates[key]["sign"] = sign(x)
    condition = {}
    for k in ["seed", "follow", "empty", "conversation", "all"]:
        keys = {
            "conversation": ["seed", "follow"],
            "all": ["seed", "follow", "empty"],
        }.get(k, [k])
        turns = [r[key] for r in obs for key in keys]
        lat = [r["ms"] for r in turns]
        condition[k] = dict(
            n=len(lat),
            mean_ms=stats.mean(lat),
            median_ms=stats.median(lat),
            p95_ms=quantile(lat, 0.95),
            max_ms=max(lat),
            over_6s=sum(x > 6000 for x in lat),
            all_stages=sum(bool(r["all_stages"]) for r in turns),
            errors=sum(r["terminal"] == "error" for r in turns),
            cancelled=sum(r["cancelled"] for r in turns),
            ms_per_turn={
                s: stats.mean(stage(r, s) for r in turns)
                for s in ["bert", "mapper", "api", "llm"]
            },
        )
    return dict(by_type=bytype, paired=estimates, condition=condition)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))

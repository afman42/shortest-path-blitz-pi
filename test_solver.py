#!/usr/bin/env python3
"""Subprocess differential tests, exact kit diffs, and reproducible benchmarks."""

import argparse
import json
import random
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KIT = Path("/home/hatch/workspace/makefun/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6-kit")
COMMAND = [sys.executable, str(ROOT / "main.py")]


def encode(n, edges, queries):
    rows = [f"{n} {len(edges)} {len(queries)}"]
    rows.extend(f"{u} {v} {w}" for u, v, w in edges)
    rows.extend(f"{s} {t}" for s, t in queries)
    return ("\n".join(rows) + "\n").encode()


def expected_bytes(answers):
    return ("\n".join(map(str, answers)) + ("\n" if answers else "")).encode()


def reference(n, edges, queries):
    # Independently implemented Floyd-Warshall: no heaps or target stopping.
    distances = [[None] * n for _ in range(n)]
    for u in range(n):
        distances[u][u] = 0
    for u, v, w in edges:
        old = distances[u][v]
        if old is None or w < old:
            distances[u][v] = w
    for k in range(n):
        for u in range(n):
            left = distances[u][k]
            if left is None:
                continue
            for v in range(n):
                right = distances[k][v]
                if right is not None:
                    candidate = left + right
                    old = distances[u][v]
                    if old is None or candidate < old:
                        distances[u][v] = candidate
    return [distances[s][t] if distances[s][t] is not None else -1 for s, t in queries]


def run(data, expected, timeout=30):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    completed = subprocess.run(COMMAND, input=data, capture_output=True, timeout=timeout, check=True)
    wall = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    assert not completed.stderr, completed.stderr.decode()
    assert completed.stdout == expected, (
        f"output mismatch\ninput={data[:1000]!r}\n"
        f"actual={completed.stdout[:1000]!r}\nexpected={expected[:1000]!r}"
    )
    return {"wall_seconds": round(wall, 6), "cpu_seconds": round(cpu, 6)}


def correctness():
    cases = [
        (0, [], []), (1, [], []), (1, [], [(0, 0)] * 4),
        (4, [], [(s, t) for s in range(4) for t in range(4)]),
        (3, [(0, 1, 100), (0, 2, 1), (2, 1, 1)], [(0, 1), (0, 2), (1, 0)]),
        (4, [(0, 1, 0), (1, 0, 0), (1, 2, 0), (0, 2, 9), (2, 2, 0)],
         [(0, 2), (0, 2), (3, 0), (0, 3), (2, 0)]),
        # Early break leaves unsettled nodes; later sources must see fresh distances.
        (6, [(0, 1, 1), (0, 2, 2), (0, 3, 100), (4, 2, 8), (2, 3, 3)],
         [(0, 1), (4, 3), (0, 5), (4, 2), (5, 3)]),
        (2, [(0, 0, 10**30), (0, 1, 10**30), (0, 1, 10**30 - 7)], [(0, 1), (1, 0)]),
        # A common-settled-node-only implementation can return 12 instead of 10.
        (5, [(0, 1, 1), (1, 2, 8), (2, 4, 1), (0, 3, 6), (3, 4, 6)], [(0, 4)]),
        (3, [(0, 0, 0), (1, 1, 10**30)], [(0, 1), (1, 2), (2, 0), (1, 1)]),
    ]
    rng = random.Random(34718413)
    for _ in range(350):
        n = rng.randrange(1, 19)
        edges = [(rng.randrange(n), rng.randrange(n), rng.choice((0, 0, 1, 2, 9, 10**12, 10**18)))
                 for _ in range(rng.randrange(0, 6 * n + 1))]
        queries = [(s, t) for s in range(n) for t in range(n)]
        rng.shuffle(queries)
        if rng.randrange(3) == 0:
            queries = queries[:rng.randrange(len(queries) + 1)]
        if queries:
            queries.extend(rng.choices(queries, k=12))
        cases.append((n, edges, queries))
        # Exercise <=4 unique targets per source on the same multigraph,
        # with duplicates and interleaved source groups (bidirectional path).
        sparse_queries = []
        for source in range(n):
            for target in rng.sample(range(n), min(n, rng.randrange(1, 5))):
                sparse_queries.extend([(source, target)] * 2)
        rng.shuffle(sparse_queries)
        cases.append((n, edges, sparse_queries))
    for n, edges, queries in cases:
        expected = reference(n, edges, queries)
        assert independent_answers(n, edges, queries) == expected
        run(encode(n, edges, queries), expected_bytes(expected))
    print(f"PASS: {len(cases)} fixed/random cases against independent Floyd-Warshall", flush=True)

    n = 20_001
    queries = [(0, n - 1), (n - 1, 0), (3, 18_999), (17, 17), (0, 1)]
    run(encode(n, [(i, i + 1, 10**12) for i in range(n - 1)], queries),
        expected_bytes([(t - s) * 10**12 if t >= s else -1 for s, t in queries]))
    n = 5001
    edges = [(0, v, v) for v in range(1, n)]
    queries = [(0, v) for v in range(n)] + [(v, 0) for v in range(1, n)]
    run(encode(n, edges, queries), expected_bytes(list(range(n)) + [-1] * (n - 1)))
    n = 70
    edges = [(u, v, abs(v - u)) for u in range(n) for v in range(n)]
    queries = [(u, v) for u in range(n) for v in range(n)]
    run(encode(n, edges, queries), expected_bytes([abs(v - u) for u, v in queries]))
    print("PASS: large huge-weight line (>2^53), directed star, all-pairs dense graph", flush=True)
    return len(cases)


def examples(kit):
    reports = {}
    with tempfile.TemporaryDirectory(prefix="shortest-path-tests-") as temporary:
        base = Path(temporary)
        file_input, file_output = base / "input", base / "output"
        file_input.mkdir()
        for name in ("ex1-brief", "ex2-edges", "ex3-single", "p1-practice"):
            case = kit / "examples" / "input" / f"{name}.in"
            reference_path = kit / "examples" / "reference" / f"{name}.out"
            data, expected = case.read_bytes(), reference_path.read_bytes()
            timings = run(data, expected)
            actual_path = base / f"{name}.out"
            completed = subprocess.run(COMMAND, input=data, capture_output=True, check=True, timeout=30)
            actual_path.write_bytes(completed.stdout)
            subprocess.run(["diff", "-u", str(reference_path), str(actual_path)], check=True)
            (file_input / case.name).write_bytes(data)
            reports[name] = timings
            print(f"PASS: diff -u {name}: exact bytes; {timings}", flush=True)
        file_command = COMMAND + ["--input-dir", str(file_input), "--output-dir", str(file_output)]
        first = None
        for _ in range(2):
            result = subprocess.run(file_command, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
            assert result.stdout == result.stderr == b""
            outputs = {path.name: path.read_bytes() for path in file_output.glob("*.out")}
            assert len(outputs) == 4
            for name, actual in outputs.items():
                assert actual == (kit / "examples" / "reference" / name).read_bytes()
            if first is not None:
                assert first == outputs, "file mode is nondeterministic"
            first = outputs
            for path in file_output.glob("*.out"):
                path.unlink()
    print("PASS: file-mode subprocess with closed stdin, twice, byte-identical", flush=True)
    return reports


def benchmark_case(component_size, many_sources):
    n, q = 100_000, 10_000
    edges = []
    for u in range(n):
        base = u // component_size * component_size
        local = u % component_size
        for step in (1, 7, 31):
            edges.append((u, base + (local + step) % component_size, step))
    rng = random.Random(2297)
    sources = [0, n // 2, n - component_size]
    queries = []
    for i in range(q):
        source = i if many_sources else sources[i % len(sources)]
        target = source // component_size * component_size + rng.randrange(component_size)
        queries.append((source, target))
    # Edge cost equals the positive cyclic step. Every walk's cost is the
    # cyclic displacement plus a nonnegative multiple of component_size.
    # Step-1 edges attain the displacement, proving this oracle independently.
    expected = [(t - s) % component_size for s, t in queries]
    return encode(n, edges, queries), expected_bytes(expected)


def random_connected_case(n, m, q, source_count):
    rng = random.Random(34718413 + n)
    # A shuffled directed Hamiltonian cycle guarantees strong connectivity;
    # the remaining edges are uniformly random, with independent weights.
    order = list(range(n))
    rng.shuffle(order)
    edges = [(order[i], order[(i + 1) % n], rng.randrange(1, 1_000_001))
             for i in range(n)]
    edges.extend((rng.randrange(n), rng.randrange(n), rng.randrange(1_000_001))
                 for _ in range(m - n))
    sources = rng.sample(range(n), source_count)
    queries = [(sources[i % source_count], rng.randrange(n)) for i in range(q)]
    return edges, queries


def independent_answers(n, edges, queries):
    # Separate dictionary-based, alternating-frontier bidirectional reference.
    # Unlike main.py, upper bounds use any discovered meeting, not settled edges.
    from heapq import heappop, heappush
    adjacency = [[] for _ in range(n)]
    reverse = [[] for _ in range(n)]
    for u, v, weight in edges:
        adjacency[u].append((v, weight))
        reverse[v].append((u, weight))
    infinity = sum(w for _, _, w in edges) + 1
    sources = {source for source, _ in queries}
    if len(sources) <= 4:
        all_distances = {}
        for source in sources:
            distance = [infinity] * n
            distance[source] = 0
            heap = [(0, source)]
            while heap:
                cost, u = heappop(heap)
                if cost != distance[u]:
                    continue
                for v, weight in adjacency[u]:
                    candidate = cost + weight
                    if candidate < distance[v]:
                        distance[v] = candidate
                        heappush(heap, (candidate, v))
            all_distances[source] = distance
        return [all_distances[s][t] if all_distances[s][t] != infinity else -1
                for s, t in queries]
    answers = []
    for source, target in queries:
        if source == target:
            answers.append(0)
            continue
        heaps = [[(0, source)], [(0, target)]]
        distances = [{source: 0}, {target: 0}]
        best = infinity
        side = 0
        while heaps[0] and heaps[1]:
            if heaps[0][0][0] + heaps[1][0][0] >= best:
                break
            current, opposite = distances[side], distances[1 - side]
            heap = heaps[side]
            distance, u = heappop(heap)
            if distance == current[u]:
                for v, weight in (adjacency if side == 0 else reverse)[u]:
                    candidate = distance + weight
                    if candidate < current.get(v, infinity):
                        current[v] = candidate
                        heappush(heap, (candidate, v))
                        if v in opposite:
                            best = min(best, candidate + opposite[v])
            side = 1 - side
        answers.append(best if best != infinity else -1)
    return answers


def benchmarks():
    reports = {}
    for name, n, m, source_count in (
        ("random_connected_few_sources", 100_000, 300_000, 3),
        ("random_connected_many_sources", 50_000, 200_000, 5000),
    ):
        q = 10_000
        edges, queries = random_connected_case(n, m, q, source_count)
        print(f"Reference {name}: N={n} M={m} Q={q}, sources={source_count}", flush=True)
        expected = expected_bytes(independent_answers(n, edges, queries))
        data = encode(n, edges, queries)
        print(f"Timing {name}", flush=True)
        samples = [run(data, expected, timeout=180) for _ in range(2)]
        reports[name] = {"N": n, "M": m, "Q": q,
                         "distinct_sources": source_count,
                         "topology": "random strongly connected, weighted directed cycle plus random edges",
                         "samples": samples}
        print(f"PASS benchmark {name}: {samples}", flush=True)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=KIT)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    case_count = correctness()
    report = {"python": sys.version, "random_seed": 34718413,
              "fixed_and_random_cases": case_count, "structured_cases": 3,
              "bidirectional_target_limit": 4,
              "examples": examples(args.kit)}
    if args.benchmark:
        report["benchmarks"] = benchmarks()
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print("ALL TESTS PASSED", flush=True)


if __name__ == "__main__":
    main()

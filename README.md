# Shortest Path Blitz

Python 3.13, standard library only. `main.py` builds CSR adjacency once and
runs exact heap-based Dijkstra once per distinct nontrivial query source.
It preserves directed edges, parallel edges, zero weights and arbitrary-size
integer distances. Nonnegative self-loops are safely omitted.

## Run

```sh
python3.13 main.py < case.in > case.out
```

For make.fun's actual file-based grader, the presence of `/input` automatically
selects `/input/*.in` -> `/output/*.out`. Standard input may be closed. Explicit
file-mode directories are also supported:

```sh
python3.13 main.py --input-dir cases --output-dir answers
```

## Correctness and complexity

For each source, a byte array marks the distinct requested targets. Heap pops
with stale distances are discarded. With nonnegative weights, each remaining
pop settles that node's exact shortest distance, including zero-cost cycles.
The search stops only when all requested targets have been settled, or the
heap is empty. Emptying the heap proves every undiscovered target unreachable.
Duplicate queries share work; answers retain the original query order.

All arithmetic is integral. The sentinel is one greater than the sum of retained
edge weights: any reachable shortest path can be chosen simple, so its weight
is strictly smaller than the sentinel. No fixed bound or floating-point value
limits valid path sums.

The distance and target arrays are allocated once. After each source, only
discovered nodes are reset, including nodes still in the heap at early exit.
This avoids an O(N) initialization for each source in disconnected graphs.

Building CSR costs O(N + M). Search costs O((V_s + E_s) log(1 + E_s)) per
source's explored subgraph, plus query bookkeeping; memory is O(N + M + Q).
Many distinct sources on one large connected graph can still require substantial
work. This implementation does not promise sublinear per-source shortest paths.

## Verification

```sh
/home/hatch/.local/bin/python3.13 test_solver.py --benchmark --report verification.json
```

`test_solver.py` invokes the solver as a subprocess and checks 358 fixed/random
small cases against independent Floyd-Warshall, plus a 20,001-node chain with
answers above 2^53, a directed star and a complete graph with all-pairs queries.
It covers empty input graphs/queries, self-loops, parallel edges, duplicate
queries, zero cycles, unreachable targets, huge weights and early-stop resets.
Four public kit examples pass literal `diff -u` comparisons. File mode is run
twice with closed stdin and checked for identical output bytes.

The committed `verification.json` contains the actual Python version and two
startup-inclusive subprocess timing samples per benchmark, including child
user+system CPU time. Every benchmark answer is checked against an independent
closed-form oracle. Input generation and comparison time are excluded.

All benchmarks have N=100,000, M=300,000, Q=10,000. Edges advance by 1, 7 or 31
cyclic positions and cost exactly their step. Thus the shortest distance is
the nonnegative cyclic displacement, independently of Dijkstra.

| Graph | Distinct sources | CPU seconds, two runs |
| --- | ---: | --- |
| One 100,000-node component | 3 | 0.430852, 0.453467 |
| 100 components of 1,000 nodes | 3 | 0.289944, 0.268433 |
| Same 100 components | 10,000 | 4.356325, 4.264374 |

These are local measurements, not official grading results. The many-source
benchmark deliberately records component size; it does not measure 10,000
full traversals of a connected 100,000-node graph.

License: MIT, see `LICENSE`.

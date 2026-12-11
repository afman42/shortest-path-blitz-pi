# Shortest Path Blitz

`main.py` is an exact Python 3.13 solver using only the standard library.

## Run

```sh
python3.13 main.py < case.in > case.out
python3.13 main.py --input-dir cases --output-dir answers
```

The presence of `/input` automatically selects make.fun's file-based grader
interface: `/input/*.in` -> `/output/*.out`. Standard input may be closed.

## Hybrid search

The solver builds forward CSR once, groups nontrivial queries by source, and
counts distinct targets (duplicate pairs share results). Groups with more than
**4 distinct targets** use a single forward Dijkstra, stopping when every target
is settled or the heap empties. Groups with at most 4 use per-pair bidirectional
Dijkstra, searching forward from the source and backward from the target on a
reverse CSR built once. Reverse storage is omitted when no group needs it.

Both searches preserve direction, parallel edges and zero weights. Nonnegative
self-loops cannot improve any path and are omitted. Self-queries return 0;
unreachable targets return -1. N=0 or Q=0 produces no output, and M=0 avoids
search entirely. Python integers preserve arbitrarily large exact path sums.

### Why bidirectional termination is exact

Each direction uses ordinary Dijkstra with stale-heap-entry rejection, so a
settled distance is exact. `best` is an upper bound from actual directed walks:
it is updated at nodes settled in both directions **and across edges connecting
the two settled regions**. Checking only common settled nodes is insufficient.

If the sum of the two frontier minimum keys reaches `best`, no shorter path
can remain. A path not already represented by a settled crossing must have an
unsettled forward prefix and backward suffix, whose distances are bounded below
by those keys. A path already crossing the settled regions has been considered
when its second endpoint settled. Thus the bound proves the returned minimum.
Stale roots only lower the frontier bounds, delaying rather than invalidating
termination. If either heap empties, any existing source-target path has already
been found across the settled regions; otherwise the target is unreachable.

`infinity = sum(retained edge weights) + 1` is exact: every finite optimum has
a simple representative using a subset of the retained edges. The solver resets
all discovered nodes, including tentative entries left at early exit, before
reusing its arrays. It never clears N entries per query.

### Cost

CSR construction costs O(N + M), with memory O(N + M + Q). Each Dijkstra search
costs O((V_explored + E_explored) log(1 + E_explored)). Bidirectional searches
usually explore far less of random connected graphs, but do not improve the
worst-case bound. The threshold remains 4; benchmarks below validate this choice
for the requested workloads without claiming it is universally optimal.

## Verification

```sh
/home/hatch/.local/bin/python3.13 test_solver.py --benchmark --report verification.json
```

The test script checks 710 fixed/random cases against independent
Floyd-Warshall, including sparse-target and many-target query groups on the same
random multigraphs. Cases include zero cycles, unreachable targets, duplicate
queries, parallel edges, huge weights, resets after early termination, and a
regression where checking only common settled nodes would return 12 instead of
10. Three structured cases cover a 20,001-node chain with answers above 2^53,
a directed star and a complete graph with all-pairs queries.

All four public kit examples are compared by literal `diff -u`. File mode runs
twice with closed stdin and must produce identical bytes.

The benchmark graphs are strongly connected: a shuffled directed Hamiltonian
cycle plus uniformly random directed edges, with independent integer weights.
They exercise 100,000 nodes / 300,000 edges / 10,000 queries / 3 sources and
50,000 nodes / 200,000 edges / 10,000 queries / 5,000 sources. Every output is
checked against a separate tuple-adjacency reference: full forward Dijkstra for
few sources, and alternating-frontier dictionary-based bidirectional search
using discovered meetings for many sources. The reference itself is checked
against Floyd-Warshall in the small-case suite.

`verification.json` records actual Python version, topology, threshold and two
startup-inclusive subprocess CPU/wall timing samples per large case. Input and
reference generation are excluded from solver timing. These are local results,
not official grading scores; earlier disconnected-component timings did not
cover the connected many-source performance failure.

License: MIT, see `LICENSE`.

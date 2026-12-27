# Plantri 5.8 Python implementation plan

## Goal and boundary

Implement the graph families and switches documented in the local `plantri58/plantri-guide.txt`, excluding `fullgen`. Runtime graph generation must be pure Python and return KnotPy `PlanarDiagram` objects. Keep all implementation under `sandbox/Plantri`; do not change `knotpy/knotpy` without a separate discussion. The local C program is a development oracle, never a runtime dependency.

The current `generate_triangulations()` is the first working slice: simple triangulations and cubic duals, with connectivity and degree filters. Its counts match the published simple-triangulation counts through 12 vertices. The dart map and primal-order `generate_planar_graphs()` / `count_planar_graphs()` APIs are now in place. Preserve `generate_triangulations()` as a compatibility wrapper while building out the broader API.

Current progress: the simple-triangulation search runs on the dart map; `-o`, `-A`, documented exact-connectivity cases, and Eulerian output are available. Stage 2's 2-connected edge-flip recursion with minimum degree 3 is also implemented and matches Plantri counts through 10 vertices. Eulerian output still filters the complete simple-triangulation search and needs a dedicated generation path for large orders. Next are degree-2 2-connected triangulations and loop expansions for connectivity 1.

## Architecture to build first

1. **Define the public API and option matrix.** Expose `generate_planar_graphs(vertices, *, family=..., connectivity=..., dual=..., ...)` with explicit keyword arguments, backed by an internal validated `PlantriOptions` data class. Options should cover primal order, degree and face bounds, orientation-preserving-only output, and family-specific restrictions. Use Plantri's convention that order refers to the primal graph even with dual output; keep the existing wrapper's documented output-order convention. Reject unsupported option combinations explicitly. Add `count_planar_graphs()` with the same arguments, without materializing diagrams, and a thin optional command-line interface later.
2. **Replace neighbor-only rotations with a compact dart map.** Store vertex incidence cycles and an involution pairing the two darts of each edge. This represents simple edges, parallel edges, and loops without ambiguity. Give the map local, reversible expansion operations; face traversal; degree and connectivity queries; a distinguished face or root where required; and conversion to/from KnotPy `PlanarDiagram`. Use KnotPy's `dual_planar_diagram`, node/endpoint APIs, and existing notation at the input/output boundary. Keep the inner search on the compact map to avoid constructing a `PlanarDiagram` for every rejected candidate.
3. **Centralize isomorphism rejection.** Implement rooted canonical encodings, automorphism orbits, and canonical construction paths on dart maps. Make mirror identification versus orientation-preserving isomorphism an option. Include marked outer faces in the code for disk families. Keep canonical-parent checks local so generation remains streaming; use bounded caches only where profiling shows a benefit.
4. **Build a reference harness.** Parse Plantri planar code and edge code in `sandbox/Plantri` for tests. Compare canonicalized outputs against Plantri 5.8 when an explicitly supplied executable is available; otherwise run published count and structural tests. The production package must never call the executable.

A practical layout is `map.py` (dart map and edits), `canonical.py`, `families/` (one module per search family), `api.py`, `io.py`, and `cli.py`, with family-specific tests beside them. Keep `main.py` as the compatibility wrapper while migrating.

## Generation milestones

| Stage | Implement | Acceptance gate |
| --- | --- | --- |
| 1. Simple triangulations | Port the current E3/E4/E5 search to the dart map. Add `-o`, exact connectivity where Plantri supports it, `-A` Apollonian networks, and mode-aware `-m`, `-c`, `-d`. Implement the Eulerian (`-b`) triangulation family with its own generation/pruning path. | Compare counts, rotation systems, automorphism-sensitive mirror cases, duals, and filters with the C oracle and the paper's tables. Preserve current wrapper results. |
| 2. Non-simple triangulations | Port the edge-flip recursion for 2-connected triangulations, then ordinary and special loop expansions for 1-connected cases. Include minimum degree 1/2/3, `-t`, exact connectivity where supported, and cubic duals with loops or parallel edges. | Check every face is triangular, every dual vertex is cubic, and small counts for each `-c`/`-m`/`-t` combination. Compare canonical output sets with C. |
| 3. Disk triangulations | Implement `-P` via a distinguished face and the source's reduction/augmentation rules. Add disk-size ranges, `-w`, chord and connectivity conditions, and marked-face duals. | Verify outer-face length, inner triangles, marked-face isomorphism, and C counts for ranges and boundary cases. |
| 4. Quadrangulations | Implement simple `-q` and general `-Q` families, then their disk variants with `-P`. Add their mode-specific degree/connectivity rules and disk modifiers `-w`, `-K`, `-C`. | Check four-sided inner faces, allowed loops/parallel edges, dual degree four, and C output sets. Treat `-c4` according to each quadrangulation mode's documented meaning. |
| 5. Polytope and bipartite families | Implement `-p` and `-bp` searches, including connectivity 1–4, minimum degree, edge-count bounds `-e`, maximum face size `-f`, and exact-connectivity cases. | Verify simplicity, bipartiteness where selected, Euler's formula, edge and face bounds, and C counts/output sets at several orders. |
| 6. Plantri interface parity | Add supported output encoders: planar code, ASCII, edge code, double code, graph6, and sparse6; headers (`-h`), duals (`-d`), orientation (`-o`), count-only (`-u`), group filters/statistics (`-G`, `-V`, `-v`), and res/mod splitting with `-X`. Provide Python filter hooks corresponding to useful C plugin filtering behavior. | Byte-for-byte format round trips where specified; splitting parts are disjoint and their union equals the unsplit output; CLI and Python API counts agree. Document any C compile-time plugin behavior that has no direct Python equivalent. |

Stages 1–5 can share the same canonical and dart-map infrastructure, but each family needs its own proven expansion/reduction rules. A final-stage filter alone must not replace a family search when it would require generating an impractically larger superclass.

## Validation and performance rules for every stage

- Use independent structural invariants: twin consistency, cyclic orders, Euler characteristic, connectedness, degree sequence, face sizes, and the relevant special conditions.
- Compare small complete output **sets** with Plantri 5.8 after canonicalizing rotations, not just totals; compare larger published totals from the paper and `more-counts.txt`.
- Test both primal and dual outputs, orientation modes, minimum and exact bounds, smallest legal orders, and invalid option combinations.
- Keep ordinary `python -m pytest sandbox/Plantri` independent of a C compiler or executable. Place optional differential/performance checks behind explicit opt-in markers or scripts.
- Track graphs per second and peak memory by family and order. Profile before optimizing, and keep the pure-Python implementation honest about its speed relative to C Plantri.
- Do not add code to `knotpy/knotpy` unless a concrete missing native operation is identified and approved separately.

## Recommended immediate work

Start with the dart-map representation and its KnotPy adapter, then migrate the already-correct simple triangulation generator and rerun its existing count tests. This is the dependency for parallel edges, loops, marked faces, and all later families. Once that foundation passes, implement the remainder of Stage 1 before moving to non-simple triangulations.

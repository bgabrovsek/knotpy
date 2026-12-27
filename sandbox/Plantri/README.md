# Plantri triangulations in pure Python

See [PLAN.md](PLAN.md) for the staged path to full Plantri 5.8 support.

This project generates **simple plane triangulations** and their **3-connected cubic plane duals**. It implements the E3, E4, and E5 expansions and canonical construction path from Brinkmann and McKay's [Fast generation of planar graphs](https://users.cecs.anu.edu.au/~bdm/papers/plantri-full.pdf), using the Plantri 5.8 C source in the adjacent `plantri58` folder as a reference.

```python
from sandbox.Plantri import count_planar_graphs, generate_planar_graphs, generate_triangulations

# General API: size refers to the primal triangulation, as in Plantri
graphs = generate_planar_graphs(8)
dual_graphs = generate_planar_graphs(8, dual=True)  # 12 cubic vertices
assert count_planar_graphs(8) == 14
stacked = generate_planar_graphs(8, family="apollonian")
eulerian = generate_planar_graphs(8, family="eulerian_triangulation")
two_connected = generate_planar_graphs(8, connectivity=2)

# Eight-vertex triangulations, as KnotPy PlanarDiagram objects
triangulations = generate_triangulations(8)
first = next(triangulations)

# Cubic duals with twelve vertices (dual of eight-vertex triangulations)
cubic_graphs = generate_triangulations(12, dual=True)

# Keep mirror images distinct when they are not orientation-preserving isomorphic
oriented_classes = generate_triangulations(8, orientation_preserving=True)

# Triangulations with vertex connectivity at least four
four_connected = generate_triangulations(10, connectivity=4)
exactly_three_connected = generate_planar_graphs(10, min_degree=4, connectivity=3, exact_connectivity=True)
```

For `generate_triangulations()`, `vertices` is the number of vertices in the returned graph. In dual mode it must be even. `connectivity` may be 2, 3, 4, or 5; connectivity 2 currently requires `min_degree=3`. `min_degree` and `max_degree` constrain the triangulation, including in dual mode. Each result is a native KnotPy `PlanarDiagram`, with vertices numbered from zero. The generator is lazy and identifies mirror images by default; `orientation_preserving=True` implements Plantri's `-o` distinction.

The newer `generate_planar_graphs(vertices, ...)` and `count_planar_graphs(vertices, ...)` APIs use Plantri's **primal** vertex count even when `dual=True`. They currently support simple 3-connected triangulations, 2-connected triangulations with minimum degree 3, Apollonian networks, and Eulerian simple triangulations. Eulerian graphs are filtered from the full simple-triangulation search and will need a dedicated search for larger orders. The older `generate_triangulations()` retains its original output-vertex-count convention for compatibility.

`exact_connectivity=True` supports the documented simple-triangulation combinations `-m4c3x`, `-m5c3x`, and `-m5c4x`, plus Eulerian `-bc3x`.

The search keeps one branch at a time, a set of candidate children for each parent, and bounded caches for faces and canonical codes. Its internal `DartMap` distinguishes loops and parallel edges and converts to/from KnotPy. It does not use C, a Plantri binary, or the older KnotPy graph generator. It is substantially slower than the optimized C program for large orders. Triangulations with degree-2 vertices or loops, quadrangulations, polytopes, and other command-line options are outside this project's current scope.

Run the focused tests from the repository root with `python -m pytest sandbox/Plantri`.

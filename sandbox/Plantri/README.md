# Plantri triangulations in pure Python

This project generates **simple plane triangulations** and their **3-connected cubic plane duals**. It implements the E3, E4, and E5 expansions and canonical construction path from Brinkmann and McKay's [Fast generation of planar graphs](https://users.cecs.anu.edu.au/~bdm/papers/plantri-full.pdf), using the Plantri 5.8 C source in the adjacent `plantri58` folder as a reference.

```python
from sandbox.Plantri import generate_triangulations

# Eight-vertex triangulations, as KnotPy PlanarDiagram objects
triangulations = generate_triangulations(8)
first = next(triangulations)

# Cubic duals with twelve vertices (dual of eight-vertex triangulations)
cubic_graphs = generate_triangulations(12, dual=True)

# Triangulations with vertex connectivity at least four
four_connected = generate_triangulations(10, connectivity=4)
```

`vertices` is the number of vertices in the returned graph. In dual mode it must be even. `connectivity` may be 3, 4, or 5. `min_degree` and `max_degree` constrain the triangulation, including in dual mode. Each result is a native KnotPy `PlanarDiagram`, with vertices numbered from zero. The generator is lazy and identifies mirror images.

The search keeps one branch at a time, a set of candidate children for each parent, and bounded caches for faces and canonical codes. It does not use C, a Plantri binary, or the older KnotPy graph generator. It is substantially slower than the optimized C program for large orders. Plantri's non-simple triangulations, quadrangulations, polytopes, orientation-preserving-only enumeration, and other command-line options are outside this project's current scope.

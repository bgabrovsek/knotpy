# KnotPy

KnotPy is a Python package for creating, manipulating, visualizing, and studying knots, links, knotoids, planar graphs, and spatial graphs.

- **Website (including documentation):** https://bgabrovsek.github.io/knotpy/
- **Author:** Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>
- **Publisher:** self-published by Boštjan Gabrovšek

## Install

KnotPy requires Python 3.10 or newer. To install the latest version, clone the repository and install it with pip:

```bash
git clone https://github.com/bgabrovsek/knotpy.git
cd knotpy
pip install .
```

For more information, see [INSTALL.md](https://github.com/bgabrovsek/knotpy/blob/main/INSTALL.md).

## Example

```python
import knotpy as kp

k = kp.knot("4_1")
kp.jones(k)       # t**2 - t + 1 - 1/t + t**(-2)
kp.draw(k, show=True)

k = kp.from_pd_notation("X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]")
kp.identify(k)    # '3_1'
```

## License

Released under the 3-Clause BSD license (see [LICENCE.txt](https://github.com/bgabrovsek/knotpy/blob/main/LICENCE.txt)).

### Project funding

This project is funded by the Slovenian Research and Innovation Agency grant J1-4031.

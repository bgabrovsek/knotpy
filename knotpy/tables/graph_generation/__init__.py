"""Generation of plane graphs, a Python version of the program plantri.

The subpackage is based on plantri 5.8 by Gunnar Brinkmann and Brendan McKay, see
https://users.cecs.anu.edu.au/~bdm/plantri/ and G. Brinkmann, B. D. McKay, Fast generation of planar graphs, MATCH
Commun. Math. Comput. Chem. 58 (2007), 323-357. Plantri is copyright of its authors and licensed under the Apache License,
Version 2.0, see the file LICENSE-plantri.txt. The code was rewritten in Python and changed.

The functions :func:`generate_planar_graphs` and :func:`count_planar_graphs` can be used directly from ``knotpy``. The
others, for the file formats of plantri and for symmetries, are used from this subpackage.

Example:
    >>> import knotpy as kp
    >>> kp.count_planar_graphs(8)
    14
    >>> k4 = next(kp.generate_planar_graphs(4))
    >>> kp.graph_generation.to_graph6(k4)
    'C~'
    >>> kp.graph_generation.automorphism_group(k4).order
    24
"""

__all__ = ["generate_planar_graphs", "count_planar_graphs"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from .generate import count_planar_graphs, generate_planar_graphs
from .double_code import from_double_code_line
from .formats import (
    from_ascii_code, from_edge_code, from_planar_code, iter_edge_code, iter_planar_code,
    to_ascii_code, to_double_code, to_edge_code, to_graph6, to_planar_code, to_sparse6,
)
from .statistics import OutputStatistics, format_statistics
from .symmetry import AutomorphismGroup, automorphism_group
from .writer import write_planar_graphs

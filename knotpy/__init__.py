"""KnotPy, a Python package for knots, links, knotoids, spatial graphs, and planar graphs.

The functions of all subpackages can be used directly from ``knotpy``.

Example:
    >>> import knotpy as kp
    >>> kp.jones(kp.knot("3_1"))
    -t**4 + t**3 + t

Documentation: https://bgabrovsek.github.io/knotpy/
"""

__version__ = "1.1.0"

from importlib import import_module

from knotpy import utils
from knotpy.utils import *

from knotpy import notation
from knotpy.notation import *

from knotpy import classes
from knotpy.classes import *

from knotpy import tables
from knotpy.tables import *

from knotpy import algorithms
from knotpy.algorithms import *

from knotpy import invariants
from knotpy.invariants import *

from knotpy import drawing
from knotpy.drawing import *

from knotpy.reidemeister import *

from knotpy._settings import settings

# the import with * above replaces the package by its module with the same name
reidemeister = import_module("knotpy.reidemeister")

del import_module

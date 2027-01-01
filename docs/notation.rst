Notation
========

KnotPy reads and writes the following notations of diagrams. In all of them, the nodes of a diagram are crossings or
vertices, and the arcs at a node are listed in counterclockwise order.

==================  ================================  ==============================================================
Notation            Functions                         What is stored
==================  ================================  ==============================================================
Native              ``from_knotpy_notation``,         everything, including the orientation, colors, and names
                    ``to_knotpy_notation``
PD [2]_             ``from_pd_notation``,             crossings and vertices
                    ``to_pd_notation``
EM [1]_             ``from_em_notation``,             crossings and vertices, but not vertices of degree 4
                    ``to_em_notation``
DT                  ``from_dt_notation``,             prime knots and links, up to mirror image
                    ``to_dt_notation``
Conway              ``from_conway_notation``          algebraic knots and links, can only be read
Braid               ``Braid``, ``to_braid``           knots and links, but not their diagrams
plantri [3]_        ``from_plantri_notation``,        planar graphs
                    ``to_plantri_notation``
==================  ================================  ==============================================================

The PD and EM notations also have condensed forms, e.g. ``to_condensed_pd_notation``.

Endpoints
---------

An **endpoint** is a pair *(x, i)*, where *x* is a node and *i* is a position 0, 1, 2, ... at the node. The positions are
enumerated in counterclockwise order. At a crossing, positions 0 and 2 belong to the under-arc, and positions 1 and 3 to
the over-arc. An **arc** is a pair of endpoints, e.g. ``a0`` and ``b3``.

EM notation
-----------

The Ewing-Millett (EM) notation lists for each node the adjacent endpoints, i.e. the other endpoints of the arcs at
positions 0, 1, 2, .... The data structure of KnotPy is similar.

>>> import knotpy as kp
>>> k = kp.knot("3_1")
>>> kp.to_em_notation(k)["a"]
[('b', 3), ('c', 0), ('c', 3), ('b', 0)]
>>> kp.to_condensed_em_notation(k)
'b3c0c3b0,a3c2c1a0,a1b2b1a2'

Node *a* is connected to the endpoints *(b, 3), (c, 0), (c, 3), (b, 0)*, so the arcs at *a* are

   {(a, 0), (b, 3)}, {(a, 1), (c, 0)}, {(a, 2), (c, 3)}, {(a, 3), (b, 0)}.

PD notation
-----------

In the planar diagram (PD) notation, the arcs are enumerated, and each node is given by its arcs. A crossing starts with
the incoming under-arc. Crossings are denoted by ``X`` and vertices by ``V``. The formats of KnotTheory, KnotInfo, and
Topoly can be read.

>>> kp.to_pd_notation(k)
'X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]'
>>> kp.identify(kp.from_pd_notation("PD[X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]]"))
'3_1'
>>> kp.identify(kp.from_pd_notation("[[1,5,2,4],[3,1,4,6],[5,3,6,2]]"))
'3_1'

Native notation
---------------

The native notation is similar to the EM notation. It also stores the types of nodes, the orientation, and the
attributes. Crossings are denoted by ``X``, vertices by ``V``, and virtual crossings by ``VX``.

>>> kp.to_knotpy_notation(k)
"a=X(b3 c0 c3 b0) b=X(a3 c2 c1 a0) c=X(a1 b2 b1 a2) ['name'='3_1']"

DT notation
-----------

In the Dowker-Thistlethwaite (DT) notation, the passes through crossings are labeled by 1, 2, 3, ... along the knot. The
notation is the list of even labels that are paired with 1, 3, 5, ....

>>> kp.to_dt_notation(kp.knot("4_1"))
[4, 6, 8, 2]

Conway notation
---------------

In the Conway notation, a knot is the numerator closure of a tangle. The tangle ``3`` is a row of 3 crossings, ``3 2`` is a
product, and ``3,2 1,2`` is a sum of the tangles ``3 0``, ``2 1 0``, and ``2 0``. Separate the numbers of a product by
spaces. The format of KnotInfo can also be read. Notations with basic polyhedra, e.g. ``.2.2`` or ``8*``, are not
supported.

>>> kp.identify(kp.from_conway_notation("2 1 1 2"))
'6_3'
>>> kp.identify(kp.from_conway_notation("[3;3;2-]"))
'8_19'

The function ``tangle_from_conway_notation`` returns the tangle.

Braid notation
--------------

A knot or link is the closure of a braid, which is given by a list of integers: *i* is the generator σᵢ and *-i* is its
inverse. The generator σᵢ is a positive crossing, as on KnotInfo. See the tutorial :doc:`tutorial/braids`.

>>> kp.Braid([1, 1, 1, 2, -1, 2])
σ₁³σ₂σ₁⁻¹σ₂
>>> kp.identify(kp.Braid([1, 1, 1, 2, -1, 2]).closure())
'5_2'
>>> kp.to_braid(kp.knot("4_1")).word
(-1, 2, -1, 2)

References
----------

.. [1] B. Ewing and K. C. Millett. *A load balanced algorithm for the calculation of the polynomial knot and link
   invariants* (1991). In: The Mathematical Heritage of C. F. Gauss.
   `doi:10.1142/9789814503457_0017 <https://www.worldscientific.com/doi/10.1142/9789814503457_0017>`__

.. [2] M. Mastin. *Links and Planar Diagram Codes* (2015). J. Knot Theory Ramifications.
   `doi:10.1142/S0218216515500169 <https://www.worldscientific.com/doi/abs/10.1142/S0218216515500169>`__

.. [3] G. Brinkmann and B. McKay. `plantri <https://users.cecs.anu.edu.au/~bdm/plantri/>`__.

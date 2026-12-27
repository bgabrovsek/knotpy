Install
=======

KnotPy requires Python 3.10 or newer and `pip <https://pip.pypa.io/en/stable/>`__.

Install the latest version
--------------------------

With `Git <https://git-scm.com/>`__ installed on your system, run:

.. code:: bash

   pip install git+https://github.com/bgabrovsek/knotpy.git

This also installs the packages that KnotPy needs: ``sympy``, ``matplotlib``, ``numpy``, and ``tqdm``. The package
``scipy`` is needed only for smooth drawings of tangles (``draw_smooth``).

Install the development version
-------------------------------

.. code:: bash

   git clone https://github.com/bgabrovsek/knotpy.git
   cd knotpy
   pip install -e ".[dev]"

To update KnotPy, run the following command in the project directory:

.. code:: bash

   git pull

Testing
-------

The tests use `pytest <https://pytest.org>`__. To run them, use the following command in the project directory:

.. code:: bash

   pytest

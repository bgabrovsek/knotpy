# Install

KnotPy requires Python 3.10 or newer and [pip](https://pip.pypa.io/en/stable/).

## Install the latest version

With [Git](https://git-scm.com/) installed on your system, run:

```bash
pip install git+https://github.com/bgabrovsek/knotpy.git
```

This also installs the packages that KnotPy needs: `sympy`, `matplotlib`, `numpy`, and `tqdm`. The package `scipy` is needed only for smooth drawings of tangles (`draw_smooth`).

## Install the development version

```bash
git clone https://github.com/bgabrovsek/knotpy.git
cd knotpy
pip install -e ".[dev]"
```

To update KnotPy, run the following command in the project directory:

```bash
git pull
```

## Testing

The tests use [pytest](https://pytest.org). To run them, use the following command in the project directory:

```bash
pytest
```

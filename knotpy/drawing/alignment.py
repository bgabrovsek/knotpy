"""Rotate and align layouts."""

from __future__ import annotations

__all__ = ["canonically_rotate_circles", "align_layouts"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
from collections.abc import Hashable
from statistics import mean

from knotpy.utils.geometry import Circle, bounding_box, translate


def _first_principal_component(points: list[complex]) -> complex:
    """Return the first principal component, the unit vector in the direction of the largest variance of the points.

    The sign is chosen so that the coordinate with the larger absolute value is positive.
    """
    import numpy as np  # imported here to keep the import of knotpy fast

    x = np.array([[z.real, z.imag] for z in points])
    center = x.mean(axis=0)
    covariance = (x.T @ x - len(points) * np.outer(center, center)) / (len(points) - 1)
    a, b = np.linalg.eigh(covariance)[1][:, -1]  # the eigenvalues are in ascending order
    component = complex(a, b) if (a if abs(a) >= abs(b) else b) > 0 else complex(-a, -b)
    return component / abs(component)


def canonically_rotate_circles(circles: dict[Hashable, Circle], degree: float = 0) -> dict[Hashable, Circle]:
    """Return the circles with the center of mass at 0, rotated so that they are widest in the horizontal direction.

    The mass of a circle is its radius and the direction is the first principal component of the centers.

    Args:
        circles: Dictionary with circles as values.
        degree: Additional rotation in degrees, counterclockwise.

    Raises:
        ValueError: If a value is not a circle.
    """
    if any(not isinstance(circle, Circle) for circle in circles.values()):
        raise ValueError("Can only rotate circles")

    mass_center = sum(c.center * c.radius for c in circles.values()) / sum(c.radius for c in circles.values())
    centers = [circle.center - mass_center for circle in circles.values()]

    rotation = _first_principal_component(centers).conjugate() * cmath.exp(1j * math.radians(degree))
    centers = [z * rotation for z in centers]

    # the sum of the centers should be on the right
    if sum(centers).real < 0:
        centers = [-z for z in centers]

    return {key: Circle(center, circle.radius) for (key, circle), center in zip(circles.items(), centers)}


def align_layouts(layout_circles_pairs: list[tuple[dict, dict]], gap: float | None = None) -> None:
    """Place the layouts side by side, from left to right.

    Args:
        layout_circles_pairs: List of pairs (layout, circles), changed in place.
        gap: Distance between two layouts, by default twice the mean radius of the circles.
    """
    if len(layout_circles_pairs) < 2:
        return

    if gap is None:
        gap = 2 * mean(mean(circle.radius for circle in circles.values()) for _, circles in layout_circles_pairs)

    right = bounding_box(layout_circles_pairs[0][0].values())[1].real
    for layout, circles in layout_circles_pairs[1:]:
        lower_left, upper_right = bounding_box(layout.values())
        dx = right + gap - lower_left.real
        for elements in (layout, circles):
            for key, element in elements.items():
                elements[key] = translate(element, dx)
        right = upper_right.real + dx

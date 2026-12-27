"""Bead-spring networks in the plane, used to relax layouts of diagrams.

Points are complex numbers. The beads are connected by springs, the forces also act on angles, straighten chains of
beads, and repel beads that are close to each other.
"""

from __future__ import annotations

__all__ = [
    "Network", "plot_bead_frame", "plot_force_history", "plot_static_frame", "animate_simulation", "simulation",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
import statistics
from collections.abc import Hashable, Iterable
from itertools import chain

DEFAULT_BOND_FORCE_CONSTANT = 0.2
DEFAULT_ANGLE_FORCE_CONSTANT = 0.2
DEFAULT_STIFFNESS_FORCE_CONSTANT = 0.1
DEFAULT_REPULSIVE_CONSTANT = 0.1
DEFAULT_REPULSIVE_CUTOFF_DISTANCE = 2.0
DEFAULT_FORCE_DAMPING = 0.95

_ANGLE_FORCE_TO_MIDPOINT = True  # add the opposite force to the middle bead of an angle
_SIN_ANGLE_FORCE = False  # use the sine of the angle difference


def _angle(z1: complex, z2: complex, z3: complex) -> float:
    """Return the oriented angle z1 z2 z3 at the vertex ``z2``, in [0, 2π)."""
    return cmath.phase((z3 - z2) / (z1 - z2)) % (2 * math.pi)


class Network:
    """Bead-spring network.

    Args:
        ideal_bond_length: Length of a spring at rest.
        force_constants: Dictionary with (some of) the keys "bond", "angle", "stiffness", "repulsion",
            "repulsion_cutoff", and "damping". Default values are used for the others.

    Attributes:
        positions: List of points.
        connections: List of pairs of indices, the springs.
        angled_triplets: Dictionary {(i, j, k): ideal angle at j}.
        stiff_triplets: List of triplets (i, j, k) that tend to be collinear.
        forces: List of forces on the beads (complex numbers).
        names: Dictionary {name of the bead: index}.
        stability_history: Mean force after each step.
    """

    def __init__(self, ideal_bond_length: float, force_constants: dict[str, float] | None = None):
        self.names = {}
        self.positions = []
        self.connections = []
        self.angled_triplets = {}
        self.stiff_triplets = []
        self.forces = []
        self.ideal_bond_length = ideal_bond_length
        self.stability_history = []
        self.frame = 0

        fc = force_constants or {}
        self.k_bond_force = fc.get("bond", DEFAULT_BOND_FORCE_CONSTANT)
        self.k_angle_force = fc.get("angle", DEFAULT_ANGLE_FORCE_CONSTANT)
        self.k_stiffness_force = fc.get("stiffness", DEFAULT_STIFFNESS_FORCE_CONSTANT)
        self.k_repulsion_force = fc.get("repulsion", DEFAULT_REPULSIVE_CONSTANT)
        self.repulsion_cutoff_distance = fc.get("repulsion_cutoff", DEFAULT_REPULSIVE_CUTOFF_DISTANCE)
        self.force_damping = fc.get("damping", DEFAULT_FORCE_DAMPING)

        self.repulsed_to = None  # sets of beads that repel each bead, computed at the first step

    def compute_repulsive_ignore(self) -> None:
        """Compute which beads repel each other, i.e. the ones that are not in a common connection or triplet."""
        not_repulsed_to = [set() for _ in self.positions]
        for i in range(len(self.positions)):
            for t in chain(self.stiff_triplets, self.angled_triplets, self.connections):
                if i in t:
                    not_repulsed_to[i].update(t)
        self.repulsed_to = [set(range(len(self.positions))) - not_repulsed_to[i] for i in range(len(self.positions))]

    def add_point(self, point: complex, name: Hashable) -> None:
        """Add a bead, if there is no bead with this name."""
        if name not in self.names:
            self.names[name] = len(self.positions)
            self.positions.append(point)
            self.forces.append(0j)

    def add_angled_triplet(self, triplet: tuple, angle: float) -> None:
        """Set the ideal angle at the middle one of three beads, given by their names."""
        indices = tuple(self.names[name] for name in triplet)
        self.angled_triplets[indices] = angle

    def add_connections_from(self, connections: Iterable) -> None:
        """Add springs, see :meth:`add_connection`."""
        for c in connections:
            self.add_connection(c)

    def add_connection(self, connection: tuple[tuple[complex, Hashable], tuple[complex, Hashable]]) -> None:
        """Add a spring between two beads, given by pairs (point, name). The beads are added if they do not exist."""
        a_point, a_name = connection[0]
        b_point, b_name = connection[1]
        self.add_point(a_point, a_name)
        self.add_point(b_point, b_name)

        a_index = self.names[a_name]
        b_index = self.names[b_name]
        if a_index == b_index:
            raise ValueError("Connection points are the same")

        idx_pair = (min(a_index, b_index), max(a_index, b_index))
        if idx_pair not in self.connections:
            self.connections.append(idx_pair)

    def add_stiff_triplets_from(self, triplets: Iterable[tuple]) -> None:
        """Add triplets of beads that tend to be collinear."""
        for triplet in triplets:
            self.add_stiff_triplet(triplet)

    def add_stiff_triplet(self, triplet: tuple) -> None:
        """Add a triplet of beads, given by their names, that tends to be collinear."""
        indices = tuple(self.names[name] for name in triplet)
        self.stiff_triplets.append(indices)

    def average_connection_length(self) -> float:
        """Return the average length of the springs."""
        return statistics.mean(self.distances()) if self.connections else 0.0

    def distances(self) -> list[float]:
        """Return the lengths of the springs."""
        return [abs(self.positions[i] - self.positions[j]) for i, j in self.connections]

    def scale(self, factor: float) -> None:
        """Multiply all positions by a factor."""
        self.positions = [p * factor for p in self.positions]

    def _repulsive_force(self, i, j):
        """Add the repulsive force between two beads, if they are closer than the cutoff distance."""
        dist = abs(self.positions[i] - self.positions[j])
        if 0.0 < dist < self.repulsion_cutoff_distance:
            force_mag = self.k_repulsion_force / (dist**2)
            force_vec = (self.positions[i] - self.positions[j]) / dist * force_mag
            self.forces[i] += force_vec
            self.forces[j] -= force_vec

    def _bond_force(self, i, j):
        """Add the force of the spring between two beads."""
        vec = self.positions[i] - self.positions[j]
        dist = abs(vec) or 1e-12
        force_mag = -(dist - self.ideal_bond_length) * self.k_bond_force
        self.forces[i] += 0.5 * force_mag * vec / dist
        self.forces[j] += -0.5 * force_mag * vec / dist

    def _angle_force(self, i1, i2, i3, ideal_angle, force_constant):
        """Add the force that changes the angle at the bead ``i2`` towards the ideal angle."""
        z1, z2, z3 = self.positions[i1], self.positions[i2], self.positions[i3]
        difference = _angle(z1, z2, z3) - ideal_angle
        if _SIN_ANGLE_FORCE:
            difference = math.sin(difference)

        # unit vectors perpendicular to the sides of the angle
        perp1, perp3 = 1j * (z1 - z2), -1j * (z3 - z2)
        force1 = force_constant * difference * perp1 / (abs(perp1) or 1)
        force3 = force_constant * difference * perp3 / (abs(perp3) or 1)

        self.forces[i1] += force1
        self.forces[i3] += force3
        if _ANGLE_FORCE_TO_MIDPOINT:
            self.forces[i2] -= force1 + force3

    def compute_forces(self) -> None:
        """Compute the forces at the current positions."""
        if self.repulsed_to is None:
            self.compute_repulsive_ignore()

        self.forces = [0j for _ in self.positions]

        for i, j in self.connections:
            self._bond_force(i, j)

        for triplet, ideal_angle in self.angled_triplets.items():
            self._angle_force(*triplet, ideal_angle, self.k_angle_force)

        for triplet in self.stiff_triplets:
            self._angle_force(*triplet, math.pi, self.k_stiffness_force)

        for i in range(len(self.positions)):
            for j in self.repulsed_to[i]:
                self._repulsive_force(i, j)

    def net_force_magnitude(self) -> float:
        """Return the mean magnitude of the forces."""
        return statistics.mean(abs(f) for f in self.forces) if self.forces else 0.0

    def step(self, dt: float) -> None:
        """Move the beads in the direction of the forces for a time step."""
        self.compute_forces()
        velocities = [f * self.force_damping for f in self.forces]
        self.positions = [p + v * dt for p, v in zip(self.positions, velocities)]
        self.stability_history.append(self.net_force_magnitude())
        self.frame += 1

    def __repr__(self):
        def _r(z):
            return f"{z.real:.2f} {'+' if z.imag >= 0 else '-'} {abs(z.imag):.2f}j"

        d = {i: _r(p) for i, p in enumerate(self.positions)}
        return f"BeadNetwork {', '.join(f'{k}: {v}' for k, v in d.items())}\n            {self.connections})"


def plot_bead_frame(ax, network: Network, show_indices: bool = False) -> None:
    """Plot the network on the axes. If ``show_indices`` is True, write also the indices and names of the beads."""
    x = [p.real for p in network.positions]
    y = [p.imag for p in network.positions]
    ax.clear()
    ax.scatter(x, y, color="blue", s=30)

    for i, j in network.connections:
        p1, p2 = network.positions[i], network.positions[j]
        ax.plot([p1.real, p2.real], [p1.imag, p2.imag], color="red", alpha=0.3)

    for i, j, k in network.angled_triplets:
        p1, p2, p3 = network.positions[i], network.positions[j], network.positions[k]
        ax.plot([p1.real, p2.real, p3.real], [p1.imag, p2.imag, p3.imag], color="green", alpha=0.3)

    if show_indices:
        for i, p in enumerate(network.positions):
            ax.text(p.real, p.imag, str(i), fontsize=8, ha="right", va="bottom", color="black")
        for name in network.names:
            if not isinstance(name, tuple):
                i = network.names[name]
                p = network.positions[i]
                ax.text(p.real, p.imag, str(name), fontsize=10, ha="left", va="top", color="black")

    ax.set_aspect("equal")
    ax.set_title("Bead Network Simulation")
    ax.grid(True)


def plot_force_history(ax, network: Network) -> None:
    """Plot the mean force after each step on the axes."""
    y = network.stability_history
    x = list(range(len(y)))
    ax.clear()
    ax.plot(x, y, color="purple")
    ax.set_ylim(0, 3)
    ax.set_ylabel("Net Force")
    ax.set_xlabel("Step")
    ax.set_title("Net Force Over Time")
    ax.grid(True)


def plot_static_frame(network: Network, show_indices: bool = False) -> None:
    """Show the network in a new figure, see :func:`plot_bead_frame`."""
    import matplotlib.pyplot as plt  # imported here to keep the import of knotpy fast

    fig, ax = plt.subplots()
    plot_bead_frame(ax, network, show_indices=show_indices)
    plt.show()


def animate_simulation(network: Network, dt: float = 0.1, show: bool = True):
    """Animate the simulation, together with the plot of the mean force.

    Return the Matplotlib animation. If ``show`` is False, store it in a variable, otherwise it does not run.
    """
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    steps = 100
    fig, (ax_network, ax_force) = plt.subplots(
        2, 1, figsize=(6, 8), gridspec_kw={"height_ratios": [3, 1]}
    )
    plt.tight_layout()

    def update(_frame):
        network.step(dt)
        plot_bead_frame(ax_network, network)
        plot_force_history(ax_force, network)

    animation = FuncAnimation(fig, update, frames=steps, interval=50)
    if show:
        plt.show()
    return animation


def simulation(network: Network, dt: float = 0.1) -> list[float]:
    """Run 100 steps of the simulation and return the mean force after each step."""
    stability = []
    for _ in range(100):
        network.step(dt)
        stability.append(network.net_force_magnitude())
    return stability

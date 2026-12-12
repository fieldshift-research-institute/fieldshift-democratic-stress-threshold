"""Reproduce the FieldShift Water Staircase physics benchmarks using standard models.

Run: python physics_checks.py
Dependencies: numpy, scipy, sympy. Output is deterministic JSON. No external data.
"""
import json
from math import exp, pi

import numpy as np
import sympy as sp
from scipy.integrate import solve_ivp


def pair_potential():
    """Dimensionless Lennard-Jones potential and its unique positive stationary point."""
    r = sp.symbols("r", positive=True)
    potential = 4 * (r**-12 - r**-6)
    slope = sp.factor(sp.diff(potential, r))
    minimum = sp.root(2, 6)
    assert sp.solve(slope, r) == [minimum]
    assert sp.simplify(potential.subs(r, minimum)) == -1
    assert sp.simplify(sp.diff(slope, r).subs(r, minimum)) > 0
    return {"r_min_over_sigma": str(minimum), "U_min_over_epsilon": -1}


def fluid():
    """Reduced equation of state and spinodal turning points below the critical T."""
    volume, temperature = sp.symbols("volume temperature", positive=True)
    pressure = 8 * temperature / (3 * volume - 1) - 3 / volume**2
    slope = sp.diff(pressure, volume)
    assert slope.subs({volume: 1, temperature: 1}) == 0
    assert sp.diff(slope, volume).subs({volume: 1, temperature: 1}) == 0
    assert pressure.subs({volume: 1, temperature: 1}) == 1

    subcritical = sp.Rational(9, 10)
    numerator, _ = sp.fraction(sp.together(slope.subs(temperature, subcritical)))
    turning_points = sorted(float(root.as_real_imag()[0]) for root in sp.nroots(numerator)
                            if abs(float(root.as_real_imag()[1])) < 1e-10
                            and float(root.as_real_imag()[0]) > 1 / 3)
    assert len(turning_points) == 2
    assert float(slope.subs({temperature: subcritical, volume: 1})) > 0
    return {"critical_reduced_T_V_P": [1, 1, 1], "reduced_T": float(subcritical),
            "spinodal_reduced_volumes": turning_points}


def landau_zener_probability(sweep_rate, endpoint):
    """Evolve from the initial instantaneous ground state in units hbar = gap = 1."""
    sigma_z = np.array([[1.0, 0.0], [0.0, -1.0]])
    sigma_x = np.array([[0.0, 1.0], [1.0, 0.0]])

    def hamiltonian(time):
        return 0.5 * (sweep_rate * time * sigma_z + sigma_x)

    tmax = endpoint / sweep_rate
    initial = np.linalg.eigh(hamiltonian(-tmax))[1][:, 0].astype(complex)
    target = np.linalg.eigh(hamiltonian(tmax))[1][:, 1]
    result = solve_ivp(lambda time, state: -1j * (hamiltonian(time) @ state),
                       (-tmax, tmax), initial, method="DOP853", rtol=2e-10, atol=2e-12)
    assert result.success, result.message
    final = result.y[:, -1]
    assert abs(np.linalg.norm(final) - 1) < 1e-6
    return float(abs(np.vdot(target, final))**2)


def quantum():
    rows = []
    for rate in (0.25, 1.0, 4.0):
        before = landau_zener_probability(rate, 14)
        after = landau_zener_probability(rate, 28)
        asymptotic = exp(-pi / (2 * rate))
        assert abs(after - asymptotic) < 0.002
        rows.append({"sweep_rate": rate, "excited_at_detuning_14": before,
                     "excited_at_detuning_28": after, "landau_zener_infinite_sweep": asymptotic,
                     "finite_window_error": abs(after - asymptotic)})
    assert rows[-1]["excited_at_detuning_28"] > 0.6
    assert rows[0]["excited_at_detuning_28"] < 0.01
    return rows


def black_holes():
    """Four-dimensional neutral Schwarzschild–AdS in the canonical ensemble."""
    x = sp.symbols("x", positive=True)
    temperature = (1 + 3*x**2) / (4*sp.pi*x)
    free_energy = x*(1-x**2) / 4
    heat_slope = sp.diff(temperature, x)  # mass increases with x, so C has this sign
    assert sp.solve(heat_slope, x) == [1/sp.sqrt(3)]
    assert sp.solve(free_energy, x) == [1]
    small = sp.Rational(1, 6)
    large = sp.Integer(2)
    assert temperature.subs(x, small) == temperature.subs(x, large) == 13/(8*sp.pi)
    assert heat_slope.subs(x, small) < 0 < heat_slope.subs(x, large)
    assert free_energy.subs(x, small) > 0 > free_energy.subs(x, large)
    return {"T_min_times_L": str(sp.simplify(temperature.subs(x, 1/sp.sqrt(3)))),
            "T_HP_times_L": str(temperature.subs(x, 1)),
            "same_T_times_L": str(temperature.subs(x, small)),
            "r_plus_over_L": [str(small), str(large)], "heat_capacity_signs": ["negative", "positive"],
            "G_times_F_over_L": [str(free_energy.subs(x, small)), str(free_energy.subs(x, large))]}


if __name__ == "__main__":
    print(json.dumps({"lennard_jones": pair_potential(), "van_der_waals_fluid": fluid(),
                      "landau_zener": quantum(), "schwarzschild_ads": black_holes()}, indent=2))

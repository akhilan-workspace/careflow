"""Checks the queueing maths against textbook values and the simulator against basic invariants."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from simulator import City, Hospital, HospitalSimulator, create_example_scenario  # noqa: E402


def erlang_c_factorial(s, a):
    """Direct textbook formula, used as a reference for small s."""
    rho = a / s
    top = a ** s / math.factorial(s) / (1 - rho)
    return top / (sum(a ** k / math.factorial(k) for k in range(s)) + top)


@pytest.mark.parametrize("s,lam,mu", [(1, 0.5, 1.0), (2, 1.0, 1.0), (5, 18.0, 5.0), (12, 50.0, 5.0)])
def test_erlang_c_matches_textbook(s, lam, mu):
    h = Hospital("H", s, mu, 0, 0)
    assert h.calculate_erlang_c(lam) == pytest.approx(erlang_c_factorial(s, lam / mu), rel=1e-9)


def test_mm1_wait_matches_closed_form():
    # M/M/1: Wq = rho / (mu - lambda)
    h = Hospital("H", 1, 2.0, 0, 0)
    assert h.calculate_average_wait_time(1.0) == pytest.approx(0.5 / (2.0 - 1.0))


def test_erlang_c_is_stable_for_many_doctors():
    h = Hospital("H", 300, 1.0, 0, 0)
    value = h.calculate_erlang_c(280.0)
    assert 0.0 < value < 1.0


def test_unstable_queue_has_infinite_wait():
    h = Hospital("H", 2, 1.0, 0, 0)
    assert h.calculate_average_wait_time(2.5) == float("inf")


def test_poisson_mean():
    import numpy as np
    rng = np.random.default_rng(0)
    city = City("C", 10_000, 0.001)  # lambda = 10
    draws = [city.generate_patients(rng=rng) for _ in range(20_000)]
    assert sum(draws) / len(draws) == pytest.approx(10.0, rel=0.02)


def test_every_patient_is_accounted_for():
    r = create_example_scenario().run_simulation(200)
    assert r['total_patients'] == r['total_served'] + r['total_lost'] + r['total_unreached']


def test_same_seed_gives_same_result():
    a = create_example_scenario().run_simulation(100)
    b = create_example_scenario().run_simulation(100)
    assert a['total_served'] == b['total_served'] and a['system_profit'] == b['system_profit']


def test_unreachable_city_is_counted():
    sim = HospitalSimulator(time_threshold=5, travel_time_limit=1.0)
    sim.add_city(City("Far", 10_000, 0.001))
    sim.add_hospital(Hospital("H", 5, 5.0, 100, 10))
    sim.add_connection("Far", "H", 3.0)  # beyond the travel limit
    r = sim.run_simulation(50)
    assert r['total_served'] == 0 and r['total_unreached'] == r['total_patients'] > 0


def test_smart_routing_avoids_a_full_hospital():
    sim = HospitalSimulator(time_threshold=10, travel_time_limit=10)
    sim.add_city(City("C", 20_000, 0.001))          # 20 patients per period
    sim.add_hospital(Hospital("Near", 1, 5.0, 100, 10))  # tiny: 5 per period
    sim.add_hospital(Hospital("Far", 10, 5.0, 100, 10))
    sim.add_connection("C", "Near", 0.1)
    sim.add_connection("C", "Far", 1.0)
    r = sim.run_simulation(200, strategy='smart')
    assert r['hospitals']['Far']['patients_served'] > r['hospitals']['Near']['patients_served']


def test_doctor_cost_is_charged_every_period():
    h = Hospital("H", 3, 5.0, 100, 50)
    h.patients_served = 10
    assert h.calculate_profit(num_periods=4) == 10 * 100 - 3 * 50 * 4


def test_siting_report_restores_the_network():
    sim = create_example_scenario()
    before = (set(sim.hospitals), sim.graph.number_of_edges())
    sim.siting_report(50)
    assert (set(sim.hospitals), sim.graph.number_of_edges()) == before


def test_replicate_gives_confidence_interval():
    sim = create_example_scenario()
    rep = sim.replicate(100, replications=8)
    s = rep['metrics']['service_level']
    assert s['ci_low'] <= s['mean'] <= s['ci_high']
    assert 0.0 <= s['mean'] <= 1.0
    assert len(rep['samples']['service_level']) == 8


def test_replicate_restores_demand():
    sim = create_example_scenario()
    before = {c: city.lambda_rate for c, city in sim.cities.items()}
    sim.replicate(50, replications=3, demand_scale=2.0)
    assert {c: city.lambda_rate for c, city in sim.cities.items()} == before


def test_surge_lowers_service_level():
    sim = create_example_scenario()
    stress = sim.surge_test(multipliers=(1.0, 2.0), num_iterations=100, replications=5)
    levels = [r['service_mean'] for r in stress['rows']]
    assert levels[1] < levels[0]


def test_surge_plan_improves_service_and_restores_staffing():
    sim = create_example_scenario()
    before = {h: x.num_doctors for h, x in sim.hospitals.items()}
    plan = sim.surge_staffing_plan(1.5, target_service=0.85, num_iterations=100,
                                   replications=4, max_extra_doctors=8)
    assert plan['final_service'] >= plan['start_service']
    assert {h: x.num_doctors for h, x in sim.hospitals.items()} == before

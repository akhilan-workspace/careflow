# CareFlow

**A stochastic decision-support simulator for regional hospital networks: Poisson demand, M/M/s queueing, load-aware routing and surge stress testing.**

![tests](https://img.shields.io/badge/tests-18%20passing-0b7a75) ![python](https://img.shields.io/badge/python-3.10%2B-3776ab) ![streamlit](https://img.shields.io/badge/dashboard-Streamlit-ff4b4b)

CareFlow couples a spatial demand model with queueing theory. Patients arise in each city as a Poisson process, travel over a weighted road graph, and join the M/M/s queue of the hospital that minimises their expected time to treatment (travel + Erlang C waiting time + service). Patients whose expected time exceeds a patience threshold renege. On top of this sample-path simulator CareFlow answers five planning questions, each on common random numbers so that differences reflect the decision rather than sampling noise:

1. **Staffing:** how many doctors maximise a hospital's profit, and at what utilization?
2. **Expansion:** which hospital gains the network most from one more doctor?
3. **Siting:** in which city would a new hospital treat the most extra patients?
4. **Uncertainty:** how precise is each estimate? Independent replications give Student-t 95% confidence intervals.
5. **Resilience:** at what demand surge does the network fail its service-level target, and which extra doctors restore it?

![Network](docs/network.png)

## Model

| Piece | Model |
|---|---|
| Arrivals from a city | Poisson, rate λ = k × population per period |
| A hospital | M/M/s queue: s doctors, each treating μ patients per period |
| Chance of waiting | Erlang C, computed with the stable Erlang B recursion |
| Expected wait | Wq = C(s, a) · ρ / (1 − ρ) / λ, with ρ = λ / (sμ) |
| Travel | shortest path over the road graph (Dijkstra), cached per city |
| Routing | `nearest`, `least_crowded` or `smart` (trip + wait + treatment) |
| Giving up | a patient leaves if trip + expected wait + treatment exceeds the threshold |
| Profit | revenue per patient treated − doctor cost per period × periods |

Each hospital's load is tracked as it fills up: a patient sees the larger of the hospital's smoothed past arrivals and the arrivals it has already taken this period, so a hospital that is filling up stops looking attractive. Every comparison reuses the same random seed (common random numbers), so differences come from the decision, not from luck.

## Surge stress testing (new)

Outbreaks, disasters and festivals raise demand everywhere at once. `surge_test` multiplies every city's arrival rate, runs independent replications at each level, and reports the share of patients treated with a 95% confidence interval. The **breaking point** is the smallest surge at which even the upper confidence bound falls below the target, so the network is failing with statistical confidence rather than by chance. `surge_staffing_plan` then adds doctors one at a time, each time to the hospital where one more doctor recovers the most service under the surge (a greedy marginal-value search on common random numbers), until the target is met.

| Demand | Treated (mean) | 95% CI |
|---|---|---|
| 1.0× | 96.0% | 95.9–96.2% |
| 1.2× | 92.0% | 91.8–92.1% |
| **1.4×** | **83.6%** | **83.4–83.7%** |
| 1.6× | 74.4% | 74.2–74.6% |
| 2.0× | 59.8% | 59.7–59.9% |

With a 90% target, the example network breaks at **1.4× normal demand**. Four extra doctors, all at Hospital_3, restore it to 91.8%: the bottleneck is the eastern cluster that Hospital_3 serves, not the network as a whole.

![Surge stress test](docs/surge.png)

## Example results

Five cities (180,000 people, about 144 patients per period) and three hospitals, 1,000 periods, seed 42 (full output in [`docs/example_output.txt`](docs/example_output.txt)):

| Routing | Treated | Gave up | Network profit |
|---|---|---|---|
| nearest | 92.1% | 7.9% | $5.49M |
| least crowded | 60.2% | 39.8% | −$3.70M |
| **smart** (trip + wait) | **96.0%** | **4.0%** | **$6.60M** |

- Weighing trip and wait together beats either alone. Sending patients to the emptiest hospital ignores the drive and loses four in ten of them.
- Hospital_1's own profit peaks at **8 doctors**, running at about 92% utilization. Beyond that, each extra doctor costs more than the patients they add.
- Adding a doctor anywhere lowers network profit in this scenario. Hospital_3 is the least bad, because it gains 983 treated patients.
- A new hospital in City_C or City_E would treat about 5.8 extra patients per period. One in City_A or City_B would add almost none.

![Staffing sweep](docs/staffing.png)

These numbers come from an illustrative scenario, not from real hospital data.

## Run it

```bash
pip install -r requirements.txt

python simulator.py          # example scenario, prints results and writes docs/*.png
streamlit run app.py         # interactive dashboard at http://localhost:8501
python -m pytest tests       # checks the queueing maths and the simulator
```

On Windows you can double-click `start.bat`; on macOS or Linux run `./start.sh`.

`web/index.html` is a separate, install-free browser version: place cities and hospitals on a grid and watch patients flow.

## Use it in your own code

```python
from simulator import City, Hospital, HospitalSimulator

sim = HospitalSimulator(time_threshold=3.0, travel_time_limit=4.0, seed=7)
sim.add_city(City("North", population=40_000, arrival_constant=0.0008))
sim.add_hospital(Hospital("General", num_doctors=8, service_rate=5.0,
                          revenue_per_patient=200, cost_per_doctor=600))
sim.add_connection("North", "General", travel_time=0.7)

results = sim.run_simulation(num_iterations=500, strategy="smart")
print(results["total_served"], results["system_profit"])
print(sim.optimize_staffing("General", num_iterations=300, min_doctors=4, max_doctors=12))

rep = sim.replicate(num_iterations=300, replications=20)        # 95% confidence intervals
print(rep["metrics"]["service_level"])
stress = sim.surge_test(multipliers=(1.0, 1.5, 2.0), target_service=0.9)
print(stress["breaking_point"], sim.surge_staffing_plan(1.5, 0.9)["extra_doctors"])
```

## Tests

`tests/test_simulator.py` checks Erlang C against the textbook factorial formula, the M/M/1 closed form, stability with 300 doctors, the Poisson mean, that every patient is counted exactly once, reproducibility under a fixed seed, unreachable cities, that smart routing avoids a full hospital, per-period doctor costs, that what-if siting leaves the network unchanged, that replication intervals contain their mean, that surge tests restore demand afterwards and lower service as demand rises, and that a surge staffing plan never lowers service and leaves staffing as it found it.

In the dashboard, the **Surge Stress Test** tab runs the same analysis interactively and builds the staffing plan with one click.

## Project layout

```
simulator.py        model, simulation, decisions and figures
app.py              Streamlit dashboard
web/                browser version (HTML, CSS, JavaScript)
tests/              pytest checks
docs/               figures and example output
assets/             city and hospital images used in the figures
```

## Limitations

- The queue formulas assume steady state within each period, so the model does not follow a queue building up over a day.
- Patients decide using expected times, not the exact wait they would face.
- Travel times are fixed numbers, with no traffic.
- The surge plan is greedy: it is fast and usually good, but it is not guaranteed to find the fewest doctors.

## References

- Erlang, A. K. (1917). Solution of some problems in the theory of probabilities of significance in automatic telephone exchanges.
- Kleinrock, L. (1975). *Queueing Systems, Volume 1: Theory*. Wiley.
- Law, A. M. (2015). *Simulation Modeling and Analysis*, 5th ed. McGraw-Hill (common random numbers, replication intervals).

Author: Akhilan S K, IIT Madras.

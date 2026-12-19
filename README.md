# CareFlow

**Hospital staffing and siting with Poisson arrivals and M/M/s queues.**

CareFlow simulates patients travelling from cities to hospitals over a road network. Each city sends patients as a Poisson process, each hospital is an M/M/s queue, and every patient picks a hospital by trip time plus expected wait. Patients who would face too long a trip and wait give up. The simulator then answers three planning questions on identical simulated demand:

1. **Staffing:** how many doctors maximise a hospital's profit, and at what utilization?
2. **Expansion:** which hospital gains the network most from one more doctor?
3. **Siting:** in which city would a new hospital treat the most extra patients?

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
```

## Tests

`tests/test_simulator.py` checks Erlang C against the textbook factorial formula, the M/M/1 closed form, stability with 300 doctors, the Poisson mean, that every patient is counted exactly once, reproducibility under a fixed seed, unreachable cities, that smart routing avoids a full hospital, per-period doctor costs, and that what-if siting leaves the network unchanged.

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

Author: Akhilan S K, IIT Madras.

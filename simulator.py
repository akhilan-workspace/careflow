"""
CareFlow: hospital staffing and siting with Poisson arrivals and M/M/s queues.

Patients arrive from each city as a Poisson process, travel over a road network
and join an M/M/s queue at the hospital they choose. The simulator measures who
is served, who gives up because the trip plus the wait is too long, and who has
no hospital in reach, then uses common random numbers to compare staffing and
siting decisions fairly.

Units: one "period" is the simulation's time step. Arrival rates, service rates,
travel times and the patience threshold are all in periods, and the cost of a
doctor is charged once per period.
"""

import math
from typing import Dict, List, Optional, Tuple

import matplotlib
matplotlib.use('Agg')  # non-interactive backend for headless runs

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np


class City:
    """A city that sends patients as a Poisson process with rate lambda = k * population."""

    def __init__(self, name: str, population: int, arrival_constant: float = 0.001):
        self.name = name
        self.population = population
        self.arrival_constant = arrival_constant
        self.lambda_rate = arrival_constant * population

    def generate_patients(self, time_period: float = 1.0,
                          rng: Optional[np.random.Generator] = None) -> int:
        """Number of patients arriving in one period, drawn from Poisson(lambda * t)."""
        rng = rng if rng is not None else np.random.default_rng()
        return int(rng.poisson(self.lambda_rate * time_period))

    def __repr__(self):
        return f"City({self.name}, pop={self.population}, lambda={self.lambda_rate:.2f})"


class Hospital:
    """A hospital modelled as an M/M/s queue with s doctors, each serving at rate mu."""

    def __init__(self, name: str, num_doctors: int, service_rate: float,
                 revenue_per_patient: float, cost_per_doctor: float):
        """
        Args:
            num_doctors: number of servers s
            service_rate: mu, patients one doctor treats per period
            revenue_per_patient: revenue for each patient treated
            cost_per_doctor: cost of one doctor for one period
        """
        self.name = name
        self.num_doctors = num_doctors
        self.service_rate = service_rate
        self.revenue_per_patient = revenue_per_patient
        self.cost_per_doctor = cost_per_doctor
        self.reset_stats()

    # ----- analytic M/M/s results -----

    def calculate_utilization(self, arrival_rate: float) -> float:
        """rho = lambda / (s * mu)."""
        if self.num_doctors <= 0 or self.service_rate <= 0:
            return float('inf')
        return arrival_rate / (self.num_doctors * self.service_rate)

    def calculate_erlang_c(self, arrival_rate: float) -> float:
        """Erlang C: probability that an arriving patient has to wait, P(Wq > 0).

        Computed through the Erlang B recursion, which stays numerically stable
        for large numbers of doctors where factorials would overflow.
        """
        s = self.num_doctors
        if s <= 0:
            return 1.0
        rho = self.calculate_utilization(arrival_rate)
        if rho >= 1:
            return 1.0
        a = arrival_rate / self.service_rate  # offered load in Erlangs
        b = 1.0
        for k in range(1, s + 1):
            b = a * b / (k + a * b)
        return b / (1 - rho * (1 - b))

    def calculate_average_queue_length(self, arrival_rate: float) -> float:
        """Lq = C(s, a) * rho / (1 - rho)."""
        rho = self.calculate_utilization(arrival_rate)
        if rho >= 1:
            return float('inf')
        return self.calculate_erlang_c(arrival_rate) * rho / (1 - rho)

    def calculate_average_wait_time(self, arrival_rate: float) -> float:
        """Wq = Lq / lambda (Little's law)."""
        if arrival_rate <= 0:
            return 0.0
        lq = self.calculate_average_queue_length(arrival_rate)
        return lq / arrival_rate

    def calculate_average_total_time(self, arrival_rate: float) -> float:
        """W = Wq + 1/mu."""
        service_time = 1 / self.service_rate if self.service_rate > 0 else float('inf')
        return self.calculate_average_wait_time(arrival_rate) + service_time

    # ----- bookkeeping -----

    def calculate_profit(self, num_periods: Optional[int] = None) -> float:
        """Revenue from patients treated minus doctor cost over the simulated periods."""
        periods = self.periods_simulated if num_periods is None else num_periods
        revenue = self.patients_served * self.revenue_per_patient
        cost = self.num_doctors * self.cost_per_doctor * max(periods, 1)
        return revenue - cost

    def reset_stats(self):
        self.patients_arrived = 0
        self.patients_served = 0
        self.patients_lost = 0
        self.total_wait_time = 0.0
        self.periods_simulated = 0

    def __repr__(self):
        return f"Hospital({self.name}, doctors={self.num_doctors}, mu={self.service_rate})"


class HospitalSimulator:
    """Monte Carlo simulator of patient flow through a city-hospital network."""

    SMOOTHING = 0.3  # weight of the latest period in each hospital's load estimate

    def __init__(self, time_threshold: float = 2.0, travel_time_limit: float = 5.0,
                 seed: Optional[int] = 42):
        """
        Args:
            time_threshold: longest trip + wait + treatment a patient accepts
            travel_time_limit: longest trip a patient is willing to make
            seed: random seed; the same seed gives the same patients, so two
                  configurations can be compared on identical demand
        """
        self.graph = nx.Graph()
        self.cities: Dict[str, City] = {}
        self.hospitals: Dict[str, Hospital] = {}
        self.time_threshold = time_threshold
        self.travel_time_limit = travel_time_limit
        self.seed = seed
        self.travel_times: Dict[Tuple[str, str], float] = {}
        self._distance_cache: Dict[str, Dict[str, float]] = {}

    # ----- building the network -----

    def add_city(self, city: City):
        self.cities[city.name] = city
        self.graph.add_node(city.name, type='city', data=city)
        self._distance_cache.clear()

    def add_hospital(self, hospital: Hospital):
        self.hospitals[hospital.name] = hospital
        self.graph.add_node(hospital.name, type='hospital', data=hospital)
        self._distance_cache.clear()

    def remove_hospital(self, name: str):
        self.hospitals.pop(name, None)
        if name in self.graph:
            self.graph.remove_node(name)
        self.travel_times = {k: v for k, v in self.travel_times.items() if name not in k}
        self._distance_cache.clear()

    def add_connection(self, node1: str, node2: str, travel_time: float):
        """Add a road between two nodes; its weight is the travel time."""
        self.graph.add_edge(node1, node2, weight=travel_time)
        self.travel_times[(node1, node2)] = travel_time
        self.travel_times[(node2, node1)] = travel_time
        self._distance_cache.clear()

    def get_travel_time(self, city_name: str, hospital_name: str) -> float:
        """Shortest travel time over the road network (cached per city)."""
        if city_name not in self._distance_cache:
            if city_name in self.graph:
                self._distance_cache[city_name] = nx.single_source_dijkstra_path_length(
                    self.graph, city_name, weight='weight')
            else:
                self._distance_cache[city_name] = {}
        return self._distance_cache[city_name].get(hospital_name, float('inf'))

    # ----- routing -----

    def _expected_time(self, hospital: Hospital, travel_time: float, load: float) -> float:
        """Trip plus expected wait and treatment if this hospital sees `load` patients per period."""
        return travel_time + hospital.calculate_average_total_time(load)

    def choose_hospital(self, city_name: str, strategy: str = 'smart',
                        loads: Optional[Dict[str, float]] = None) -> Optional[str]:
        """Pick a hospital for one patient.

        Args:
            strategy: 'nearest' (shortest trip), 'least_crowded' (shortest expected
                      wait) or 'smart' (shortest trip + wait + treatment)
            loads: each hospital's current arrival-rate estimate; when omitted,
                   total demand is split evenly across hospitals
        Returns:
            The chosen hospital's name, or None if none is within the travel limit.
        """
        if not self.hospitals:
            return None
        if loads is None:
            even = sum(c.lambda_rate for c in self.cities.values()) / len(self.hospitals)
            loads = {h: even for h in self.hospitals}

        best, best_key = None, None
        for name, hospital in self.hospitals.items():
            travel = self.get_travel_time(city_name, name)
            if travel > self.travel_time_limit:
                continue
            load = loads.get(name, 0.0)
            if strategy == 'nearest':
                key = travel
            elif strategy == 'least_crowded':
                key = hospital.calculate_average_wait_time(load)
            else:
                key = self._expected_time(hospital, travel, load)
            if best_key is None or key < best_key:
                best, best_key = name, key
        return best

    # ----- simulation -----

    def run_simulation(self, num_iterations: int = 100, strategy: str = 'smart',
                       seed: Optional[int] = None) -> Dict:
        """Simulate `num_iterations` periods of patient flow.

        Each period, every city draws its Poisson number of patients. Patients
        pick a hospital one at a time, seeing each hospital's load estimate:
        the larger of its smoothed past arrivals and the arrivals it has already
        taken this period, so a hospital that fills up stops looking attractive.
        A patient whose trip plus expected wait and treatment exceeds the
        threshold leaves untreated (counted as lost).
        """
        rng = np.random.default_rng(self.seed if seed is None else seed)
        for hospital in self.hospitals.values():
            hospital.reset_stats()

        patient_flows = {c: {h: 0 for h in self.hospitals} for c in self.cities}
        city_stats = {c: {'generated': 0, 'served': 0, 'lost': 0, 'unreached': 0}
                      for c in self.cities}
        smoothed = {h: 0.0 for h in self.hospitals}
        total_generated = total_unreached = 0

        for _ in range(num_iterations):
            this_period = {h: 0 for h in self.hospitals}
            arrivals = [(c, self.cities[c].generate_patients(rng=rng)) for c in self.cities]
            # interleave cities so no city always gets first pick
            queue = [c for c, n in arrivals for _ in range(n)]
            rng.shuffle(queue)

            for city_name in queue:
                total_generated += 1
                city_stats[city_name]['generated'] += 1
                loads = {h: max(smoothed[h], this_period[h] + 1) for h in self.hospitals}
                name = self.choose_hospital(city_name, strategy, loads)
                if name is None:
                    total_unreached += 1
                    city_stats[city_name]['unreached'] += 1
                    continue

                hospital = self.hospitals[name]
                travel = self.get_travel_time(city_name, name)
                expected = self._expected_time(hospital, travel, loads[name])
                hospital.patients_arrived += 1
                patient_flows[city_name][name] += 1

                if expected > self.time_threshold:
                    # the patient gives up before joining the queue
                    hospital.patients_lost += 1
                    city_stats[city_name]['lost'] += 1
                else:
                    this_period[name] += 1
                    hospital.patients_served += 1
                    hospital.total_wait_time += expected
                    city_stats[city_name]['served'] += 1

            for h in self.hospitals:
                smoothed[h] = (1 - self.SMOOTHING) * smoothed[h] + self.SMOOTHING * this_period[h]

        for hospital in self.hospitals.values():
            hospital.periods_simulated = num_iterations

        results = {
            'periods': num_iterations,
            'hospitals': {},
            'patient_flows': patient_flows,
            'city_stats': city_stats,
            'total_patients': total_generated,
            'expected_patients': sum(c.lambda_rate for c in self.cities.values()) * num_iterations,
            'total_served': sum(h.patients_served for h in self.hospitals.values()),
            'total_lost': sum(h.patients_lost for h in self.hospitals.values()),
            'total_unreached': total_unreached,
        }
        for name, hospital in self.hospitals.items():
            served = hospital.patients_served
            results['hospitals'][name] = {
                'patients_arrived': hospital.patients_arrived,
                'patients_served': served,
                'patients_lost': hospital.patients_lost,
                'average_wait_time': hospital.total_wait_time / served if served else 0.0,
                'profit': hospital.calculate_profit(),
                # load actually placed on the doctors (patients who stayed)
                'utilization': hospital.calculate_utilization(
                    served / max(num_iterations, 1)),
            }
        results['system_profit'] = sum(h['profit'] for h in results['hospitals'].values())
        return results

    # ----- decisions -----

    def optimize_staffing(self, hospital_name: str, num_iterations: int = 100,
                          min_doctors: int = 1, max_doctors: int = 20,
                          objective: str = 'hospital') -> Dict:
        """Sweep the doctor count at one hospital on identical demand.

        Args:
            objective: 'hospital' maximises that hospital's profit, 'system'
                       maximises the whole network's profit.
        """
        hospital = self.hospitals[hospital_name]
        original = hospital.num_doctors
        rows = []
        try:
            for n in range(min_doctors, max_doctors + 1):
                hospital.num_doctors = n
                r = self.run_simulation(num_iterations)
                h = r['hospitals'][hospital_name]
                rows.append({
                    'num_doctors': n,
                    'profit': h['profit'],
                    'system_profit': r['system_profit'],
                    'patients_served': h['patients_served'],
                    'patients_lost': h['patients_lost'],
                    'utilization': h['utilization'],
                    'system_served': r['total_served'],
                })
        finally:
            hospital.num_doctors = original
        key = 'system_profit' if objective == 'system' else 'profit'
        best = max(rows, key=lambda x: x[key])
        return {
            'optimal_doctors': best['num_doctors'],
            'max_profit': best[key],
            'optimal_utilization': best['utilization'],
            'objective': objective,
            'all_results': rows,
        }

    def expansion_report(self, num_iterations: int = 100) -> List[Dict]:
        """Network profit and patients served if each hospital adds one doctor."""
        baseline = self.run_simulation(num_iterations)
        report = []
        for name, hospital in self.hospitals.items():
            hospital.num_doctors += 1
            try:
                r = self.run_simulation(num_iterations)
            finally:
                hospital.num_doctors -= 1
            report.append({
                'hospital': name,
                'profit_change': r['system_profit'] - baseline['system_profit'],
                'extra_served': r['total_served'] - baseline['total_served'],
            })
        return sorted(report, key=lambda x: x['profit_change'], reverse=True)

    def find_best_expansion(self, num_iterations: int = 100) -> Optional[str]:
        """Hospital where one more doctor raises network profit the most."""
        report = self.expansion_report(num_iterations)
        return report[0]['hospital'] if report else None

    def siting_report(self, num_iterations: int = 200, num_doctors: Optional[int] = None,
                      local_travel: float = 0.25) -> List[Dict]:
        """What-if test: open a new hospital in each city in turn and re-simulate.

        The new hospital copies the network's typical staffing and prices, sits
        `local_travel` from its city, and reaches other cities over the existing roads.
        """
        if not self.hospitals:
            return []
        template = next(iter(self.hospitals.values()))
        doctors = num_doctors or int(np.median([h.num_doctors for h in self.hospitals.values()]))
        baseline = self.run_simulation(num_iterations)
        report = []
        for city_name in self.cities:
            if city_name in self.hospitals:
                continue
            new_name = f"New@{city_name}"
            self.add_hospital(Hospital(new_name, doctors, template.service_rate,
                                       template.revenue_per_patient, template.cost_per_doctor))
            self.add_connection(city_name, new_name, local_travel)
            try:
                r = self.run_simulation(num_iterations)
            finally:
                self.remove_hospital(new_name)
            report.append({
                'city': city_name,
                'extra_served_per_period': (r['total_served'] - baseline['total_served']) / num_iterations,
                'profit_change': r['system_profit'] - baseline['system_profit'],
            })
        return sorted(report, key=lambda x: x['extra_served_per_period'], reverse=True)

    def suggest_new_hospital_location(self, num_iterations: int = 200) -> Tuple[Optional[str], float]:
        """City where a new hospital would treat the most extra patients per period."""
        report = self.siting_report(num_iterations)
        if not report:
            return None, 0.0
        return report[0]['city'], report[0]['extra_served_per_period']

    # ----- uncertainty and resilience -----

    @staticmethod
    def _t_critical(df: int) -> float:
        """Two-sided 95% Student-t critical value (normal value beyond df=30)."""
        table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
                 8: 2.306, 9: 2.262, 10: 2.228, 12: 2.179, 15: 2.131, 20: 2.086,
                 25: 2.060, 30: 2.042}
        if df <= 0:
            return float('nan')
        if df > 30:
            return 1.960
        key = max(k for k in table if k <= df)
        return table[key]

    def _scale_demand(self, factor: float) -> Dict[str, float]:
        saved = {c: city.lambda_rate for c, city in self.cities.items()}
        for c, city in self.cities.items():
            city.lambda_rate = saved[c] * factor
        return saved

    def _restore_demand(self, saved: Dict[str, float]):
        for c, rate in saved.items():
            self.cities[c].lambda_rate = rate

    def replicate(self, num_iterations: int = 200, replications: int = 20,
                  strategy: str = 'smart', demand_scale: float = 1.0,
                  base_seed: Optional[int] = None) -> Dict:
        """Run independent replications and report means with 95% confidence intervals.

        A single run is one sample path. Replications use seeds base_seed+0..R-1,
        so two configurations evaluated with the same base seed still share
        random numbers (paired comparison), while the spread across seeds gives
        an honest Student-t interval for each output.
        """
        base = self.seed if base_seed is None else base_seed
        saved = self._scale_demand(demand_scale)
        samples = {'service_level': [], 'loss_rate': [], 'unreached_rate': [],
                   'system_profit_per_period': [], 'max_utilization': []}
        try:
            for i in range(replications):
                r = self.run_simulation(num_iterations, strategy=strategy, seed=base + i)
                n = max(r['total_patients'], 1)
                samples['service_level'].append(r['total_served'] / n)
                samples['loss_rate'].append(r['total_lost'] / n)
                samples['unreached_rate'].append(r['total_unreached'] / n)
                samples['system_profit_per_period'].append(r['system_profit'] / num_iterations)
                samples['max_utilization'].append(
                    max((h['utilization'] for h in r['hospitals'].values()), default=0.0))
        finally:
            self._restore_demand(saved)

        t = self._t_critical(replications - 1)
        summary = {}
        for key, xs in samples.items():
            arr = np.asarray(xs, dtype=float)
            mean = float(arr.mean())
            sd = float(arr.std(ddof=1)) if len(arr) > 1 else 0.0
            half = t * sd / math.sqrt(len(arr)) if len(arr) > 1 else 0.0
            summary[key] = {'mean': mean, 'sd': sd, 'ci_low': mean - half,
                            'ci_high': mean + half, 'half_width': half}
        return {'replications': replications, 'periods': num_iterations,
                'demand_scale': demand_scale, 'strategy': strategy,
                'metrics': summary, 'samples': samples}

    def surge_test(self, multipliers=(1.0, 1.2, 1.4, 1.6, 1.8, 2.0),
                   target_service: float = 0.90, num_iterations: int = 200,
                   replications: int = 15, strategy: str = 'smart') -> Dict:
        """Stress-test the network against demand surges (outbreak, disaster, festival).

        Every city's arrival rate is multiplied by each factor in turn. The
        breaking point is the smallest surge whose upper 95% bound on service
        level falls below `target_service`, i.e. the network is confidently
        failing the target there.
        """
        rows = []
        breaking_point = None
        for m in multipliers:
            rep = self.replicate(num_iterations, replications, strategy, demand_scale=m)
            s = rep['metrics']['service_level']
            row = {'multiplier': m, 'service_mean': s['mean'], 'service_low': s['ci_low'],
                   'service_high': s['ci_high'],
                   'loss_mean': rep['metrics']['loss_rate']['mean'],
                   'max_utilization': rep['metrics']['max_utilization']['mean']}
            rows.append(row)
            if breaking_point is None and s['ci_high'] < target_service:
                breaking_point = m
        return {'target_service': target_service, 'rows': rows, 'breaking_point': breaking_point}

    def surge_staffing_plan(self, multiplier: float, target_service: float = 0.90,
                            num_iterations: int = 200, replications: int = 10,
                            max_extra_doctors: int = 30, strategy: str = 'smart') -> Dict:
        """Greedy surge plan: add one doctor at a time where it recovers the most service.

        At each step every hospital is trialled with one extra doctor under the
        surge, using common random numbers, and the best one is kept. Stops when
        mean service level reaches the target or the budget of doctors runs out.
        Staffing is restored afterwards; the plan is returned, not applied.
        """
        original = {h: hosp.num_doctors for h, hosp in self.hospitals.items()}
        added = {h: 0 for h in self.hospitals}
        steps = []
        try:
            current = self.replicate(num_iterations, replications, strategy,
                                     demand_scale=multiplier)['metrics']['service_level']['mean']
            start = current
            while current < target_service and sum(added.values()) < max_extra_doctors:
                best_name, best_level = None, current
                for name, hosp in self.hospitals.items():
                    hosp.num_doctors += 1
                    try:
                        level = self.replicate(num_iterations, replications, strategy,
                                               demand_scale=multiplier)['metrics']['service_level']['mean']
                    finally:
                        hosp.num_doctors -= 1
                    if level > best_level:
                        best_name, best_level = name, level
                if best_name is None:
                    break  # no single doctor helps: the bottleneck is reach, not capacity
                self.hospitals[best_name].num_doctors += 1
                added[best_name] += 1
                current = best_level
                steps.append({'hospital': best_name, 'service_level': current})
        finally:
            for h, n in original.items():
                self.hospitals[h].num_doctors = n
        return {'multiplier': multiplier, 'target_service': target_service,
                'start_service': start, 'final_service': current,
                'extra_doctors': {h: n for h, n in added.items() if n},
                'total_extra': sum(added.values()), 'steps': steps,
                'target_met': current >= target_service}

    def visualize_network(self, results: Dict = None, save_path: str = None):
        """
        Visualize the hospital-city network using NetworkX with custom images.
        
        Args:
            results: Simulation results to color nodes by profit
            save_path: Path to save the figure (optional)
        """
        import os
        from matplotlib.offsetbox import OffsetImage, AnnotationBbox
        from PIL import Image
        
        fig, ax = plt.subplots(figsize=(16, 12))
        
        # Position nodes using spring layout
        pos = nx.spring_layout(self.graph, k=2.5, iterations=50, seed=42)
        
        # Separate cities and hospitals
        city_nodes = [n for n, d in self.graph.nodes(data=True) if d['type'] == 'city']
        hospital_nodes = [n for n, d in self.graph.nodes(data=True) 
                         if d['type'] == 'hospital']
        
        # Draw edges first (so they appear behind nodes)
        edges = self.graph.edges()
        
        # Draw edges with thickness based on travel time (inverse)
        for (u, v) in edges:
            weight = self.graph[u][v]['weight']
            edge_width = max(0.5, 3 / weight)  # Thicker for shorter distances
            ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], 
                   'gray', linewidth=edge_width, alpha=0.4, zorder=1)
            
            # Add edge labels (travel times)
            mid_x = (pos[u][0] + pos[v][0]) / 2
            mid_y = (pos[u][1] + pos[v][1]) / 2
            ax.text(mid_x, mid_y, f'{weight:.1f}', fontsize=8, 
                   bbox=dict(boxstyle='round,pad=0.3', facecolor='white', 
                            edgecolor='gray', alpha=0.8), zorder=2)
        
        # Check if custom images exist
        city_img_path = os.path.join('assets', 'city.png')
        hospital_img_path = os.path.join('assets', 'hospital.png')
        
        use_custom_images = os.path.exists(city_img_path) and os.path.exists(hospital_img_path)
        
        if use_custom_images:
            # Load images
            city_img = Image.open(city_img_path)
            hospital_img = Image.open(hospital_img_path)
            
            # Draw city nodes with images
            for city_name in city_nodes:
                city = self.cities[city_name]
                # Scale image based on population
                zoom = 0.15 + (city.population / 100000) * 0.15  # Scale between 0.15-0.30
                
                imagebox = OffsetImage(city_img, zoom=zoom)
                ab = AnnotationBbox(imagebox, pos[city_name], frameon=False, zorder=3)
                ax.add_artist(ab)
                
                # Add city name below image
                ax.text(pos[city_name][0], pos[city_name][1] - 0.12, city_name,
                       fontsize=10, fontweight='bold', ha='center',
                       bbox=dict(boxstyle='round,pad=0.4', facecolor='lightblue', 
                                edgecolor='blue', alpha=0.8), zorder=4)
                
                # Add population info
                ax.text(pos[city_name][0], pos[city_name][1] - 0.18, 
                       f'Pop: {city.population:,}',
                       fontsize=7, ha='center', style='italic',
                       bbox=dict(boxstyle='round,pad=0.2', facecolor='white', 
                                edgecolor='lightblue', alpha=0.7), zorder=4)
            
            # Draw hospital nodes with images  
            for hospital_name in hospital_nodes:
                hospital = self.hospitals[hospital_name]
                # Scale image based on number of doctors
                zoom = 0.15 + (hospital.num_doctors / 20) * 0.15  # Scale between 0.15-0.30
                
                imagebox = OffsetImage(hospital_img, zoom=zoom)
                ab = AnnotationBbox(imagebox, pos[hospital_name], frameon=False, zorder=3)
                ax.add_artist(ab)
                
                # Determine color based on profit
                if results:
                    profit = results['hospitals'][hospital_name]['profit']
                    if profit > 0:
                        color = 'lightgreen'
                        edge_color = 'green'
                    else:
                        color = 'lightcoral'
                        edge_color = 'red'
                else:
                    color = 'lightyellow'
                    edge_color = 'orange'
                
                # Add hospital name below image
                ax.text(pos[hospital_name][0], pos[hospital_name][1] - 0.12, hospital_name,
                       fontsize=10, fontweight='bold', ha='center',
                       bbox=dict(boxstyle='round,pad=0.4', facecolor=color, 
                                edgecolor=edge_color, alpha=0.9), zorder=4)
                
                # Add hospital info
                info_text = f'{hospital.num_doctors} doctors'
                if results:
                    profit = results['hospitals'][hospital_name]['profit']
                    info_text += f'\nProfit: ${profit:,.0f}'
                
                ax.text(pos[hospital_name][0], pos[hospital_name][1] - 0.20, info_text,
                       fontsize=7, ha='center', style='italic',
                       bbox=dict(boxstyle='round,pad=0.2', facecolor='white', 
                                edgecolor=edge_color, alpha=0.8), zorder=4)
        
        else:
            # Fallback to basic visualization if images not found
            print("Warning: Custom images not found in assets folder, using basic visualization")
            
            # Node sizes based on population/doctors
            city_sizes = [self.cities[n].population / 10 for n in city_nodes]
            hospital_sizes = [self.hospitals[n].num_doctors * 300 for n in hospital_nodes]
            
            # Node colors based on profit (for hospitals)
            if results:
                hospital_colors = []
                for h_name in hospital_nodes:
                    profit = results['hospitals'][h_name]['profit']
                    hospital_colors.append(profit)
                
                # Normalize colors
                vmin = min(hospital_colors) if hospital_colors else 0
                vmax = max(hospital_colors) if hospital_colors else 1
            else:
                hospital_colors = 'lightcoral'
                vmin, vmax = 0, 1
            
            # Draw cities (blue)
            nx.draw_networkx_nodes(self.graph, pos, nodelist=city_nodes,
                                  node_size=city_sizes, node_color='skyblue',
                                  alpha=0.8, label='Cities', ax=ax)
            
            # Draw hospitals (colored by profit)
            if results and isinstance(hospital_colors, list):
                nodes = nx.draw_networkx_nodes(self.graph, pos, nodelist=hospital_nodes,
                                              node_size=hospital_sizes, 
                                              node_color=hospital_colors,
                                              cmap='RdYlGn', vmin=vmin, vmax=vmax,
                                              alpha=0.9, label='Hospitals', ax=ax)
                plt.colorbar(nodes, label='Profit ($)', ax=ax)
            else:
                nx.draw_networkx_nodes(self.graph, pos, nodelist=hospital_nodes,
                                      node_size=hospital_sizes, node_color='lightcoral',
                                      alpha=0.9, label='Hospitals', ax=ax)
            
            # Labels
            nx.draw_networkx_labels(self.graph, pos, font_size=9, font_weight='bold', ax=ax)
        
        # Title and legend
        title = "CareFlow network: travel times, staffing and profit"
        ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
        
        # Add legend
        from matplotlib.lines import Line2D
        legend_elements = [
            Line2D([0], [0], marker='o', color='w', markerfacecolor='skyblue', 
                  markersize=10, label='Cities'),
            Line2D([0], [0], marker='s', color='w', markerfacecolor='lightcoral', 
                  markersize=10, label='Hospitals'),
            Line2D([0], [0], color='gray', linewidth=2, label='Travel Routes')
        ]
        ax.legend(handles=legend_elements, loc='upper left', fontsize=10)
        
        ax.axis('off')
        ax.set_aspect('equal')
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight', facecolor='white')
        
        return fig
    
    def plot_analysis(self, results: Dict, save_path: str = None):
        """
        Create comprehensive analysis plots.
        
        Args:
            results: Simulation results
            save_path: Path to save the figure (optional)
        """
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        
        hospital_names = list(results['hospitals'].keys())
        
        # 1. Patients served vs lost
        ax1 = axes[0, 0]
        served = [results['hospitals'][h]['patients_served'] for h in hospital_names]
        lost = [results['hospitals'][h]['patients_lost'] for h in hospital_names]
        
        x = np.arange(len(hospital_names))
        width = 0.35
        
        ax1.bar(x - width/2, served, width, label='Served', color='green', alpha=0.7)
        ax1.bar(x + width/2, lost, width, label='Lost', color='red', alpha=0.7)
        ax1.set_xlabel('Hospital', fontweight='bold')
        ax1.set_ylabel('Number of Patients', fontweight='bold')
        ax1.set_title('Patients Served vs Lost', fontsize=12, fontweight='bold')
        ax1.set_xticks(x)
        ax1.set_xticklabels(hospital_names, rotation=45, ha='right')
        ax1.legend()
        ax1.grid(axis='y', alpha=0.3)
        
        # 2. Average waiting time
        ax2 = axes[0, 1]
        wait_times = [results['hospitals'][h]['average_wait_time'] for h in hospital_names]
        
        colors = ['green' if wt < 1.5 else 'orange' if wt < 2.5 else 'red' 
                 for wt in wait_times]
        ax2.bar(hospital_names, wait_times, color=colors, alpha=0.7)
        ax2.set_xlabel('Hospital', fontweight='bold')
        ax2.set_ylabel('Average Wait Time', fontweight='bold')
        ax2.set_title('Average Patient Wait Time', fontsize=12, fontweight='bold')
        ax2.tick_params(axis='x', rotation=45)
        ax2.grid(axis='y', alpha=0.3)
        
        # 3. Profit by hospital
        ax3 = axes[1, 0]
        profits = [results['hospitals'][h]['profit'] for h in hospital_names]
        
        colors = ['green' if p > 0 else 'red' for p in profits]
        ax3.bar(hospital_names, profits, color=colors, alpha=0.7)
        ax3.axhline(y=0, color='black', linestyle='-', linewidth=0.8)
        ax3.set_xlabel('Hospital', fontweight='bold')
        ax3.set_ylabel('Profit ($)', fontweight='bold')
        ax3.set_title('Profit by Hospital', fontsize=12, fontweight='bold')
        ax3.tick_params(axis='x', rotation=45)
        ax3.grid(axis='y', alpha=0.3)
        
        # 4. Utilization rates
        ax4 = axes[1, 1]
        utilizations = [results['hospitals'][h]['utilization'] for h in hospital_names]
        
        colors = ['green' if 0.6 <= u <= 0.85 else 'orange' if u < 0.6 else 'red' 
                 for u in utilizations]
        ax4.bar(hospital_names, utilizations, color=colors, alpha=0.7)
        ax4.axhline(y=0.8, color='blue', linestyle='--', linewidth=1, label='Target (0.8)')
        ax4.axhline(y=1.0, color='red', linestyle='--', linewidth=1, label='Unstable (1.0)')
        ax4.set_xlabel('Hospital', fontweight='bold')
        ax4.set_ylabel('Utilization (ρ)', fontweight='bold')
        ax4.set_title('Hospital Utilization Rates', fontsize=12, fontweight='bold')
        ax4.tick_params(axis='x', rotation=45)
        ax4.legend()
        ax4.grid(axis='y', alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig


def create_example_scenario():
    """Create an example scenario for demonstration."""
    
    # Initialize simulator
    sim = HospitalSimulator(time_threshold=3.0, travel_time_limit=4.0)
    
    # Create cities
    cities = [
        City("City_A", population=50000, arrival_constant=0.0008),
        City("City_B", population=30000, arrival_constant=0.0008),
        City("City_C", population=40000, arrival_constant=0.0008),
        City("City_D", population=25000, arrival_constant=0.0008),
        City("City_E", population=35000, arrival_constant=0.0008),
    ]
    
    for city in cities:
        sim.add_city(city)
    
    # Create hospitals
    hospitals = [
        Hospital("Hospital_1", num_doctors=12, service_rate=5.0,
                revenue_per_patient=200, cost_per_doctor=600),
        Hospital("Hospital_2", num_doctors=9, service_rate=5.0,
                revenue_per_patient=200, cost_per_doctor=600),
        Hospital("Hospital_3", num_doctors=14, service_rate=5.0,
                revenue_per_patient=200, cost_per_doctor=600),
    ]
    
    for hospital in hospitals:
        sim.add_hospital(hospital)
    
    # Connect cities to hospitals (travel times)
    connections = [
        ("City_A", "Hospital_1", 0.5),
        ("City_A", "Hospital_2", 2.0),
        ("City_B", "Hospital_1", 1.5),
        ("City_B", "Hospital_2", 0.8),
        ("City_C", "Hospital_2", 1.2),
        ("City_C", "Hospital_3", 0.6),
        ("City_D", "Hospital_3", 1.0),
        ("City_E", "Hospital_1", 3.5),
        ("City_E", "Hospital_3", 1.8),
    ]
    
    for c1, c2, time in connections:
        sim.add_connection(c1, c2, time)
    
    return sim


def main(out_dir: str = "docs"):
    """Run the example scenario and write the figures used in the README."""
    import os
    os.makedirs(out_dir, exist_ok=True)
    sim = create_example_scenario()
    periods = 1000

    print("CareFlow: Poisson arrivals and M/M/s queues on a city-hospital network")
    print(f"{len(sim.cities)} cities, {len(sim.hospitals)} hospitals, {periods} periods, seed {sim.seed}\n")

    for strategy in ("nearest", "least_crowded", "smart"):
        r = sim.run_simulation(periods, strategy=strategy)
        n = r['total_patients']
        print(f"{strategy:>14}: served {r['total_served'] / n:6.1%}  lost {r['total_lost'] / n:6.1%}  "
              f"unreached {r['total_unreached'] / n:6.1%}  network profit ${r['system_profit']:,.0f}")

    results = sim.run_simulation(periods, strategy='smart')
    print("\nPer hospital (smart routing):")
    for name, h in results['hospitals'].items():
        print(f"  {name}: {sim.hospitals[name].num_doctors} doctors, rho={h['utilization']:.2f}, "
              f"served {h['patients_served']}, lost {h['patients_lost']}, profit ${h['profit']:,.0f}")

    opt = sim.optimize_staffing("Hospital_1", num_iterations=500, min_doctors=6, max_doctors=22)
    print(f"\nBest staffing at Hospital_1: {opt['optimal_doctors']} doctors "
          f"(utilization {opt['optimal_utilization']:.2f}, profit ${opt['max_profit']:,.0f} over 500 periods)")

    print("\nAdding one doctor (network profit change over 500 periods):")
    for row in sim.expansion_report(500):
        print(f"  {row['hospital']}: {row['profit_change']:+,.0f}  ({row['extra_served']:+d} patients served)")

    print("\nOpening a new hospital (extra patients served per period):")
    for row in sim.siting_report(500):
        print(f"  {row['city']}: {row['extra_served_per_period']:+.2f}")

    sim.visualize_network(results, save_path=os.path.join(out_dir, "network.png"))
    sim.plot_analysis(results, save_path=os.path.join(out_dir, "analysis.png"))

    fig, ax1 = plt.subplots(figsize=(9, 5))
    xs = [r['num_doctors'] for r in opt['all_results']]
    ax1.plot(xs, [r['profit'] for r in opt['all_results']], 'o-', color='#0b7a75', label='Hospital_1 profit')
    ax1.axvline(opt['optimal_doctors'], color='#d62839', ls='--', label=f"best: {opt['optimal_doctors']} doctors")
    ax1.set_xlabel('Doctors at Hospital_1')
    ax1.set_ylabel('Profit over 500 periods ($)')
    ax2 = ax1.twinx()
    ax2.plot(xs, [r['utilization'] for r in opt['all_results']], 's:', color='#555', label='utilization')
    ax2.set_ylabel('Utilization rho')
    ax1.legend(loc='upper right')
    ax1.set_title('Staffing sweep on identical simulated demand')
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "staffing.png"), dpi=150)
    plt.close(fig)

    rep = sim.replicate(500, replications=20)
    s = rep['metrics']['service_level']
    print(f"\nSmart routing over 20 replications: service level {s['mean']:.1%} "
          f"(95% CI {s['ci_low']:.1%} to {s['ci_high']:.1%})")

    stress = sim.surge_test(multipliers=(1.0, 1.2, 1.4, 1.6, 1.8, 2.0), target_service=0.90)
    print("\nDemand surge stress test (target 90% treated):")
    for row in stress['rows']:
        print(f"  {row['multiplier']:.1f}x demand: {row['service_mean']:6.1%} "
              f"[{row['service_low']:.1%}, {row['service_high']:.1%}]")
    bp = stress['breaking_point']
    print(f"  breaking point: {bp}x" if bp else "  target met at every level")
    if bp:
        plan = sim.surge_staffing_plan(bp, 0.90)
        extra = ", ".join(f"{h} +{n}" for h, n in plan['extra_doctors'].items())
        print(f"  surge plan at {bp}x: {plan['start_service']:.1%} -> {plan['final_service']:.1%} "
              f"with {plan['total_extra']} extra doctors ({extra})")

    fig, ax = plt.subplots(figsize=(9, 5))
    xs = [r['multiplier'] for r in stress['rows']]
    ax.plot(xs, [r['service_mean'] for r in stress['rows']], 'o-', color='#0b7a75', label='mean service level')
    ax.fill_between(xs, [r['service_low'] for r in stress['rows']],
                    [r['service_high'] for r in stress['rows']], color='#0b7a75', alpha=0.25, label='95% CI')
    ax.axhline(0.90, color='#d62839', ls='--', label='90% target')
    if bp:
        ax.axvline(bp, color='#555', ls=':', label=f'breaking point {bp}x')
    ax.set_xlabel('Demand multiplier (all cities)')
    ax.set_ylabel('Share of patients treated')
    ax.set_title('Surge stress test: 15 replications per level')
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "surge.png"), dpi=150)
    plt.close(fig)
    print(f"\nFigures written to {out_dir}/")


if __name__ == "__main__":
    main()

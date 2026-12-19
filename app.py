"""
CareFlow: Streamlit interface for the hospital staffing and siting simulator.

Interactive web interface for configuring and running hospital simulations.
"""

import streamlit as st
import pandas as pd
import numpy as np
from simulator import City, Hospital, HospitalSimulator
import matplotlib.pyplot as plt
import io


# Page configuration
st.set_page_config(
    page_title="CareFlow",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        padding: 1rem 0;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .success-metric {
        color: #28a745;
        font-weight: bold;
    }
    .warning-metric {
        color: #ffc107;
        font-weight: bold;
    }
    .danger-metric {
        color: #dc3545;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize session state variables."""
    if 'simulator' not in st.session_state:
        st.session_state.simulator = None
    if 'results' not in st.session_state:
        st.session_state.results = None
    if 'cities' not in st.session_state:
        st.session_state.cities = []
    if 'hospitals' not in st.session_state:
        st.session_state.hospitals = []


def create_simulator_from_inputs(cities_data, hospitals_data, connections_data,
                                 time_threshold, travel_limit):
    """Create simulator from user inputs."""
    sim = HospitalSimulator(time_threshold=time_threshold, 
                           travel_time_limit=travel_limit)
    
    # Add cities
    for _, row in cities_data.iterrows():
        city = City(row['name'], int(row['population']), float(row['arrival_constant']))
        sim.add_city(city)
    
    # Add hospitals
    for _, row in hospitals_data.iterrows():
        hospital = Hospital(
            row['name'],
            int(row['num_doctors']),
            float(row['service_rate']),
            float(row['revenue_per_patient']),
            float(row['cost_per_doctor'])
        )
        sim.add_hospital(hospital)
    
    # Add connections
    for _, row in connections_data.iterrows():
        sim.add_connection(row['from'], row['to'], float(row['travel_time']))
    
    return sim


def main():
    """Main Streamlit application."""
    initialize_session_state()
    
    # Header
    st.markdown('<div class="main-header">CareFlow</div>', 
                unsafe_allow_html=True)
    st.markdown("### Hospital staffing and siting with Poisson arrivals and M/M/s queues")
    st.divider()
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Load example or custom
        setup_mode = st.radio("Setup Mode", ["Use Example Scenario", "Custom Configuration"])
        
        if setup_mode == "Use Example Scenario":
            if st.button("Load Example", type="primary"):
                from simulator import create_example_scenario
                st.session_state.simulator = create_example_scenario()
                st.success("✅ Example scenario loaded!")
        
        st.divider()
        
        # Simulation parameters
        st.subheader("Simulation Parameters")
        
        seed = st.number_input("Random seed", min_value=0, max_value=10_000, value=42,
                               help="Same seed, same patients: lets you compare settings fairly")

        num_iterations = st.slider("Number of Periods", 
                                   min_value=100, max_value=2000, 
                                   value=1000, step=100,
                                   help="Number of time periods to simulate")
        
        time_threshold = st.slider("Time Threshold", 
                                   min_value=1.0, max_value=10.0, 
                                   value=3.0, step=0.5,
                                   help="Max acceptable total time before patient leaves")
        
        travel_limit = st.slider("Travel Time Limit", 
                                min_value=1.0, max_value=10.0, 
                                value=4.0, step=0.5,
                                help="Max travel time patients will accept")
        
        strategy = st.selectbox("Patient Routing Strategy",
                               ["smart", "nearest", "least_crowded"],
                               help="How patients choose hospitals")
        
        st.divider()
        
        # Run simulation button
        if st.button("▶️ Run Simulation", type="primary", width='stretch'):
            if st.session_state.simulator is not None:
                with st.spinner("Running simulation..."):
                    # Update parameters
                    st.session_state.simulator.time_threshold = time_threshold
                    st.session_state.simulator.travel_time_limit = travel_limit
                    st.session_state.simulator.seed = int(seed)
                    
                    # Run simulation
                    results = st.session_state.simulator.run_simulation(
                        num_iterations=num_iterations,
                        strategy=strategy
                    )
                    st.session_state.results = results
                st.success("✅ Simulation complete!")
            else:
                st.error("❌ Please load a scenario first!")
    
    # Main content area
    if setup_mode == "Custom Configuration":
        st.header("📋 Custom Configuration")
        
        tab1, tab2, tab3 = st.tabs(["Cities", "Hospitals", "Connections"])
        
        with tab1:
            st.subheader("Define Cities")
            
            num_cities = st.number_input("Number of Cities", min_value=1, max_value=20, value=3)
            
            cities_data = []
            for i in range(num_cities):
                col1, col2, col3 = st.columns(3)
                with col1:
                    name = st.text_input(f"City {i+1} Name", value=f"City_{chr(65+i)}", key=f"city_name_{i}")
                with col2:
                    pop = st.number_input(f"Population", min_value=1000, max_value=1000000, 
                                        value=30000, step=5000, key=f"city_pop_{i}")
                with col3:
                    arrival = st.number_input(f"Arrival Constant", min_value=0.0001, max_value=0.01,
                                            value=0.0008, step=0.0001, format="%.4f", 
                                            key=f"city_arrival_{i}")
                cities_data.append({'name': name, 'population': pop, 'arrival_constant': arrival})
            
            st.session_state.cities = pd.DataFrame(cities_data)
        
        with tab2:
            st.subheader("Define Hospitals")
            
            num_hospitals = st.number_input("Number of Hospitals", min_value=1, max_value=10, value=2)
            
            hospitals_data = []
            for i in range(num_hospitals):
                col1, col2, col3, col4, col5 = st.columns(5)
                with col1:
                    name = st.text_input(f"Hospital {i+1}", value=f"Hospital_{i+1}", key=f"hosp_name_{i}")
                with col2:
                    doctors = st.number_input(f"Doctors", min_value=1, max_value=50, 
                                             value=5, key=f"hosp_doctors_{i}")
                with col3:
                    service_rate = st.number_input(f"Service Rate μ", min_value=0.1, max_value=20.0,
                                                  value=5.0, step=0.5, key=f"hosp_service_{i}")
                with col4:
                    revenue = st.number_input(f"Revenue/Patient", min_value=10, max_value=5000,
                                            value=200, step=10, key=f"hosp_revenue_{i}")
                with col5:
                    cost = st.number_input(f"Cost/Doctor per period", min_value=10, max_value=50000,
                                         value=600, step=50, key=f"hosp_cost_{i}")
                
                hospitals_data.append({
                    'name': name, 'num_doctors': doctors, 'service_rate': service_rate,
                    'revenue_per_patient': revenue, 'cost_per_doctor': cost
                })
            
            st.session_state.hospitals = pd.DataFrame(hospitals_data)
        
        with tab3:
            st.subheader("Define Connections (Travel Times)")
            
            st.info("Connect cities to hospitals with travel times")
            
            num_connections = st.number_input("Number of Connections", min_value=1, max_value=50, value=5)
            
            connections_data = []
            for i in range(num_connections):
                col1, col2, col3 = st.columns(3)
                with col1:
                    from_node = st.text_input(f"From (City)", value=f"City_A", key=f"conn_from_{i}")
                with col2:
                    to_node = st.text_input(f"To (Hospital)", value=f"Hospital_1", key=f"conn_to_{i}")
                with col3:
                    travel_time = st.number_input(f"Travel Time", min_value=0.1, max_value=20.0,
                                                 value=1.0, step=0.1, key=f"conn_time_{i}")
                
                connections_data.append({'from': from_node, 'to': to_node, 'travel_time': travel_time})
            
            connections_df = pd.DataFrame(connections_data)
            
            if st.button("Create Simulator from Configuration", type="primary"):
                try:
                    sim = create_simulator_from_inputs(
                        st.session_state.cities,
                        st.session_state.hospitals,
                        connections_df,
                        time_threshold,
                        travel_limit
                    )
                    st.session_state.simulator = sim
                    st.success("✅ Simulator created successfully!")
                except Exception as e:
                    st.error(f"❌ Error creating simulator: {str(e)}")
    
    # Results display
    if st.session_state.results is not None:
        st.divider()
        st.header("📊 Simulation Results")
        
        results = st.session_state.results
        
        # Summary metrics
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.metric("Total Patients Generated", f"{results['total_patients']:.0f}")
        with col5:
            st.metric("No Hospital in Reach", results.get('total_unreached', 0))
        with col2:
            st.metric("Patients Served", results['total_served'],
                     delta=f"{results['total_served']/results['total_patients']*100:.1f}%")
        with col3:
            st.metric("Patients Lost", results['total_lost'],
                     delta=f"-{results['total_lost']/results['total_patients']*100:.1f}%",
                     delta_color="inverse")
        with col4:
            total_profit = sum(h['profit'] for h in results['hospitals'].values())
            st.metric("Total Profit", f"${total_profit:,.0f}",
                     delta="Positive" if total_profit > 0 else "Negative")
        
        st.divider()
        
        # Hospital details table
        st.subheader("🏥 Hospital Performance")
        
        hospitals_df = pd.DataFrame([
            {
                'Hospital': name,
                'Doctors': st.session_state.simulator.hospitals[name].num_doctors,
                'Patients Arrived': stats['patients_arrived'],
                'Patients Served': stats['patients_served'],
                'Patients Lost': stats['patients_lost'],
                'Avg Wait Time': f"{stats['average_wait_time']:.2f}",
                'Utilization (ρ)': f"{stats['utilization']:.2f}",
                'Profit': f"${stats['profit']:,.0f}"
            }
            for name, stats in results['hospitals'].items()
        ])
        
        st.dataframe(hospitals_df, width='stretch', hide_index=True)
        
        # Visualizations
        st.divider()
        st.subheader("📈 Visualizations")
        
        viz_tab1, viz_tab2, viz_tab3, viz_tab4 = st.tabs(["Network Graph", "Analysis Charts", "Optimization", "Surge Stress Test"])
        
        with viz_tab1:
            st.write("**Hospital-City Network**")
            fig = st.session_state.simulator.visualize_network(results)
            st.pyplot(fig)
            plt.close()
        
        with viz_tab2:
            st.write("**Performance Analysis**")
            fig = st.session_state.simulator.plot_analysis(results)
            st.pyplot(fig)
            plt.close()
        
        with viz_tab3:
            st.write("**Optimization Analysis**")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**Staffing Optimization**")
                hospital_to_optimize = st.selectbox(
                    "Select Hospital",
                    list(st.session_state.simulator.hospitals.keys())
                )
                
                min_docs = st.number_input("Min Doctors", 1, 20, 1)
                max_docs = st.number_input("Max Doctors", 1, 30, 15)
                
                if st.button("Optimize Staffing"):
                    with st.spinner("Optimizing..."):
                        opt_results = st.session_state.simulator.optimize_staffing(
                            hospital_to_optimize,
                            num_iterations=500,
                            min_doctors=min_docs,
                            max_doctors=max_docs
                        )
                    
                    st.success(f"✅ Optimal Doctors: {opt_results['optimal_doctors']}")
                    st.info(f"💰 Maximum Profit: ${opt_results['max_profit']:,.2f}")
                    
                    # Plot profit vs doctors
                    fig, ax = plt.subplots(figsize=(10, 6))
                    doctors = [r['num_doctors'] for r in opt_results['all_results']]
                    profits = [r['profit'] for r in opt_results['all_results']]
                    
                    ax.plot(doctors, profits, 'o-', linewidth=2, markersize=8)
                    ax.axvline(x=opt_results['optimal_doctors'], color='red', 
                              linestyle='--', linewidth=2,
                              label=f"Optimal: {opt_results['optimal_doctors']}")
                    ax.set_xlabel('Number of Doctors', fontweight='bold')
                    ax.set_ylabel('Profit ($)', fontweight='bold')
                    ax.set_title(f'Profit vs Doctors ({hospital_to_optimize})', 
                                fontweight='bold')
                    ax.grid(True, alpha=0.3)
                    ax.legend()
                    
                    st.pyplot(fig)
                    plt.close()
            
            with col2:
                st.write("**Expansion & Location Recommendations**")
                
                if st.button("Find Best Expansion"):
                    with st.spinner("Analyzing..."):
                        report = st.session_state.simulator.expansion_report(500)
                    st.success(f"🎯 Best hospital to expand: **{report[0]['hospital']}**")
                    st.dataframe(pd.DataFrame(report).rename(columns={
                        'hospital': 'Hospital', 'profit_change': 'Network profit change',
                        'extra_served': 'Extra patients served'}), hide_index=True)
                    st.caption("Each row adds one doctor and re-runs the same simulated demand.")
                
                st.divider()
                
                if st.button("Suggest New Hospital Location"):
                    with st.spinner("Testing a new hospital in each city..."):
                        report = st.session_state.simulator.siting_report(300)
                    if report:
                        st.success(f"📍 Suggested location: **{report[0]['city']}**")
                        st.dataframe(pd.DataFrame(report).rename(columns={
                            'city': 'City', 'extra_served_per_period': 'Extra patients served per period',
                            'profit_change': 'Network profit change'}), hide_index=True)
                        st.caption("Each row opens a hospital in that city and re-runs the same simulated demand.")
                    else:
                        st.warning("No suitable location found")
        
        with viz_tab4:
            st.write("**Demand surge stress test**")
            st.caption("Multiplies every city's arrival rate, runs independent replications "
                       "and reports service level with 95% confidence intervals.")
            c1, c2, c3 = st.columns(3)
            max_surge = c1.slider("Largest surge (x normal demand)", 1.2, 3.0, 2.0, 0.1)
            target = c2.slider("Service-level target", 0.50, 0.99, 0.90, 0.01)
            reps = c3.number_input("Replications per level", 5, 40, 10)
            if st.button("Run Stress Test"):
                mults = [round(x, 2) for x in np.linspace(1.0, max_surge, 6)]
                with st.spinner("Running replications at each surge level..."):
                    stress = st.session_state.simulator.surge_test(
                        multipliers=mults, target_service=target,
                        num_iterations=200, replications=int(reps), strategy=strategy)
                st.session_state.stress = stress
            stress = st.session_state.get('stress')
            if stress:
                rows = stress['rows']
                fig, ax = plt.subplots(figsize=(9, 4.5))
                xs = [r['multiplier'] for r in rows]
                ax.plot(xs, [r['service_mean'] for r in rows], 'o-', color='#0b7a75', label='mean service level')
                ax.fill_between(xs, [r['service_low'] for r in rows], [r['service_high'] for r in rows],
                                color='#0b7a75', alpha=0.25, label='95% CI')
                ax.axhline(stress['target_service'], color='#d62839', ls='--', label='target')
                ax.set_xlabel('Demand multiplier'); ax.set_ylabel('Share of patients treated')
                ax.grid(alpha=0.3); ax.legend()
                st.pyplot(fig); plt.close()
                bp = stress['breaking_point']
                if bp:
                    st.warning(f"The network falls confidently below target at **{bp}x** normal demand.")
                    if st.button(f"Plan surge staffing for {bp}x"):
                        with st.spinner("Adding doctors one at a time where they help most..."):
                            plan = st.session_state.simulator.surge_staffing_plan(
                                bp, stress['target_service'], strategy=strategy)
                        msg = ", ".join(f"{h}: +{n}" for h, n in plan['extra_doctors'].items()) or "none"
                        (st.success if plan['target_met'] else st.error)(
                            f"Service {plan['start_service']:.1%} → {plan['final_service']:.1%} "
                            f"with {plan['total_extra']} extra doctors ({msg}).")
                else:
                    st.success("The network meets the target at every surge level tested.")

        # Download data
        st.divider()
        st.subheader("💾 Download Results")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # CSV export
            csv = hospitals_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Results (CSV)",
                data=csv,
                file_name="hospital_results.csv",
                mime="text/csv"
            )
        
        with col2:
            # Network graph download
            buf = io.BytesIO()
            fig = st.session_state.simulator.visualize_network(results)
            fig.savefig(buf, format='png', dpi=300, bbox_inches='tight')
            buf.seek(0)
            
            st.download_button(
                label="📥 Download Network Graph (PNG)",
                data=buf,
                file_name="network_graph.png",
                mime="image/png"
            )
            plt.close()
    
    else:
        # Welcome message
        st.info("""
        👋 **Welcome to the Hospital Resource & Location Optimizer!**
        
        This simulator uses:
        - **Poisson Distribution** for patient arrivals
        - **M/M/s Queueing Theory** for hospital modeling
        - **Network Analysis** for patient routing
        - **Optimization Algorithms** for resource allocation
        
        **To get started:**
        1. Use the sidebar to load the example scenario or create custom configuration
        2. Adjust simulation parameters
        3. Click "Run Simulation"
        4. Explore results and optimization recommendations
        """)
        
        st.divider()
        
        st.subheader("📚 Key Concepts")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            **Queueing Model (M/M/s)**
            - M/M/s = Markovian arrivals / Markovian service / s servers
            - **λ (lambda)**: Arrival rate (patients/time)
            - **μ (mu)**: Service rate (patients/time/doctor)
            - **s**: Number of servers (doctors)
            - **ρ (rho)**: Utilization = λ / (s × μ)
            """)
        
        with col2:
            st.markdown("""
            **Performance Metrics**
            - **Wq**: Average wait time in queue
            - **W**: Average total time in system
            - **Lq**: Average queue length
            - **Profit**: Revenue - Cost
            - Target utilization: 0.6 - 0.85
            """)


if __name__ == "__main__":
    main()

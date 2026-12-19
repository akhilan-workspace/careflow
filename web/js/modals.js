// Modal handlers - Add to end of game.js or create separate file

// Parameter info data
const parameterInfo = {
    population: {
        title: "City Population",
        description: `
            <p><strong>What it is:</strong> The number of people living in a city.</p>
            <p><strong>How it works:</strong> Higher population generates more patients using the Poisson distribution.</p>
            <p><strong>Formula:</strong> λ = Population × Arrival Constant</p>
            <p><strong>Range:</strong> 10,000 - 100,000</p>
            <p><strong>Effect:</strong> More population = More patients = Higher demand for hospitals</p>
        `
    },
    arrival: {
        title: "Arrival Constant (k)",
        description: `
            <p><strong>What it is:</strong> The rate at which each person becomes a patient.</p>
            <p><strong>How it works:</strong> Multiplied by population to get arrival rate λ (lambda).</p>
            <p><strong>Formula:</strong> λ = Population × k</p>
            <p><strong>Range:</strong> 0.0001 - 0.002</p>
            <p><strong>Effect:</strong> Higher k = More patients generated per period</p>
        `
    },
    doctors: {
        title: "Doctors per Hospital",
        description: `
            <p><strong>What it is:</strong> Number of servers (doctors) in an M/M/s queue.</p>
            <p><strong>How it works:</strong> More doctors = More capacity to serve patients</p>
            <p><strong>Formula:</strong> Utilization ρ = λ / (s × μ) where s = doctors</p>
            <p><strong>Range:</strong> 1 - 20</p>
            <p><strong>Effect:</strong> More doctors = Shorter wait times BUT higher costs</p>
        `
    },
    service: {
        title: "Service Rate (μ)",
        description: `
            <p><strong>What it is:</strong> Number of patients one doctor can serve per time period.</p>
            <p><strong>How it works:</strong> Higher μ = Faster service per doctor</p>
            <p><strong>Formula:</strong> Total capacity = s × μ (doctors × service rate)</p>
            <p><strong>Range:</strong> 1.0 - 10.0 patients/period/doctor</p>
            <p><strong>Effect:</strong> Higher μ = Shorter wait times, higher throughput</p>
        `
    },
    revenue: {
        title: "Revenue per Patient",
        description: `
            <p><strong>What it is:</strong> Income earned from serving each patient.</p>
            <p><strong>How it works:</strong> Total revenue = Patients served × Revenue per patient</p>
            <p><strong>Formula:</strong> Profit = (Patients × Revenue) - (Doctors × Cost)</p>
            <p><strong>Range:</strong> $50 - $500</p>
            <p><strong>Effect:</strong> Higher revenue = More profit per patient served</p>
        `
    },
    cost: {
        title: "Cost per Doctor",
        description: `
            <p><strong>What it is:</strong> Fixed cost of hiring one doctor.</p>
            <p><strong>How it works:</strong> Total cost = Doctors × Cost per doctor</p>
            <p><strong>Formula:</strong> Profit = Revenue - (s × Cost) where s = doctors</p>
            <p><strong>Range:</strong> $1,000 - $10,000</p>
            <p><strong>Effect:</strong> Higher cost = Need more patients to be profitable</p>
        `
    },
    threshold: {
        title: "Time Threshold",
        description: `
            <p><strong>What it is:</strong> Maximum acceptable total time for patients.</p>
            <p><strong>How it works:</strong> Patients leave if: Travel + Queue + Service > Threshold</p>
            <p><strong>Formula:</strong> Total time = Travel time + Wq + (1/μ)</p>
            <p><strong>Range:</strong> 1.0 - 10.0 time units</p>
            <p><strong>Effect:</strong> Lower threshold = More patients lost, stricter service requirements</p>
        `
    },
    travel: {
        title: "Travel Time Limit",
        description: `
            <p><strong>What it is:</strong> Maximum acceptable travel distance to hospital.</p>
            <p><strong>How it works:</strong> Patients won't travel to hospitals beyond this limit.</p>
            <p><strong>Formula:</strong> Distance calculated using Euclidean distance / 50</p>
            <p><strong>Range:</strong> 5.0 - 20.0 units</p>
            <p><strong>Effect:</strong> Lower limit = Fewer hospital choices, more patients lost</p>
        `
    }
};

// Add click handlers for info icons - append to existing game.js setupEventListeners()
document.querySelectorAll('.info-icon').forEach(icon => {
    icon.addEventListener('click', (e) => {
        e.stopPropagation();
        const param = icon.dataset.param;
        if (parameterInfo[param]) {
            document.getElementById('modalTitle').textContent = parameterInfo[param].title;
            document.getElementById('modalDescription').innerHTML = parameterInfo[param].description;
            document.getElementById('paramInfoModal').classList.add('show');
        }
    });
});

// Close modal handlers
document.querySelector('.close-modal').addEventListener('click', () => {
    document.getElementById('paramInfoModal').classList.remove('show');
});

document.querySelector('.close-modal-edge').addEventListener('click', () => {
    document.getElementById('edgeModal').classList.remove('show');
});

// Click outside to close
window.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal')) {
        e.target.classList.remove('show');
    }
});

// Add to game.js - edge click detection (add to handleClick method)
// Check if clicking on an edge/connection
function getConnectionAt(x, y) {
    for (const conn of game.simulation.connections) {
        const city = game.simulation.cities.get(conn.cityId);
        const hospital = game.simulation.hospitals.get(conn.hospitalId);
        if (!city || !hospital) continue;

        // Check if point is near line
        const dist = distanceToLine(x, y, city.x, city.y, hospital.x, hospital.y);
        if (dist < 10) { // 10px tolerance
            return conn;
        }
    }
    return null;
}

function distanceToLine(px, py, x1, y1, x2, y2) {
    const A = px - x1;
    const B = py - y1;
    const C = x2 - x1;
    const D = y2 - y1;
    const dot = A * C + B * D;
    const lenSq = C * C + D * D;
    let param = -1;
    if (lenSq != 0) param = dot / lenSq;
    let xx, yy;
    if (param < 0) {
        xx = x1;
        yy = y1;
    } else if (param > 1) {
        xx = x2;
        yy = y2;
    } else {
        xx = x1 + param * C;
        yy = y1 + param * D;
    }
    const dx = px - xx;
    const dy = py - yy;
    return Math.sqrt(dx * dx + dy * dy);
}

console.log('Modal handlers loaded!');

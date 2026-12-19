// Simulation Engine for Hospital Optimizer Game

class SimulationEngine {
    constructor() {
        this.cities = new Map();
        this.hospitals = new Map();
        this.connections = [];
        this.particles = []; // Visual patient particles
        this.isRunning = false;
        this.speed = 1;
        this.iteration = 0;

        // Statistics
        this.stats = {
            totalPatients: 0,
            patientsServed: 0,
            patientsLost: 0,
            totalProfit: 0
        };

        // Parameters
        this.params = {
            arrivalConstant: 0.0008,
            serviceRate: 5.0,
            revenuePerPatient: 200,
            costPerDoctor: 600, // per period
            timeThreshold: 3.0,
            travelLimit: 10.0
        };
    }

    addCity(id, x, y, population) {
        this.cities.set(id, {
            id,
            x,
            y,
            population,
            lambda: population * this.params.arrivalConstant,
            patientsGenerated: 0
        });
    }

    addHospital(id, x, y, numDoctors) {
        this.hospitals.set(id, {
            id,
            x,
            y,
            numDoctors,
            patientsArrived: 0,
            patientsServed: 0,
            patientsLost: 0,
            totalWaitTime: 0,
            profit: 0
        });
    }

    addConnection(cityId, hospitalId) {
        const city = this.cities.get(cityId);
        const hospital = this.hospitals.get(hospitalId);

        if (!city || !hospital) return;

        const travelTime = distance(city.x, city.y, hospital.x, hospital.y) / 50; // Normalize

        // Check if connection already exists
        const exists = this.connections.some(c =>
            c.cityId === cityId && c.hospitalId === hospitalId
        );

        if (!exists) {
            this.connections.push({
                cityId,
                hospitalId,
                travelTime
            });
        }
    }

    removeConnection(cityId, hospitalId) {
        this.connections = this.connections.filter(c =>
            !(c.cityId === cityId && c.hospitalId === hospitalId)
        );
    }

    getConnectionsForCity(cityId) {
        return this.connections.filter(c => c.cityId === cityId);
    }

    chooseHospital(cityId) {
        const cityConnections = this.getConnectionsForCity(cityId);
        if (cityConnections.length === 0) return null;

        let bestChoice = null;
        let minTotalTime = Infinity;

        for (const conn of cityConnections) {
            const hospital = this.hospitals.get(conn.hospitalId);
            if (!hospital) continue;

            // Calculate expected total time
            const arrivalRate = hospital.patientsArrived / Math.max(this.iteration, 1);
            const utilization = calculateUtilization(arrivalRate, this.params.serviceRate, hospital.numDoctors);

            let queueWait = 0;
            if (utilization < 1) {
                queueWait = calculateWaitTime(arrivalRate, this.params.serviceRate, hospital.numDoctors);
            } else {
                queueWait = 100; // Penalty for unstable system
            }

            const serviceTime = 1 / this.params.serviceRate;
            const totalTime = conn.travelTime + queueWait + serviceTime;

            if (totalTime < minTotalTime && conn.travelTime <= this.params.travelLimit) {
                minTotalTime = totalTime;
                bestChoice = {
                    hospitalId: conn.hospitalId,
                    travelTime: conn.travelTime,
                    totalTime
                };
            }
        }

        return bestChoice;
    }

    step() {
        if (!this.isRunning) return;

        this.iteration++;

        // Generate patients from each city
        for (const [cityId, city] of this.cities) {
            const numPatients = poissonRandom(city.lambda);
            city.patientsGenerated += numPatients;
            this.stats.totalPatients += numPatients;

            // Route each patient
            for (let i = 0; i < numPatients; i++) {
                const choice = this.chooseHospital(cityId);

                if (!choice) continue; // No hospital available

                const hospital = this.hospitals.get(choice.hospitalId);
                hospital.patientsArrived++;

                // Create visual particle
                this.particles.push({
                    cityId,
                    hospitalId: choice.hospitalId,
                    x: city.x,
                    y: city.y,
                    targetX: hospital.x,
                    targetY: hospital.y,
                    progress: 0,
                    speed: 0.02 * this.speed
                });

                // Check if patient waits or leaves
                if (choice.totalTime > this.params.timeThreshold) {
                    hospital.patientsLost++;
                    this.stats.patientsLost++;
                } else {
                    hospital.patientsServed++;
                    hospital.totalWaitTime += choice.totalTime;
                    this.stats.patientsServed++;
                }
            }
        }

        // Update hospital profits
        for (const [id, hospital] of this.hospitals) {
            const revenue = hospital.patientsServed * this.params.revenuePerPatient;
            const cost = hospital.numDoctors * this.params.costPerDoctor * Math.max(this.iteration, 1);
            hospital.profit = revenue - cost;
        }

        // Update total profit
        this.stats.totalProfit = Array.from(this.hospitals.values())
            .reduce((sum, h) => sum + h.profit, 0);

        // Update particles
        this.updateParticles();
    }

    updateParticles() {
        for (let i = this.particles.length - 1; i >= 0; i--) {
            const p = this.particles[i];
            p.progress += p.speed;

            if (p.progress >= 1) {
                this.particles.splice(i, 1);
            } else {
                // Interpolate position
                const t = easeInOutQuad(p.progress);
                p.x = lerp(this.cities.get(p.cityId).x, p.targetX, t);
                p.y = lerp(this.cities.get(p.cityId).y, p.targetY, t);
            }
        }
    }

    updateParameter(param, value) {
        if (this.params.hasOwnProperty(param)) {
            this.params[param] = value;

            // Update city lambda rates
            if (param === 'arrivalConstant') {
                for (const city of this.cities.values()) {
                    city.lambda = city.population * value;
                }
            }
        }
    }

    play() {
        this.isRunning = true;
    }

    pause() {
        this.isRunning = false;
    }

    reset() {
        this.isRunning = false;
        this.iteration = 0;
        this.particles = [];

        // Reset statistics
        this.stats = {
            totalPatients: 0,
            patientsServed: 0,
            patientsLost: 0,
            totalProfit: 0
        };

        // Reset city stats
        for (const city of this.cities.values()) {
            city.patientsGenerated = 0;
        }

        // Reset hospital stats
        for (const hospital of this.hospitals.values()) {
            hospital.patientsArrived = 0;
            hospital.patientsServed = 0;
            hospital.patientsLost = 0;
            hospital.totalWaitTime = 0;
            hospital.profit = 0;
        }
    }

    setSpeed(multiplier) {
        this.speed = multiplier;
    }

    getStatistics() {
        return {
            ...this.stats,
            serviceRate: this.stats.totalPatients > 0
                ? (this.stats.patientsServed / this.stats.totalPatients * 100).toFixed(1)
                : 0
        };
    }

    getHospitalStats(hospitalId) {
        const hospital = this.hospitals.get(hospitalId);
        if (!hospital) return null;

        const arrivalRate = hospital.patientsArrived / Math.max(this.iteration, 1);
        const utilization = calculateUtilization(arrivalRate, this.params.serviceRate, hospital.numDoctors);
        const avgWaitTime = hospital.patientsServed > 0
            ? hospital.totalWaitTime / hospital.patientsServed
            : 0;

        return {
            ...hospital,
            utilization,
            avgWaitTime,
            arrivalRate
        };
    }
}

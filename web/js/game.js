// Main Game Logic and Controller for Hospital Optimizer

class HospitalGame {
    constructor() {
        // Get canvas and elements
        this.canvas = document.getElementById('gameCanvas');
        this.tooltip = document.getElementById('tooltip');

        // Initialize simulation and renderer
        this.simulation = new SimulationEngine();
        this.renderer = new GameRenderer(this.canvas, this.simulation);

        // Game state
        this.currentTool = 'city';
        this.selectedNode = null;
        this.connectionStart = null;
        this.hoveredNode = null;
        this.isDragging = false;
        this.draggedNode = null;

        // Parameters
        this.defaultPopulation = 30000;
        this.defaultDoctors = 5;

        // Animation loop
        this.animationFrameId = null;
        this.lastStepTime = 0;
        this.stepInterval = 100; // ms between simulation steps

        this.initialize();
    }

    initialize() {
        this.setupEventListeners();
        this.startGameLoop();
        this.updateUI();
    }

    setupEventListeners() {
        // Tool buttons
        document.querySelectorAll('.tool-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.tool-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.currentTool = btn.dataset.tool;
                this.connectionStart = null;
            });
        });

        // Parameter sliders
        document.getElementById('populationSlider').addEventListener('input', (e) => {
            this.defaultPopulation = parseInt(e.target.value);
            document.getElementById('popValue').textContent = formatNumber(this.defaultPopulation);
        });

        document.getElementById('arrivalSlider').addEventListener('input', (e) => {
            const value = parseFloat(e.target.value);
            document.getElementById('arrivalValue').textContent = value.toFixed(4);
            this.simulation.updateParameter('arrivalConstant', value);
        });

        document.getElementById('doctorsSlider').addEventListener('input', (e) => {
            this.defaultDoctors = parseInt(e.target.value);
            document.getElementById('doctorsValue').textContent = this.defaultDoctors;
        });

        document.getElementById('serviceSlider').addEventListener('input', (e) => {
            const value = parseFloat(e.target.value);
            document.getElementById('serviceValue').textContent = value.toFixed(1);
            this.simulation.updateParameter('serviceRate', value);
        });

        document.getElementById('revenueSlider').addEventListener('input', (e) => {
            const value = parseInt(e.target.value);
            document.getElementById('revenueValue').textContent = formatMoney(value);
            this.simulation.updateParameter('revenuePerPatient', value);
        });

        document.getElementById('costSlider').addEventListener('input', (e) => {
            const value = parseInt(e.target.value);
            document.getElementById('costValue').textContent = formatMoney(value);
            this.simulation.updateParameter('costPerDoctor', value);
        });

        document.getElementById('thresholdSlider').addEventListener('input', (e) => {
            const value = parseFloat(e.target.value);
            document.getElementById('thresholdValue').textContent = value.toFixed(1);
            this.simulation.updateParameter('timeThreshold', value);
        });

        document.getElementById('travelLimitSlider').addEventListener('input', (e) => {
            const value = parseFloat(e.target.value);
            document.getElementById('travelLimitValue').textContent = value.toFixed(1);
            this.simulation.updateParameter('travelLimit', value);
        });

        document.getElementById('speedSlider').addEventListener('input', (e) => {
            const value = parseInt(e.target.value);
            document.getElementById('speedValue').textContent = value + 'x';
            this.simulation.setSpeed(value);
        });

        // Simulation controls
        document.getElementById('playBtn').addEventListener('click', () => {
            this.simulation.play();
            document.getElementById('playBtn').disabled = true;
            document.getElementById('pauseBtn').disabled = false;
        });

        document.getElementById('pauseBtn').addEventListener('click', () => {
            this.simulation.pause();
            document.getElementById('playBtn').disabled = false;
            document.getElementById('pauseBtn').disabled = true;
        });

        document.getElementById('resetBtn').addEventListener('click', () => {
            this.simulation.reset();
            this.updateUI();
            document.getElementById('playBtn').disabled = false;
            document.getElementById('pauseBtn').disabled = true;
        });

        // Canvas events
        this.canvas.addEventListener('click', (e) => this.handleClick(e));
        this.canvas.addEventListener('mousemove', (e) => this.handleMouseMove(e));
        this.canvas.addEventListener('mousedown', (e) => this.handleMouseDown(e));
        this.canvas.addEventListener('mouseup', (e) => this.handleMouseUp(e));
        this.canvas.addEventListener('mouseleave', () => {
            this.tooltip.classList.remove('show');
            this.isDragging = false;
        });
    }

    getMousePos(e) {
        const rect = this.canvas.getBoundingClientRect();
        return {
            x: e.clientX - rect.left,
            y: e.clientY - rect.top
        };
    }

    getNodeAtPosition(x, y) {
        // Check cities
        for (const [id, city] of this.simulation.cities) {
            if (isInsideCircle(x, y, city.x, city.y, this.renderer.nodeRadius)) {
                return { type: 'city', id, node: city };
            }
        }

        // Check hospitals
        for (const [id, hospital] of this.simulation.hospitals) {
            if (isInsideCircle(x, y, hospital.x, hospital.y, this.renderer.nodeRadius)) {
                return { type: 'hospital', id, node: hospital };
            }
        }

        return null;
    }

    handleClick(e) {
        const pos = this.getMousePos(e);
        const nodeInfo = this.getNodeAtPosition(pos.x, pos.y);

        if (this.currentTool === 'city') {
            if (!nodeInfo) {
                const id = `City_${this.simulation.cities.size + 1}`;
                this.simulation.addCity(id, pos.x, pos.y, this.defaultPopulation);
                this.updateUI();
            }
        } else if (this.currentTool === 'hospital') {
            if (!nodeInfo) {
                const id = `Hospital_${this.simulation.hospitals.size + 1}`;
                this.simulation.addHospital(id, pos.x, pos.y, this.defaultDoctors);
                this.updateUI();
            }
        } else if (this.currentTool === 'connection') {
            if (nodeInfo) {
                if (!this.connectionStart) {
                    // Start connection from a city
                    if (nodeInfo.type === 'city') {
                        this.connectionStart = nodeInfo.id;
                    }
                } else {
                    // Complete connection to a hospital
                    if (nodeInfo.type === 'hospital' && nodeInfo.id !== this.connectionStart) {
                        this.simulation.addConnection(this.connectionStart, nodeInfo.id);
                        this.connectionStart = null;
                        this.updateUI();
                    } else if (nodeInfo.type === 'city') {
                        // Change starting city
                        this.connectionStart = nodeInfo.id;
                    }
                }
            }
        } else if (this.currentTool === 'delete') {
            if (nodeInfo) {
                if (nodeInfo.type === 'city') {
                    this.simulation.cities.delete(nodeInfo.id);
                    // Remove associated connections
                    this.simulation.connections = this.simulation.connections.filter(
                        c => c.cityId !== nodeInfo.id
                    );
                } else if (nodeInfo.type === 'hospital') {
                    this.simulation.hospitals.delete(nodeInfo.id);
                    // Remove associated connections
                    this.simulation.connections = this.simulation.connections.filter(
                        c => c.hospitalId !== nodeInfo.id
                    );
                }
                this.updateUI();
            }
        }
    }

    handleMouseDown(e) {
        const pos = this.getMousePos(e);
        const nodeInfo = this.getNodeAtPosition(pos.x, pos.y);

        if (nodeInfo && this.currentTool !== 'connection' && this.currentTool !== 'delete') {
            this.isDragging = true;
            this.draggedNode = nodeInfo;
        }
    }

    handleMouseUp(e) {
        this.isDragging = false;
        this.draggedNode = null;
    }

    handleMouseMove(e) {
        const pos = this.getMousePos(e);

        // Handle dragging
        if (this.isDragging && this.draggedNode) {
            this.draggedNode.node.x = pos.x;
            this.draggedNode.node.y = pos.y;
            return;
        }

        // Handle hover
        const nodeInfo = this.getNodeAtPosition(pos.x, pos.y);

        if (nodeInfo) {
            this.hoveredNode = nodeInfo.id;
            this.showTooltip(e, nodeInfo);
        } else {
            this.hoveredNode = null;
            this.tooltip.classList.remove('show');
        }
    }

    showTooltip(e, nodeInfo) {
        const { type, id, node } = nodeInfo;

        let content = '';
        if (type === 'city') {
            content = `<strong>${id}</strong><br>`;
            content += `Population: ${formatNumber(node.population)}<br>`;
            content += `Arrival Rate: ${node.lambda.toFixed(2)}/period`;
        } else if (type === 'hospital') {
            const stats = this.simulation.getHospitalStats(id);
            content = `<strong>${id}</strong><br>`;
            content += `Doctors: ${node.numDoctors}<br>`;
            content += `Served: ${node.patientsServed}<br>`;
            content += `Lost: ${node.patientsLost}<br>`;
            content += `Profit: ${formatMoney(node.profit)}<br>`;
            content += `Utilization: ${(stats.utilization * 100).toFixed(1)}%`;
        }

        this.tooltip.innerHTML = content;
        this.tooltip.style.left = e.clientX + 10 + 'px';
        this.tooltip.style.top = e.clientY + 10 + 'px';
        this.tooltip.classList.add('show');
    }

    updateUI() {
        // Update statistics
        const stats = this.simulation.getStatistics();
        document.getElementById('totalPatients').textContent = formatNumber(stats.totalPatients);
        document.getElementById('patientsServed').textContent = formatNumber(stats.patientsServed);
        document.getElementById('patientsLost').textContent = formatNumber(stats.patientsLost);
        document.getElementById('totalProfit').textContent = formatMoney(stats.totalProfit);
        document.getElementById('serviceRate').textContent = stats.serviceRate + '%';

        // Update hospitals list
        const hospitalsList = document.getElementById('hospitalsList');
        if (this.simulation.hospitals.size === 0) {
            hospitalsList.innerHTML = '<p class="placeholder">No hospitals placed yet</p>';
        } else {
            let html = '';
            for (const [id, hospital] of this.simulation.hospitals) {
                const profitClass = hospital.profit > 0 ? 'profit' : hospital.profit < 0 ? 'loss' : '';
                html += `
                    <div class="hospital-item ${profitClass}">
                        <div class="hospital-name">${id}</div>
                        <div class="hospital-stat">Doctors: ${hospital.numDoctors}</div>
                        <div class="hospital-stat">Served: ${hospital.patientsServed} | Lost: ${hospital.patientsLost}</div>
                        <div class="hospital-stat">Profit: ${formatMoney(hospital.profit)}</div>
                    </div>
                `;
            }
            hospitalsList.innerHTML = html;
        }
    }

    startGameLoop() {
        const gameLoop = (timestamp) => {
            // Run simulation step at intervals
            if (timestamp - this.lastStepTime >= this.stepInterval / this.simulation.speed) {
                this.simulation.step();
                this.updateUI();
                this.lastStepTime = timestamp;
            }

            // Render frame
            this.renderer.render(this.hoveredNode, this.connectionStart);

            this.animationFrameId = requestAnimationFrame(gameLoop);
        };

        this.animationFrameId = requestAnimationFrame(gameLoop);
    }
}

// Initialize game when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    const game = new HospitalGame();
});

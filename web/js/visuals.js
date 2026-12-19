// Visual Rendering Module for Hospital Optimizer Game

class GameRenderer {
    constructor(canvas, simulation) {
        this.canvas = canvas;
        this.ctx = canvas.getContext('2d');
        this.simulation = simulation;

        // Images
        this.cityImage = null;
        this.hospitalImage = null;
        this.imagesLoaded = false;

        // Grid settings
        this.gridSize = 20;
        this.nodeRadius = 35; // Increased from 25 for better visibility

        // Load images
        this.loadImages();
    }

    async loadImages() {
        try {
            this.cityImage = await loadImage('assets/city.png');
            this.hospitalImage = await loadImage('assets/hospital.png');
            this.imagesLoaded = true;
        } catch (e) {
            console.log('Using fallback rendering (images not found)');
            this.imagesLoaded = false;
        }
    }

    clear() {
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    }

    drawGrid() {
        this.ctx.strokeStyle = '#2a3050'; // Darker grid for space theme
        this.ctx.lineWidth = 0.5;

        // Vertical lines
        for (let x = 0; x <= this.canvas.width; x += this.gridSize) {
            this.ctx.beginPath();
            this.ctx.moveTo(x, 0);
            this.ctx.lineTo(x, this.canvas.height);
            this.ctx.stroke();
        }

        // Horizontal lines
        for (let y = 0; y <= this.canvas.height; y += this.gridSize) {
            this.ctx.beginPath();
            this.ctx.moveTo(0, y);
            this.ctx.lineTo(this.canvas.width, y);
            this.ctx.stroke();
        }
    }

    drawConnections() {
        for (const conn of this.simulation.connections) {
            const city = this.simulation.cities.get(conn.cityId);
            const hospital = this.simulation.hospitals.get(conn.hospitalId);

            if (!city || !hospital) continue;

            // Draw line
            this.ctx.strokeStyle = '#999';
            this.ctx.lineWidth = 2;
            this.ctx.setLineDash([5, 5]);

            this.ctx.beginPath();
            this.ctx.moveTo(city.x, city.y);
            this.ctx.lineTo(hospital.x, hospital.y);
            this.ctx.stroke();

            this.ctx.setLineDash([]);

            // Draw travel time label
            const midX = (city.x + hospital.x) / 2;
            const midY = (city.y + hospital.y) / 2;

            this.ctx.fillStyle = 'white';
            this.ctx.fillRect(midX - 20, midY - 10, 40, 20);

            this.ctx.fillStyle = '#667eea';
            this.ctx.font = 'bold 11px Arial';
            this.ctx.textAlign = 'center';
            this.ctx.textBaseline = 'middle';
            this.ctx.fillText(conn.travelTime.toFixed(1), midX, midY);
        }
    }

    drawParticles() {
        for (const particle of this.simulation.particles) {
            // Draw as small moving circle
            const gradient = this.ctx.createRadialGradient(
                particle.x, particle.y, 0,
                particle.x, particle.y, 5
            );
            gradient.addColorStop(0, '#38ef7d');
            gradient.addColorStop(1, 'rgba(56, 239, 125, 0)');

            this.ctx.fillStyle = gradient;
            this.ctx.beginPath();
            this.ctx.arc(particle.x, particle.y, 5, 0, Math.PI * 2);
            this.ctx.fill();
        }
    }

    drawCities() {
        for (const [id, city] of this.simulation.cities) {
            const size = this.nodeRadius;

            if (this.imagesLoaded && this.cityImage) {
                // Draw image
                this.ctx.drawImage(
                    this.cityImage,
                    city.x - size,
                    city.y - size,
                    size * 2,
                    size * 2
                );
            } else {
                // Fallback circle
                this.ctx.fillStyle = '#667eea';
                this.ctx.beginPath();
                this.ctx.arc(city.x, city.y, size, 0, Math.PI * 2);
                this.ctx.fill();
            }

            // Draw label
            this.ctx.fillStyle = 'white';
            this.ctx.fillRect(city.x - 40, city.y + size + 5, 80, 40);

            this.ctx.strokeStyle = '#667eea';
            this.ctx.lineWidth = 2;
            this.ctx.strokeRect(city.x - 40, city.y + size + 5, 80, 40);

            this.ctx.fillStyle = '#333';
            this.ctx.font = 'bold 12px Arial';
            this.ctx.textAlign = 'center';
            this.ctx.fillText(id, city.x, city.y + size + 20);

            this.ctx.font = '10px Arial';
            this.ctx.fillStyle = '#666';
            this.ctx.fillText(`Pop: ${formatNumber(city.population)}`, city.x, city.y + size + 35);
        }
    }

    drawHospitals() {
        for (const [id, hospital] of this.simulation.hospitals) {
            const size = this.nodeRadius;
            const stats = this.simulation.getHospitalStats(id);

            if (this.imagesLoaded && this.hospitalImage) {
                // Draw image
                this.ctx.drawImage(
                    this.hospitalImage,
                    hospital.x - size,
                    hospital.y - size,
                    size * 2,
                    size * 2
                );
            } else {
                // Fallback circle
                this.ctx.fillStyle = '#ef5350';
                this.ctx.beginPath();
                this.ctx.arc(hospital.x, hospital.y, size, 0, Math.PI * 2);
                this.ctx.fill();
            }

            // Draw label with profit color
            const profitColor = getProfitColor(hospital.profit);

            this.ctx.fillStyle = profitColor;
            this.ctx.fillRect(hospital.x - 45, hospital.y + size + 5, 90, 55);

            this.ctx.strokeStyle = profitColor;
            this.ctx.lineWidth = 3;
            this.ctx.strokeRect(hospital.x - 45, hospital.y + size + 5, 90, 55);

            this.ctx.fillStyle = 'white';
            this.ctx.font = 'bold 12px Arial';
            this.ctx.textAlign = 'center';
            this.ctx.fillText(id, hospital.x, hospital.y + size + 20);

            this.ctx.font = '10px Arial';
            this.ctx.fillText(`${hospital.numDoctors} doctors`, hospital.x, hospital.y + size + 35);
            this.ctx.fillText(formatMoney(hospital.profit), hospital.x, hospital.y + size + 50);
        }
    }

    drawHighlight(x, y, color = '#38ef7d') {
        this.ctx.strokeStyle = color;
        this.ctx.lineWidth = 3;
        this.ctx.setLineDash([5, 5]);
        this.ctx.beginPath();
        this.ctx.arc(x, y, this.nodeRadius + 5, 0, Math.PI * 2);
        this.ctx.stroke();
        this.ctx.setLineDash([]);
    }

    render(highlightNode = null, connectionStart = null) {
        this.clear();
        this.drawGrid();
        this.drawConnections();
        this.drawParticles();
        this.drawCities();
        this.drawHospitals();

        // Draw highlights
        if (highlightNode) {
            const node = this.simulation.cities.get(highlightNode) ||
                this.simulation.hospitals.get(highlightNode);
            if (node) {
                this.drawHighlight(node.x, node.y);
            }
        }

        if (connectionStart) {
            const node = this.simulation.cities.get(connectionStart) ||
                this.simulation.hospitals.get(connectionStart);
            if (node) {
                this.drawHighlight(node.x, node.y, '#ffa726');
            }
        }
    }
}

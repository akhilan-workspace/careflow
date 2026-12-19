// Utility Functions for Hospital Optimizer Game

// Poisson distribution random generation
function poissonRandom(lambda) {
    if (lambda <= 0) return 0;

    let L = Math.exp(-lambda);
    let k = 0;
    let p = 1;

    do {
        k++;
        p *= Math.random();
    } while (p > L);

    return k - 1;
}

// Factorial calculation (with caching for performance)
const factorialCache = [1];
function factorial(n) {
    if (n < 0) return 0;
    if (factorialCache[n] !== undefined) return factorialCache[n];

    let result = factorialCache[factorialCache.length - 1];
    for (let i = factorialCache.length; i <= n; i++) {
        result *= i;
        factorialCache[i] = result;
    }
    return result;
}

// Calculate Erlang-C probability (probability all servers busy)
function erlangC(lambda, mu, s) {
    if (s === 0) return 1;

    const rho = lambda / (s * mu);
    if (rho >= 1) return 1; // Unstable system

    const numerator = Math.pow(s * rho, s) / factorial(s);

    let sumPart = 0;
    for (let k = 0; k < s; k++) {
        sumPart += Math.pow(s * rho, k) / factorial(k);
    }

    const erlangCValue = numerator / (numerator + (1 - rho) * sumPart);
    return erlangCValue;
}

// Calculate average queue length (Lq)
function calculateQueueLength(lambda, mu, s) {
    const rho = lambda / (s * mu);
    if (rho >= 1) return Infinity;

    const pc = erlangC(lambda, mu, s);
    const lq = pc * rho / (1 - rho);
    return lq;
}

// Calculate average wait time in queue (Wq)
function calculateWaitTime(lambda, mu, s) {
    if (lambda === 0) return 0;
    const lq = calculateQueueLength(lambda, mu, s);
    return lq / lambda; // Little's Law
}

// Calculate utilization
function calculateUtilization(lambda, mu, s) {
    if (s === 0) return Infinity;
    return lambda / (s * mu);
}

// Distance between two points
function distance(x1, y1, x2, y2) {
    return Math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2);
}

// Check if point is inside circle
function isInsideCircle(px, py, cx, cy, radius) {
    return distance(px, py, cx, cy) <= radius;
}

// Format number with commas
function formatNumber(num) {
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

// Format money
function formatMoney(amount) {
    return '$' + formatNumber(Math.round(amount));
}

// Clamp value between min and max
function clamp(value, min, max) {
    return Math.min(Math.max(value, min), max);
}

// Generate unique ID
let idCounter = 0;
function generateId(prefix = 'node') {
    return `${prefix}_${++idCounter}`;
}

// Linear interpolation
function lerp(start, end, t) {
    return start + (end - start) * t;
}

// Random number between min and max
function randomRange(min, max) {
    return Math.random() * (max - min) + min;
}

// Random integer between min and max (inclusive)
function randomInt(min, max) {
    return Math.floor(randomRange(min, max + 1));
}

//  Get color based on profit
function getProfitColor(profit) {
    if (profit > 0) return '#38ef7d'; // Green
    if (profit < 0) return '#ef5350'; // Red
    return '#ffa726'; // Orange (neutral)
}

// Load image with promise
function loadImage(src) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = reject;
        img.src = src;
    });
}

// Smooth easing function
function easeInOutQuad(t) {
    return t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t;
}

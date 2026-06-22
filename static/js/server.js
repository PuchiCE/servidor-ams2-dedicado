/**
 * static/js/server.js - Server control and WebSockets for live console.
 */

const outputEl = document.getElementById('console-output');
const wsIndicator = document.getElementById('ws-indicator');
let ws = null;

function initWebSocket() {
    // Protocol wss if https, ws if http
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/ws/console`;
    
    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
        wsIndicator.innerHTML = '<div class="w-2 h-2 rounded-full bg-ams2-success"></div> WS Conectado';
    };

    ws.onmessage = (event) => {
        // Data format is JSON string with { line: "...", level: "..." } or simple string
        try {
            const data = JSON.parse(event.data);
            appendLog(data.line, data.level);
        } catch(e) {
            appendLog(event.data, "INFO");
        }
    };

    ws.onclose = () => {
        wsIndicator.innerHTML = '<div class="w-2 h-2 rounded-full bg-ams2-danger"></div> WS Desconectado (Reconectando...)';
        setTimeout(initWebSocket, 3000); // Auto reconnect
    };
}

function appendLog(text, level) {
    const span = document.createElement('div');
    span.className = `log-${level}`;
    span.textContent = text;
    outputEl.appendChild(span);
    
    // Max 1000 lines in UI to avoid lag
    if (outputEl.childElementCount > 1000) {
        outputEl.removeChild(outputEl.firstChild);
    }
    
    // Auto scroll to bottom
    outputEl.scrollTop = outputEl.scrollHeight;
}

// Server Control Actions
async function controlServer(action) {
    try {
        if(action === 'start') updateGlobalStatus('STARTING');
        const res = await fetch(`/api/server/${action}`, { method: 'POST' });
        const data = await res.json();
        
        if (res.ok) {
            showToast(data.message, 'success');
            setTimeout(fetchStatus, 1500); // Check status after a bit
        } else {
            showToast(data.detail, 'error');
            fetchStatus(); // Revert to actual status
        }
    } catch(err) {
        showToast(`Error de red: ${err.message}`, 'error');
        fetchStatus();
    }
}

async function fetchStatus() {
    try {
        const res = await fetch('/api/server/status');
        const data = await res.json();
        updateGlobalStatus(data.is_running ? 'ONLINE' : 'OFFLINE');
    } catch(err) {
        console.error("No se pudo obtener el estado:", err);
    }
}

// Event Listeners
document.getElementById('btn-server-start').addEventListener('click', () => controlServer('start'));
document.getElementById('btn-server-stop').addEventListener('click', () => controlServer('stop'));
document.getElementById('btn-server-restart').addEventListener('click', () => controlServer('restart'));

// Init
document.addEventListener('DOMContentLoaded', () => {
    fetchStatus();
    initWebSocket();
});

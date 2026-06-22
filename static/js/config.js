/**
 * static/js/config.js - Configuration management
 */

const configForm = document.getElementById('form-server-config');

async function loadServerConfig() {
    try {
        const res = await fetch('/api/server/config');
        if (res.ok) {
            const data = await res.json();
            
            // Populate known fields
            if (data.SERVER_NAME) document.getElementById('cfg-SERVER_NAME').value = data.SERVER_NAME;
            if (data.PASSWORD) document.getElementById('cfg-PASSWORD').value = data.PASSWORD;
            if (data.ADMIN_PASSWORD) document.getElementById('cfg-ADMIN_PASSWORD').value = data.ADMIN_PASSWORD;
            if (data.MAX_PLAYERS) document.getElementById('cfg-MAX_PLAYERS').value = data.MAX_PLAYERS;
        }
    } catch(err) {
        showToast('No se pudo cargar la config', 'error');
    }
}

configForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const payload = {
        SERVER_NAME: document.getElementById('cfg-SERVER_NAME').value,
        PASSWORD: document.getElementById('cfg-PASSWORD').value,
        ADMIN_PASSWORD: document.getElementById('cfg-ADMIN_PASSWORD').value,
        MAX_PLAYERS: document.getElementById('cfg-MAX_PLAYERS').value
    };

    // Clean empty values
    Object.keys(payload).forEach(k => {
        if (!payload[k]) delete payload[k];
    });

    const btn = configForm.querySelector('button[type="submit"]');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Guardando...';
    btn.disabled = true;

    try {
        const res = await fetch('/api/server/config', {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (res.ok) {
            showToast('Configuración guardada en server.cfg', 'success');
        } else {
            showToast('Error al guardar config', 'error');
        }
    } catch(err) {
        showToast('Error de red', 'error');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
});

// Init Tab
document.addEventListener('DOMContentLoaded', () => {
    loadServerConfig();
});

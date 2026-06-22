/**
 * static/js/main.js - Core UI routing and utilities.
 */

// Global State
const state = {
    server: {
        status: 'OFFLINE', // OFFLINE, STARTING, ONLINE
    }
};

// Toast Notification System
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    
    let bgColor, icon;
    switch(type) {
        case 'success': bgColor = 'bg-ams2-success text-ams2-dark'; icon = 'fa-check-circle'; break;
        case 'error': bgColor = 'bg-ams2-danger text-white'; icon = 'fa-circle-xmark'; break;
        case 'warning': bgColor = 'bg-yellow-500 text-ams2-dark'; icon = 'fa-triangle-exclamation'; break;
        default: bgColor = 'bg-ams2-border text-white'; icon = 'fa-info-circle'; break;
    }

    toast.className = `flex items-center gap-3 px-4 py-3 rounded shadow-lg transform transition-all translate-x-full opacity-0 ${bgColor}`;
    toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span class="font-medium text-sm">${message}</span>`;
    
    container.appendChild(toast);
    
    // Animate in
    setTimeout(() => {
        toast.classList.remove('translate-x-full', 'opacity-0');
    }, 10);

    // Auto remove
    setTimeout(() => {
        toast.classList.add('translate-x-full', 'opacity-0');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Tab Navigation Logic
document.addEventListener('DOMContentLoaded', () => {
    const navButtons = document.querySelectorAll('.nav-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    navButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            // Update buttons
            navButtons.forEach(b => {
                b.classList.remove('bg-ams2-border', 'text-white', 'border-ams2-primary');
                b.classList.add('text-ams2-muted', 'border-transparent');
            });
            btn.classList.add('bg-ams2-border', 'text-white', 'border-ams2-primary');
            btn.classList.remove('text-ams2-muted', 'border-transparent');

            // Update panels
            const targetId = btn.getAttribute('data-tab');
            tabContents.forEach(content => {
                if(content.id === targetId) {
                    content.classList.remove('hidden');
                } else {
                    content.classList.add('hidden');
                }
            });
        });
    });
});

// Utility to update global server status visually
function updateGlobalStatus(newStatus) {
    state.server.status = newStatus;
    const widget = document.getElementById('sidebar-server-status');
    const textEl = widget.querySelector('.status-text');
    
    widget.classList.remove('status-offline', 'status-online', 'status-starting');
    
    if (newStatus === 'ONLINE') {
        widget.classList.add('status-online');
        textEl.innerText = 'ONLINE';
    } else if (newStatus === 'STARTING') {
        widget.classList.add('status-starting');
        textEl.innerText = 'INICIANDO...';
    } else {
        widget.classList.add('status-offline');
        textEl.innerText = 'OFFLINE';
    }
}

/**
 * static/js/championships.js - Championship Management Module
 */

let activeChampionships = [];
let currentChampionshipId = null;

// DOM Elements
const champListEl = document.getElementById('championships-list');
const champDetailEmpty = document.getElementById('champ-detail-empty');
const champDetailView = document.getElementById('champ-detail-view');

const champDetailName = document.getElementById('champ-detail-name');
const champDetailBadge = document.getElementById('champ-detail-badge');
const btnChampActivate = document.getElementById('btn-champ-activate');
const btnChampFinish = document.getElementById('btn-champ-finish');
const btnChampDelete = document.getElementById('btn-champ-delete');
const btnAddRound = document.getElementById('btn-add-round');
const champRoundsList = document.getElementById('champ-rounds-list');
const champStandingsBody = document.getElementById('champ-standings-body');

// Modals
const modalCreateChamp = document.getElementById('modal-create-champ');
const formCreateChamp = document.getElementById('form-create-champ');
const btnCreateChamp = document.getElementById('btn-create-championship');

const modalAddRound = document.getElementById('modal-add-round');
const formAddRound = document.getElementById('form-add-round');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadChampionships();
});

// Load all championships
async function loadChampionships() {
    try {
        const res = await fetch('/api/championships/');
        activeChampionships = await res.json();
        renderChampionshipsList();
        
        if (currentChampionshipId) {
            const exists = activeChampionships.find(c => c.id === currentChampionshipId);
            if (exists) {
                loadChampionshipDetail(currentChampionshipId);
            } else {
                showEmptyDetail();
            }
        }
    } catch (err) {
        showToast('Error cargando campeonatos', 'error');
    }
}

// Render the sidebar list
function renderChampionshipsList() {
    champListEl.innerHTML = '';
    
    if (activeChampionships.length === 0) {
        champListEl.innerHTML = `
            <div class="text-center py-8 text-ams2-muted text-sm border border-dashed border-ams2-border rounded">
                <i class="fa-solid fa-trophy text-2xl mb-2 opacity-50"></i>
                <p>Sin campeonatos creados</p>
            </div>
        `;
        return;
    }

    activeChampionships.forEach(champ => {
        const card = document.createElement('div');
        card.className = `champ-card ${champ.id === currentChampionshipId ? 'selected' : ''}`;
        
        let badgeClass = 'badge-draft';
        if (champ.status === 'ACTIVE') badgeClass = 'badge-active';
        if (champ.status === 'FINISHED') badgeClass = 'badge-finished';

        card.innerHTML = `
            <div class="flex items-center justify-between mb-2">
                <h4 class="font-bold text-white text-sm truncate pr-2">${champ.name}</h4>
                <span class="badge ${badgeClass} text-[10px]">${champ.status}</span>
            </div>
            <p class="text-xs text-ams2-muted"><i class="fa-solid fa-flag-checkered mr-1"></i> ${champ.rounds ? champ.rounds.length : 0} Rondas</p>
        `;

        card.addEventListener('click', () => {
            document.querySelectorAll('.champ-card').forEach(c => c.classList.remove('selected'));
            card.classList.add('selected');
            loadChampionshipDetail(champ.id);
        });

        champListEl.appendChild(card);
    });
}

// Load and render a specific championship
async function loadChampionshipDetail(id) {
    currentChampionshipId = id;
    champDetailEmpty.classList.add('hidden');
    champDetailView.classList.remove('hidden');
    
    try {
        const [resChamp, resStandings] = await Promise.all([
            fetch(`/api/championships/${id}`),
            fetch(`/api/championships/${id}/standings`)
        ]);

        const champ = await resChamp.json();
        const standings = resStandings.ok ? await resStandings.json() : [];

        // Header
        champDetailName.textContent = champ.name;
        champDetailBadge.textContent = champ.status;
        champDetailBadge.className = 'badge';
        
        // Setup action buttons based on status
        btnChampActivate.classList.add('hidden');
        btnChampFinish.classList.add('hidden');
        btnChampDelete.classList.add('hidden');
        btnAddRound.classList.add('hidden');

        if (champ.status === 'DRAFT') {
            champDetailBadge.classList.add('badge-draft');
            btnChampActivate.classList.remove('hidden');
            btnChampDelete.classList.remove('hidden');
            btnAddRound.classList.remove('hidden');
        } else if (champ.status === 'ACTIVE') {
            champDetailBadge.classList.add('badge-active');
            btnChampFinish.classList.remove('hidden');
        } else {
            champDetailBadge.classList.add('badge-finished');
        }

        // Action listeners
        btnChampActivate.onclick = () => updateChampionshipStatus(champ.id, 'ACTIVE');
        btnChampFinish.onclick = () => updateChampionshipStatus(champ.id, 'FINISHED');
        btnChampDelete.onclick = () => deleteChampionship(champ.id);

        // Render Rounds
        renderRounds(champ.rounds, champ.status);
        
        // Render Standings
        renderStandings(standings);

    } catch (err) {
        showToast('Error cargando detalles', 'error');
    }
}

function showEmptyDetail() {
    currentChampionshipId = null;
    champDetailEmpty.classList.remove('hidden');
    champDetailView.classList.add('hidden');
}

function renderRounds(rounds, status) {
    champRoundsList.innerHTML = '';
    
    if (!rounds || rounds.length === 0) {
        champRoundsList.innerHTML = '<p class="text-sm text-ams2-muted italic p-2">No hay rondas configuradas.</p>';
        return;
    }

    rounds.forEach(round => {
        const circuitName = round.combo_session?.circuit?.name || 'Circuito Desconocido';
        const cars = round.combo_session?.car_classes?.map(c => c.name).join(', ') || 'N/A';
        const isCompleted = round.is_completed;
        
        const row = document.createElement('div');
        row.className = `round-row ${isCompleted ? 'completed' : ''}`;
        
        row.innerHTML = `
            <div class="round-number">${round.round_number}</div>
            <div class="flex-1">
                <h5 class="text-white font-bold text-sm mb-1">${circuitName}</h5>
                <p class="text-xs text-ams2-muted">${cars}</p>
            </div>
            ${status === 'DRAFT' ? `
                <button class="btn-remove-round w-8 h-8 rounded text-ams2-muted hover:text-ams2-danger transition-colors">
                    <i class="fa-solid fa-trash"></i>
                </button>
            ` : ''}
        `;

        if (status === 'DRAFT') {
            row.querySelector('.btn-remove-round').addEventListener('click', () => {
                removeRound(currentChampionshipId, round.id);
            });
        }

        champRoundsList.appendChild(row);
    });
}

function renderStandings(standings) {
    champStandingsBody.innerHTML = '';
    
    if (!standings || standings.length === 0) {
        champStandingsBody.innerHTML = `
            <tr>
                <td colspan="4" class="text-center text-ams2-muted py-4 text-xs italic">Sin resultados aún</td>
            </tr>
        `;
        return;
    }

    standings.forEach((driver, idx) => {
        const tr = document.createElement('tr');
        
        let posClass = 'text-ams2-muted';
        if (idx === 0) posClass = 'text-yellow-400 font-bold';
        if (idx === 1) posClass = 'text-gray-300 font-bold';
        if (idx === 2) posClass = 'text-amber-600 font-bold';

        tr.innerHTML = `
            <td class="${posClass}">${idx + 1}</td>
            <td class="font-medium truncate max-w-[150px]">${driver.driver_name}</td>
            <td class="text-right font-bold text-ams2-primary">${driver.total_points}</td>
            <td class="text-right text-ams2-muted">${driver.rounds_participated}</td>
        `;
        champStandingsBody.appendChild(tr);
    });
}

// API Actions
async function updateChampionshipStatus(id, newStatus) {
    if (newStatus === 'FINISHED' && !confirm('¿Finalizar campeonato? Ya no podrás añadir rondas ni actualizar resultados.')) return;
    
    try {
        const res = await fetch(`/api/championships/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: newStatus })
        });
        if (res.ok) {
            showToast(`Campeonato ${newStatus === 'ACTIVE' ? 'Activado' : 'Finalizado'}`, 'success');
            loadChampionships();
        } else {
            showToast('Error al actualizar estado', 'error');
        }
    } catch (err) {
        showToast('Error de red', 'error');
    }
}

async function deleteChampionship(id) {
    if (!confirm('¿Seguro que deseas eliminar este campeonato? Esta acción no se puede deshacer.')) return;
    
    try {
        const res = await fetch(`/api/championships/${id}`, { method: 'DELETE' });
        if (res.ok) {
            showToast('Campeonato eliminado', 'success');
            currentChampionshipId = null;
            loadChampionships();
        } else {
            showToast('Error al eliminar', 'error');
        }
    } catch (err) {
        showToast('Error de red', 'error');
    }
}

async function removeRound(champId, roundId) {
    if (!confirm('¿Quitar esta ronda del campeonato?')) return;
    
    try {
        const res = await fetch(`/api/championships/${champId}/rounds/${roundId}`, { method: 'DELETE' });
        if (res.ok) {
            showToast('Ronda eliminada', 'success');
            loadChampionshipDetail(champId);
        } else {
            showToast('Error al eliminar ronda', 'error');
        }
    } catch (err) {
        showToast('Error de red', 'error');
    }
}

// Modals UI Logic
btnCreateChamp.addEventListener('click', () => {
    document.getElementById('champ-name-input').value = '';
    modalCreateChamp.classList.remove('hidden');
});
document.getElementById('btn-cancel-create-champ').addEventListener('click', () => {
    modalCreateChamp.classList.add('hidden');
});

formCreateChamp.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = document.getElementById('champ-name-input').value;
    
    try {
        const res = await fetch('/api/championships/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        });
        if (res.ok) {
            const champ = await res.json();
            showToast('Campeonato creado', 'success');
            modalCreateChamp.classList.add('hidden');
            currentChampionshipId = champ.id;
            loadChampionships();
        } else {
            showToast('Error al crear campeonato', 'error');
        }
    } catch (err) {
        showToast('Error de red', 'error');
    }
});

btnAddRound.addEventListener('click', async () => {
    // Populate combos from queue
    try {
        const res = await fetch('/api/combos/queue');
        const queue = await res.json();
        
        const select = document.getElementById('round-combo-select');
        select.innerHTML = '';
        
        if (queue.length === 0) {
            select.innerHTML = '<option value="" disabled selected>La cola está vacía. Añade combos primero.</option>';
        } else {
            queue.forEach(combo => {
                const opt = document.createElement('option');
                opt.value = combo.id;
                opt.textContent = `[#${combo.queue_position}] ${combo.circuit.name} - ${combo.car_classes.map(c => c.name).join(', ')}`;
                select.appendChild(opt);
            });
        }
        
        // Auto increment round number guess
        const roundsCount = champRoundsList.children.length;
        document.getElementById('round-number').value = roundsCount + 1;
        
        modalAddRound.classList.remove('hidden');
    } catch (err) {
        showToast('Error cargando combos de la cola', 'error');
    }
});
document.getElementById('btn-cancel-add-round').addEventListener('click', () => {
    modalAddRound.classList.add('hidden');
});

formAddRound.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const comboId = document.getElementById('round-combo-select').value;
    if (!comboId) {
        showToast('Selecciona un combo', 'error');
        return;
    }
    
    const roundNumber = parseInt(document.getElementById('round-number').value);
    
    try {
        const res = await fetch(`/api/championships/${currentChampionshipId}/rounds`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                combo_session_id: parseInt(comboId),
                round_number: roundNumber
            })
        });
        if (res.ok) {
            showToast('Ronda añadida', 'success');
            modalAddRound.classList.add('hidden');
            loadChampionshipDetail(currentChampionshipId);
        } else {
            showToast('Error al añadir ronda', 'error');
        }
    } catch (err) {
        showToast('Error de red', 'error');
    }
});

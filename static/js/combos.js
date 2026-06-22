/**
 * static/js/combos.js - Generator & Queue management
 */

// State
let generatedProposals = [];

// DOM Elements
const proposalsContainer = document.getElementById('proposals-container');
const queueContainer = document.getElementById('queue-container');
const tplComboCard = document.getElementById('tpl-combo-card');
const tplQueueCard = document.getElementById('tpl-queue-card');

// Fetch and render the active queue
async function loadQueue() {
    try {
        const res = await fetch('/api/combos/queue');
        const queue = await res.json();
        
        queueContainer.innerHTML = '';
        if (queue.length === 0) {
            queueContainer.innerHTML = `<div class="text-center py-4 text-ams2-muted text-sm border border-dashed border-ams2-border rounded">La cola está vacía</div>`;
            return;
        }

        queue.forEach(combo => {
            const clone = tplQueueCard.content.cloneNode(true);
            const card = clone.querySelector('div');
            
            clone.querySelector('.tpl-pos').textContent = `#${combo.queue_position}`;
            clone.querySelector('.tpl-circuit').textContent = combo.circuit.name;
            clone.querySelector('.tpl-cars').textContent = combo.car_classes.map(c => c.name).join(', ');
            clone.querySelector('.tpl-time').textContent = `${combo.time_of_day_hour}h`;
            clone.querySelector('.tpl-weather').textContent = combo.weather;
            clone.querySelector('.tpl-race').textContent = `${combo.race_duration} ${combo.race_type === 'Laps' ? 'Vueltas' : 'Min.'}`;
            clone.querySelector('.tpl-sessions').textContent = [combo.has_practice ? 'P' : '', combo.has_qualify ? 'Q' : '', combo.has_warmup ? 'W' : '', 'R'].filter(Boolean).join('/');
            clone.querySelector('.tpl-start').textContent = combo.start_type;
            
            // Headlight warning
            if (combo.headlight_warning) {
                card.classList.add('border-ams2-danger');
                card.classList.remove('border-ams2-success');
                clone.querySelector('.alert-icon').classList.remove('hidden');
            }

            // Delete button
            clone.querySelector('.btn-action-delete').addEventListener('click', () => deleteFromQueue(combo.id));

            queueContainer.appendChild(clone);
        });

    } catch(err) {
        showToast('Error cargando la cola', 'error');
    }
}

async function deleteFromQueue(comboId) {
    if(!confirm("¿Seguro que deseas eliminar este combo de la cola?")) return;
    try {
        const res = await fetch(`/api/combos/${comboId}`, { method: 'DELETE' });
        if(res.ok) {
            showToast('Combo eliminado de la cola', 'success');
            loadQueue();
        } else {
            showToast('Error al eliminar', 'error');
        }
    } catch(e) {
        showToast('Error de red', 'error');
    }
}

// Generate new proposals
document.getElementById('btn-generate-combos').addEventListener('click', async () => {
    const btn = document.getElementById('btn-generate-combos');
    btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Generando...';
    btn.disabled = true;

    const filters = {
        count: parseInt(document.getElementById('gen-count').value) || 3,
        exclude_kart_tracks: document.getElementById('gen-exclude-karts').checked,
        min_year: parseInt(document.getElementById('gen-min-year').value) || null,
        max_year: parseInt(document.getElementById('gen-max-year').value) || null,
        min_length_km: parseFloat(document.getElementById('gen-min-km').value) || null,
        max_length_km: parseFloat(document.getElementById('gen-max-km').value) || null,
        exclude_circuit_ids: [],
        allowed_categories: []
    };

    try {
        const res = await fetch('/api/combos/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(filters)
        });
        
        if (!res.ok) {
            const data = await res.json();
            throw new Error(data.detail || 'Error al generar');
        }

        generatedProposals = await res.json();
        renderProposals();
        showToast(`Generados ${generatedProposals.length} combos`, 'success');

    } catch(err) {
        showToast(err.message, 'error');
    } finally {
        btn.innerHTML = '<i class="fa-solid fa-dice"></i> Generar Propuestas';
        btn.disabled = false;
    }
});

function renderProposals() {
    proposalsContainer.innerHTML = '';
    
    if (generatedProposals.length === 0) {
        proposalsContainer.innerHTML = `<div class="text-center py-10 text-ams2-muted border border-dashed border-ams2-border rounded"><p>No hay propuestas.</p></div>`;
        return;
    }

    generatedProposals.forEach((combo, index) => {
        const clone = tplComboCard.content.cloneNode(true);
        const card = clone.querySelector('.combo-card');
        
        clone.querySelector('.tpl-circuit').textContent = combo.circuit.name;
        clone.querySelector('.tpl-cars').textContent = combo.car_classes.map(c => c.name).join(', ');
        clone.querySelector('.tpl-weather').textContent = combo.weather;
        clone.querySelector('.tpl-time').textContent = `${combo.time_of_day_hour}h`;
        clone.querySelector('.tpl-multiplier').textContent = `${combo.time_multiplier}x`;
        clone.querySelector('.tpl-race').textContent = `${combo.race_duration} ${combo.race_type === 'Laps' ? 'Vueltas' : 'Min.'}`;
        clone.querySelector('.tpl-sessions').textContent = [combo.has_practice ? 'P' : '', combo.has_qualify ? 'Q' : '', combo.has_warmup ? 'W' : '', 'R'].filter(Boolean).join('/');
        clone.querySelector('.tpl-start').textContent = combo.start_type;
        clone.querySelector('.tpl-physics').textContent = `${combo.tire_wear}/${combo.fuel_consumption}`;
        clone.querySelector('.tpl-damage').textContent = combo.damage_level.substring(0, 4) + '.';

        // Warning luces
        if (combo.headlight_warning) {
            card.classList.add('alert');
            clone.querySelector('.alert-banner').classList.remove('hidden');
        }

        // Actions
        clone.querySelector('.btn-action-delete').addEventListener('click', () => {
            generatedProposals.splice(index, 1);
            renderProposals();
        });

        clone.querySelector('.btn-action-enqueue').addEventListener('click', () => {
            enqueueProposal(combo, index);
        });

        proposalsContainer.appendChild(clone);
    });
}

async function enqueueProposal(combo, index) {
    const payload = {
        circuit_id: combo.circuit.id,
        car_class_ids: combo.car_classes.map(c => c.id),
        weather: combo.weather,
        time_of_day_hour: combo.time_of_day_hour,
        time_multiplier: combo.time_multiplier,
        has_practice: combo.has_practice,
        practice_duration: combo.practice_duration,
        has_qualify: combo.has_qualify,
        qualify_duration: combo.qualify_duration,
        has_warmup: combo.has_warmup,
        warmup_duration: combo.warmup_duration,
        race_type: combo.race_type,
        race_duration: combo.race_duration,
        start_type: combo.start_type,
        formation_lap: combo.formation_lap,
        mandatory_pitstop: combo.mandatory_pitstop,
        tire_wear: combo.tire_wear,
        fuel_consumption: combo.fuel_consumption,
        damage_level: combo.damage_level
    };

    try {
        const res = await fetch('/api/combos/queue', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        if (res.ok) {
            showToast('Combo añadido a la cola', 'success');
            // Quitar de propuestas
            generatedProposals.splice(index, 1);
            renderProposals();
            // Refrescar cola
            loadQueue();
        } else {
            showToast('Error al encolar', 'error');
        }
    } catch(err) {
        showToast('Error de red', 'error');
    }
}

document.getElementById('btn-clear-proposals').addEventListener('click', () => {
    generatedProposals = [];
    renderProposals();
});

// ==========================================
// MANUAL COMBO LOGIC
// ==========================================

const btnTabRandom = document.getElementById('btn-tab-random');
const btnTabManual = document.getElementById('btn-tab-manual');
const formRandom = document.getElementById('form-random');
const formManual = document.getElementById('form-manual');
const manualForm = document.getElementById('manual-combo-form');

// Toggle Tabs
btnTabRandom.addEventListener('click', () => {
    btnTabRandom.classList.replace('text-ams2-muted', 'text-white');
    btnTabRandom.classList.add('bg-ams2-border');
    btnTabManual.classList.replace('text-white', 'text-ams2-muted');
    btnTabManual.classList.remove('bg-ams2-border');
    formRandom.classList.remove('hidden');
    formManual.classList.add('hidden');
});

btnTabManual.addEventListener('click', () => {
    btnTabManual.classList.replace('text-ams2-muted', 'text-white');
    btnTabManual.classList.add('bg-ams2-border');
    btnTabRandom.classList.replace('text-white', 'text-ams2-muted');
    btnTabRandom.classList.remove('bg-ams2-border');
    formManual.classList.remove('hidden');
    formRandom.classList.add('hidden');
});

// Load Catalogs for Dropdowns
async function loadCatalogs() {
    try {
        const [resCircuits, resCars, resWeather] = await Promise.all([
            fetch('/api/combos/circuits'),
            fetch('/api/combos/cars'),
            fetch('/api/combos/weather')
        ]);

        const circuits = await resCircuits.json();
        const cars = await resCars.json();
        const weathers = await resWeather.json();

        const selCircuit = document.getElementById('manual-circuit');
        circuits.forEach(c => {
            const opt = document.createElement('option');
            opt.value = c.id;
            opt.textContent = `${c.name} ${c.is_kart ? '(Kart)' : ''}`;
            selCircuit.appendChild(opt);
        });

        const selCar = document.getElementById('manual-car');
        cars.forEach(c => {
            const opt = document.createElement('option');
            opt.value = c.id;
            opt.textContent = `${c.name} ${!c.has_headlights ? '🚫🔦' : ''}`;
            selCar.appendChild(opt);
        });

        const selWeather = document.getElementById('manual-weather');
        weathers.forEach(w => {
            const opt = document.createElement('option');
            opt.value = w;
            opt.textContent = w;
            selWeather.appendChild(opt);
        });

    } catch(err) {
        showToast('Error cargando catálogos', 'error');
    }
}

// Submit Manual Form
manualForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const payload = {
        circuit_id: parseInt(document.getElementById('manual-circuit').value),
        car_class_ids: [parseInt(document.getElementById('manual-car').value)],
        weather: document.getElementById('manual-weather').value,
        time_of_day_hour: parseFloat(document.getElementById('manual-time').value),
        time_multiplier: parseFloat(document.getElementById('manual-multiplier').value),
        has_practice: document.getElementById('manual-has-practice').value === 'true',
        practice_duration: parseInt(document.getElementById('manual-practice-duration').value),
        has_qualify: document.getElementById('manual-has-qualify').value === 'true',
        qualify_duration: parseInt(document.getElementById('manual-qualify-duration').value),
        has_warmup: document.getElementById('manual-has-warmup').value === 'true',
        warmup_duration: parseInt(document.getElementById('manual-warmup-duration').value),
        race_type: document.getElementById('manual-race-type').value,
        race_duration: parseInt(document.getElementById('manual-race-duration').value),
        start_type: document.getElementById('manual-start-type').value,
        formation_lap: document.getElementById('manual-formation-lap').checked,
        mandatory_pitstop: document.getElementById('manual-mandatory-pitstop').checked,
        tire_wear: document.getElementById('manual-tire-wear').value,
        fuel_consumption: document.getElementById('manual-fuel-consumption').value,
        damage_level: document.getElementById('manual-damage-level').value
    };

    const btn = manualForm.querySelector('button[type="submit"]');
    btn.disabled = true;

    try {
        const res = await fetch('/api/combos/queue', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        if (res.ok) {
            showToast('Combo manual encolado', 'success');
            loadQueue();
        } else {
            showToast('Error al encolar manual', 'error');
        }
    } catch(err) {
        showToast('Error de red', 'error');
    } finally {
        btn.disabled = false;
    }
});

// Toggle logic for manual form
document.querySelectorAll('.toggle-switch').forEach(toggle => {
    toggle.addEventListener('click', function() {
        this.classList.toggle('active');
        const hiddenInputId = this.getAttribute('data-toggle');
        const hiddenInput = document.getElementById(hiddenInputId);
        hiddenInput.value = this.classList.contains('active') ? 'true' : 'false';
        
        // Disable/enable parent card
        const card = this.closest('.session-config-card');
        if (this.classList.contains('active')) {
            card.classList.remove('disabled');
        } else {
            card.classList.add('disabled');
        }
    });
});

document.getElementById('manual-race-type').addEventListener('change', function() {
    const label = document.getElementById('race-duration-label');
    label.textContent = this.value === 'Laps' ? 'Vueltas' : 'Minutos';
});

// Init Tab
document.addEventListener('DOMContentLoaded', () => {
    loadQueue();
    loadCatalogs();
});

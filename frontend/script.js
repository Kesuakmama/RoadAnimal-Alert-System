/* ================================================================
   RoadAnimal Alert — Complete Dashboard Script
   Integrates Flask REST APIs, MJPEG live stream, Chart.js analytics,
   multi-camera channels, evidence lightbox, custom model config,
   and robust error handling.
   ================================================================ */

/* ================================================================
   CONSTANTS & API ENDPOINTS
   ================================================================ */
const API = {
    STATUS:       '/api/status',
    DETECTIONS:   '/api/detections',
    STATISTICS:   '/api/statistics',
    ANIMAL_TYPES: '/api/animal_types',
    CAMERAS:      '/api/cameras',
    START:        '/api/start',
    STOP:         '/api/stop',
    CONFIG:       '/api/config',
    VIDEO_FEED:   '/video_feed'
};

const POLL_INTERVAL_FAST = 2000;   // 2s while running
const POLL_INTERVAL_SLOW = 5000;   // 5s while idle
const HISTORY_PAGE_SIZE  = 20;

/* ================================================================
   APPLICATION STATE
   ================================================================ */
let isRunning        = false;
let currentCameraId  = 'cam1';
let pollTimer        = null;
let histPage         = 0;
let histTotalCount   = 0;
const _evidenceMap   = {};

// Chart.js Chart instances
let chartTimelineInstance = null;
let chartAnimalInstance   = null;
let chartRiskInstance     = null;
let chartZoneInstance     = null;

/* ================================================================
   PAGE NAVIGATION
   ================================================================ */
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', e => {
        e.preventDefault();
        navigateTo(link.dataset.page);
    });
});

function navigateTo(page) {
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));

    const link = document.querySelector(`.nav-link[data-page="${page}"]`);
    const section = document.getElementById(`page-${page}`);
    if (link)    link.classList.add('active');
    if (section) section.classList.add('active');

    if (page === 'history')   { histPage = 0; loadAnimalDropdown(); loadHistory(); }
    if (page === 'analytics') { loadAnalytics(); }
    if (page === 'settings')  { loadConfig(); }
    if (page === 'monitor')   { syncMonitorVideoFeed(); }
}

/* ================================================================
   THEME TOGGLE
   ================================================================ */
function toggleTheme() {
    const isLight = document.body.classList.toggle('theme-light');
    localStorage.setItem('roadanimal_theme', isLight ? 'light' : 'dark');
}

(function initTheme() {
    const saved = localStorage.getItem('roadanimal_theme');
    if (saved === 'light') {
        document.body.classList.add('theme-light');
    }
})();

/* ================================================================
   GLOBAL ERROR BANNER
   ================================================================ */
function showGlobalError(msg) {
    const banner = document.getElementById('global-error-banner');
    const text   = document.getElementById('global-error-text');
    if (banner && text) {
        text.textContent = msg;
        banner.classList.remove('hidden');
    }
}

function dismissError() {
    const banner = document.getElementById('global-error-banner');
    if (banner) banner.classList.add('hidden');
}

/* ================================================================
   MULTI-CAMERA CHANNEL SWITCHER & CONTROLS
   =============================================================== */
function onSourceTypeChange() {
    const sel   = document.getElementById('source-select').value;
    const wrap  = document.getElementById('custom-source-wrap');
    const label = document.getElementById('custom-source-label');
    const input = document.getElementById('custom-source-input');

    if (sel === 'custom_video') {
        wrap.classList.remove('hidden');
        label.textContent = 'Custom Video File Path:';
        input.placeholder = 'e.g. videos/road.mp4 or D:\\videos\\test.mp4';
    } else if (sel === 'custom_cam') {
        wrap.classList.remove('hidden');
        label.textContent = 'Custom Camera Device Index:';
        input.placeholder = 'e.g. 1 or 2';
    } else {
        wrap.classList.add('hidden');
        currentCameraId = sel;
        updateActiveCameraButton(sel);
    }
}

function updateActiveCameraButton(camId) {
    document.querySelectorAll('.cam-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    const activeBtn = document.getElementById(`cambtn-${camId}`);
    if (activeBtn) activeBtn.classList.add('active');
}

/**
 * Switch camera feed dynamically from the Live Monitor quick-switch bar.
 */
async function switchCamera(camId) {
    currentCameraId = camId;
    updateActiveCameraButton(camId);

    const sel = document.getElementById('source-select');
    if (sel) sel.value = camId;

    const wrap = document.getElementById('custom-source-wrap');
    if (wrap) wrap.classList.add('hidden');

    // If already running, restart seamlessly on the new camera
    if (isRunning) {
        await startPipelineForCamera(camId);
    }
}

async function startPipeline() {
    const sel = document.getElementById('source-select').value;
    await startPipelineForCamera(sel);
}

async function startPipelineForCamera(camId) {
    dismissError();
    const errBox = document.getElementById('control-error-box');
    errBox.classList.add('hidden');
    errBox.textContent = '';

    let payload = {};

    if (camId === 'custom_video') {
        payload.source = 'video';
        payload.source_path = document.getElementById('custom-source-input').value.trim() || 'videos/road.mp4';
    } else if (camId === 'custom_cam') {
        payload.source = 'webcam';
        payload.source_path = document.getElementById('custom-source-input').value.trim() || '0';
    } else {
        payload.camera_id = camId;
    }

    setBtn(true);

    try {
        const res = await fetch(API.START, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok || !data.success) {
            const err = data.error || data.message || 'Failed to start pipeline';
            errBox.textContent = err;
            errBox.classList.remove('hidden');
            showGlobalError(err);
            setBtn(false);
            return;
        }
        isRunning = true;
        currentCameraId = data.camera_id || camId;
        updateActiveCameraButton(currentCameraId);
        startPolling();
        syncMonitorVideoFeed();
    } catch (err) {
        const msg = 'Could not connect to Flask backend. Is backend/app.py running?\n' + err;
        errBox.textContent = msg;
        errBox.classList.remove('hidden');
        showGlobalError(msg);
        setBtn(false);
    }
}

async function stopPipeline() {
    try {
        await fetch(API.STOP, { method: 'POST' });
    } catch(_) {}
    isRunning = false;
    setBtn(false);
    stopPolling();
    document.getElementById('video-overlay').classList.remove('hidden');
    document.getElementById('video-feed').src = '';
}

function setBtn(running) {
    document.getElementById('btn-start').disabled = running;
    document.getElementById('btn-stop').disabled  = !running;
}

function syncMonitorVideoFeed() {
    const img     = document.getElementById('video-feed');
    const overlay = document.getElementById('video-overlay');
    if (isRunning) {
        img.src = API.VIDEO_FEED + '?t=' + Date.now();
        overlay.classList.add('hidden');
    } else {
        img.src = '';
        overlay.classList.remove('hidden');
    }
}

/* ================================================================
   STATUS POLLING & DASHBOARD UPDATES
   ================================================================ */
function startPolling() {
    stopPolling();
    pollStatus();
    pollTimer = setInterval(pollStatus, POLL_INTERVAL_FAST);
}

function stopPolling() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
}

async function pollStatus() {
    try {
        const res  = await fetch(API.STATUS);
        if (!res.ok) return;
        const data = await res.json();
        updateStatusUI(data);
    } catch(_) {
        updateNavDot(false, false);
    }
}

function updateStatusUI(s) {
    if (s.is_running !== isRunning) {
        isRunning = s.is_running;
        setBtn(isRunning);
        stopPolling();
        pollTimer = setInterval(pollStatus, isRunning ? POLL_INTERVAL_FAST : POLL_INTERVAL_SLOW);
    }

    const hasError = !!s.error_message;
    updateNavDot(s.is_running, hasError);

    if (hasError) {
        showGlobalError(s.error_message);
    }

    const risk = s.risk_level || '—';

    setText('stat-status',      hasError ? 'ERROR' : (s.status || 'IDLE'));
    setText('stat-fps',         s.fps ? s.fps.toFixed(1) + ' FPS' : '— FPS');
    setText('stat-animals',     s.current_animals ?? 0);
    setText('stat-unique',      (s.total_unique_animals ?? 0) + ' unique tracked');
    setText('stat-risk',        risk);
    setText('stat-risk-reason', s.risk_reason || 'No active detection');
    setText('stat-alerts',      s.total_alerts ?? 0);

    const riskCard = document.getElementById('card-risk');
    if (riskCard) riskCard.className = 'stat-card ' + riskClass(risk);

    // Alert Banner
    const banner = document.getElementById('alert-banner');
    if (banner) {
        if (s.active_alert && s.active_alert.in_cooldown && risk === 'HIGH') {
            setText('alert-text', '🚨 ANIMAL ON ROAD — ' + (s.latest_detection?.animal_type || 'ANIMAL'));
            banner.classList.remove('hidden');
        } else {
            banner.classList.add('hidden');
        }
    }

    // Latest Detection Panel
    const latestBody = document.getElementById('latest-body');
    const latestTs   = document.getElementById('latest-ts');
    const ld = s.latest_detection;
    if (ld) {
        latestBody.innerHTML = buildDetectionCard(ld.animal_type, ld.track_id, ld.confidence, ld.zone, ld.risk_level);
        if (latestTs) latestTs.textContent = 'Active Track #' + (ld.track_id ?? '1');
    }

    // Live Monitor Sidebar
    setText('live-status',       hasError ? 'ERROR' : (s.status || 'IDLE'));
    setText('live-camera-name',  s.camera_name || s.active_camera_id || 'Camera 1');
    setText('live-fps',          s.fps ? s.fps.toFixed(1) + ' FPS' : '—');
    setText('live-animals',      s.current_animals ?? 0);
    setText('live-unique',       s.total_unique_animals ?? 0);
    setText('live-alerts',       s.total_alerts ?? 0);
    setText('live-reason',       s.risk_reason || '—');
    setText('live-source',       s.source_path || '—');

    if (s.active_camera_id) {
        updateActiveCameraButton(s.active_camera_id);
    }

    const liveRiskEl = document.getElementById('live-risk');
    if (liveRiskEl) {
        liveRiskEl.textContent = risk;
        liveRiskEl.className = 'live-val risk-badge ' + riskBadgeClass(risk);
    }

    const monLatest = document.getElementById('monitor-latest');
    if (monLatest && ld) {
        monLatest.innerHTML = buildDetectionCard(ld.animal_type, ld.track_id, ld.confidence, ld.zone, ld.risk_level);
    }

    refreshDashTable();
}

function updateNavDot(running, isError) {
    const dot  = document.getElementById('nav-status-dot');
    const text = document.getElementById('nav-status-text');
    if (!dot || !text) return;

    if (isError) {
        dot.className = 'status-dot dot-error';
        text.textContent = 'ERROR';
    } else if (running) {
        dot.className = 'status-dot dot-running';
        text.textContent = 'ONLINE';
    } else {
        dot.className = 'status-dot dot-idle';
        text.textContent = 'IDLE';
    }
}

async function refreshDashTable() {
    try {
        const res  = await fetch(API.DETECTIONS + '?limit=10&offset=0');
        if (!res.ok) return;
        const data = await res.json();
        renderDetectionsTable('dash-tbody', data.detections, false);
        setText('badge-total', (data.total ?? data.count ?? 0) + ' total');
    } catch(_) {}
}

/* ================================================================
   HISTORY PAGE
   ================================================================ */
let histSearchTimer = null;

function debounceHistory() {
    const searchEl = document.getElementById('hist-search');
    const clearBtn = document.getElementById('btn-clear-search');
    if (searchEl.value.trim()) {
        clearBtn.classList.remove('hidden');
    } else {
        clearBtn.classList.add('hidden');
    }
    clearTimeout(histSearchTimer);
    histSearchTimer = setTimeout(() => { resetAndLoad(); }, 400);
}

function clearSearch() {
    document.getElementById('hist-search').value = '';
    document.getElementById('btn-clear-search').classList.add('hidden');
    resetAndLoad();
}

function resetAndLoad() {
    histPage = 0;
    loadHistory();
}

function clearAllFilters() {
    document.getElementById('hist-search').value    = '';
    document.getElementById('hist-animal').value    = '';
    document.getElementById('hist-risk').value      = '';
    document.getElementById('hist-zone').value      = '';
    document.getElementById('hist-date-from').value = '';
    document.getElementById('hist-date-to').value   = '';
    document.getElementById('btn-clear-search').classList.add('hidden');
    histPage = 0;
    loadHistory();
}

async function loadAnimalDropdown() {
    try {
        const res  = await fetch(API.ANIMAL_TYPES);
        if (!res.ok) return;
        const data = await res.json();
        const sel  = document.getElementById('hist-animal');
        const prev = sel.value;
        sel.innerHTML = '<option value="">All Animals</option>';
        (data.animal_types || []).forEach(type => {
            const opt = document.createElement('option');
            opt.value = type;
            opt.textContent = type.charAt(0) + type.slice(1).toLowerCase();
            sel.appendChild(opt);
        });
        if (prev) sel.value = prev;
    } catch(_) {}
}

async function loadHistory() {
    const search   = (document.getElementById('hist-search').value || '').trim();
    const animal   = document.getElementById('hist-animal').value;
    const risk     = document.getElementById('hist-risk').value;
    const zone     = document.getElementById('hist-zone').value;
    const dateFrom = document.getElementById('hist-date-from').value;
    const dateTo   = document.getElementById('hist-date-to').value;
    const offset   = histPage * HISTORY_PAGE_SIZE;

    const anyFilter = search || animal || risk || zone || dateFrom || dateTo;
    const badge = document.getElementById('filter-active-badge');
    if (badge) {
        if (anyFilter) badge.classList.remove('hidden');
        else           badge.classList.add('hidden');
    }

    const params = new URLSearchParams({ limit: HISTORY_PAGE_SIZE, offset });
    if (animal)   params.set('animal',    animal);
    if (risk)     params.set('risk',      risk);
    if (zone)     params.set('zone',      zone);
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo)   params.set('date_to',   dateTo);
    if (search)   params.set('search',    search);

    const tbody = document.getElementById('hist-tbody');
    tbody.innerHTML = '<tr><td colspan="9" class="empty-row">Loading records…</td></tr>';

    try {
        const res  = await fetch(API.DETECTIONS + '?' + params.toString());
        if (!res.ok) { showHistError('Server error: ' + res.status); return; }
        const data = await res.json();

        histTotalCount = data.total ?? data.count ?? 0;
        setText('hist-count-badge', histTotalCount + ' records');
        renderHistoryTable(data.detections);
        updatePagination();
    } catch(err) {
        showHistError('Cannot connect to backend: ' + err);
    }
}

function showHistError(msg) {
    document.getElementById('hist-tbody').innerHTML =
        `<tr><td colspan="9" class="empty-row">${escHtml(msg)}</td></tr>`;
}

function updatePagination() {
    const totalPages = Math.max(1, Math.ceil(histTotalCount / HISTORY_PAGE_SIZE));
    setText('page-indicator', `Page ${histPage + 1} of ${totalPages}`);
    document.getElementById('btn-prev').disabled = (histPage === 0);
    document.getElementById('btn-next').disabled = (histPage >= totalPages - 1);
}

function changePage(dir) {
    histPage += dir;
    if (histPage < 0) histPage = 0;
    loadHistory();
}

function renderHistoryTable(rows) {
    const tbody = document.getElementById('hist-tbody');
    if (!rows || rows.length === 0) {
        tbody.innerHTML = '<tr><td colspan="9" class="empty-row">No detections match the selected filters.</td></tr>';
        return;
    }

    let html = '';
    rows.forEach(r => {
        const conf    = (r.confidence * 100).toFixed(0);
        const rBadge  = riskBadgeClass(r.risk_level);
        const zBadge  = zoneBadgeClass(r.zone);
        const timeStr = r.timestamp ? r.timestamp.split('.')[0] : '—';
        const confW   = Math.min(100, parseInt(conf));

        let evidHTML = '<span style="color:var(--text-muted);font-size:0.8rem">—</span>';
        if (r.image_path) {
            evidHTML = `<button class="thumb-btn" onclick="openLightbox(${r.id})">📸 View Photo</button>`;
            _evidenceMap[r.id] = r;
        }

        html += `<tr>
            <td style="color:var(--text-muted)">${r.id}</td>
            <td style="font-size:0.78rem;white-space:nowrap;color:var(--text-sub)">${timeStr}</td>
            <td><strong>${escHtml(r.animal_type)}</strong></td>
            <td style="color:var(--text-sub)">#${r.animal_id ?? '—'}</td>
            <td>${confBar(conf, confW)}</td>
            <td><span class="zone-badge ${zBadge}">${escHtml(r.zone)}</span></td>
            <td><span class="risk-badge ${rBadge}">${escHtml(r.risk_level)}</span></td>
            <td style="font-size:0.78rem;color:var(--text-sub);max-width:180px">${escHtml(r.risk_reason || '—')}</td>
            <td>${evidHTML}</td>
        </tr>`;
    });
    tbody.innerHTML = html;
}

function renderDetectionsTable(tbodyId, rows, extended) {
    const tbody = document.getElementById(tbodyId);
    if (!rows || rows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="empty-row">No detections found.</td></tr>`;
        return;
    }
    let html = '';
    rows.forEach(r => {
        const conf    = (r.confidence * 100).toFixed(0);
        const rBadge  = riskBadgeClass(r.risk_level);
        const zBadge  = zoneBadgeClass(r.zone);
        const timeStr = r.timestamp ? r.timestamp.split('.')[0] : '—';
        const confW   = Math.min(100, parseInt(conf));

        html += `<tr>
            <td>${r.id}</td>
            <td style="font-size:0.78rem">${timeStr}</td>
            <td><strong>${escHtml(r.animal_type)}</strong></td>
            <td>${confBar(conf, confW)}</td>
            <td><span class="zone-badge ${zBadge}">${escHtml(r.zone)}</span></td>
            <td><span class="risk-badge ${rBadge}">${escHtml(r.risk_level)}</span></td>
        </tr>`;
    });
    tbody.innerHTML = html;
}

function confBar(pct, width) {
    return `<div class="conf-wrap">
        <div class="conf-bar-bg"><div class="conf-bar" style="width:${width}%"></div></div>
        <span class="conf-pct">${pct}%</span>
    </div>`;
}

/* ================================================================
   EVIDENCE LIGHTBOX
   ================================================================ */
function openLightbox(recordId) {
    const r = _evidenceMap[recordId];
    if (!r || !r.image_path) return;

    const filename = r.image_path.replace(/^evidence\//, '');
    const url      = '/evidence/' + filename;

    document.getElementById('lightbox-img').src = url;

    const conf    = r.confidence ? (r.confidence * 100).toFixed(1) + '%' : '—';
    const timeStr = r.timestamp ? r.timestamp.split('.')[0] : '—';
    const rBadge  = riskBadgeClass(r.risk_level);
    const zBadge  = zoneBadgeClass(r.zone);

    document.getElementById('lightbox-meta').innerHTML = `
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Animal Target</div>
            <div class="lightbox-meta-val">${escHtml(r.animal_type)} #${r.animal_id ?? '—'}</div>
        </div>
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Confidence</div>
            <div class="lightbox-meta-val">${conf}</div>
        </div>
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Danger Zone</div>
            <div class="lightbox-meta-val"><span class="zone-badge ${zBadge}">${escHtml(r.zone)}</span></div>
        </div>
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Assigned Risk</div>
            <div class="lightbox-meta-val"><span class="risk-badge ${rBadge}">${escHtml(r.risk_level)}</span></div>
        </div>
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Timestamp</div>
            <div class="lightbox-meta-val">${timeStr}</div>
        </div>
        <div class="lightbox-meta-item">
            <div class="lightbox-meta-label">Snapshot File</div>
            <div class="lightbox-meta-val" style="font-size:0.75rem">${escHtml(filename)}</div>
        </div>
    `;

    document.getElementById('lightbox').classList.remove('hidden');
    document.body.style.overflow = 'hidden';
}

function closeLightbox(event) {
    if (event && event.target !== document.getElementById('lightbox')) return;
    document.getElementById('lightbox').classList.add('hidden');
    document.getElementById('lightbox-img').src = '';
    document.body.style.overflow = '';
}

document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        const lb = document.getElementById('lightbox');
        if (lb && !lb.classList.contains('hidden')) {
            lb.classList.add('hidden');
            document.getElementById('lightbox-img').src = '';
            document.body.style.overflow = '';
        }
    }
});

/* ================================================================
   ANALYTICS & CHART.JS
   ================================================================ */
async function loadAnalytics() {
    try {
        const res  = await fetch(API.STATISTICS);
        if (!res.ok) return;
        const data = await res.json();

        setText('an-total',      data.total_detections ?? 0);
        setText('an-top-animal', data.most_frequently_detected_animal || '—');
        setText('an-evidence',   data.evidence_count ?? 0);

        // 1. Timeline Chart
        renderTimelineChart(data.detection_timeline || []);

        // 2. Animal Distribution Chart
        renderAnimalChart(data.animal_distribution || {});

        // 3. Risk Distribution Chart
        renderRiskChart(data.risk_distribution || {});

        // 4. Zone Distribution Chart
        renderZoneChart(data.zone_distribution || {});

        // Pure CSS Bar Fallbacks
        renderBars('animal-bars', data.animal_distribution || {}, () => '#448aff');
        renderBars('risk-bars',   data.risk_distribution   || {}, l => l === 'HIGH' ? '#ff5252' : l === 'MEDIUM' ? '#ffd740' : '#00e676');
        renderBars('zone-bars',   data.zone_distribution   || {}, l => l === 'ON ROAD' ? '#ff5252' : l === 'NEAR ROAD' ? '#ffd740' : '#00e676');

        setText('footer-db-count', `Database: ${data.total_detections} records`);
    } catch(err) {
        console.error('Analytics load failed:', err);
    }
}

function renderTimelineChart(timeline) {
    const canvas = document.getElementById('chart-timeline');
    if (!canvas || typeof Chart === 'undefined') return;

    const labels = timeline.map(t => t.time);
    const counts = timeline.map(t => t.count);

    if (chartTimelineInstance) {
        chartTimelineInstance.destroy();
    }

    chartTimelineInstance = new Chart(canvas, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Detections Recorded',
                data: counts,
                borderColor: '#448aff',
                backgroundColor: 'rgba(68, 138, 255, 0.15)',
                borderWidth: 2,
                fill: true,
                tension: 0.3,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { beginAtZero: true, ticks: { precision: 0 } }
            },
            plugins: {
                legend: { display: false }
            }
        }
    });
}

function renderAnimalChart(animalDist) {
    const canvas = document.getElementById('chart-animal');
    if (!canvas || typeof Chart === 'undefined') return;

    const labels = Object.keys(animalDist);
    const data   = Object.values(animalDist);

    if (chartAnimalInstance) {
        chartAnimalInstance.destroy();
    }

    chartAnimalInstance = new Chart(canvas, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: ['#448aff', '#00e676', '#ffd740', '#ff5252', '#ab47bc', '#26a69a', '#ffa726']
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom' }
            }
        }
    });
}

function renderRiskChart(riskDist) {
    const canvas = document.getElementById('chart-risk');
    if (!canvas || typeof Chart === 'undefined') return;

    const labels = ['HIGH', 'MEDIUM', 'LOW'];
    const data   = labels.map(k => riskDist[k] || 0);

    if (chartRiskInstance) {
        chartRiskInstance.destroy();
    }

    chartRiskInstance = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: ['High Risk', 'Medium Risk', 'Low Risk'],
            datasets: [{
                data: data,
                backgroundColor: ['#ff5252', '#ffd740', '#00e676']
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
        }
    });
}

function renderZoneChart(zoneDist) {
    const canvas = document.getElementById('chart-zone');
    if (!canvas || typeof Chart === 'undefined') return;

    const labels = ['ON ROAD', 'NEAR ROAD', 'SAFE'];
    const data   = labels.map(k => zoneDist[k] || 0);

    if (chartZoneInstance) {
        chartZoneInstance.destroy();
    }

    chartZoneInstance = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: ['On Road', 'Near Road', 'Safe'],
            datasets: [{
                data: data,
                backgroundColor: ['#ff5252', '#ffd740', '#00e676']
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
        }
    });
}

function renderBars(containerId, distribution, colorFn) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const entries = Object.entries(distribution).sort((a, b) => b[1] - a[1]);
    if (entries.length === 0) {
        container.innerHTML = '<div class="empty-state">No records yet.</div>';
        return;
    }
    const max = entries[0][1] || 1;

    let html = '';
    entries.forEach(([label, count]) => {
        const pct = Math.round((count / max) * 100);
        const color = colorFn(label);
        html += `<div class="bar-item">
            <span class="bar-label">${escHtml(label)}</span>
            <div class="bar-track">
                <div class="bar-fill" style="width:${pct}%;background:${color}"></div>
            </div>
            <span class="bar-count">${count}</span>
        </div>`;
    });
    container.innerHTML = html;
}

/* ================================================================
   SETTINGS & CONFIGURATION
   ================================================================ */
async function loadConfig() {
    try {
        const res = await fetch(API.CONFIG);
        if (!res.ok) return;
        const cfg = await res.json();

        const modelInput  = document.getElementById('cfg-model-path');
        const sliderInput = document.getElementById('cfg-conf-slider');
        const sliderVal   = document.getElementById('cfg-conf-val');
        const targetCls   = document.getElementById('cfg-target-classes');

        if (modelInput)  modelInput.value  = cfg.model_path || 'models/animal_model.pt';
        if (sliderInput) sliderInput.value = cfg.conf_threshold || 0.35;
        if (sliderVal)   sliderVal.textContent = cfg.conf_threshold ? cfg.conf_threshold.toFixed(2) : '0.35';
        if (targetCls && cfg.target_classes) {
            targetCls.textContent = cfg.target_classes.join(', ');
        }
    } catch(err) {
        console.error('Config fetch failed:', err);
    }
}

function onConfSliderChange(val) {
    const display = document.getElementById('cfg-conf-val');
    if (display) display.textContent = parseFloat(val).toFixed(2);
}

async function saveModelPath() {
    const path = document.getElementById('cfg-model-path').value.trim();
    if (!path) return;

    try {
        const res = await fetch(API.CONFIG, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ model_path: path })
        });
        const data = await res.json();
        if (!res.ok) {
            alert('Failed to set model: ' + (data.error || res.statusText));
            return;
        }
        alert('Model path updated to: ' + data.model_path);
    } catch(err) {
        alert('Network error updating model: ' + err);
    }
}

async function saveConfidenceThreshold() {
    const val = parseFloat(document.getElementById('cfg-conf-slider').value);
    try {
        const res = await fetch(API.CONFIG, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ conf_threshold: val })
        });
        const data = await res.json();
        if (!res.ok) {
            alert('Failed to update threshold: ' + (data.error || res.statusText));
            return;
        }
        alert('Confidence threshold updated to: ' + data.conf_threshold);
    } catch(err) {
        alert('Network error updating threshold: ' + err);
    }
}

/* ================================================================
   HTML CARD & BADGE BUILDERS
   ================================================================ */
function buildDetectionCard(animalType, animalId, confidence, zone, riskLevel, timestamp) {
    const conf   = confidence ? (confidence * 100).toFixed(0) + '%' : '—';
    const rBadge = riskBadgeClass(riskLevel);
    const zBadge = zoneBadgeClass(zone);
    const tsLine = timestamp ? `<div class="det-row"><span>${timestamp.split('.')[0]}</span></div>` : '';
    return `<div class="detection-card">
        <div class="det-animal">${escHtml(animalType || '—')} <span style="font-size:1rem;color:var(--text-sub)">#${animalId || 0}</span></div>
        <div class="det-row"><strong>Confidence:</strong> ${conf}</div>
        <div class="det-row"><strong>Zone:</strong> <span class="zone-badge ${zBadge}">${escHtml(zone || '—')}</span></div>
        <div class="det-row"><strong>Risk:</strong> <span class="risk-badge ${rBadge}">${escHtml(riskLevel || '—')}</span></div>
        ${tsLine}
    </div>`;
}

function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
}

function escHtml(str) {
    if (str == null) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function riskClass(risk) {
    if (risk === 'HIGH')   return 'risk-high';
    if (risk === 'MEDIUM') return 'risk-medium';
    if (risk === 'LOW')    return 'risk-low';
    return '';
}

function riskBadgeClass(risk) {
    if (risk === 'HIGH')   return 'badge-HIGH';
    if (risk === 'MEDIUM') return 'badge-MEDIUM';
    if (risk === 'LOW')    return 'badge-LOW';
    return '';
}

function zoneBadgeClass(zone) {
    if (zone === 'ON ROAD')   return 'zone-ON-ROAD';
    if (zone === 'NEAR ROAD') return 'zone-NEAR-ROAD';
    if (zone === 'SAFE')      return 'zone-SAFE';
    return '';
}

/* ================================================================
   BOOTSTRAP
   ================================================================ */
(async function init() {
    try {
        const res = await fetch(API.STATUS);
        if (res.ok) {
            const data = await res.json();
            updateStatusUI(data);
            if (data.is_running) {
                isRunning = true;
                setBtn(true);
                syncMonitorVideoFeed();
                startPolling();
            } else {
                pollTimer = setInterval(pollStatus, POLL_INTERVAL_SLOW);
            }
        }
    } catch(_) {
        updateNavDot(false, false);
    }
    loadAnalytics();
})();

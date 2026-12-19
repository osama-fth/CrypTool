document.addEventListener('DOMContentLoaded', () => {
    const API_BASE_URL = window.location.origin.includes(':5173') ? 'http://localhost:8080' : '';

    // =========================================================================
    // 1. CORE UTILITIES (API CLIENT, LOADING STATES, COPY, TOASTS, ERRORS)
    // =========================================================================

    function setInlineAlert(el, message, tone = 'danger') {
        if (!el) return;
        if (!message) {
            el.hidden = true;
            el.textContent = '';
            return;
        }
        el.className = `inline-alert ${tone}`;
        el.textContent = message;
        el.hidden = false;
    }

    async function withButtonLoading(button, loadingLabel, fn) {
        if (!button) return fn();
        const originalText = button.textContent;
        button.disabled = true;
        button.setAttribute('aria-busy', 'true');
        button.textContent = '';

        const spinner = document.createElement('span');
        spinner.className = 'spinner';
        spinner.setAttribute('aria-hidden', 'true');
        const label = document.createElement('span');
        label.textContent = loadingLabel;
        button.append(spinner, label);

        try {
            return await fn();
        } finally {
            button.disabled = false;
            button.removeAttribute('aria-busy');
            button.textContent = originalText;
        }
    }

    async function apiPostJson(endpoint, fields) {
        const formData = new FormData();
        for (const [key, value] of Object.entries(fields)) {
            formData.append(key, value);
        }
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            method: 'POST',
            body: formData,
        });

        let payload = null;
        try {
            payload = await response.json();
        } catch {
            payload = null;
        }

        if (!response.ok) {
            const detail =
                (payload && typeof payload.detail === 'string' && payload.detail) ||
                `Errore HTTP ${response.status}`;
            throw new Error(detail);
        }
        return payload;
    }

    async function apiGetJson(endpoint) {
        const response = await fetch(`${API_BASE_URL}${endpoint}`);
        const payload = await response.json().catch(() => null);
        if (!response.ok) {
            throw new Error((payload && payload.detail) || `Errore HTTP ${response.status}`);
        }
        return payload;
    }

    function announce(message) {
        if (typeof document.ariaNotify === 'function') {
            document.ariaNotify(message);
            return;
        }
        const announcer = document.getElementById('srAnnouncer');
        if (!announcer) return;
        announcer.textContent = '';
        window.setTimeout(() => {
            announcer.textContent = message;
        }, 30);
    }

    function showToast(message, isError = false) {
        const region = document.getElementById('toastRegion');
        if (!region) return;

        const supportsPopover = Object.hasOwn(HTMLElement.prototype, 'popover');
        if (supportsPopover && !region.hasAttribute('popover')) {
            region.setAttribute('popover', 'manual');
        }

        const toast = document.createElement('div');
        toast.className = `toast-item ${isError ? 'danger' : 'success'}`;
        toast.setAttribute('role', 'status');

        const textSpan = document.createElement('span');
        textSpan.textContent = message;

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'toast-close';
        closeBtn.setAttribute('aria-label', 'Chiudi notifica');
        closeBtn.textContent = '×';

        let dismissTimer = null;
        const removeToast = () => {
            if (dismissTimer) window.clearTimeout(dismissTimer);
            toast.remove();
            if (supportsPopover && region.childElementCount === 0 && region.matches(':popover-open')) {
                try {
                    region.hidePopover();
                } catch {
                    // Ignore if already closed
                }
            }
        };

        closeBtn.addEventListener('click', removeToast);
        toast.append(textSpan, closeBtn);
        region.appendChild(toast);

        if (supportsPopover && !region.matches(':popover-open')) {
            try {
                region.showPopover();
            } catch {
                // Fallback: remains visible via fixed positioning
            }
        }

        announce(message);

        const scheduleDismiss = () => {
            dismissTimer = window.setTimeout(() => {
                if (toast.contains(document.activeElement)) {
                    scheduleDismiss();
                    return;
                }
                removeToast();
            }, isError ? 5200 : 3400);
        };

        toast.addEventListener('mouseenter', () => {
            if (dismissTimer) window.clearTimeout(dismissTimer);
        });
        toast.addEventListener('mouseleave', scheduleDismiss);
        toast.addEventListener('focusin', () => {
            if (dismissTimer) window.clearTimeout(dismissTimer);
        });
        toast.addEventListener('focusout', scheduleDismiss);

        scheduleDismiss();
    }

    function formatBytes(bytes) {
        if (!bytes) return '0 B';
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function flipLastHexByte(hexStr) {
        if (!hexStr || hexStr.length < 2) return hexStr;
        const lastByte = parseInt(hexStr.slice(-2), 16);
        if (Number.isNaN(lastByte)) return hexStr;
        const flipped = (lastByte ^ 0xff).toString(16).padStart(2, '0');
        return hexStr.slice(0, -2) + flipped;
    }

    // =========================================================================
    // 2. THEME TOGGLE (Two-State Modern Web Guidance Pattern)
    // =========================================================================

    function getSystemScheme() {
        return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }

    function applyColorScheme(value) {
        const meta = document.querySelector('meta[name="color-scheme"]');
        if (value === 'dark' || value === 'light') {
            if (meta) meta.content = value;
            document.documentElement.dataset.theme = value;
        } else {
            if (meta) meta.content = 'light dark';
            delete document.documentElement.dataset.theme;
        }
    }

    document.querySelectorAll('.js-theme-toggle').forEach((btn) => {
        btn.addEventListener('click', () => {
            let stored = null;
            try {
                stored = localStorage.getItem('color-scheme');
            } catch {
                stored = null;
            }
            const system = getSystemScheme();
            const currentRendered = stored === 'dark' || stored === 'light' ? stored : system;
            const target = currentRendered === 'dark' ? 'light' : 'dark';

            try {
                if (target === system) {
                    localStorage.removeItem('color-scheme');
                    applyColorScheme(null);
                } else {
                    localStorage.setItem('color-scheme', target);
                    applyColorScheme(target);
                }
            } catch {
                applyColorScheme(target);
            }
        });
    });

    window.addEventListener('storage', (e) => {
        if (e.key === 'color-scheme') {
            applyColorScheme(e.newValue);
        }
    });

    // =========================================================================
    // 3. PASSWORD VISIBILITY TOGGLES & COPY BUTTONS
    // =========================================================================

    function createEyeIcon(visible) {
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('width', '17');
        svg.setAttribute('height', '17');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('stroke', 'currentColor');
        svg.setAttribute('stroke-width', '2');
        svg.setAttribute('stroke-linecap', 'round');
        svg.setAttribute('stroke-linejoin', 'round');
        svg.setAttribute('aria-hidden', 'true');

        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        path.setAttribute('d', 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z');
        const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        circle.setAttribute('cx', '12');
        circle.setAttribute('cy', '12');
        circle.setAttribute('r', '3');
        svg.append(path, circle);

        if (visible) {
            const slash = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            slash.setAttribute('x1', '2');
            slash.setAttribute('y1', '2');
            slash.setAttribute('x2', '22');
            slash.setAttribute('y2', '22');
            svg.append(slash);
        }
        return svg;
    }

    document.querySelectorAll('.js-toggle-password').forEach((btn) => {
        btn.replaceChildren(createEyeIcon(false));
        btn.addEventListener('click', () => {
            const input = document.getElementById(btn.dataset.target);
            if (!input) return;
            const showing = input.type === 'password';
            input.type = showing ? 'text' : 'password';
            btn.setAttribute('aria-pressed', String(showing));
            btn.setAttribute('aria-label', showing ? 'Nascondi password' : 'Mostra password');
            btn.replaceChildren(createEyeIcon(showing));
        });
    });

    document.querySelectorAll('.js-copy-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const target = document.getElementById(btn.dataset.copyTarget);
            if (!target) return;
            const value = 'value' in target ? target.value : target.textContent;
            if (!value || !value.trim()) {
                showToast('Nessun contenuto da copiare', true);
                return;
            }
            try {
                await navigator.clipboard.writeText(value);
                const prev = btn.textContent;
                btn.textContent = 'Copiato ✓';
                window.setTimeout(() => {
                    btn.textContent = prev;
                }, 1500);
                showToast('Copiato negli appunti');
            } catch {
                showToast('Impossibile accedere agli appunti', true);
            }
        });
    });

    // =========================================================================
    // 4. RESPONSIVE SIDEBAR DRAWER & HASH DEEP-LINK NAVIGATION
    // =========================================================================

    const sidebar = document.getElementById('sidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    const mainStage = document.getElementById('main-content');
    const btnOpenSidebar = document.getElementById('btnOpenSidebar');
    const btnCloseSidebar = document.getElementById('btnCloseSidebar');
    const navButtons = Array.from(document.querySelectorAll('.nav-item-btn'));
    const toolViews = Array.from(document.querySelectorAll('.tool-view'));

    function setDrawerOpen(open) {
        if (!sidebar || !backdrop || !btnOpenSidebar) return;
        sidebar.classList.toggle('open', open);
        backdrop.classList.toggle('open', open);
        btnOpenSidebar.setAttribute('aria-expanded', String(open));
        if (mainStage && window.innerWidth <= 960) {
            mainStage.inert = open;
        } else if (mainStage) {
            mainStage.inert = false;
        }
        if (open) {
            const activeNav = sidebar.querySelector('.nav-item-btn.active');
            if (activeNav) activeNav.focus();
        } else if (window.innerWidth <= 960) {
            btnOpenSidebar.focus();
        }
    }

    if (btnOpenSidebar) btnOpenSidebar.addEventListener('click', () => setDrawerOpen(true));
    if (btnCloseSidebar) btnCloseSidebar.addEventListener('click', () => setDrawerOpen(false));
    if (backdrop) backdrop.addEventListener('click', () => setDrawerOpen(false));

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && sidebar && sidebar.classList.contains('open')) {
            setDrawerOpen(false);
        }
    });

    window.addEventListener('resize', () => {
        if (window.innerWidth > 960 && mainStage) {
            mainStage.inert = false;
            if (sidebar) sidebar.classList.remove('open');
            if (backdrop) backdrop.classList.remove('open');
        }
    });

    function activateViewByHash(hashName, updateHash = true) {
        const cleanHash = (hashName || 'caesar').replace(/^#/, '');
        const matchedBtn =
            navButtons.find((b) => b.dataset.hash === cleanHash) || navButtons[0];
        if (!matchedBtn) return;

        const targetViewId = matchedBtn.dataset.view;
        navButtons.forEach((b) => {
            const isActive = b === matchedBtn;
            b.classList.toggle('active', isActive);
            if (isActive) {
                b.setAttribute('aria-current', 'page');
            } else {
                b.removeAttribute('aria-current');
            }
        });

        toolViews.forEach((v) => v.classList.toggle('active', v.id === targetViewId));
        document.title = `${matchedBtn.dataset.title} | CrypTool`;

        if (updateHash && window.location.hash !== `#${matchedBtn.dataset.hash}`) {
            history.replaceState(null, '', `#${matchedBtn.dataset.hash}`);
        }
        if (window.innerWidth <= 960) {
            setDrawerOpen(false);
        }
    }

    navButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
            activateViewByHash(btn.dataset.hash, true);
        });
    });

    window.addEventListener('hashchange', () => {
        activateViewByHash(window.location.hash, false);
    });

    activateViewByHash(window.location.hash || 'caesar', false);

    // =========================================================================
    // 5. LIVE HEALTH CHECK & GROVER IMPACT MATRIX
    // =========================================================================

    async function loadSystemHealth() {
        const dot = document.getElementById('apiHealthDot');
        const text = document.getElementById('apiHealthText');
        try {
            const health = await apiGetJson('/api/health');
            if (dot) dot.className = 'status-dot success';
            const pqcMode = health.pqc_native?.ml_kem ? 'PQC Nativo' : 'PQC Simulatore';
            if (text) text.textContent = `API v${health.version} • ${pqcMode}`;
        } catch {
            if (dot) dot.className = 'status-dot danger';
            if (text) text.textContent = 'API non raggiungibile';
        }
    }

    async function loadGroverMatrix() {
        const principleEl = document.getElementById('groverPrinciple');
        const tbody = document.getElementById('groverTableBody');
        const summaryEl = document.getElementById('groverSummary');
        if (!tbody) return;

        try {
            const data = await apiGetJson('/api/quantum/grover');
            if (principleEl) principleEl.textContent = data.principle;
            tbody.replaceChildren();

            const baselineRows = [
                {
                    algorithm: 'RSA-2048',
                    threat: 'Shor O((log N)³)',
                    security: '0 bit (Compromesso)',
                    rec: 'Migrare a ML-KEM / ML-DSA',
                    tone: 'row-danger',
                },
                {
                    algorithm: 'ECC-256',
                    threat: 'Shor O((log N)³)',
                    security: '0 bit (Compromesso)',
                    rec: 'Migrare a ML-KEM / ML-DSA',
                    tone: 'row-danger',
                },
            ];

            const rows = [
                ...baselineRows,
                ...(data.implications || []).map((item) => ({
                    algorithm: item.algorithm,
                    threat: 'Grover O(√N)',
                    security: `${item.quantum_security_bits} bit (da ${item.classical_security_bits})`,
                    rec: item.recommendation,
                    tone: item.quantum_security_bits < 128 ? 'row-warning' : 'row-success',
                })),
            ];

            rows.forEach((r) => {
                const tr = document.createElement('tr');
                tr.className = r.tone;

                const tdAlgo = document.createElement('td');
                const strong = document.createElement('strong');
                strong.textContent = r.algorithm;
                tdAlgo.appendChild(strong);

                const tdThreat = document.createElement('td');
                tdThreat.className = 'font-mono';
                tdThreat.textContent = r.threat;

                const tdSec = document.createElement('td');
                tdSec.textContent = r.security;

                const tdRec = document.createElement('td');
                tdRec.textContent = r.rec;

                tr.append(tdAlgo, tdThreat, tdSec, tdRec);
                tbody.appendChild(tr);
            });

            if (summaryEl && data.summary) {
                setInlineAlert(summaryEl, data.summary, 'warning');
            }
        } catch (err) {
            if (principleEl) {
                principleEl.textContent = `Impossibile caricare la matrice Grover: ${err.message}`;
            }
        }
    }

    loadSystemHealth();
    loadGroverMatrix();

    // =========================================================================
    // 6. TOOL HANDLERS
    // =========================================================================

    // --- 1. CESARE ---
    const caesarForm = document.getElementById('caesarForm');
    if (caesarForm) {
        caesarForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('caesarError');
            setInlineAlert(errEl, '');
            const btn = caesarForm.querySelector('button[type="submit"]');
            const decode = document.getElementById('caesarDecode').checked;

            await withButtonLoading(btn, 'Elaborazione…', async () => {
                try {
                    const data = await apiPostJson('/api/caesar', {
                        text: document.getElementById('caesarText').value,
                        shift: document.getElementById('caesarShift').value,
                        decode,
                    });
                    document.getElementById('caesarResult').textContent = data.result;
                    document.getElementById('caesarResultContainer').hidden = false;
                    if (!decode) {
                        document.getElementById('caesarCiphertext').value = data.result;
                    }
                    showToast('Operazione Cesare completata');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const caesarBruteforceForm = document.getElementById('caesarBruteforceForm');
    if (caesarBruteforceForm) {
        caesarBruteforceForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('caesarBruteError');
            setInlineAlert(errEl, '');
            const btn = caesarBruteforceForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Attacco in corso…', async () => {
                try {
                    const data = await apiPostJson('/api/caesar/bruteforce', {
                        ciphertext: document.getElementById('caesarCiphertext').value,
                    });
                    document.getElementById('caesarBruteforceTime').textContent = `${data.total_ms} ms`;

                    const table = document.createElement('table');
                    table.className = 'data-table';
                    const thead = document.createElement('thead');
                    const hRow = document.createElement('tr');
                    ['Shift', 'Plaintext candidato'].forEach((label) => {
                        const th = document.createElement('th');
                        th.scope = 'col';
                        th.textContent = label;
                        hRow.appendChild(th);
                    });
                    thead.appendChild(hRow);

                    const tbody = document.createElement('tbody');
                    data.results.forEach((item) => {
                        const tr = document.createElement('tr');
                        const tdShift = document.createElement('td');
                        tdShift.className = 'font-mono';
                        tdShift.textContent = `+${item.shift}`;
                        const tdPlain = document.createElement('td');
                        tdPlain.className = 'font-mono';
                        tdPlain.textContent = item.plaintext;
                        tr.append(tdShift, tdPlain);
                        tbody.appendChild(tr);
                    });

                    table.append(thead, tbody);
                    document.getElementById('caesarBruteforceResults').replaceChildren(table);
                    document.getElementById('caesarBruteContainer').hidden = false;
                    showToast('Brute force completato (25 combinazioni)');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 2. VIGENERE ---
    const vigenereForm = document.getElementById('vigenereForm');
    if (vigenereForm) {
        vigenereForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('vigenereError');
            setInlineAlert(errEl, '');
            const btn = vigenereForm.querySelector('button[type="submit"]');
            const decode = document.getElementById('vigenereDecode').checked;

            await withButtonLoading(btn, 'Elaborazione…', async () => {
                try {
                    const data = await apiPostJson('/api/vigenere', {
                        text: document.getElementById('vigenereText').value,
                        key: document.getElementById('vigenereKey').value,
                        decode,
                    });
                    document.getElementById('vigenereResult').textContent = data.result;
                    document.getElementById('vigenereResultContainer').hidden = false;
                    if (!decode) {
                        document.getElementById('vigenereAttackText').value = data.result;
                    }
                    showToast('Operazione Vigenère completata');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const vigenereDictionaryForm = document.getElementById('vigenereDictionaryForm');
    if (vigenereDictionaryForm) {
        vigenereDictionaryForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('vigenereAttackError');
            setInlineAlert(errEl, '');
            const btn = vigenereDictionaryForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Scansione dizionario…', async () => {
                try {
                    const data = await apiPostJson('/api/vigenere/dictionaryattack', {
                        text: document.getElementById('vigenereAttackText').value,
                        dictionary: document.getElementById('vigenereDictionary').value,
                    });
                    document.getElementById('vigenereAttackTime').textContent = `${data.total_ms} ms`;

                    const table = document.createElement('table');
                    table.className = 'data-table';
                    const thead = document.createElement('thead');
                    const hRow = document.createElement('tr');
                    ['Chiave', 'Plaintext candidato'].forEach((label) => {
                        const th = document.createElement('th');
                        th.scope = 'col';
                        th.textContent = label;
                        hRow.appendChild(th);
                    });
                    thead.appendChild(hRow);

                    const tbody = document.createElement('tbody');
                    data.results.forEach((item) => {
                        const tr = document.createElement('tr');
                        const tdKey = document.createElement('td');
                        tdKey.className = 'font-mono';
                        tdKey.textContent = item.key;
                        const tdPlain = document.createElement('td');
                        tdPlain.className = 'font-mono';
                        tdPlain.textContent = item.plaintext;
                        tr.append(tdKey, tdPlain);
                        tbody.appendChild(tr);
                    });

                    table.append(thead, tbody);
                    document.getElementById('vigenereDictionaryResults').replaceChildren(table);
                    document.getElementById('vigenereAttackContainer').hidden = false;
                    showToast('Attacco a dizionario completato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 3. HASH ---
    const hashForm = document.getElementById('hashForm');
    if (hashForm) {
        hashForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('hashError');
            setInlineAlert(errEl, '');
            const btn = hashForm.querySelector('button[type="submit"]');
            const algorithm = document.getElementById('hashAlgorithm').value;

            await withButtonLoading(btn, 'Calcolo…', async () => {
                try {
                    const data = await apiPostJson('/api/hash', {
                        text: document.getElementById('hashText').value,
                        algorithm,
                    });
                    document.getElementById('hashResult').textContent = data.result;
                    document.getElementById('hashResultContainer').hidden = false;
                    document.getElementById('hashTarget').value = data.result;
                    document.getElementById('hashAttackAlgorithm').value = algorithm;
                    showToast('Digest calcolato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const hashDictionaryForm = document.getElementById('hashDictionaryForm');
    if (hashDictionaryForm) {
        hashDictionaryForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('hashAttackError');
            setInlineAlert(errEl, '');
            const btn = hashDictionaryForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Ricerca…', async () => {
                try {
                    const data = await apiPostJson('/api/hash/dictionaryattack', {
                        hash: document.getElementById('hashTarget').value.trim(),
                        algorithm: document.getElementById('hashAttackAlgorithm').value,
                        dictionary: document.getElementById('hashDictionary').value,
                    });
                    document.getElementById('hashAttackTime').textContent = `${data.total_ms} ms`;

                    const outDiv = document.getElementById('hashDictionaryResults');
                    outDiv.replaceChildren();
                    const alertBox = document.createElement('div');

                    if (!data.results || data.results.length === 0) {
                        alertBox.className = 'inline-alert warning';
                        alertBox.textContent = 'Nessuna corrispondenza trovata nella wordlist.';
                    } else {
                        alertBox.className = 'inline-alert success';
                        const strong = document.createElement('strong');
                        strong.textContent = 'Preimage trovata: ';
                        const code = document.createElement('code');
                        code.className = 'font-mono';
                        code.textContent = data.results[0].text;
                        alertBox.append(strong, code);
                    }
                    outDiv.appendChild(alertBox);
                    document.getElementById('hashAttackContainer').hidden = false;
                    showToast('Lookup completato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 4. BCRYPT ---
    const bcryptForm = document.getElementById('bcryptForm');
    if (bcryptForm) {
        bcryptForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('bcryptError');
            setInlineAlert(errEl, '');
            const btn = bcryptForm.querySelector('button[type="submit"]');
            const password = document.getElementById('bcryptPassword').value;

            await withButtonLoading(btn, 'Calcolo hash adattivo…', async () => {
                try {
                    const data = await apiPostJson('/api/hash/bcrypt', {
                        password,
                        rounds1: document.getElementById('bcryptRounds1').value,
                        rounds2: document.getElementById('bcryptRounds2').value,
                        rounds3: document.getElementById('bcryptRounds3').value,
                    });

                    const table = document.createElement('table');
                    table.className = 'data-table';
                    const thead = document.createElement('thead');
                    const hRow = document.createElement('tr');
                    ['Cost', 'Tempo', 'Hash Bcrypt'].forEach((label) => {
                        const th = document.createElement('th');
                        th.scope = 'col';
                        th.textContent = label;
                        hRow.appendChild(th);
                    });
                    thead.appendChild(hRow);

                    const tbody = document.createElement('tbody');
                    data.bcrypt.forEach((item) => {
                        const tr = document.createElement('tr');

                        const tdRounds = document.createElement('td');
                        tdRounds.className = 'font-mono';
                        tdRounds.textContent = String(item.rounds);

                        const tdTime = document.createElement('td');
                        tdTime.className = 'font-mono';
                        tdTime.textContent = `${item.time_ms} ms`;

                        const tdHash = document.createElement('td');
                        const code = document.createElement('code');
                        code.className = 'font-mono';
                        code.style.wordBreak = 'break-all';
                        code.textContent = item.hash;
                        tdHash.appendChild(code);

                        tr.append(tdRounds, tdTime, tdHash);
                        tbody.appendChild(tr);
                    });

                    table.append(thead, tbody);
                    document.getElementById('bcryptResults').replaceChildren(table);
                    document.getElementById('bcryptResultsContainer').hidden = false;

                    if (data.bcrypt.length > 0) {
                        document.getElementById('bcryptVerifyHash').value = data.bcrypt[0].hash;
                        document.getElementById('bcryptVerifyPassword').value = password;
                    }
                    showToast('Benchmark Bcrypt completato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const bcryptVerifyForm = document.getElementById('bcryptVerifyForm');
    if (bcryptVerifyForm) {
        bcryptVerifyForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('bcryptVerifyError');
            setInlineAlert(errEl, '');
            const btn = bcryptVerifyForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Verifica…', async () => {
                try {
                    const data = await apiPostJson('/api/hash/bcrypt-verify', {
                        password: document.getElementById('bcryptVerifyPassword').value,
                        hashedPassword: document.getElementById('bcryptVerifyHash').value.trim(),
                    });
                    const resBox = document.getElementById('bcryptVerifyResult');
                    document.getElementById('bcryptVerifyResultContainer').hidden = false;
                    if (data.verified) {
                        setInlineAlert(resBox, 'Corrispondenza verificata: la password è corretta.', 'success');
                        showToast('Password verificata');
                    } else {
                        setInlineAlert(resBox, 'Nessuna corrispondenza: password errata.', 'danger');
                        showToast('Password non corrispondente', true);
                    }
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 5. AES-256-GCM (Dropzones + Chunked Download) ---
    function setupDropzone(inputId, labelId) {
        const input = document.getElementById(inputId);
        const label = document.getElementById(labelId);
        const zone = document.querySelector(`[data-dropzone-for="${inputId}"]`);
        if (!input || !label || !zone) return;

        const updateFileInfo = () => {
            const file = input.files && input.files[0];
            if (file) {
                label.textContent = `${file.name} (${formatBytes(file.size)})`;
            } else {
                label.textContent = 'Trascina un file qui o clicca per selezionarlo';
            }
        };

        input.addEventListener('change', updateFileInfo);
        ['dragenter', 'dragover'].forEach((ev) => {
            zone.addEventListener(ev, (e) => {
                e.preventDefault();
                zone.classList.add('dragover');
            });
        });
        ['dragleave', 'drop'].forEach((ev) => {
            zone.addEventListener(ev, () => zone.classList.remove('dragover'));
        });
    }

    setupDropzone('encryptFile', 'encryptFileLabel');
    setupDropzone('decryptFile', 'decryptFileLabel');

    function extractFilenameFromDisposition(header, fallback) {
        if (!header) return fallback;
        const match = header.match(/filename="([^"]+)"/i);
        return match && match[1] ? match[1] : fallback;
    }

    function triggerBlobDownload(blob, filename) {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    }

    const encryptFileForm = document.getElementById('encryptFileForm');
    if (encryptFileForm) {
        encryptFileForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const statusEl = document.getElementById('aesEncryptStatus');
            setInlineAlert(statusEl, '');
            const file = document.getElementById('encryptFile').files[0];
            const password = document.getElementById('encryptPassword').value;
            if (!file) return;

            const btn = encryptFileForm.querySelector('button[type="submit"]');
            await withButtonLoading(btn, 'Derivazione PBKDF2 & cifratura…', async () => {
                try {
                    const formData = new FormData();
                    formData.append('file', file);
                    formData.append('password', password);

                    const response = await fetch(`${API_BASE_URL}/api/aes/encrypt-file`, {
                        method: 'POST',
                        body: formData,
                    });
                    if (!response.ok) {
                        const err = await response.json().catch(() => null);
                        throw new Error((err && err.detail) || `Errore HTTP ${response.status}`);
                    }
                    const blob = await response.blob();
                    const outName = extractFilenameFromDisposition(
                        response.headers.get('content-disposition'),
                        `${file.name}.enc`
                    );
                    triggerBlobDownload(blob, outName);
                    setInlineAlert(statusEl, `File cifrato scaricato: ${outName} (${formatBytes(blob.size)})`, 'success');
                    showToast('File cifrato con AES-256-GCM');
                } catch (err) {
                    setInlineAlert(statusEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const decryptFileForm = document.getElementById('decryptFileForm');
    if (decryptFileForm) {
        decryptFileForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const statusEl = document.getElementById('aesDecryptStatus');
            setInlineAlert(statusEl, '');
            const file = document.getElementById('decryptFile').files[0];
            const password = document.getElementById('decryptPassword').value;
            if (!file) return;

            const btn = decryptFileForm.querySelector('button[type="submit"]');
            await withButtonLoading(btn, 'Verifica tag GCM & decifratura…', async () => {
                try {
                    const formData = new FormData();
                    formData.append('file', file);
                    formData.append('password', password);

                    const response = await fetch(`${API_BASE_URL}/api/aes/decrypt-file`, {
                        method: 'POST',
                        body: formData,
                    });
                    if (!response.ok) {
                        const err = await response.json().catch(() => null);
                        throw new Error((err && err.detail) || `Errore HTTP ${response.status}`);
                    }
                    const blob = await response.blob();
                    const fallbackName = file.name.endsWith('.enc')
                        ? file.name.slice(0, -4)
                        : `decrypted_${file.name}`;
                    const outName = extractFilenameFromDisposition(
                        response.headers.get('content-disposition'),
                        fallbackName
                    );
                    triggerBlobDownload(blob, outName);
                    setInlineAlert(statusEl, `Tag GCM valido. File decifrato scaricato: ${outName}`, 'success');
                    showToast('File decifrato con successo');
                } catch (err) {
                    setInlineAlert(statusEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 6. RSA ---
    const btnGenerateRsa = document.getElementById('btnGenerateRsa');
    if (btnGenerateRsa) {
        btnGenerateRsa.addEventListener('click', async () => {
            const errEl = document.getElementById('rsaKeygenError');
            setInlineAlert(errEl, '');
            const keySize = document.getElementById('rsaKeySize').value;

            await withButtonLoading(btnGenerateRsa, `Generazione RSA-${keySize}…`, async () => {
                try {
                    const data = await apiPostJson('/api/rsa/generate', { key_size: keySize });
                    document.getElementById('rsaPublicKey').value = data.public_key;
                    document.getElementById('rsaPrivateKey').value = data.private_key;
                    showToast(`Coppia RSA-${keySize} generata`);
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const rsaEncryptForm = document.getElementById('rsaEncryptForm');
    if (rsaEncryptForm) {
        rsaEncryptForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('rsaEncryptError');
            setInlineAlert(errEl, '');
            const btn = rsaEncryptForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Cifratura…', async () => {
                try {
                    const data = await apiPostJson('/api/rsa/encrypt', {
                        public_key: document.getElementById('rsaPublicKey').value.trim(),
                        message: document.getElementById('rsaMessage').value,
                    });
                    document.getElementById('rsaEncryptResult').textContent = data.ciphertext;
                    document.getElementById('rsaEncryptResultContainer').hidden = false;
                    document.getElementById('rsaCiphertext').value = data.ciphertext;
                    showToast('Messaggio cifrato con RSA OAEP-SHA256');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    const rsaDecryptForm = document.getElementById('rsaDecryptForm');
    if (rsaDecryptForm) {
        rsaDecryptForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('rsaDecryptError');
            setInlineAlert(errEl, '');
            const btn = rsaDecryptForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Decifratura…', async () => {
                try {
                    const data = await apiPostJson('/api/rsa/decrypt', {
                        private_key: document.getElementById('rsaPrivateKey').value.trim(),
                        ciphertext: document.getElementById('rsaCiphertext').value.trim(),
                    });
                    document.getElementById('rsaDecryptResult').textContent = data.plaintext;
                    document.getElementById('rsaDecryptResultContainer').hidden = false;
                    showToast('Messaggio decifrato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 7. BB84 QKD ---
    const bb84Form = document.getElementById('bb84Form');
    if (bb84Form) {
        bb84Form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('bb84Error');
            setInlineAlert(errEl, '');
            const btn = bb84Form.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Trasmissione fotoni…', async () => {
                try {
                    const data = await apiPostJson('/api/quantum/bb84', {
                        num_bits: document.getElementById('bb84Bits').value,
                        eve_present: document.getElementById('bb84Eve').checked,
                    });

                    const qberPct = (data.error_rate * 100).toFixed(1);
                    document.getElementById('bb84QberBadge').textContent =
                        `QBER: ${qberPct}% (${data.error_count} errori su ${data.matching_indices.length} basi coincidenti)`;

                    const alertEl = document.getElementById('bb84AlertStatus');
                    const sharedKeyPre = document.getElementById('bb84SharedKey');

                    if (data.eve_detected) {
                        setInlineAlert(
                            alertEl,
                            `ALLARME INTERCETTAZIONE: QBER = ${qberPct}% (> 11%). La chiave negoziata viene scartata.`,
                            'danger'
                        );
                        sharedKeyPre.textContent = '[CHIAVE SCARTATA — CANALE COMPROMESSO]';
                    } else if (data.eve_present) {
                        setInlineAlert(
                            alertEl,
                            `QBER = ${qberPct}% (<= 11%): Eve era attiva ma su una sequenza così corta non ha superato la soglia statistica. Aumenta i fotoni a 64 o 128.`,
                            'warning'
                        );
                        sharedKeyPre.textContent = data.shared_key_hex || '[Nessun bit utile]';
                    } else {
                        setInlineAlert(
                            alertEl,
                            `Canale sicuro: QBER = ${qberPct}% (<= 11%). Chiave crittografica condivisa con successo.`,
                            'success'
                        );
                        sharedKeyPre.textContent = data.shared_key_hex || '[Nessun bit utile]';
                    }

                    // Build photon matrix cleanly via DOM API
                    const table = document.getElementById('bb84Table');
                    table.replaceChildren();
                    const thead = document.createElement('thead');
                    const hRow = document.createElement('tr');
                    const thCorner = document.createElement('th');
                    thCorner.scope = 'col';
                    thCorner.textContent = 'Fotone';
                    hRow.appendChild(thCorner);
                    for (let i = 0; i < data.num_bits; i += 1) {
                        const th = document.createElement('th');
                        th.scope = 'col';
                        th.textContent = String(i + 1);
                        hRow.appendChild(th);
                    }
                    thead.appendChild(hRow);

                    const matchSet = new Set(data.matching_indices);
                    const tbody = document.createElement('tbody');

                    const addRow = (label, values, highlightMode) => {
                        const tr = document.createElement('tr');
                        const th = document.createElement('th');
                        th.scope = 'row';
                        th.textContent = label;
                        tr.appendChild(th);
                        values.forEach((val, idx) => {
                            const td = document.createElement('td');
                            td.textContent = String(val);
                            if (matchSet.has(idx)) {
                                const isBitMismatch =
                                    highlightMode === 'outcome' && data.alice_bits[idx] !== data.bob_measurements[idx];
                                td.className = isBitMismatch ? 'cell-error' : 'cell-match';
                            } else {
                                td.className = 'cell-muted';
                            }
                            tr.appendChild(td);
                        });
                        tbody.appendChild(tr);
                    };

                    addRow('Alice Bit', data.alice_bits, 'base');
                    addRow('Alice Base', data.alice_bases, 'base');
                    if (data.eve_present && data.eve_bases.length) {
                        addRow('Eve Base', data.eve_bases, 'base');
                    }
                    addRow('Bob Base', data.bob_bases, 'base');
                    addRow('Bob Misura', data.bob_measurements, 'outcome');
                    addRow(
                        'Sifting',
                        Array.from({ length: data.num_bits }, (_, idx) => {
                            if (!matchSet.has(idx)) return '·';
                            return data.alice_bits[idx] === data.bob_measurements[idx] ? '✓' : '✗';
                        }),
                        'outcome'
                    );

                    table.append(thead, tbody);

                    const stepsList = document.getElementById('bb84StepsList');
                    stepsList.replaceChildren();
                    (data.steps || []).forEach((s) => {
                        const li = document.createElement('li');
                        const strong = document.createElement('strong');
                        strong.textContent = `${s.step}. ${s.title}: `;
                        const span = document.createElement('span');
                        span.textContent = s.description;
                        li.append(strong, span);
                        stepsList.appendChild(li);
                    });

                    document.getElementById('bb84ResultContainer').hidden = false;
                    showToast('Simulazione BB84 completata');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 8. SHOR ---
    const shorForm = document.getElementById('shorForm');
    if (shorForm) {
        shorForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const errEl = document.getElementById('shorError');
            setInlineAlert(errEl, '');
            const btn = shorForm.querySelector('button[type="submit"]');

            await withButtonLoading(btn, 'Order-Finding in corso…', async () => {
                try {
                    const data = await apiPostJson('/api/quantum/shor', {
                        rsa_bits: document.getElementById('shorBits').value,
                    });
                    document.getElementById('shorSummaryText').textContent =
                        `Fattorizzato N = ${data.n} (${data.n_bit_length} bit) in p = ${data.true_p} e q = ${data.true_q}. ` +
                        `Chiave privata d = ${data.recovered_private_key_d} recuperata in ${data.elapsed_ms} ms (${data.attempts} tentativi).`;

                    const stepsList = document.getElementById('shorStepsList');
                    stepsList.replaceChildren();
                    data.steps.forEach((s) => {
                        const li = document.createElement('li');
                        const strong = document.createElement('strong');
                        strong.textContent = `${s.step}. ${s.title}: `;
                        const span = document.createElement('span');
                        span.textContent = s.details;
                        li.append(strong, span);
                        stepsList.appendChild(li);
                    });

                    document.getElementById('shorCircuit').textContent = data.circuit_diagram.trim();
                    document.getElementById('shorResultContainer').hidden = false;
                    showToast('Attacco Shor completato');
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 9. ML-KEM (FIPS 203) ---
    const mlkemLevelSelect = document.getElementById('mlkemLevel');
    const btnMlkemKeygen = document.getElementById('btnMlkemKeygen');
    const btnMlkemEnc = document.getElementById('btnMlkemEncapsulate');
    const btnMlkemDec = document.getElementById('btnMlkemDecapsulate');
    const btnMlkemTamper = document.getElementById('btnMlkemTamper');
    let activeMlkemLevel = 768;

    function resetMlkemDownstream() {
        document.getElementById('mlkemCt').value = '';
        document.getElementById('mlkemCtBytes').textContent = '0 B';
        document.getElementById('mlkemSsBob').value = '';
        document.getElementById('mlkemSsAlice').value = '';
        setInlineAlert(document.getElementById('mlkemMatchStatus'), '');
        if (btnMlkemDec) btnMlkemDec.disabled = true;
        if (btnMlkemTamper) btnMlkemTamper.disabled = true;
    }

    if (mlkemLevelSelect) {
        mlkemLevelSelect.addEventListener('change', () => {
            activeMlkemLevel = parseInt(mlkemLevelSelect.value, 10);
            document.getElementById('mlkemPk').value = '';
            document.getElementById('mlkemSk').value = '';
            document.getElementById('mlkemPkBytes').textContent = '0 B';
            document.getElementById('mlkemSkBytes').textContent = '0 B';
            if (btnMlkemEnc) btnMlkemEnc.disabled = true;
            resetMlkemDownstream();
        });
    }

    if (btnMlkemKeygen) {
        btnMlkemKeygen.addEventListener('click', async () => {
            const errEl = document.getElementById('mlkemError');
            setInlineAlert(errEl, '');
            activeMlkemLevel = parseInt(mlkemLevelSelect.value, 10);

            await withButtonLoading(btnMlkemKeygen, 'Generazione…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-kem/keygen', {
                        security_level: activeMlkemLevel,
                    });
                    document.getElementById('mlkemPk').value = data.public_key_hex;
                    document.getElementById('mlkemSk').value = data.secret_key_hex;
                    document.getElementById('mlkemPkBytes').textContent = `${data.public_key_bytes} B`;
                    document.getElementById('mlkemSkBytes').textContent = `${data.secret_key_bytes} B`;
                    document.getElementById('mlkemBackendBadge').textContent = data.backend;
                    btnMlkemEnc.disabled = false;
                    resetMlkemDownstream();
                    showToast(`ML-KEM-${activeMlkemLevel}: chiavi generate (${data.elapsed_ms} ms)`);
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    if (btnMlkemEnc) {
        btnMlkemEnc.addEventListener('click', async () => {
            const errEl = document.getElementById('mlkemError');
            setInlineAlert(errEl, '');

            await withButtonLoading(btnMlkemEnc, 'Incapsulamento…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-kem/encapsulate', {
                        public_key_hex: document.getElementById('mlkemPk').value.trim(),
                        security_level: activeMlkemLevel,
                    });
                    document.getElementById('mlkemCt').value = data.ciphertext_hex;
                    document.getElementById('mlkemCtBytes').textContent = `${data.ciphertext_bytes} B`;
                    document.getElementById('mlkemSsBob').value = data.shared_secret_hex;
                    document.getElementById('mlkemSsAlice').value = '';
                    setInlineAlert(document.getElementById('mlkemMatchStatus'), '');
                    btnMlkemDec.disabled = false;
                    btnMlkemTamper.disabled = false;
                    showToast(`Segreto incapsulato (${data.elapsed_ms} ms)`);
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    if (btnMlkemTamper) {
        btnMlkemTamper.addEventListener('click', () => {
            const ctInput = document.getElementById('mlkemCt');
            ctInput.value = flipLastHexByte(ctInput.value.trim());
            showToast('Alterato 1 byte nel ciphertext KEM: ora clicca Decapsula', true);
        });
    }

    if (btnMlkemDec) {
        btnMlkemDec.addEventListener('click', async () => {
            const errEl = document.getElementById('mlkemError');
            setInlineAlert(errEl, '');
            const ssBob = document.getElementById('mlkemSsBob').value.trim();

            await withButtonLoading(btnMlkemDec, 'Decapsulamento…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-kem/decapsulate', {
                        secret_key_hex: document.getElementById('mlkemSk').value.trim(),
                        ciphertext_hex: document.getElementById('mlkemCt').value.trim(),
                        security_level: activeMlkemLevel,
                    });
                    document.getElementById('mlkemSsAlice').value = data.shared_secret_hex;
                    const statusEl = document.getElementById('mlkemMatchStatus');
                    if (data.shared_secret_hex === ssBob) {
                        setInlineAlert(
                            statusEl,
                            `Match perfetto: Alice e Bob condividono lo stesso segreto a 256 bit (${data.elapsed_ms} ms).`,
                            'success'
                        );
                        showToast('ML-KEM: segreti coincidenti');
                    } else {
                        setInlineAlert(
                            statusEl,
                            `Implicit Rejection attiva: i segreti NON coincidono (${data.status}).`,
                            'danger'
                        );
                        showToast('ML-KEM: segreti diversi (ciphertext alterato)', true);
                    }
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    // --- 10. ML-DSA (FIPS 204) ---
    const mldsaLevelSelect = document.getElementById('mldsaLevel');
    const btnMldsaKeygen = document.getElementById('btnMldsaKeygen');
    const btnMldsaSign = document.getElementById('btnMldsaSign');
    const btnMldsaVerify = document.getElementById('btnMldsaVerify');
    const btnMldsaTamperMsg = document.getElementById('btnMldsaTamperMsg');
    let activeMldsaLevel = 65;

    function resetMldsaDownstream() {
        document.getElementById('mldsaSignature').value = '';
        document.getElementById('mldsaSigBytes').textContent = '0 B';
        setInlineAlert(document.getElementById('mldsaVerifyResult'), '');
        if (btnMldsaVerify) btnMldsaVerify.disabled = true;
        if (btnMldsaTamperMsg) btnMldsaTamperMsg.disabled = true;
    }

    if (mldsaLevelSelect) {
        mldsaLevelSelect.addEventListener('change', () => {
            activeMldsaLevel = parseInt(mldsaLevelSelect.value, 10);
            document.getElementById('mldsaPk').value = '';
            document.getElementById('mldsaSk').value = '';
            document.getElementById('mldsaPkBytes').textContent = '0 B';
            if (btnMldsaSign) btnMldsaSign.disabled = true;
            resetMldsaDownstream();
        });
    }

    if (btnMldsaKeygen) {
        btnMldsaKeygen.addEventListener('click', async () => {
            const errEl = document.getElementById('mldsaError');
            setInlineAlert(errEl, '');
            activeMldsaLevel = parseInt(mldsaLevelSelect.value, 10);

            await withButtonLoading(btnMldsaKeygen, 'Generazione…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-dsa/keygen', {
                        security_level: activeMldsaLevel,
                    });
                    document.getElementById('mldsaPk').value = data.public_key_hex;
                    document.getElementById('mldsaSk').value = data.secret_key_hex;
                    document.getElementById('mldsaPkBytes').textContent = `${data.public_key_bytes} B`;
                    document.getElementById('mldsaBackendBadge').textContent = data.backend;
                    btnMldsaSign.disabled = false;
                    resetMldsaDownstream();
                    showToast(`ML-DSA-${activeMldsaLevel}: chiavi generate (${data.elapsed_ms} ms)`);
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    if (btnMldsaSign) {
        btnMldsaSign.addEventListener('click', async () => {
            const errEl = document.getElementById('mldsaError');
            setInlineAlert(errEl, '');
            const message = document.getElementById('mldsaMessage').value;

            await withButtonLoading(btnMldsaSign, 'Firma in corso…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-dsa/sign', {
                        secret_key_hex: document.getElementById('mldsaSk').value.trim(),
                        message,
                        security_level: activeMldsaLevel,
                    });
                    document.getElementById('mldsaSignature').value = data.signature_hex;
                    document.getElementById('mldsaSigBytes').textContent = `${data.signature_bytes} B`;
                    document.getElementById('mldsaVerifyMessage').value = message;
                    setInlineAlert(document.getElementById('mldsaVerifyResult'), '');
                    btnMldsaVerify.disabled = false;
                    btnMldsaTamperMsg.disabled = false;
                    showToast(`Messaggio firmato (${data.elapsed_ms} ms)`);
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }

    if (btnMldsaTamperMsg) {
        btnMldsaTamperMsg.addEventListener('click', () => {
            const verifyInput = document.getElementById('mldsaVerifyMessage');
            verifyInput.value = verifyInput.value.includes('204')
                ? verifyInput.value.replace('204', '205')
                : `${verifyInput.value} [modificato]`;
            showToast('Messaggio alterato: ora clicca Verifica Firma', true);
        });
    }

    if (btnMldsaVerify) {
        btnMldsaVerify.addEventListener('click', async () => {
            const errEl = document.getElementById('mldsaError');
            setInlineAlert(errEl, '');

            await withButtonLoading(btnMldsaVerify, 'Verifica…', async () => {
                try {
                    const data = await apiPostJson('/api/pqc/ml-dsa/verify', {
                        public_key_hex: document.getElementById('mldsaPk').value.trim(),
                        message: document.getElementById('mldsaVerifyMessage').value,
                        signature_hex: document.getElementById('mldsaSignature').value.trim(),
                        security_level: activeMldsaLevel,
                    });
                    const resEl = document.getElementById('mldsaVerifyResult');
                    if (data.valid) {
                        setInlineAlert(
                            resEl,
                            `Firma VALIDA e autentica (${data.elapsed_ms} ms). Nessuna manomissione rilevata.`,
                            'success'
                        );
                        showToast('Firma ML-DSA valida');
                    } else {
                        setInlineAlert(
                            resEl,
                            `Firma NON VALIDA (${data.elapsed_ms} ms): messaggio, firma o chiave alterati!`,
                            'danger'
                        );
                        showToast('Firma ML-DSA non valida', true);
                    }
                } catch (err) {
                    setInlineAlert(errEl, err.message, 'danger');
                    showToast(err.message, true);
                }
            });
        });
    }
});

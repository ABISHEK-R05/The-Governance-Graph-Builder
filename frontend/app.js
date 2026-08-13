/**
 * Governance Graph Builder - Frontend Logic
 */

const state = {
    graph: null,           
    network: null,         
    nodes: new vis.DataSet([]),
    edges: new vis.DataSet([]),
    selectedNode: null,    
    queryResults: null,    
    highlightedNodes: new Set(),
    stats: null
};

// Colors matching CSS
const COLORS = {
    user: '#6366f1',
    agent: '#8b5cf6',
    model: '#ec4899',
    tool: '#f59e0b',
    datasource: '#10b981',
    policy: '#3b82f6',
    danger: '#ef4444',
    text: '#e2e8f0',
    edge: '#3a3a5c'
};

// DOM Elements
const els = {
    loadingOverlay: document.getElementById('loading-overlay'),
    queryType: document.getElementById('query-type'),
    queryTarget: document.getElementById('query-target'),
    queryInputGroup: document.getElementById('query-input-group'),
    btnExecute: document.getElementById('btn-execute-query'),
    resultsArea: document.getElementById('query-results'),
    
    detailPanel: document.getElementById('detail-panel'),
    btnCloseDetails: document.getElementById('btn-close-details'),
    detailName: document.getElementById('detail-name'),
    detailBadge: document.getElementById('detail-badge'),
    detailAttributes: document.getElementById('detail-attributes'),
    
    btnUpload: document.getElementById('btn-upload-config'),
    btnReload: document.getElementById('btn-reload'),
    
    uploadModal: document.getElementById('upload-modal'),
    btnCloseModal: document.getElementById('btn-close-modal'),
    dropZone: document.getElementById('drop-zone'),
    configTextarea: document.getElementById('config-textarea'),
    btnIngest: document.getElementById('btn-ingest'),
    
    toastContainer: document.getElementById('toast-container'),
    
    orphanBadge: document.getElementById('orphan-badge')
};

// Wait for DOM to load
document.addEventListener('DOMContentLoaded', async () => {
    setupEventListeners();
    await initializeApp();
});

async function initializeApp() {
    showLoading(true);
    try {
        await fetchStats();
        await fetchGraph();
    } catch (err) {
        showToast('Failed to initialize application', 'error');
        console.error(err);
    } finally {
        showLoading(false);
    }
}

// ==========================================
// API CLIENT
// ==========================================

async function fetchGraph() {
    try {
        const res = await fetch('/api/graph');
        if (!res.ok) throw new Error('Failed to fetch graph data');
        const data = await res.json();
        state.graph = data;
        initGraph(data);
    } catch (err) {
        // Mock data for development if API fails
        console.warn('API /api/graph failed. You may need to run the backend.');
        showToast('Could not load graph from backend. Make sure API is running.', 'error');
    }
}

async function fetchStats() {
    try {
        const res = await fetch('/api/graph/stats');
        if (!res.ok) throw new Error('Failed to fetch stats');
        const stats = await res.json();
        updateStats(stats);
    } catch (err) {
        console.warn('API /api/graph/stats failed.');
    }
}

async function executeQuery() {
    const type = els.queryType.value;
    const target = els.queryTarget.value.trim();
    
    if (type !== 'orphan-agents' && !target) {
        showToast('Please specify a Target ID', 'error');
        return;
    }
    
    showLoading(true);
    try {
        let res, data;
        let queryName = '';
        
        switch (type) {
            case 'agent-tools':
                res = await fetch(`/api/query/agent-tools/${target}`);
                queryName = 'Tools available to Agent';
                break;
            case 'model-agents':
                res = await fetch(`/api/query/model-agents/${target}`);
                queryName = 'Agents using Model';
                break;
            case 'datasource-agents':
                res = await fetch(`/api/query/datasource-agents/${target}`);
                queryName = 'Agents accessing DataSource';
                break;
            case 'orphan-agents':
                res = await fetch(`/api/query/orphan-agents`);
                queryName = 'Orphan Agents';
                break;
            case 'blast-radius':
                res = await fetch(`/api/query/blast-radius/${target}`);
                queryName = 'Blast Radius';
                break;
        }
        
        if (!res.ok) throw new Error('Query failed');
        data = await res.json();
        
        displayResults(queryName, data, type);
        
        // Highlight nodes logic
        clearHighlights();
        
        if (type === 'blast-radius') {
            // BlastRadiusResponse has affected_agents, affected_users, affected_datasources
            const allAffected = [
                ...(data.affected_agents || []).map(a => a.id),
                ...(data.affected_users || []).map(u => u.id),
                ...(data.affected_datasources || []).map(d => d.id),
                data.tool_id
            ].filter(Boolean);
            highlightNodes(allAffected, COLORS.danger, true);
        } else {
            // QueryResultResponse: { query, count, results: [...] }
            const results = data.results || [];
            const nodeIds = results.map(n => n.id).filter(Boolean);
            highlightNodes(nodeIds, COLORS.text);
            if (target) highlightNodes([target], COLORS.agent, true);
        }
        
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        showLoading(false);
    }
}

async function reloadData() {
    showLoading(true);
    try {
        const res = await fetch('/api/ingest/reload', { method: 'POST' });
        if (!res.ok) throw new Error('Failed to reload');
        showToast('Data reloaded successfully', 'success');
        await initializeApp();
    } catch (err) {
        showToast('Reload failed', 'error');
    } finally {
        showLoading(false);
    }
}

async function uploadConfig(configStr) {
    try {
        const parsed = JSON.parse(configStr);
        showLoading(true);
        const res = await fetch('/api/ingest/agent-config', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ config: parsed })
        });
        if (!res.ok) throw new Error('Upload rejected by server');
        showToast('Configuration ingested successfully', 'success');
        els.uploadModal.classList.add('hidden');
        await initializeApp();
    } catch (err) {
        showToast('Invalid JSON or upload failed', 'error');
    } finally {
        showLoading(false);
    }
}

// ==========================================
// GRAPH RENDERING (vis.js)
// ==========================================

function initGraph(data) {
    const container = document.getElementById('graph-container');
    
    // Backend already sends vis.js-compatible format: {id, label, group, title}
    const visNodes = data.nodes.map(n => {
        let group = (n.group || 'Unknown').toLowerCase();
        return {
            id: n.id,
            label: n.label || n.id,
            group: group,
            title: n.title || '',
            raw: n // Keep raw data for details panel
        };
    });
    
    // Backend sends {from, to, label, arrows, title}
    const visEdges = data.edges.map(e => ({
        from: e.from,
        to: e.to,
        label: e.label || '',
        arrows: e.arrows || 'to',
        title: e.title || '',
        font: { size: 10, color: COLORS.text, align: 'middle' }
    }));
    
    state.nodes = new vis.DataSet(visNodes);
    state.edges = new vis.DataSet(visEdges);
    
    const networkData = {
        nodes: state.nodes,
        edges: state.edges
    };
    
    const options = {
        nodes: {
            font: { color: COLORS.text, size: 14, face: 'Inter' },
            borderWidth: 2,
            shadow: { enabled: true, color: 'rgba(0,0,0,0.5)', size: 10, x: 0, y: 4 }
        },
        edges: {
            arrows: { to: { enabled: true, scaleFactor: 0.5 } },
            color: { color: COLORS.edge, highlight: COLORS.agent },
            smooth: { type: 'cubicBezier' }
        },
        groups: {
            user: { shape: 'icon', icon: { face: '"Font Awesome 6 Free"', code: '\uf007', weight: 900, color: COLORS.user } },
            agent: { shape: 'diamond', color: { background: COLORS.agent, border: '#ffffff' } },
            model: { shape: 'hexagon', color: { background: COLORS.model, border: '#ffffff' } },
            tool: { shape: 'triangle', color: { background: COLORS.tool, border: '#ffffff' } },
            datasource: { shape: 'database', color: { background: COLORS.datasource, border: '#ffffff' } },
            policy: { shape: 'square', color: { background: COLORS.policy, border: '#ffffff' } }
        },
        physics: {
            solver: 'barnesHut',
            barnesHut: {
                gravitationalConstant: -4000,
                springLength: 150,
                damping: 0.09
            }
        },
        interaction: {
            hover: true,
            tooltipDelay: 100,
            navigationButtons: true,
            keyboard: true
        }
    };
    
    if (state.network) {
        state.network.destroy();
    }
    
    state.network = new vis.Network(container, networkData, options);
    
    // Events
    state.network.on('click', function (params) {
        if (params.nodes.length > 0) {
            const nodeId = params.nodes[0];
            const nodeData = state.nodes.get(nodeId);
            handleNodeClick(nodeData);
        } else {
            closeDetailPanel();
        }
    });
}

function handleNodeClick(nodeData) {
    state.selectedNode = nodeData.raw;
    
    // Auto-fill query panel
    els.queryTarget.value = nodeData.id;
    
    // Auto-select dropdown based on type
    const type = nodeData.group;
    if (type === 'agent') els.queryType.value = 'agent-tools';
    else if (type === 'model') els.queryType.value = 'model-agents';
    else if (type === 'datasource') els.queryType.value = 'datasource-agents';
    else if (type === 'tool') els.queryType.value = 'blast-radius';
    
    triggerTypeChange();
    
    // Show Details Panel
    els.detailName.textContent = nodeData.raw.name || nodeData.id;
    els.detailBadge.textContent = type;
    els.detailBadge.className = `type-badge bg-${type}`;
    
    // Inject attributes
    els.detailAttributes.innerHTML = '';
    Object.entries(nodeData.raw).forEach(([key, val]) => {
        if (['id', 'name', 'type'].includes(key)) return; // Skip basic props
        
        let displayVal = typeof val === 'object' ? JSON.stringify(val) : val;
        
        const div = document.createElement('div');
        div.className = 'attr-box';
        div.innerHTML = `
            <div class="attr-label">${key}</div>
            <div class="attr-value id-text">${displayVal}</div>
        `;
        els.detailAttributes.appendChild(div);
    });
    
    // Specific metadata unwrapping if available
    if (nodeData.raw.metadata) {
        Object.entries(nodeData.raw.metadata).forEach(([key, val]) => {
            const div = document.createElement('div');
            div.className = 'attr-box';
            div.innerHTML = `
                <div class="attr-label">Meta: ${key}</div>
                <div class="attr-value">${val}</div>
            `;
            els.detailAttributes.appendChild(div);
        });
    }
    
    els.detailPanel.classList.remove('hidden');
}

function closeDetailPanel() {
    els.detailPanel.classList.add('hidden');
    state.selectedNode = null;
}

// ==========================================
// UI LOGIC & HIGHLIGHTING
// ==========================================

function updateStats(stats) {
    if(!stats) return;
    
    // Backend sends: { node_counts: { User: N, Agent: N, ... }, edge_count, total_nodes }
    const counts = stats.node_counts || {};
    
    const updateCard = (id, value) => {
        const el = document.querySelector(`#${id} .stat-value`);
        if (el) el.textContent = value;
    };
    
    updateCard('stat-users', counts.User || 0);
    updateCard('stat-agents', counts.Agent || 0);
    updateCard('stat-models', counts.Model || 0);
    updateCard('stat-tools', counts.Tool || 0);
    updateCard('stat-datasources', counts.DataSource || 0);
    updateCard('stat-policies', counts.Policy || 0);
    
    // Check for orphan agents via API
    fetch('/api/query/orphan-agents')
        .then(res => res.json())
        .then(data => {
            const orphanCount = data.count || 0;
            if (orphanCount > 0) {
                els.orphanBadge.classList.remove('hidden');
                els.orphanBadge.querySelector('.orphan-count').textContent = orphanCount;
            } else {
                els.orphanBadge.classList.add('hidden');
            }
        })
        .catch(() => {});
}

function displayResults(queryName, data, queryType) {
    els.resultsArea.innerHTML = '';
    
    if (queryType === 'blast-radius') {
        // BlastRadiusResponse format
        const totalAffected = data.total_affected || 0;
        if (totalAffected === 0) {
            els.resultsArea.innerHTML = '<div class="empty-state">No affected nodes found</div>';
            return;
        }
        
        const header = document.createElement('div');
        header.style.marginBottom = '12px';
        header.innerHTML = `<strong>💥 ${totalAffected}</strong> node(s) in blast radius of <em>${data.tool_name || data.tool_id}</em>`;
        els.resultsArea.appendChild(header);
        
        // Show risk paths
        if (data.risk_paths && data.risk_paths.length > 0) {
            const pathsDiv = document.createElement('div');
            pathsDiv.style.marginBottom = '12px';
            pathsDiv.innerHTML = '<div style="font-weight:600;margin-bottom:6px;color:var(--color-danger)">Risk Paths:</div>';
            data.risk_paths.forEach(path => {
                const item = document.createElement('div');
                item.className = 'result-item';
                item.innerHTML = `<div class="result-item-header"><i class="fa-solid fa-burst" style="color:var(--color-danger);margin-right:8px"></i><span class="id-text" style="color:var(--color-danger)">${path}</span></div>`;
                pathsDiv.appendChild(item);
            });
            els.resultsArea.appendChild(pathsDiv);
        }
        
        // Show affected entities
        const sections = [
            { label: 'Affected Agents', items: data.affected_agents || [], icon: 'fa-robot', color: 'var(--color-agent)' },
            { label: 'Affected Users', items: data.affected_users || [], icon: 'fa-users', color: 'var(--color-user)' },
            { label: 'Affected Data Sources', items: data.affected_datasources || [], icon: 'fa-database', color: 'var(--color-datasource)' }
        ];
        sections.forEach(sec => {
            if (sec.items.length > 0) {
                const secDiv = document.createElement('div');
                secDiv.innerHTML = `<div style="font-weight:600;margin:8px 0 4px;color:${sec.color}"><i class="fa-solid ${sec.icon}" style="margin-right:6px"></i>${sec.label} (${sec.items.length})</div>`;
                sec.items.forEach(item => {
                    const el = document.createElement('div');
                    el.className = 'result-item';
                    el.innerHTML = `<div class="result-item-header"><span class="id-text">${item.id}</span></div><div>${item.label || item.name || ''}</div>`;
                    secDiv.appendChild(el);
                });
                els.resultsArea.appendChild(secDiv);
            }
        });
    } else {
        // QueryResultResponse: { query, count, results: [...] }
        const results = data.results || [];
        const count = data.count || results.length;
        
        if (count === 0) {
            els.resultsArea.innerHTML = '<div class="empty-state">No results found</div>';
            return;
        }
        
        const header = document.createElement('div');
        header.style.marginBottom = '12px';
        header.innerHTML = `<strong>${count}</strong> result(s) for <em>${queryName}</em>`;
        els.resultsArea.appendChild(header);
        
        results.forEach(res => {
            const item = document.createElement('div');
            item.className = 'result-item';
            const typeBadge = res.type ? `<span class="type-badge bg-${res.type.toLowerCase()}" style="font-size:0.7rem;padding:2px 8px;margin-left:8px">${res.type}</span>` : '';
            item.innerHTML = `
                <div class="result-item-header">
                    <span class="id-text">${res.id}</span>${typeBadge}
                </div>
                ${res.label ? `<div style="color:var(--text-secondary);font-size:0.85rem">${res.label}</div>` : ''}
            `;
            item.style.cursor = 'pointer';
            item.addEventListener('click', () => {
                if (state.network && state.nodes.get(res.id)) {
                    state.network.focus(res.id, { scale: 1.5, animation: true });
                    state.network.selectNodes([res.id]);
                }
            });
            els.resultsArea.appendChild(item);
        });
    }
}

function highlightNodes(nodeIds, highlightColor, addGlow = false) {
    if (!state.network) return;
    
    const updates = [];
    nodeIds.forEach(id => {
        const node = state.nodes.get(id);
        if (node) {
            state.highlightedNodes.add(id);
            const updateObj = { id: id };
            
            if (addGlow) {
                updateObj.color = { 
                    background: highlightColor, 
                    border: '#fff',
                    highlight: { background: highlightColor, border: '#fff' } 
                };
                updateObj.shadow = { enabled: true, color: highlightColor, size: 20 };
                // Keep icon color correct if it's a user
                if(node.group === 'user') {
                    updateObj.icon = { ...node.icon, color: highlightColor };
                }
            } else {
                updateObj.borderWidth = 4;
            }
            
            updates.push(updateObj);
        }
    });
    
    if (updates.length > 0) {
        state.nodes.update(updates);
        // Focus camera on first highlighted node
        state.network.focus(updates[0].id, { scale: 1.2, animation: { duration: 1000, easingFunction: 'easeInOutQuad' } });
    }
}

function clearHighlights() {
    if (!state.network || state.highlightedNodes.size === 0) return;
    
    const updates = Array.from(state.highlightedNodes).map(id => {
        const node = state.nodes.get(id);
        if (!node) return null;
        
        // Reset to group defaults
        const baseColor = COLORS[node.group] || COLORS.text;
        
        let updateObj = {
            id: id,
            borderWidth: 2,
            shadow: { enabled: true, color: 'rgba(0,0,0,0.5)', size: 10, x: 0, y: 4 }
        };
        
        if (node.group === 'user') {
            updateObj.icon = { face: '"Font Awesome 6 Free"', code: '\uf007', weight: 900, color: baseColor };
        } else {
            updateObj.color = { background: baseColor, border: '#ffffff' };
        }
        
        return updateObj;
    }).filter(Boolean);
    
    state.nodes.update(updates);
    state.highlightedNodes.clear();
}

// ==========================================
// EVENT LISTENERS SETUP
// ==========================================

function setupEventListeners() {
    // Query Setup
    els.queryType.addEventListener('change', triggerTypeChange);
    
    els.btnExecute.addEventListener('click', executeQuery);
    
    // Header Buttons
    els.btnReload.addEventListener('click', reloadData);
    
    els.btnUpload.addEventListener('click', () => {
        els.uploadModal.classList.remove('hidden');
    });
    
    // Detail Panel
    els.btnCloseDetails.addEventListener('click', closeDetailPanel);
    
    // Modal
    els.btnCloseModal.addEventListener('click', () => {
        els.uploadModal.classList.add('hidden');
    });
    
    els.btnIngest.addEventListener('click', () => {
        const content = els.configTextarea.value.trim();
        if (content) uploadConfig(content);
    });
    
    // Drag and Drop
    els.dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        els.dropZone.classList.add('dragover');
    });
    
    els.dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        els.dropZone.classList.remove('dragover');
    });
    
    els.dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        els.dropZone.classList.remove('dragover');
        
        if (e.dataTransfer.files.length) {
            const file = e.dataTransfer.files[0];
            const reader = new FileReader();
            reader.onload = (event) => {
                els.configTextarea.value = event.target.result;
            };
            reader.readAsText(file);
        }
    });
}

function triggerTypeChange() {
    const type = els.queryType.value;
    if (type === 'orphan-agents') {
        els.queryInputGroup.style.display = 'none';
        els.queryTarget.value = '';
    } else {
        els.queryInputGroup.style.display = 'flex';
        // Adjust placeholder
        if (type === 'blast-radius') els.queryTarget.placeholder = 'Enter Tool ID...';
        else if (type === 'agent-tools') els.queryTarget.placeholder = 'Enter Agent ID...';
        else els.queryTarget.placeholder = 'Enter ID...';
    }
}

// ==========================================
// UTILITIES
// ==========================================

function showLoading(show) {
    if (show) els.loadingOverlay.classList.remove('hidden');
    else els.loadingOverlay.classList.add('hidden');
}

function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icon = type === 'success' ? '<i class="fa-solid fa-check-circle"></i>' : '<i class="fa-solid fa-circle-exclamation"></i>';
    
    toast.innerHTML = `
        ${icon}
        <span>${message}</span>
    `;
    
    els.toastContainer.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

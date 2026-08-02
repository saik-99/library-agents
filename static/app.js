// Library Specialist Agents Web UI Controller

document.addEventListener('DOMContentLoaded', () => {
  // DOM Elements
  const researchForm = document.getElementById('research-form');
  const requestInput = document.getElementById('request-input');
  const submitBtn = document.getElementById('submit-btn');
  const btnText = document.getElementById('btn-text');
  const btnSpinner = document.getElementById('btn-spinner');
  
  const pipelineStatus = document.getElementById('pipeline-status');
  const toggleTraceBtn = document.getElementById('toggle-trace-btn');
  const traceTerminal = document.getElementById('trace-terminal');
  const terminalLogs = document.getElementById('terminal-logs');
  const logCount = document.getElementById('log-count');
  
  const presetBtns = document.querySelectorAll('.preset-btn');
  const tabBtns = document.querySelectorAll('.tab-btn');
  const tabPanes = document.querySelectorAll('.tab-pane');
  
  const reportContainer = document.getElementById('report-container');
  const reportToolbar = document.getElementById('report-toolbar');
  const reportStatusText = document.getElementById('report-status-text');
  const copyReportBtn = document.getElementById('copy-report-btn');
  const downloadReportBtn = document.getElementById('download-report-btn');
  
  const insightsContainer = document.getElementById('insights-container');
  const sourcesContainer = document.getElementById('sources-container');
  const sourceCount = document.getElementById('source-count');
  const auditContainer = document.getElementById('audit-container');
  
  const toast = document.getElementById('toast');
  const toastMessage = document.getElementById('toast-message');

  let currentEventSource = null;
  let activeState = null;
  let totalLogs = 0;

  // Agent Node IDs
  const agentsList = ['planner', 'search_agent', 'fundamentals_analyst', 'category_finder', 'writer', 'reviewer'];

  // Preset Buttons Click Handler
  presetBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const query = btn.getAttribute('data-query');
      if (query) {
        requestInput.value = query;
        startResearch(query);
      }
    });
  });

  // Tab Switch Handler
  tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetTab = btn.getAttribute('data-tab');
      tabBtns.forEach(b => b.classList.remove('active'));
      tabPanes.forEach(p => p.classList.remove('active'));
      
      btn.classList.add('active');
      document.getElementById(targetTab).classList.add('active');
    });
  });

  // Toggle Console Log Terminal
  toggleTraceBtn.addEventListener('click', () => {
    if (traceTerminal.style.display === 'none') {
      traceTerminal.style.display = 'block';
      toggleTraceBtn.style.background = 'rgba(99, 102, 241, 0.2)';
    } else {
      traceTerminal.style.display = 'none';
      toggleTraceBtn.style.background = '';
    }
  });

  // Form Submit Handler
  researchForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const query = requestInput.value.trim();
    if (query) {
      startResearch(query);
    }
  });

  // Start Pipeline Execution (via Server-Sent Events)
  function startResearch(query) {
    if (currentEventSource) {
      currentEventSource.close();
    }

    // UI Loading state
    setLoading(true);
    resetGraphState();
    clearTerminal();
    pipelineStatus.textContent = '(Executing pipeline...)';
    addLogEntry('System', `Initiating research task: "${query}"`);

    const streamUrl = `/research/stream?request=${encodeURIComponent(query)}`;
    currentEventSource = new EventSource(streamUrl);

    currentEventSource.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        
        if (payload.event === 'done') {
          handlePipelineComplete(payload.final);
          return;
        }

        if (payload.event === 'error') {
          handlePipelineError(payload.error);
          return;
        }

        if (payload.agent) {
          updateAgentState(payload.agent, payload.accumulated);
        }
      } catch (err) {
        console.error('Error parsing SSE payload:', err);
      }
    };

    currentEventSource.onerror = (err) => {
      console.warn('SSE disconnected or fallback triggered:', err);
      currentEventSource.close();
      
      // If SSE failed early, fallback to standard POST /research endpoint
      if (!activeState || !activeState.final_output) {
        addLogEntry('System', 'Streaming fallback triggered. Running via standard API...');
        runFallbackPost(query);
      }
    };
  }

  // Fallback REST POST request
  async function runFallbackPost(query) {
    try {
      const response = await fetch('/research', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request: query })
      });

      if (!response.ok) {
        const errData = await response.json();
        throw new Error(errData.detail || 'Failed to complete research request.');
      }

      const result = await response.json();
      // Simulate sequential step display for fallback response
      agentsList.forEach((agent, idx) => {
        setTimeout(() => {
          updateAgentState(agent, result);
          if (idx === agentsList.length - 1) {
            handlePipelineComplete(result);
          }
        }, (idx + 1) * 300);
      });

    } catch (err) {
      handlePipelineError(err.message);
    }
  }

  // Reset Graph Nodes to Idle
  function resetGraphState() {
    agentsList.forEach(agent => {
      const node = document.getElementById(`node-${agent}`);
      const badge = document.getElementById(`badge-${agent}`);
      if (node && badge) {
        node.className = 'agent-node status-idle';
        badge.className = 'node-badge badge-idle';
        badge.textContent = 'Idle';
      }
    });
  }

  // Update Agent State & UI Panels
  function updateAgentState(agentName, state) {
    activeState = state;

    // Highlight node graph
    agentsList.forEach(agent => {
      const node = document.getElementById(`node-${agent}`);
      const badge = document.getElementById(`badge-${agent}`);
      if (!node || !badge) return;

      if (agent === agentName) {
        node.className = 'agent-node status-active';
        badge.className = 'node-badge badge-active';
        badge.textContent = 'Active...';
      } else if (isAgentDone(agent, agentName, state)) {
        node.className = 'agent-node status-completed';
        badge.className = 'node-badge badge-done';
        badge.textContent = 'Completed';
      }
    });

    // Check if Reviewer triggered revision
    if (agentName === 'reviewer' && state.review && !state.review.approved) {
      const reviewerBadge = document.getElementById('badge-reviewer');
      if (reviewerBadge) {
        reviewerBadge.className = 'node-badge badge-revise';
        reviewerBadge.textContent = `Revision #${state.revisions || 1}`;
      }
      addLogEntry('Reviewer', `Draft requires revision! Re-routing back to Writer...`);
    }

    // Log trace notes
    if (state.trace && state.trace.length > 0) {
      const latestTrace = state.trace[state.trace.length - 1];
      if (latestTrace) {
        addLogEntry(latestTrace.agent, latestTrace.note);
      }
    }

    // Render partial & accumulated state updates across tabs
    renderReport(state);
    renderInsights(state);
    renderSources(state);
    renderAudit(state);
  }

  function isAgentDone(agent, currentAgent, state) {
    const order = ['planner', 'search_agent', 'fundamentals_analyst', 'category_finder', 'writer', 'reviewer'];
    const currentIdx = order.indexOf(currentAgent);
    const agentIdx = order.indexOf(agent);

    if (agentIdx < currentIdx) return true;
    if (agent === 'planner' && state.plan && Object.keys(state.plan).length > 0) return true;
    if (agent === 'search_agent' && state.sources && state.sources.length > 0) return true;
    if (agent === 'fundamentals_analyst' && state.fundamentals && Object.keys(state.fundamentals).length > 0) return true;
    if (agent === 'category_finder' && state.categories && Object.keys(state.categories).length > 0) return true;
    if (agent === 'writer' && (state.draft || state.final_output)) return true;
    if (agent === 'reviewer' && state.review && Object.keys(state.review).length > 0) return true;
    
    return false;
  }

  // Handle Pipeline Execution Finish
  function handlePipelineComplete(finalState) {
    activeState = finalState;
    if (currentEventSource) {
      currentEventSource.close();
    }

    setLoading(false);
    pipelineStatus.textContent = '(Pipeline Completed Successfully)';

    // Mark all graph nodes complete
    agentsList.forEach(agent => {
      const node = document.getElementById(`node-${agent}`);
      const badge = document.getElementById(`badge-${agent}`);
      if (node && badge) {
        node.className = 'agent-node status-completed';
        badge.className = 'node-badge badge-done';
        badge.textContent = 'Completed';
      }
    });

    addLogEntry('System', 'All 6 agents finished. Research report ready!');

    // Render full final state
    renderReport(finalState);
    renderInsights(finalState);
    renderSources(finalState);
    renderAudit(finalState);
  }

  // Handle Error
  function handlePipelineError(errMsg) {
    if (currentEventSource) currentEventSource.close();
    setLoading(false);
    pipelineStatus.textContent = '(Pipeline Error)';
    addLogEntry('Error', errMsg);
    
    if (errMsg.includes('GROQ_API_KEY') || errMsg.includes('TAVILY_API_KEY')) {
      reportContainer.innerHTML = `
        <div class="card" style="border-color: var(--accent-amber); background: rgba(245, 158, 11, 0.05); padding: 32px;">
          <h3 style="color: var(--accent-amber); font-family: var(--font-heading); font-size: 22px; margin-bottom: 12px; display: flex; align-items: center; gap: 10px;">
            <span>🔑 API Key Setup Required</span>
          </h3>
          <p style="color: var(--text-main); font-size: 15px; margin-bottom: 20px;">
            To perform research with the multi-agent pipeline, please add your free API keys to your <code>.env</code> file:
          </p>
          <div style="display: flex; flex-direction: column; gap: 14px; margin-bottom: 24px;">
            <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid var(--border-color); padding: 16px; border-radius: 10px;">
              <strong style="color: var(--accent-cyan); font-size: 15px;">1. GROQ_API_KEY</strong> (Free tier - no credit card required)
              <div style="margin-top: 6px; font-size: 13.5px; color: var(--text-muted);">
                Get your key instantly at <a href="https://console.groq.com/keys" target="_blank" rel="noopener" style="color: var(--primary);">https://console.groq.com/keys</a>
              </div>
            </div>
            <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid var(--border-color); padding: 16px; border-radius: 10px;">
              <strong style="color: var(--accent-emerald); font-size: 15px;">2. TAVILY_API_KEY</strong> (Free tier - 1,000 searches/month)
              <div style="margin-top: 6px; font-size: 13.5px; color: var(--text-muted);">
                Get your search key at <a href="https://app.tavily.com" target="_blank" rel="noopener" style="color: var(--primary);">https://app.tavily.com</a>
              </div>
            </div>
          </div>
          <p style="font-size: 14px; color: var(--text-dim);">
            Once saved in <code>.env</code>, restart server or resubmit your research query!
          </p>
        </div>
      `;
    } else {
      showToast(`❌ Error: ${errMsg}`);
    }
  }

  // Set Loading State
  function setLoading(isLoading) {
    submitBtn.disabled = isLoading;
    if (isLoading) {
      btnText.textContent = 'Analyzing...';
      btnSpinner.style.display = 'inline-block';
    } else {
      btnText.textContent = 'Run Research';
      btnSpinner.style.display = 'none';
    }
  }

  // Terminal Log Utilities
  function clearTerminal() {
    terminalLogs.innerHTML = '';
    totalLogs = 0;
    logCount.textContent = '0 logs recorded';
  }

  function addLogEntry(agent, note) {
    totalLogs++;
    logCount.textContent = `${totalLogs} log${totalLogs === 1 ? '' : 's'} recorded`;

    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.innerHTML = `
      <span class="log-agent">[${escapeHtml(agent)}]</span>
      <span class="log-note">${escapeHtml(note)}</span>
    `;
    terminalLogs.appendChild(entry);
    terminalLogs.scrollTop = terminalLogs.scrollHeight;
  }

  // ----------------------------------------------------
  // Renderers for Tabs
  // ----------------------------------------------------

  // Tab 1: Render Research Report
  function renderReport(state) {
    const markdownText = state.final_output || state.draft;
    if (!markdownText) return;

    reportToolbar.style.display = 'flex';
    reportStatusText.textContent = state.review?.approved ? 'Final Approved' : 'Draft in Progress';

    const renderedHtml = parseMarkdown(markdownText);
    reportContainer.innerHTML = `<div class="markdown-body">${renderedHtml}</div>`;
  }

  // Tab 2: Render Agent Insights (Planner, Fundamentals, Categories)
  function renderInsights(state) {
    if (!state.plan && !state.fundamentals && !state.categories) return;

    let html = '<div class="cards-grid">';

    // 1. Planner Card
    if (state.plan) {
      const plan = state.plan;
      html += `
        <div class="card">
          <div class="card-title">📋 Planner Agent Breakdown</div>
          <div class="info-list">
            <div class="info-item">
              <span class="info-label">Objective:</span>
              <span class="info-val">${escapeHtml(plan.objective || 'N/A')}</span>
            </div>
            <div class="info-item">
              <span class="info-label">Target Audience:</span>
              <span class="info-val">${escapeHtml(plan.audience || 'General Reader')}</span>
            </div>
            <div class="info-item">
              <span class="info-label">Research Depth:</span>
              <span class="info-val">${escapeHtml(plan.depth || 'Standard')}</span>
            </div>
          </div>
          ${plan.search_queries ? `
            <div style="margin-top: 14px;">
              <span class="info-label">Executed Queries:</span>
              <ul style="padding-left: 18px; margin-top: 6px; font-size: 13px; color: var(--text-muted);">
                ${plan.search_queries.map(q => `<li>${escapeHtml(q)}</li>`).join('')}
              </ul>
            </div>
          ` : ''}
        </div>
      `;
    }

    // 2. Fundamentals Card
    if (state.fundamentals) {
      const f = state.fundamentals;
      html += `
        <div class="card">
          <div class="card-title">🧬 Fundamentals Analyst</div>
          <div class="info-list">
            <div class="info-item">
              <span class="info-label">Title / Subject:</span>
              <span class="info-val">${escapeHtml(f.title || 'N/A')}</span>
            </div>
            <div class="info-item">
              <span class="info-label">Author / Creator:</span>
              <span class="info-val">${escapeHtml(f.author || 'N/A')}</span>
            </div>
            <div class="info-item" style="flex-direction: column; align-items: flex-start; gap: 4px; margin-top: 8px;">
              <span class="info-label">Summary Overview:</span>
              <p style="font-size: 13.5px; color: var(--text-muted);">${escapeHtml(f.summary || f.overview || 'Extracted facts ready.')}</p>
            </div>
          </div>
        </div>
      `;
    }

    // 3. Category & Read-Alikes Card
    if (state.categories) {
      const c = state.categories;
      html += `
        <div class="card">
          <div class="card-title">📚 Book Categories & Shelf Placement</div>
          <div class="info-list">
            <div class="info-item">
              <span class="info-label">Primary Genre:</span>
              <span class="info-val" style="color: var(--accent-cyan);">${escapeHtml(c.primary_genre || 'Non-Fiction')}</span>
            </div>
            <div class="info-item">
              <span class="info-label">Target Shelf:</span>
              <span class="info-val">${escapeHtml(c.shelf_location || c.shelf || 'General Literature')}</span>
            </div>
          </div>
          ${c.comparable_titles || c.read_alikes ? `
            <div style="margin-top: 14px;">
              <span class="info-label">Read-Alikes & Comparable Titles:</span>
              <div class="readalikes-grid">
                ${(c.comparable_titles || c.read_alikes || []).map(title => `
                  <div class="readalike-card">
                    <span class="readalike-icon">📖</span>
                    <span>${escapeHtml(title)}</span>
                  </div>
                `).join('')}
              </div>
            </div>
          ` : ''}
        </div>
      `;
    }

    html += '</div>';
    insightsContainer.innerHTML = html;
  }

  // Tab 3: Render Sourced Web References
  function renderSources(state) {
    const sources = state.sources || [];
    sourceCount.textContent = sources.length;

    if (sources.length === 0) return;

    let html = '<div class="sources-list">';
    sources.forEach(src => {
      html += `
        <div class="source-card">
          <div class="source-header">
            <a href="${escapeHtml(src.url || '#')}" target="_blank" rel="noopener" class="source-title">
              ${escapeHtml(src.title || src.url || 'Web Source')}
            </a>
            <span class="source-url">${escapeHtml(src.url ? new URL(src.url).hostname : '')}</span>
          </div>
          <div class="source-snippet">${escapeHtml(src.content || src.snippet || '')}</div>
        </div>
      `;
    });
    html += '</div>';
    sourcesContainer.innerHTML = html;
  }

  // Tab 4: Render Quality & Audit Score
  function renderAudit(state) {
    if (!state.review) return;

    const review = state.review;
    const score = review.score || (review.approved ? 9 : 5);
    const approved = review.approved;
    const revisions = state.revisions || 0;

    let html = `
      <div class="score-card">
        <div class="score-circle" style="border-color: ${approved ? 'var(--accent-emerald)' : 'var(--accent-amber)'};">
          <span class="score-num" style="color: ${approved ? 'var(--accent-emerald)' : 'var(--accent-amber)'};">${score}</span>
          <span class="score-max">/ 10</span>
        </div>
        <div class="score-details">
          <div class="score-status" style="color: ${approved ? 'var(--accent-emerald)' : 'var(--accent-amber)'};">
            ${approved ? '✅ Approved for Publication' : '⚠️ Revision Requested'}
          </div>
          <div class="score-feedback">
            ${escapeHtml(review.feedback || 'The reviewer passed all quality criteria.')}
          </div>
          <div style="margin-top: 10px; font-size: 13px; color: var(--text-dim);">
            Total Revision Cycles: <strong>${revisions}</strong> (Capped at 2 max loops)
          </div>
        </div>
      </div>
    `;

    if (review.issues && review.issues.length > 0) {
      html += `
        <div class="card">
          <div class="card-title">📝 Quality Checklist Notes</div>
          <ul style="padding-left: 20px; font-size: 14px; color: var(--text-muted);">
            ${review.issues.map(iss => `<li>${escapeHtml(iss)}</li>`).join('')}
          </ul>
        </div>
      `;
    }

    auditContainer.innerHTML = html;
  }

  // Copy & Export Handlers
  copyReportBtn.addEventListener('click', () => {
    const rawMarkdown = activeState?.final_output || activeState?.draft;
    if (rawMarkdown) {
      navigator.clipboard.writeText(rawMarkdown).then(() => {
        showToast('📋 Copied Markdown report to clipboard!');
      });
    }
  });

  downloadReportBtn.addEventListener('click', () => {
    const rawMarkdown = activeState?.final_output || activeState?.draft;
    if (rawMarkdown) {
      const blob = new Blob([rawMarkdown], { type: 'text/markdown' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `research_report_${Date.now()}.md`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('⬇️ Downloaded research_report.md');
    }
  });

  function showToast(msg) {
    toastMessage.textContent = msg;
    toast.style.display = 'flex';
    setTimeout(() => {
      toast.style.display = 'none';
    }, 3000);
  }

  // Lightweight Markdown Parser
  function parseMarkdown(md) {
    if (!md) return '';
    
    let html = md
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

    // Code blocks
    html = html.replace(/```([\s\S]*?)```/g, (match, p1) => {
      return `<pre><code>${p1.trim()}</code></pre>`;
    });

    // Headers
    html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
    html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
    html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');

    // Blockquotes
    html = html.replace(/^\> (.*$)/gim, '<blockquote>$1</blockquote>');

    // Bold & Italic & Inline Code
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

    // Links
    html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');

    // Lists
    html = html.replace(/^\s*[\-\*] (.*$)/gim, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');

    // Paragraphs
    const lines = html.split(/\n\n+/);
    html = lines.map(line => {
      line = line.trim();
      if (line.startsWith('<h') || line.startsWith('<ul') || line.startsWith('<pre') || line.startsWith('<blockquote')) {
        return line;
      }
      return `<p>${line.replace(/\n/g, '<br>')}</p>`;
    }).join('');

    return html;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }
});

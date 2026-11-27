/**
 * ShortLink // Controlador Principal da Interface (Frontend)
 * Orquestração de estado, interações, validações e renderização
 */

document.addEventListener('DOMContentLoaded', () => {
  // Estado local da UI
  const state = {
    links: [],
    totalLinks: 0,
    activeFilter: null, // null = todos, true = ativos, false = desativados
    limit: 25,
    offset: 0,
    currentStatsCode: null,
    currentLinkData: null,
    activePresetDays: 30,
    deactivatingCode: null
  };

  // Elementos do DOM
  const dom = {
    // Header & Health
    serviceStatus: document.getElementById('service-status'),
    
    // Formulário de encurtamento
    shortenForm: document.getElementById('shorten-form'),
    urlInput: document.getElementById('original-url-input'),
    btnShorten: document.getElementById('btn-shorten'),
    formError: document.getElementById('form-error'),
    
    // Caixa de resultado rápido
    resultBox: document.getElementById('result-box'),
    resultShortUrl: document.getElementById('result-short-url'),
    btnCopyResult: document.getElementById('btn-copy-result'),
    btnViewStatsResult: document.getElementById('btn-view-stats-result'),

    // Tabela e Listagem
    linksCounter: document.getElementById('links-counter'),
    filterBtns: document.querySelectorAll('.filter-btn'),
    btnRefreshLinks: document.getElementById('btn-refresh-links'),
    linksTable: document.getElementById('links-table'),
    linksTbody: document.getElementById('links-tbody'),
    tableLoading: document.getElementById('table-loading'),
    tableEmpty: document.getElementById('table-empty'),
    tableError: document.getElementById('table-error'),
    tableErrorDesc: document.getElementById('table-error-desc'),
    btnRetryList: document.getElementById('btn-retry-list'),
    
    // Paginação
    paginationInfo: document.getElementById('pagination-info'),
    btnPrevPage: document.getElementById('btn-prev-page'),
    btnNextPage: document.getElementById('btn-next-page'),

    // Modal de Estatísticas
    statsModal: document.getElementById('stats-modal'),
    modalLinkCode: document.getElementById('modal-link-code'),
    modalShortLink: document.getElementById('modal-short-link'),
    modalOrigLink: document.getElementById('modal-orig-link'),
    btnCopyModalLink: document.getElementById('btn-copy-modal-link'),
    btnCloseModal: document.getElementById('btn-close-modal'),
    btnCloseModalBottom: document.getElementById('btn-close-modal-bottom'),
    statsStartDate: document.getElementById('stats-start-date'),
    statsEndDate: document.getElementById('stats-end-date'),
    btnApplyDateFilter: document.getElementById('btn-apply-date-filter'),
    presetBtns: document.querySelectorAll('.btn-preset'),
    statsLoading: document.getElementById('stats-loading'),
    statsContent: document.getElementById('stats-content'),
    
    // KPIs no Modal
    kpiPeriodAccesses: document.getElementById('kpi-period-accesses'),
    kpiPeriodRange: document.getElementById('kpi-period-range'),
    kpiTotalAccesses: document.getElementById('kpi-total-accesses'),
    kpiTopBrowser: document.getElementById('kpi-top-browser'),
    kpiTopBrowserCount: document.getElementById('kpi-top-browser-count'),
    kpiStatusBadge: document.getElementById('kpi-status-badge'),
    kpiTimezone: document.getElementById('kpi-timezone'),
    dailyChartWrapper: document.getElementById('daily-chart-wrapper'),
    browserChartWrapper: document.getElementById('browser-chart-wrapper'),

    // Modal de Desativação
    deactModal: document.getElementById('deactivate-modal'),
    deactLinkCode: document.getElementById('deact-link-code'),
    btnCloseDeact: document.getElementById('btn-close-deact'),
    btnCancelDeact: document.getElementById('btn-cancel-deact'),
    btnConfirmDeact: document.getElementById('btn-confirm-deact'),

    // Notificações Toast
    toastContainer: document.getElementById('toast-container')
  };

  /**
   * Função utilitária para escapar tags HTML contra XSS
   */
  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  /**
   * Formata data ISO para padrão local (DD/MM/AAAA às HH:MM)
   */
  function formatDateTime(isoString) {
    if (!isoString) return '-';
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString('pt-BR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return isoString;
    }
  }

  /**
   * Retorna data formatada como YYYY-MM-DD
   */
  function formatDateInput(d) {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  /**
   * Exibe notificação toast elegante
   */
  function showToast(message, type = 'info', duration = 3500) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let icon = 'ℹ️';
    if (type === 'success') icon = '✅';
    else if (type === 'error') icon = '⚠️';

    toast.innerHTML = `<span>${icon}</span> <span>${escapeHtml(message)}</span>`;
    dom.toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 200ms ease';
      setTimeout(() => toast.remove(), 250);
    }, duration);
  }

  /**
   * Copia texto para a área de transferência com feedback
   */
  async function copyToClipboard(text, triggerButton) {
    try {
      await navigator.clipboard.writeText(text);
      showToast('Link copiado para a área de transferência!', 'success');
      
      if (triggerButton) {
        const originalContent = triggerButton.innerHTML;
        triggerButton.innerHTML = `<span>Copiado!</span>`;
        triggerButton.disabled = true;
        setTimeout(() => {
          triggerButton.innerHTML = originalContent;
          triggerButton.disabled = false;
        }, 1500);
      }
    } catch {
      showToast('Falha ao copiar automaticamente.', 'error');
    }
  }

  /**
   * Checagem periódica de status do backend (/health/live)
   */
  async function updateHealth() {
    const isOnline = await Api.checkHealth();
    if (isOnline) {
      dom.serviceStatus.className = 'status-indicator online';
      dom.serviceStatus.querySelector('.status-label').textContent = 'API Online';
      dom.serviceStatus.title = 'Serviço ativo e respondendo requisições';
    } else {
      dom.serviceStatus.className = 'status-indicator offline';
      dom.serviceStatus.querySelector('.status-label').textContent = 'API Offline';
      dom.serviceStatus.title = 'Não foi possível conectar à API';
    }
  }

  /**
   * Validação defensiva client-side da URL antes do envio
   */
  function validateUrl(urlStr) {
    if (!urlStr || !urlStr.trim()) {
      return 'Por favor, informe a URL a ser encurtada.';
    }
    const trimmed = urlStr.trim();
    if (trimmed.length > 4096) {
      return 'A URL não pode ultrapassar 4096 caracteres.';
    }
    try {
      const parsed = new URL(trimmed);
      if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
        return 'Apenas protocolos HTTP e HTTPS são aceitos.';
      }
      if (parsed.username || parsed.password) {
        return 'A URL não pode conter usuário ou senha embutidos.';
      }
    } catch {
      return 'A URL informada não possui formato válido. Inclua http:// ou https://';
    }
    return null;
  }

  /**
   * Envia requisição para criar link curto
   */
  async function handleCreateLink(e) {
    e.preventDefault();
    dom.formError.classList.add('hidden');
    dom.formError.textContent = '';

    const originalUrl = dom.urlInput.value.trim();
    const errorMsg = validateUrl(originalUrl);
    if (errorMsg) {
      dom.formError.textContent = errorMsg;
      dom.formError.classList.remove('hidden');
      dom.urlInput.focus();
      return;
    }

    // Estado de loading no botão
    dom.btnShorten.disabled = true;
    dom.btnShorten.querySelector('.btn-text').textContent = 'Encurtando...';
    dom.btnShorten.querySelector('.spinner').classList.remove('hidden');

    try {
      const link = await Api.createLink(originalUrl);
      showToast('Link encurtado com sucesso!', 'success');

      // Exibe caixa de resultado
      dom.resultShortUrl.textContent = link.short_url;
      dom.resultShortUrl.href = link.short_url;
      dom.resultBox.classList.remove('hidden');

      // Guarda código recém-criado para acesso rápido
      state.currentStatsCode = link.code;

      // Limpa formulário
      dom.urlInput.value = '';

      // Atualiza lista de links
      loadLinks();
    } catch (err) {
      dom.formError.textContent = err.message || 'Erro ao encurtar o link.';
      dom.formError.classList.remove('hidden');
      showToast(err.message, 'error');
    } finally {
      dom.btnShorten.disabled = false;
      dom.btnShorten.querySelector('.btn-text').textContent = 'Encurtar URL';
      dom.btnShorten.querySelector('.spinner').classList.add('hidden');
    }
  }

  /**
   * Carrega a lista de links da API de acordo com os filtros e paginação
   */
  async function loadLinks() {
    dom.tableLoading.classList.remove('hidden');
    dom.tableEmpty.classList.add('hidden');
    dom.tableError.classList.add('hidden');
    dom.linksTbody.innerHTML = '';

    try {
      const data = await Api.listLinks({
        limit: state.limit,
        offset: state.offset,
        active: state.activeFilter
      });

      state.links = data.items || [];
      state.totalLinks = data.total || 0;

      renderLinksTable();
    } catch (err) {
      dom.tableLoading.classList.add('hidden');
      dom.tableError.classList.remove('hidden');
      dom.tableErrorDesc.textContent = err.message || 'Erro de comunicação com o servidor.';
      dom.linksCounter.textContent = 'Erro';
    }
  }

  /**
   * Renderiza os itens da tabela de links
   */
  function renderLinksTable() {
    dom.tableLoading.classList.add('hidden');
    dom.linksCounter.textContent = `${state.totalLinks} ${state.totalLinks === 1 ? 'link' : 'links'}`;

    if (state.links.length === 0) {
      dom.tableEmpty.classList.remove('hidden');
      dom.paginationInfo.textContent = '0 de 0 links';
      dom.btnPrevPage.disabled = true;
      dom.btnNextPage.disabled = true;
      return;
    }

    const rowsHtml = state.links.map(link => {
      const statusBadge = link.active 
        ? `<span class="badge badge-active">Ativo</span>` 
        : `<span class="badge badge-inactive">Desativado</span>`;

      const deactivateBtn = link.active
        ? `<button type="button" class="btn btn-secondary btn-sm btn-deactivate" data-code="${escapeHtml(link.code)}" title="Desativar link">Desativar</button>`
        : `<button type="button" class="btn btn-secondary btn-sm" disabled title="Link já desativado">Inativo</button>`;

      return `
        <tr data-code="${escapeHtml(link.code)}">
          <td>
            <div class="short-code-cell">
              <span class="code-badge">${escapeHtml(link.code)}</span>
              <button type="button" class="btn-copy-mini" data-copy="${escapeHtml(link.short_url)}" title="Copiar link curto">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
              </button>
            </div>
          </td>
          <td class="dest-url-cell">
            <a href="${escapeHtml(link.original_url)}" target="_blank" rel="noopener noreferrer" class="dest-url-text" title="${escapeHtml(link.original_url)}">
              ${escapeHtml(link.original_url)}
            </a>
          </td>
          <td style="text-align: center;">
            <span class="access-counter">${link.total_accesses}</span>
          </td>
          <td style="text-align: center;">
            ${statusBadge}
          </td>
          <td>
            <span class="date-text">${formatDateTime(link.created_at)}</span>
          </td>
          <td class="actions-cell">
            <button type="button" class="btn btn-accent btn-sm btn-view-stats" data-code="${escapeHtml(link.code)}" title="Ver métricas e gráficos">
              Métricas
            </button>
            ${deactivateBtn}
          </td>
        </tr>
      `;
    }).join('');

    dom.linksTbody.innerHTML = rowsHtml;

    // Atualiza footer de paginação
    const start = state.offset + 1;
    const end = Math.min(state.offset + state.links.length, state.totalLinks);
    dom.paginationInfo.textContent = `Mostrando ${start}-${end} de ${state.totalLinks} links`;
    dom.btnPrevPage.disabled = state.offset === 0;
    dom.btnNextPage.disabled = state.offset + state.limit >= state.totalLinks;
  }

  /**
   * Abre e preenche o modal de estatísticas
   */
  async function openStatsModal(code) {
    state.currentStatsCode = code;
    dom.modalLinkCode.textContent = `Código: ${code}`;
    dom.statsModal.classList.remove('hidden');

    // Inicializa datas com base no preset ativo (padrão 30 dias)
    setPresetRange(state.activePresetDays);

    // Carrega dados básicos do link e as estatísticas
    dom.statsLoading.classList.remove('hidden');
    dom.statsContent.classList.add('hidden');

    try {
      const link = await Api.getLink(code);
      state.currentLinkData = link;

      dom.modalShortLink.textContent = link.short_url;
      dom.modalShortLink.href = link.short_url;
      dom.modalOrigLink.textContent = link.original_url;
      dom.modalOrigLink.href = link.original_url;

      dom.kpiTotalAccesses.textContent = link.total_accesses;
      if (link.active) {
        dom.kpiStatusBadge.className = 'badge badge-active';
        dom.kpiStatusBadge.textContent = 'Ativo';
      } else {
        dom.kpiStatusBadge.className = 'badge badge-inactive';
        dom.kpiStatusBadge.textContent = 'Desativado';
      }

      await fetchAndRenderStats();
    } catch (err) {
      showToast(err.message || 'Erro ao carregar estatísticas.', 'error');
      closeStatsModal();
    } finally {
      dom.statsLoading.classList.add('hidden');
      dom.statsContent.classList.remove('hidden');
    }
  }

  /**
   * Busca estatísticas da API para o período selecionado e renderiza gráficos
   */
  async function fetchAndRenderStats() {
    if (!state.currentStatsCode) return;

    const startDate = dom.statsStartDate.value;
    const endDate = dom.statsEndDate.value;

    try {
      const stats = await Api.getStats(state.currentStatsCode, { startDate, endDate });

      // Atualiza KPIs
      dom.kpiPeriodAccesses.textContent = stats.total_accesses;
      dom.kpiPeriodRange.textContent = `${formatDateTime(stats.start_date).split(' ')[0]} até ${formatDateTime(stats.end_date).split(' ')[0]}`;
      dom.kpiTimezone.textContent = stats.timezone || 'America/Fortaleza';

      // Top navegador
      if (stats.browsers && stats.browsers.length > 0) {
        const sorted = [...stats.browsers].sort((a, b) => b.accesses - a.accesses);
        dom.kpiTopBrowser.textContent = sorted[0].browser;
        dom.kpiTopBrowserCount.textContent = `${sorted[0].accesses} acessos`;
      } else {
        dom.kpiTopBrowser.textContent = 'Nenhum';
        dom.kpiTopBrowserCount.textContent = '0 acessos';
      }

      // Renderiza os gráficos SVG nativos
      Charts.renderDailyAccessChart(dom.dailyChartWrapper, stats.daily);
      Charts.renderBrowserDistribution(dom.browserChartWrapper, stats.browsers);
    } catch (err) {
      showToast(err.message || 'Falha ao buscar período de estatísticas.', 'error');
    }
  }

  /**
   * Configura os inputs de data para um intervalo pré-determinado de dias
   */
  function setPresetRange(days) {
    state.activePresetDays = days;
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - (days - 1));

    dom.statsEndDate.value = formatDateInput(end);
    dom.statsStartDate.value = formatDateInput(start);

    dom.presetBtns.forEach(btn => {
      if (parseInt(btn.getAttribute('data-days')) === days) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });
  }

  function closeStatsModal() {
    dom.statsModal.classList.add('hidden');
    state.currentStatsCode = null;
  }

  /**
   * Confirmação e Desativação de Link
   */
  function openDeactivateModal(code) {
    state.deactivatingCode = code;
    dom.deactLinkCode.textContent = code;
    dom.deactModal.classList.remove('hidden');
  }

  function closeDeactivateModal() {
    dom.deactModal.classList.add('hidden');
    state.deactivatingCode = null;
  }

  async function handleConfirmDeactivate() {
    if (!state.deactivatingCode) return;

    dom.btnConfirmDeact.disabled = true;
    try {
      await Api.deactivateLink(state.deactivatingCode);
      showToast(`Link ${state.deactivatingCode} desativado com sucesso.`, 'info');
      closeDeactivateModal();
      loadLinks();
    } catch (err) {
      showToast(err.message || 'Erro ao desativar link.', 'error');
    } finally {
      dom.btnConfirmDeact.disabled = false;
    }
  }

  // ==========================================
  // Registro de Event Listeners
  // ==========================================

  // Formulário de encurtar
  dom.shortenForm.addEventListener('submit', handleCreateLink);

  // Ações da caixa de resultado rápido
  dom.btnCopyResult.addEventListener('click', () => {
    copyToClipboard(dom.resultShortUrl.textContent, dom.btnCopyResult);
  });

  dom.btnViewStatsResult.addEventListener('click', () => {
    if (state.currentStatsCode) {
      openStatsModal(state.currentStatsCode);
    }
  });

  // Filtros de status (Todos, Ativos, Desativados)
  dom.filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      dom.filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const filterVal = btn.getAttribute('data-filter');
      if (filterVal === 'active') state.activeFilter = true;
      else if (filterVal === 'inactive') state.activeFilter = false;
      else state.activeFilter = null;

      state.offset = 0;
      loadLinks();
    });
  });

  // Botão de recarregar lista
  dom.btnRefreshLinks.addEventListener('click', loadLinks);
  dom.btnRetryList.addEventListener('click', loadLinks);

  // Paginação
  dom.btnPrevPage.addEventListener('click', () => {
    if (state.offset > 0) {
      state.offset = Math.max(0, state.offset - state.limit);
      loadLinks();
    }
  });

  dom.btnNextPage.addEventListener('click', () => {
    if (state.offset + state.limit < state.totalLinks) {
      state.offset += state.limit;
      loadLinks();
    }
  });

  // Event Delegation para cliques na tabela
  dom.linksTbody.addEventListener('click', (e) => {
    // Botão copiar mini
    const copyBtn = e.target.closest('.btn-copy-mini');
    if (copyBtn) {
      const urlToCopy = copyBtn.getAttribute('data-copy');
      copyToClipboard(urlToCopy);
      return;
    }

    // Botão ver métricas
    const statsBtn = e.target.closest('.btn-view-stats');
    if (statsBtn) {
      const code = statsBtn.getAttribute('data-code');
      openStatsModal(code);
      return;
    }

    // Botão desativar
    const deactBtn = e.target.closest('.btn-deactivate');
    if (deactBtn) {
      const code = deactBtn.getAttribute('data-code');
      openDeactivateModal(code);
      return;
    }
  });

  // Modal de Métricas: fechamento
  dom.btnCloseModal.addEventListener('click', closeStatsModal);
  dom.btnCloseModalBottom.addEventListener('click', closeStatsModal);
  dom.statsModal.addEventListener('click', (e) => {
    if (e.target === dom.statsModal) closeStatsModal();
  });

  dom.btnCopyModalLink.addEventListener('click', () => {
    copyToClipboard(dom.modalShortLink.textContent);
  });

  // Modal de Métricas: presets de dias
  dom.presetBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const days = parseInt(btn.getAttribute('data-days'));
      setPresetRange(days);
      fetchAndRenderStats();
    });
  });

  // Modal de Métricas: filtro manual de datas
  dom.btnApplyDateFilter.addEventListener('click', () => {
    dom.presetBtns.forEach(b => b.classList.remove('active'));
    fetchAndRenderStats();
  });

  // Modal de Desativação
  dom.btnCloseDeact.addEventListener('click', closeDeactivateModal);
  dom.btnCancelDeact.addEventListener('click', closeDeactivateModal);
  dom.btnConfirmDeact.addEventListener('click', handleConfirmDeactivate);
  dom.deactModal.addEventListener('click', (e) => {
    if (e.target === dom.deactModal) closeDeactivateModal();
  });

  // Fechar modais ao pressionar tecla ESC
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (!dom.statsModal.classList.contains('hidden')) closeStatsModal();
      if (!dom.deactModal.classList.contains('hidden')) closeDeactivateModal();
    }
  });

  // Inicialização
  updateHealth();
  setInterval(updateHealth, 30000); // Polling amigável a cada 30 segundos
  loadLinks();
});

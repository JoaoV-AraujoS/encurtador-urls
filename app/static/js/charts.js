/**
 * ShortLink // Motor de Gráficos SVG Nativo
 * Renderização limpa, responsiva e com zero dependências externas
 */

const Charts = (() => {
  /**
   * Escapa caracteres para prevenir injeções em labels SVG/HTML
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
   * Formata data ISO (AAAA-MM-DD) para formato legível DD/MM
   */
  function formatDateLabel(isoDate) {
    if (!isoDate) return '';
    const parts = isoDate.split('-');
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}`;
    }
    return isoDate;
  }

  return {
    /**
     * Renderiza o gráfico diário de acessos em SVG
     */
    renderDailyAccessChart(container, dailyData) {
      if (!container) return;
      container.innerHTML = '';

      if (!dailyData || dailyData.length === 0) {
        container.innerHTML = `
          <div class="state-container" style="padding: 30px;">
            <p class="empty-desc">Nenhum registro de acesso diário disponível para este período.</p>
          </div>
        `;
        return;
      }

      // Parâmetros de dimensionamento do viewBox SVG
      const svgWidth = 680;
      const svgHeight = 200;
      const padLeft = 40;
      const padRight = 20;
      const padTop = 20;
      const padBottom = 35;

      const chartWidth = svgWidth - padLeft - padRight;
      const chartHeight = svgHeight - padTop - padBottom;

      // Cálculo do valor máximo para escala vertical (pelo menos 4 para ter graduação razoável)
      const maxAccess = Math.max(...dailyData.map(d => d.accesses), 4);
      const niceMax = Math.ceil(maxAccess / 4) * 4;

      // Criação de linhas de grade horizontais e rótulos do eixo Y
      const gridLevels = 4;
      let gridLinesHtml = '';
      for (let i = 0; i <= gridLevels; i++) {
        const val = Math.round((niceMax / gridLevels) * i);
        const y = padTop + chartHeight - (val / niceMax) * chartHeight;
        gridLinesHtml += `
          <line x1="${padLeft}" y1="${y}" x2="${svgWidth - padRight}" y2="${y}" class="chart-grid-line" />
          <text x="${padLeft - 8}" y="${y + 3}" text-anchor="end" class="chart-axis-text">${val}</text>
        `;
      }

      // Barras do gráfico
      const barCount = dailyData.length;
      const slotWidth = chartWidth / barCount;
      const barWidth = Math.max(Math.min(slotWidth * 0.65, 32), 2);
      let barsHtml = '';

      // Decisão de amostragem de rótulos do eixo X para não sobrepor
      const labelInterval = barCount > 35 ? Math.ceil(barCount / 10) : (barCount > 15 ? 2 : 1);

      dailyData.forEach((item, index) => {
        const barHeight = item.accesses > 0 
          ? Math.max((item.accesses / niceMax) * chartHeight, 3) 
          : 0;
        const x = padLeft + (index * slotWidth) + (slotWidth - barWidth) / 2;
        const y = padTop + chartHeight - barHeight;

        barsHtml += `
          <rect 
            x="${x}" 
            y="${y}" 
            width="${barWidth}" 
            height="${barHeight}" 
            class="chart-bar"
            data-date="${escapeHtml(item.date)}"
            data-accesses="${item.accesses}"
            tabindex="0"
            role="graphics-symbol"
            aria-label="${escapeHtml(item.date)}: ${item.accesses} acessos"
          />
        `;

        // Rótulo do eixo X
        if (index % labelInterval === 0 || index === barCount - 1) {
          const textX = padLeft + (index * slotWidth) + slotWidth / 2;
          barsHtml += `
            <text x="${textX}" y="${svgHeight - 12}" text-anchor="middle" class="chart-axis-text">
              ${formatDateLabel(item.date)}
            </text>
          `;
        }
      });

      // Montagem do SVG
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('viewBox', `0 0 ${svgWidth} ${svgHeight}`);
      svg.setAttribute('class', 'svg-chart');
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', 'Gráfico de barras de acessos por dia');
      svg.innerHTML = gridLinesHtml + barsHtml;

      container.appendChild(svg);

      // Elemento de Tooltip flutuante
      const tooltip = document.createElement('div');
      tooltip.className = 'chart-tooltip hidden';
      container.appendChild(tooltip);

      // Eventos interativos de hover e foco nas barras
      svg.querySelectorAll('.chart-bar').forEach(bar => {
        function showTip(e) {
          const dateStr = bar.getAttribute('data-date');
          const count = bar.getAttribute('data-accesses');
          const rect = bar.getBoundingClientRect();
          const containerRect = container.getBoundingClientRect();

          tooltip.innerHTML = `
            <div class="tooltip-date">${escapeHtml(dateStr)}</div>
            <div class="tooltip-val">${count} ${count === '1' ? 'acesso' : 'acessos'}</div>
          `;
          tooltip.style.left = `${rect.left - containerRect.left + rect.width / 2}px`;
          tooltip.style.top = `${rect.top - containerRect.top}px`;
          tooltip.classList.remove('hidden');
        }

        function hideTip() {
          tooltip.classList.add('hidden');
        }

        bar.addEventListener('mouseenter', showTip);
        bar.addEventListener('mouseleave', hideTip);
        bar.addEventListener('focus', showTip);
        bar.addEventListener('blur', hideTip);
      });
    },

    /**
     * Renderiza o ranking de navegadores com barras proporcionais
     */
    renderBrowserDistribution(container, browserData) {
      if (!container) return;
      container.innerHTML = '';

      if (!browserData || browserData.length === 0) {
        container.innerHTML = `
          <div class="state-container" style="padding: 24px;">
            <p class="empty-desc">Nenhum dado de navegador registrado ainda.</p>
          </div>
        `;
        return;
      }

      // Ordenar por volume de acessos decrescente
      const sorted = [...browserData].sort((a, b) => b.accesses - a.accesses);
      const totalAcessos = sorted.reduce((acc, curr) => acc + curr.accesses, 0);

      // Ícones de navegador
      const browserIcons = {
        'Chrome': '🌐',
        'Firefox': '🦊',
        'Safari': '🧭',
        'Edge': '🌊',
        'Opera': '🔴',
        'Other': '💻'
      };

      sorted.forEach(item => {
        const pct = totalAcessos > 0 ? ((item.accesses / totalAcessos) * 100).toFixed(1) : 0;
        const icon = browserIcons[item.browser] || '💻';

        const barItem = document.createElement('div');
        barItem.className = 'browser-bar-item';
        barItem.innerHTML = `
          <div class="browser-meta">
            <span class="browser-name">
              <span>${icon}</span>
              <span>${escapeHtml(item.browser)}</span>
            </span>
            <span class="browser-count">
              <strong>${item.accesses}</strong> (${pct}%)
            </span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width: ${pct}%"></div>
          </div>
        `;
        container.appendChild(barItem);
      });
    }
  };
})();

/**
 * ShortLink // Cliente de API
 * Camada de comunicação assíncrona com os endpoints FastAPI
 */

const Api = (() => {
  const BASE_URL = '';

  /**
   * Trata respostas da Fetch API de forma padronizada
   */
  async function handleResponse(response) {
    if (response.ok) {
      if (response.status === 204) return null;
      return await response.json();
    }

    let errorMessage = `Erro HTTP ${response.status}`;
    try {
      const errorData = await response.json();
      if (errorData.detail) {
        if (typeof errorData.detail === 'string') {
          errorMessage = errorData.detail;
        } else if (Array.isArray(errorData.detail)) {
          errorMessage = errorData.detail.map(d => d.msg || d.message).join('; ');
        }
      }
    } catch (_) {
      if (response.status === 404) errorMessage = 'Recurso não encontrado.';
      else if (response.status === 410) errorMessage = 'Este link foi desativado.';
      else if (response.status === 503) errorMessage = 'Serviço temporariamente indisponível.';
    }

    const error = new Error(errorMessage);
    error.status = response.status;
    throw error;
  }

  return {
    /**
     * Verifica vivacidade da aplicação (/health/live)
     */
    async checkHealth() {
      try {
        const res = await fetch(`${BASE_URL}/health/live`, {
          headers: { 'Accept': 'application/json' },
          cache: 'no-store'
        });
        return res.ok;
      } catch {
        return false;
      }
    },

    /**
     * Lista links paginados com filtro opcional por status
     */
    async listLinks({ limit = 25, offset = 0, active = null } = {}) {
      const params = new URLSearchParams();
      params.set('limit', limit.toString());
      params.set('offset', offset.toString());
      if (active !== null) {
        params.set('active', active ? 'true' : 'false');
      }

      const res = await fetch(`${BASE_URL}/api/v1/links?${params.toString()}`, {
        headers: { 'Accept': 'application/json' },
        cache: 'no-store'
      });
      return await handleResponse(res);
    },

    /**
     * Encurta uma nova URL
     */
    async createLink(originalUrl) {
      const res = await fetch(`${BASE_URL}/api/v1/links`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        body: JSON.stringify({ original_url: originalUrl })
      });
      return await handleResponse(res);
    },

    /**
     * Consulta dados de um link específico pelo código
     */
    async getLink(code) {
      const res = await fetch(`${BASE_URL}/api/v1/links/${encodeURIComponent(code)}`, {
        headers: { 'Accept': 'application/json' },
        cache: 'no-store'
      });
      return await handleResponse(res);
    },

    /**
     * Desativa um link ativo (idempotente)
     */
    async deactivateLink(code) {
      const res = await fetch(`${BASE_URL}/api/v1/links/${encodeURIComponent(code)}/deactivate`, {
        method: 'POST',
        headers: { 'Accept': 'application/json' }
      });
      return await handleResponse(res);
    },

    /**
     * Consulta estatísticas com período de datas
     */
    async getStats(code, { startDate, endDate } = {}) {
      const params = new URLSearchParams();
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);

      const qs = params.toString() ? `?${params.toString()}` : '';
      const res = await fetch(`${BASE_URL}/api/v1/links/${encodeURIComponent(code)}/stats${qs}`, {
        headers: { 'Accept': 'application/json' },
        cache: 'no-store'
      });
      return await handleResponse(res);
    }
  };
})();

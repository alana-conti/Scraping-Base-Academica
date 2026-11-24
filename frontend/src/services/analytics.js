// Umami (https://umami.is) — analytics de tráfego (visitantes, páginas, origem, dispositivo).
// Só carrega se VITE_UMAMI_WEBSITE_ID estiver definido no build; sem ele, tudo vira no-op.
// O script do Umami rastreia mudanças de rota do React Router sozinho (hook em history.pushState).
// Dados de domínio (termos buscados, teses, perfil do usuário) ficam no banco próprio, não aqui.

const WEBSITE_ID = import.meta.env.VITE_UMAMI_WEBSITE_ID;
const SCRIPT_URL = import.meta.env.VITE_UMAMI_SCRIPT_URL || 'https://cloud.umami.is/script.js';
// Opcional: lista de hosts (vírgula) onde o tracking é ativo, ex. "academic-base.guivi.tech"
const DOMAINS = import.meta.env.VITE_UMAMI_DOMAINS;

export const initAnalytics = () => {
    if (!WEBSITE_ID || typeof document === 'undefined') return;
    if (document.querySelector('script[data-website-id]')) return;

    const script = document.createElement('script');
    script.defer = true;
    script.src = SCRIPT_URL;
    script.dataset.websiteId = WEBSITE_ID;
    if (DOMAINS) script.dataset.domains = DOMAINS;
    document.head.appendChild(script);
};

// Evento customizado. Falha em silêncio (adblock, script não carregado, sem ID).
export const trackEvent = (name, data) => {
    try {
        if (typeof window !== 'undefined' && window.umami && typeof window.umami.track === 'function') {
            if (data) window.umami.track(name, data);
            else window.umami.track(name);
        }
    } catch {
        // analytics nunca pode quebrar a UI
    }
};

// ID aleatório por aba (sessionStorage): agrupa eventos da mesma visita sem cookie e sem
// identificar a pessoa — some ao fechar a aba.
const SESSION_KEY = 'usage_session_id';
export const getSessionId = () => {
    try {
        let sid = sessionStorage.getItem(SESSION_KEY);
        if (!sid) {
            sid = typeof crypto !== 'undefined' && crypto.randomUUID
                ? crypto.randomUUID()
                : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
            sessionStorage.setItem(SESSION_KEY, sid);
        }
        return sid;
    } catch {
        return null;
    }
};

import axios from 'axios';
import { trackEvent, getSessionId } from './analytics';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';

export const api = axios.create({
    baseURL: API_URL,
});

api.interceptors.request.use((config) => {
    const token = localStorage.getItem('token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
}, (error) => {
    return Promise.reject(error);
});

// Evento de uso: vai para o Umami e para o log interno (usage_events), com ou sem login.
// Fire-and-forget: nunca quebra a UI.
export const logEvent = (name, data) => {
    trackEvent(name, data);
    api.post('/analytics/event', { event: name, session_id: getSessionId(), props: data || null })
        .catch(() => {});
};

export const getPublications = async (page = 1, limit = 100, type = 'all', sortBy = 'id', order = 'asc', filters = null, search = null, opts = {}) => {
    const { includeIpg = false, signal } = typeof opts === 'object' && opts !== null && ('includeIpg' in opts || 'signal' in opts) ? opts : {};
    // compat: se passar boolean direto como 7º arg
    const _includeIpg = typeof opts === 'boolean' ? opts : includeIpg;
    let url = `/publications/?skip=${(page - 1) * limit}&limit=${limit}&type=${type}&sort_by=${sortBy}&order=${order}&include_ipg=${_includeIpg}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (filters) {
        url += `&filters=${encodeURIComponent(JSON.stringify(filters))}`;
    }
    const response = await api.get(url, signal ? { signal } : undefined);
    return response.data;
};

export const getSemanticSearch = async (query, university = null, ppg = null, limit = 15, type = 'all', skip = 0, opts = {}) => {
    // opts: { includeIpg, signal } — mantido compat com chamadas antigas (positional)
    let includeIpg = false;
    let signal;
    if (typeof opts === 'object' && opts !== null) {
        includeIpg = !!opts.includeIpg;
        signal = opts.signal;
    } else if (typeof opts === 'boolean') {
        includeIpg = opts;
    }
    // se chamado com 7º arg posicional (legado), opts será number/bool
    let url = `/search/semantic?query=${encodeURIComponent(query)}&limit=${limit}&type=${type}&skip=${skip}&include_ipg=${includeIpg}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url, signal ? { signal } : undefined);
    return response.data;
};

export const getUniversities = async () => {
    const response = await api.get('/universities/');
    return response.data;
};

export const updateUser = async (id, userData) => {
    const response = await api.put(`/users/${id}`, userData);
    return response.data;
};

export const startScrape = async (universities = []) => {
    const response = await api.post('/scrape', { universities });
    return response.data;
};

export const getAvailableScrapers = async () => {
    const response = await api.get('/scrapers');
    return response.data;
};

export const downloadCSV = (type = 'all', filters = null, sortBy = 'id', order = 'asc', ids = null, search = null) => {
    logEvent('exportar', { formato: 'csv', origem: ids ? 'selecao' : 'listagem' });
    let url = `${API_URL}/export/csv?type=${type}&sort_by=${sortBy}&order=${order}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (ids) {
        url += `&ids=${encodeURIComponent(JSON.stringify(ids))}`;
    } else if (filters) {
        url += `&filters=${encodeURIComponent(JSON.stringify(filters))}`;
    }
    window.open(url, '_blank');
};

export const downloadExcel = (type = 'all', filters = null, sortBy = 'id', order = 'asc', ids = null, search = null) => {
    logEvent('exportar', { formato: 'excel', origem: ids ? 'selecao' : 'listagem' });
    let url = `${API_URL}/export/excel?type=${type}&sort_by=${sortBy}&order=${order}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (ids) {
        url += `&ids=${encodeURIComponent(JSON.stringify(ids))}`;
    } else if (filters) {
        url += `&filters=${encodeURIComponent(JSON.stringify(filters))}`;
    }
    window.location.href = url;
}

export const getStats = async () => {
    const response = await api.get('/stats')
    return response.data
}

export const getPpgTypesStats = async () => {
    const response = await api.get('/analytics/ppg-types');
    return response.data;
};

export const getPpgYearsStats = async () => {
    const response = await api.get('/analytics/ppg-years');
    return response.data;
};

export const getPpgMissingStats = async () => {
    const response = await api.get('/analytics/ppg-missing');
    return response.data;
};

export const getKeywordsStats = async (limit = 50) => {
    const response = await api.get(`/analytics/keywords?limit=${limit}`);
    return response.data;
};
export const getKeywordsByPPG = async () => {
    const response = await api.get('/analytics/keywords-by-ppg');
    return response.data;
};

export const getKeywordsByYear = async () => {
    const response = await api.get('/analytics/keywords-by-year');
    return response.data;
};

export const getKeywordsByGrade = async (year = null) => {
    let url = '/analytics/keywords-by-grade';
    if (year && year !== 'Geral') {
        url += `?year=${year}`;
    }
    const response = await api.get(url);
    return response.data;
};

export const getKeywordsByRegion = async (year = null) => {
    let url = '/analytics/keywords-by-region';
    if (year && year !== 'Geral') {
        url += `?year=${year}`;
    }
    const response = await api.get(url);
    return response.data;
};

export const getSampleStats = async () => {
    const response = await api.get('/analytics/sample');
    return response.data;
};

export const getCapesPyramid = async () => {
    const response = await api.get('/analytics/capes-pyramid');
    return response.data;
};

export const getProgramsByGrade = async (grade, period) => {
    const response = await api.get(`/analytics/programs-by-grade?grade=${grade}&period=${period}`);
    return response.data;
};

export const getAnalysisTrackingStats = async () => {
    const response = await api.get('/analytics/tracking');
    return response.data;
};

export const getKeywordEvolution = async (keywords = []) => {
    const params = new URLSearchParams();
    keywords.forEach(kw => params.append('keywords', kw));
    const response = await api.get(`/analytics/keywords-evolution?${params.toString()}`);
    return response.data;
};

// Trabalhos com palavras-chave por ano: denominador do % da evolução temporal
export const getPublicationsByYear = async () => {
    const response = await api.get('/analytics/publications-by-year');
    return response.data;
};

export const getPpgStatsByGrade = async () => {
    const response = await api.get('/analytics/stats-by-grade');
    return response.data;
};

export const getPpgStatsByRegion = async () => {
    const response = await api.get('/analytics/stats-by-region');
    return response.data;
};

export const getCustomTopicAnalytics = async (publicationIds) => {
    logEvent('analise_customizada', { publicacoes: publicationIds?.length || 0 });
    const response = await api.post('/analytics/custom-topic', {
        publication_ids: publicationIds
    });
    return response.data;
};

export const getLocalPdfUrl = (pubId, part = 1) => {
    return `${API_URL}/publications/${pubId}/pdf?part=${part}`;
};

export const getSavedPublications = async () => {
    const response = await api.get('/users/me/saved-publications');
    return response.data;
};

export const savePublication = async (pubId) => {
    const response = await api.post('/users/me/saved-publications', { publication_id: pubId });
    logEvent('salvar_publicacao');
    return response.data;
};

export const removeSavedPublication = async (pubId) => {
    const response = await api.delete(`/users/me/saved-publications/${pubId}`);
    return response.data;
};

export const getSavedAnalyses = async () => {
    const response = await api.get('/users/me/saved-analyses');
    return response.data;
};

export const saveAnalysis = async (title, basketIds) => {
    const response = await api.post('/users/me/saved-analyses', { title: title, basket_ids: basketIds });
    return response.data;
};

export const removeSavedAnalysis = async (analysisId) => {
    const response = await api.delete(`/users/me/saved-analyses/${analysisId}`);
    return response.data;
};

export const forgotPassword = async (email) => {
    const response = await api.post('/auth/forgot-password', { email });
    return response.data;
};

export const resetPassword = async (email, code, newPassword) => {
    const response = await api.post('/auth/reset-password', { 
        email, 
        code, 
        new_password: newPassword 
    });
    return response.data;
};

export const trackPublicationView = async (pubId, origem = null) => {
    logEvent('abrir_pdf', origem ? { origem } : undefined);
    try {
        await api.post(`/publications/${pubId}/view`);
    } catch (error) {
        console.error('Failed to track publication view', error);
    }
};

export const getPopularSearches = async () => {
    const response = await api.get('/analytics/popular-searches');
    return response.data;
};

export const getUsageTimeseries = async (days = 30) => {
    const response = await api.get('/analytics/usage-timeseries', { params: { days } });
    return response.data;
};

export const getEngagement = async (days = 30) => {
    const response = await api.get('/analytics/engagement', { params: { days } });
    return response.data;
};

export const getSearchInsights = async (days = 30) => {
    const response = await api.get('/analytics/search-insights', { params: { days } });
    return response.data;
};

export const getCollectionInterest = async (days = 30) => {
    const response = await api.get('/analytics/collection-interest', { params: { days } });
    return response.data;
};

export const getZeroResultSearches = async (limit = 10) => {
    const response = await api.get('/analytics/zero-result-searches', { params: { limit } });
    return response.data;
};

export const getPopularPublications = async () => {
    const response = await api.get('/analytics/popular-publications');
    return response.data;
};

// Log interno (termo + modo + nº de resultados + filtros). No Umami vai só o modo e se
// houve resultado — o termo em si fica no banco próprio.
export const logSearch = async (query, { mode = null, resultCount = null, filters = null } = {}) => {
    logEvent('busca', {
        modo: mode || 'keyword',
        ...(resultCount !== null ? { com_resultado: resultCount > 0 } : {}),
    });
    try {
        const params = { query };
        if (mode) params.mode = mode;
        if (resultCount !== null && resultCount !== undefined) params.result_count = resultCount;
        if (filters && Object.keys(filters).length > 0) params.filters = JSON.stringify(filters);
        await api.post('/analytics/log-search', null, { params });
    } catch (error) {
        console.error('Failed to log search', error);
    }
};

export const getVectorizationSummary = async (page = 1, limit = 50, dataset = 'completo') => {
    const skip = (page - 1) * limit;
    const response = await api.get(`/analytics/vectorization?skip=${skip}&limit=${limit}&dataset=${dataset}`);
    return response.data;
};

export const getThematicData = async (dataset = 'completo', opts = {}) => {
    // opts: { university, ppg, engine, fields, skip, limit, signal }
    const { university, ppg, engine = 'ai', fields, skip, limit, signal } = typeof opts === 'object' && opts !== null ? opts : {};
    const params = new URLSearchParams({ dataset, engine });
    if (university) params.set('university', university);
    if (ppg) params.set('ppg', ppg);
    if (fields) params.set('fields', fields);
    if (skip != null) params.set('skip', String(skip));
    if (limit != null) params.set('limit', String(limit));
    const response = await api.get(`/analytics/thematic-data?${params.toString()}`, signal ? { signal } : undefined);
    return response.data;
};

export const getClusters = async (k = 5, university = null, ppg = null, engine = 'tfidf', dataset = 'completo') => {
    let url = `/analytics/clusters?k=${k}&engine=${engine}&dataset=${dataset}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

export const getIntraClusterMetrics = async (university = null, ppg = null, engine = 'tfidf', dataset = 'completo', groupBy = 'ppg') => {
    let url = `/analytics/metrics/intra-cluster?engine=${engine}&dataset=${dataset}&group_by=${groupBy}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

export const getInterClusterMetrics = async (university = null, ppg = null, engine = 'tfidf', dataset = 'completo', groupBy = 'ppg') => {
    let url = `/analytics/metrics/inter-cluster?engine=${engine}&dataset=${dataset}&group_by=${groupBy}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

// --- ADMIN CONTROLS ---

export const runAdminScraping = async () => {
    const response = await api.post('/admin/scraping/run');
    return response.data;
};

export const startEmbeddingsBatch = async (university = null, limit = null, mode = 'completo') => {
    let url = '/admin/embeddings/batch/start';
    const params = [];
    if (university) params.push(`university=${encodeURIComponent(university)}`);
    if (limit) params.push(`limit=${limit}`);
    if (mode) params.push(`mode=${mode}`);
    
    if (params.length > 0) {
        url += `?${params.join('&')}`;
    }
    
    const response = await api.post(url);
    return response.data;
};

export const collectEmbeddingsBatch = async (batchId = null, mode = null, batchJobId = null) => {
    let url = '/admin/embeddings/batch/collect';
    const params = [];
    if (batchId) params.push(`batch_id=${batchId}`);
    if (mode) params.push(`mode=${mode}`);
    if (batchJobId) params.push(`batch_job_id=${batchJobId}`);
    
    if (params.length > 0) {
        url += `?${params.join('&')}`;
    }
    const response = await api.post(url);
    return response.data;
};

export const getEmbeddingsBatchStatus = async (batchId = null) => {
    let url = '/admin/embeddings/batch/status';
    if (batchId) url += `?batch_id=${batchId}`;
    const response = await api.get(url);
    return response.data;
};

export const processAIAnalytics = async (mode = null) => {
    let url = '/admin/embeddings/batch/process-analytics';
    if (mode) url += `?mode=${mode}`;
    const response = await api.post(url);
    return response.data;
};

// --- CITATIONS API ---

export const startPageDetectBatch = async (limit = null) => {
    let url = '/api/citations/extract-pagedetect';
    if (limit) url += `?limit=${limit}`;
    const response = await api.post(url);
    return response.data;
};

export const collectCitationDetectionResults = async (batchJobId = null) => {
    let url = '/api/citations/collect-citation-detection';
    if (batchJobId) url += `?batch_job_id=${batchJobId}`;
    const response = await api.post(url);
    return response.data;
};

export const startParsingBatch = async () => {
    let url = '/api/citations/extract-parsing';
    const response = await api.post(url);
    return response.data;
};

export const collectParsingBatch = async (batchJobId) => {
    const response = await api.post(`/api/citations/collect-parsing?batch_job_id=${batchJobId}`);
    return response.data;
};

export const getPendingConflicts = async (skip = 0, limit = 25) => {
    const response = await api.get('/api/citations/pending-conflicts', {
        params: { skip, limit }
    });
    return response.data;
};

export const previewConflictResolution = async (referenceId, authorId) => {
    const response = await api.post('/api/citations/resolve-conflict-preview', {
        reference_id: referenceId,
        author_id: authorId
    });
    return response.data;
};

export const resolveConflict = async (referenceId, authorId, action, candidateAuthorId = null, newAuthorName = null, autoResolveAlias = false, applyToAllPending = false) => {
    const response = await api.post('/api/citations/resolve-conflict', {
        reference_id: referenceId,
        author_id: authorId,
        action,
        candidate_author_id: candidateAuthorId,
        new_author_name: newAuthorName,
        auto_resolve_alias: autoResolveAlias,
        apply_to_all_pending: applyToAllPending
    });
    return response.data;
};

export const getCitationsList = async (page = 1, limit = 50, filters = {}) => {
    const skip = (page - 1) * limit;
    let url = `/api/citations/list?skip=${skip}&limit=${limit}`;
    if (filters.author) url += `&search_author=${encodeURIComponent(filters.author)}`;
    if (filters.title) url += `&search_title=${encodeURIComponent(filters.title)}`;
    if (filters.type && filters.type !== 'all') url += `&pub_type=${encodeURIComponent(filters.type)}`;
    if (filters.year) url += `&year=${filters.year}`;
    if (filters.university) url += `&university=${encodeURIComponent(filters.university)}`;
    if (filters.citingPublication) url += `&citing_publication=${encodeURIComponent(filters.citingPublication)}`;
    if (filters.citingPpg) url += `&citing_ppg=${encodeURIComponent(filters.citingPpg)}`;
    if (filters.citingUniversity) url += `&citing_university=${encodeURIComponent(filters.citingUniversity)}`;
    if (filters.citingRegion) url += `&citing_region=${encodeURIComponent(filters.citingRegion)}`;
    const response = await api.get(url);
    return response.data;
};

export const getCitationNetwork = async (params = {}) => {
    const {
        networkType = 'publication_reference_bipartite',
        limitNodes = 50,
        refsPerPub = 5,
        jaccardThreshold = 0.05,
        minCoCitation = 1,
        ppg = null,
        university = null,
        region = null,
        startYear = null,
        endYear = null
    } = typeof params === 'object' ? params : { limitNodes: params };

    let url = `/api/citations/network?network_type=${networkType}&limit_nodes=${limitNodes}&refs_per_pub=${refsPerPub}&jaccard_threshold=${jaccardThreshold}&min_co_citation=${minCoCitation}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (region) url += `&region=${encodeURIComponent(region)}`;
    if (startYear) url += `&start_year=${startYear}`;
    if (endYear) url += `&end_year=${endYear}`;

    const response = await api.get(url);
    return response.data;
};

export const getCitationAnalyticsSummary = async (params = {}) => {
    const response = await api.get('/api/citations/analytics/summary', { params });
    return response.data;
};

export const exportCitationNetwork = (params = {}) => {
    const query = new URLSearchParams({
        network_type: params.networkType || 'publication_reference_bipartite',
        format: params.format || 'gexf',
        limit_nodes: params.limitNodes ?? 100,
        refs_per_pub: params.refsPerPub ?? 5,
        jaccard_threshold: params.jaccardThreshold ?? 0.05,
        min_co_citation: params.minCoCitation ?? 1
    });
    if (params.ppg) query.set('ppg', params.ppg);
    if (params.university) query.set('university', params.university);
    if (params.region) query.set('region', params.region);
    if (params.startYear) query.set('start_year', params.startYear);
    if (params.endYear) query.set('end_year', params.endYear);
    const url = `${API_URL}/api/citations/network/export?${query.toString()}`;
    window.open(url, '_blank');
};

export const getOpenAlexEvidence = async (referenceId) => {
    try {
        const response = await api.get(`/api/citations/openalex-evidence/${referenceId}`);
        return response.data;
    } catch (e) {
        if (e.response?.status === 429) {
            const data = e.response.data || {};
            const retryAfter = e.response.headers?.['retry-after'] || data.retry_after;
            const err = new Error(data.detail || 'OpenAlex rate limited');
            err.isRateLimited = true;
            err.retryAfter = retryAfter ? parseInt(retryAfter, 10) : (data.retry_after || 60);
            err.data = data;
            throw err;
        }
        throw e;
    }
};

export const batchOpenAlexEvidence = async (referenceIds) => {
    try {
        const response = await api.post('/api/citations/openalex-evidence/batch', { reference_ids: referenceIds });
        return response.data;
    } catch (e) {
        if (e.response?.status === 429) {
            // lote abortado por quota: retorna partial results para não perder o que já veio
            return e.response.data;
        }
        throw e;
    }
};

export const getOpenAlexExpansion = async (referenceId) => {
    try {
        const response = await api.get(`/api/citations/openalex-expansion/${referenceId}`);
        return response.data;
    } catch (e) {
        if (e.response?.status === 429) {
            const data = e.response.data || {};
            const retryAfter = e.response.headers?.['retry-after'] || data.retry_after || (data.anchor && data.anchor.retry_after);
            const err = new Error(data.detail || 'OpenAlex rate limited');
            err.isRateLimited = true;
            err.retryAfter = retryAfter ? parseInt(retryAfter, 10) : 60;
            err.data = data;
            throw err;
        }
        throw e;
    }
};

export const getBatchJobs = async (limit = 20) => {
    const response = await api.get(`/api/batch-jobs?limit=${limit}`);
    return response.data;
};

export const getCanonicalAuthors = async (search = null, skip = 0, limit = 25) => {
    let url = `/api/citations/authors?skip=${skip}&limit=${limit}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    const response = await api.get(url);
    return response.data;
};

export const mergeAuthors = async (keepId, mergeId, createAlias = true) => {
    const response = await api.post('/api/citations/authors/merge', {
        keep_id: keepId,
        merge_id: mergeId,
        create_alias: createAlias
    });
    return response.data;
};

export const getMergePreview = async (keepId, mergeIds) => {
    const ids = mergeIds.join(',');
    const response = await api.get(
        `/api/citations/authors/merge-preview?keep_id=${keepId}&merge_ids=${encodeURIComponent(ids)}`
    );
    return response.data;
};

export const checkBatchJobStatus = async (batchJobId) => {
    const response = await api.post(`/api/batch-jobs/check-status?batch_job_id=${batchJobId}`);
    return response.data;
};

// --- TOPOLOGY API ---

export const getTopologySummary = async (engine = 'ai', dataset = 'completo', k = 10, university = null, ppg = null, thresholdMethod = 'mean') => {
    let url = `/analytics/topology/summary?engine=${engine}&dataset=${dataset}&k=${k}&threshold_method=${thresholdMethod}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

export const getTopologyDocuments = async (engine = 'ai', dataset = 'completo', k = 10, university = null, ppg = null, skip = 0, limit = 100, thresholdMethod = 'mean') => {
    let url = `/analytics/topology/documents?engine=${engine}&dataset=${dataset}&k=${k}&skip=${skip}&limit=${limit}&threshold_method=${thresholdMethod}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

export const getTopologyGroups = async (groupBy = 'ppg', engine = 'ai', dataset = 'completo', k = 10, university = null, ppg = null, thresholdMethod = 'mean') => {
    let url = `/analytics/topology/groups?group_by=${groupBy}&engine=${engine}&dataset=${dataset}&k=${k}&threshold_method=${thresholdMethod}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url);
    return response.data;
};

export const getTopologyRobustness = async (balanceBy = 'ppg', engine = 'ai', dataset = 'completo', k = 10, university = null, ppg = null, thresholdMethod = 'mean', opts = {}) => {
    const { signal } = typeof opts === 'object' && opts !== null ? opts : {};
    let url = `/analytics/topology/robustness?balance_by=${balanceBy}&engine=${engine}&dataset=${dataset}&k=${k}&threshold_method=${thresholdMethod}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url, signal ? { signal } : undefined);
    return response.data;
};

export const getTopologyRobustnessMulticriteria = async (engine = 'ai', dataset = 'completo', k = 10, university = null, ppg = null, thresholdMethod = 'mean', opts = {}) => {
    const { signal } = typeof opts === 'object' && opts !== null ? opts : {};
    let url = `/analytics/topology/robustness/multicriteria?engine=${engine}&dataset=${dataset}&k=${k}&threshold_method=${thresholdMethod}`;
    if (university) url += `&university=${encodeURIComponent(university)}`;
    if (ppg) url += `&ppg=${encodeURIComponent(ppg)}`;
    const response = await api.get(url, signal ? { signal } : undefined);
    return response.data;
};

export const getTopologyFull = async ({
    engine = 'ai',
    dataset = 'completo',
    k = 10,
    university = null,
    ppg = null,
    thresholdMethod = 'mean',
    groupBy = 'ppg',
    includeGroups = true,
    includeRobustness = false,
    skip = 0,
    limit = 10000,
} = {}) => {
    const params = new URLSearchParams({
        engine,
        dataset,
        k: String(k),
        threshold_method: thresholdMethod,
        group_by: groupBy,
        include_groups: String(includeGroups),
        include_robustness: String(includeRobustness),
        skip: String(skip),
        limit: String(limit),
    });
    if (university) params.set('university', university);
    if (ppg) params.set('ppg', ppg);
    const response = await api.get(`/analytics/topology/full?${params.toString()}`);
    return response.data;
};



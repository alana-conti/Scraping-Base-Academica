import axios from 'axios';

const API_URL = 'http://localhost:8000';

export const api = axios.create({
    baseURL: API_URL,
});

export const getPublications = async (page = 1, limit = 100, type = 'all', sortBy = 'id', order = 'asc', filters = null, search = null) => {
    let url = `/publications/?skip=${(page - 1) * limit}&limit=${limit}&type=${type}&sort_by=${sortBy}&order=${order}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (filters) {
        url += `&filters=${encodeURIComponent(JSON.stringify(filters))}`;
    }
    const response = await api.get(url);
    return response.data;
};

export const getUniversities = async () => {
    const response = await api.get('/universities/');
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

export const getPpgStatsByGrade = async () => {
    const response = await api.get('/analytics/stats-by-grade');
    return response.data;
};

export const getPpgStatsByRegion = async () => {
    const response = await api.get('/analytics/stats-by-region');
    return response.data;
};

export const getCustomTopicAnalytics = async (publicationIds) => {
    const response = await api.post('/analytics/custom-topic', {
        publication_ids: publicationIds
    });
    return response.data;
};

export const getLocalPdfUrl = (pubId, part = 1) => {
    return `${API_URL}/publications/${pubId}/pdf?part=${part}`;
};

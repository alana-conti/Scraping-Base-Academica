import axios from 'axios';

const API_URL = 'http://localhost:8000';

export const api = axios.create({
    baseURL: API_URL,
});

export const getPublications = async (skip = 0, limit = 50, type = 'all', filters = null) => {
    let url = `/publications/?skip=${skip}&limit=${limit}&type=${type}`;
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

export const startFurbScrape = async () => {
    const response = await api.post('/scrape');
    return response.data;
};

export const downloadCSV = () => {
    window.open(`${API_URL}/export/csv`, '_blank');
};

export const downloadExcel = () => {
    window.location.href = `${API_URL}/export/excel`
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

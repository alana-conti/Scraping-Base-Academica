import axios from 'axios';

const API_URL = 'http://localhost:8000';

export const api = axios.create({
    baseURL: API_URL,
});

export const getPublications = async (skip = 0, limit = 50, type = 'all') => {
    const response = await api.get(`/publications/?skip=${skip}&limit=${limit}&type=${type}`);
    return response.data;
};

export const startFurbScrape = async () => {
    const response = await api.post('/scrape/furb');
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

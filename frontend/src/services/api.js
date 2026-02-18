import axios from 'axios';

const API_URL = 'http://localhost:8000';

export const api = axios.create({
    baseURL: API_URL,
});

export const getPublications = async (skip = 0, limit = 100) => {
    const response = await api.get(`/publications/?skip=${skip}&limit=${limit}`);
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
    window.open(`${API_URL}/export/excel`, '_blank');
};

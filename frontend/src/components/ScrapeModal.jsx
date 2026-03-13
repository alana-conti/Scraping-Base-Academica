import React, { useState, useEffect } from 'react';
import Button from './Button';
import Checkbox from './Checkbox';
import Spinner from './Spinner';
import { getAvailableScrapers } from '../services/api';

const ScrapeModal = ({ isOpen, onClose, onStart }) => {
    const [scrapers, setScrapers] = useState([]);
    const [selected, setSelected] = useState({});
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);

    useEffect(() => {
        if (isOpen) {
            fetchScrapers();
        }
    }, [isOpen]);

    const fetchScrapers = async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await getAvailableScrapers();
            setScrapers(data);
            
            // Inicialmente seleciona todos
            const initialSelected = {};
            data.forEach(s => {
                initialSelected[s.id] = true;
            });
            setSelected(initialSelected);
        } catch (err) {
            console.error("Erro ao carregar scrapers:", err);
            setError("Falha ao carregar scrapers disponíveis.");
        } finally {
            setLoading(false);
        }
    };

    const handleToggleAll = (checked) => {
        const newSelected = {};
        scrapers.forEach(s => {
            newSelected[s.id] = checked;
        });
        setSelected(newSelected);
    };

    const handleToggleOne = (id, checked) => {
        setSelected(prev => ({ ...prev, [id]: checked }));
    };

    const allSelected = scrapers.length > 0 && Object.values(selected).every(v => v);
    const someSelected = Object.values(selected).some(v => v);

    const handleStart = () => {
        const universitiesToScrape = Object.keys(selected).filter(id => selected[id]);
        if (universitiesToScrape.length === 0) {
            alert("Por favor, selecione pelo menos uma universidade para raspar.");
            return;
        }
        onStart(universitiesToScrape);
    };

    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 overflow-y-auto w-full h-full">
            <div className="relative mx-auto p-5 border w-96 shadow-lg rounded-md bg-white">
                <div className="mt-3">
                    <h3 className="text-lg leading-6 font-medium text-gray-900 flex justify-between items-center">
                        Selecionar Scrapers
                        <button onClick={onClose} className="text-gray-400 hover:text-gray-500 focus:outline-none">
                            <span className="sr-only">Fechar</span>
                            <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                            </svg>
                        </button>
                    </h3>
                    <div className="mt-4">
                        <p className="text-sm text-gray-500 mb-4">
                            Selecione as universidades que deseja realizar a raspagem de dados:
                        </p>

                        {loading ? (
                            <div className="flex justify-center py-4">
                                <Spinner />
                            </div>
                        ) : error ? (
                            <div className="text-sm text-red-500 py-2">{error}</div>
                        ) : (
                            <div className="space-y-3 max-h-60 overflow-y-auto p-2 border border-gray-100 rounded">
                                <Checkbox
                                    id="select-all"
                                    label="Selecionar Todos"
                                    checked={allSelected}
                                    onChange={(e) => handleToggleAll(e.target.checked)}
                                    className="font-bold border-b pb-2 mb-2"
                                />
                                {scrapers.map((scraper) => (
                                    <Checkbox
                                        key={scraper.id}
                                        id={`scraper-${scraper.id}`}
                                        label={scraper.name}
                                        checked={!!selected[scraper.id]}
                                        onChange={(e) => handleToggleOne(scraper.id, e.target.checked)}
                                    />
                                ))}
                            </div>
                        )}
                    </div>
                </div>
                
                <div className="mt-6 flex justify-end gap-3">
                    <Button variant="secondary" onClick={onClose} className="w-full sm:w-auto">
                        Cancelar
                    </Button>
                    <Button 
                        onClick={handleStart} 
                        className="w-full sm:w-auto"
                        disabled={!someSelected || loading}
                    >
                        Iniciar
                    </Button>
                </div>
            </div>
        </div>
    );
};

export default ScrapeModal;

import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import NavBar from '../components/NavBar';
import DadosPPG from '../components/DadosPPG';
import PalavrasChave from '../components/PalavrasChave';
import Amostra from '../components/Amostra';
import Tematica from '../components/Tematica';
import TopicoEspecifico from '../components/TopicoEspecifico';
import CitationsAnalysis from '../components/CitationsAnalysis';
import DashboardHeader from '../components/DashboardHeader';
import GlobalFilters from '../components/GlobalFilters';
import { getAnalysisTrackingStats, getUniversities, getPpgTypesStats } from '../services/api';
import { Tag, Database, ClipboardList, LayoutDashboard, Target, Share2, Sparkles, BookOpen } from 'lucide-react';

const Analises = () => {
    const location = useLocation();
    
    // Check if we came from "Biblioteca Pessoal" with an analysis to load
    const initialAspect = location.state?.loadAnalysis ? 'topico_especifico' : 'amostra';
    const [selectedAspect, setSelectedAspect] = useState(initialAspect);
    const [filters, setFilters] = useState({ university: '', ppg: '' });
    const [stats, setStats] = useState(null);
    const [universities, setUniversities] = useState([]);
    const [allPpgs, setAllPpgs] = useState([]);
    const [loading, setLoading] = useState(true);
    const [refreshKey, setRefreshKey] = useState(0);
    const [engine, setEngine] = useState('ai'); // 'ai' ou 'tfidf'

    const fetchInitialData = async () => {
        setLoading(true);
        try {
            const [trackingStats, uniList, ppgStats] = await Promise.all([
                getAnalysisTrackingStats().catch(e => { console.error(e); return null; }),
                getUniversities().catch(e => { console.error(e); return []; }),
                getPpgTypesStats().catch(e => { console.error(e); return []; })
            ]);

            setStats(trackingStats);
            setUniversities(Array.isArray(uniList) ? uniList : []);

            // Armazenar objetos completos de PPGs para filtragem cruzada
            if (Array.isArray(ppgStats)) {
                setAllPpgs(ppgStats);
            } else {
                setAllPpgs([]);
            }
        } catch (error) {
            console.error("Erro crítico ao carregar dados iniciais de análise:", error);
            setUniversities([]);
            setAllPpgs([]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchInitialData();
    }, []);

    const handleRefresh = () => {
        setRefreshKey(prev => prev + 1);
        fetchInitialData();
    };



    const handleFilterChange = (key, value) => {
        setFilters(prev => {
            const newFilters = { ...prev, [key]: value };
            
            // Lógica de Sincronização Cruzada
            if (key === 'ppg' && value !== '') {
                // Se selecionou um PPG, encontra a universidade dele
                const ppgObj = allPpgs.find(p => p.ppg === value);
                if (ppgObj) {
                    newFilters.university = ppgObj.universidade;
                }
            } else if (key === 'university' && value !== '') {
                // Se mudou a universidade, e o PPG atual não pertence a ela, limpa o PPG
                if (prev.ppg) {
                    const currentPpgObj = allPpgs.find(p => p.ppg === prev.ppg);
                    if (currentPpgObj && currentPpgObj.universidade !== value) {
                        newFilters.ppg = '';
                    }
                }
            }
            
            return newFilters;
        });
    };

    const clearFilters = () => {
        setFilters({ university: '', ppg: '' });
    };

    const renderContent = () => {
        switch (selectedAspect) {
            case 'amostra':
                return <Amostra onSelectAspect={setSelectedAspect} filters={filters} refreshKey={refreshKey} />;
            case 'dados_ppgs':
                return <DadosPPG filters={filters} refreshKey={refreshKey} />;
            case 'palavras_chave':
                return <PalavrasChave filters={filters} refreshKey={refreshKey} engine={engine} />;
            case 'tematica':
                return <Tematica filters={filters} refreshKey={refreshKey} engine={engine} />;
            case 'referencias':
                return <CitationsAnalysis filters={filters} refreshKey={refreshKey} />;
            case 'topico_especifico':
                return <TopicoEspecifico filters={filters} refreshKey={refreshKey} initialBasketIds={location.state?.loadAnalysis || null} />;

            default:
                return (
                    <div className="p-12 text-center text-gray-500 bg-white rounded-xl shadow-sm border border-gray-100">
                        <LayoutDashboard size={48} className="mx-auto mb-4 text-gray-300" />
                        <p className="text-lg font-medium">Selecione um aspecto lateral para visualizar a análise detalhada.</p>
                    </div>
                );
        }
    };

    return (
        <div className="min-h-screen bg-gray-50 flex flex-col font-sans">
            <NavBar />

            <div className="flex-1 max-w-7xl mx-auto w-full pt-8 px-4 sm:px-6 lg:px-8">
                {/* Dashboard Header - Always Visible */}
                <DashboardHeader stats={stats} loading={loading} />

                {/* Global Filters */}
                <GlobalFilters 
                    filters={filters} 
                    onFilterChange={handleFilterChange}
                    universities={universities}
                    ppgs={
                        filters.university 
                            ? allPpgs.filter(p => p.universidade === filters.university).map(p => p.ppg)
                            : [...new Set(allPpgs.map(p => p.ppg))].sort()
                    }
                    onClear={clearFilters}
                    onRefresh={handleRefresh}
                    refreshing={loading}
                />


                <div className="flex gap-8">
                    {/* Sidebar */}
                    <aside className="w-64 flex-shrink-0">
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 sticky top-8">
                            <h2 className="text-xs font-black text-gray-400 uppercase tracking-widest mb-6 border-b border-gray-50 pb-3 flex items-center gap-2">
                                <LayoutDashboard size={14} />
                                Grupos de Análise
                            </h2>
                            <nav className="space-y-2">
                                <button
                                    onClick={() => setSelectedAspect('amostra')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'amostra'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <ClipboardList size={18} />
                                    <span>Amostra</span>
                                </button>
                                <button
                                    onClick={() => setSelectedAspect('dados_ppgs')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'dados_ppgs'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Database size={18} />
                                    <span>Dados por PPG</span>
                                </button>
                                <button
                                    onClick={() => setSelectedAspect('palavras_chave')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'palavras_chave'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Tag size={18} />
                                    <span>Palavras-chave</span>
                                </button>
                                <button
                                    onClick={() => setSelectedAspect('tematica')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'tematica'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Share2 size={18} />
                                    <span>Temática</span>
                                </button>
                                <button
                                    onClick={() => setSelectedAspect('referencias')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'referencias'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <BookOpen size={18} />
                                    <span>Referências</span>
                                </button>
                                <button
                                    onClick={() => setSelectedAspect('topico_especifico')}
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'topico_especifico'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Target size={18} />
                                    <span>Tópico Específico</span>
                                </button>
                            </nav>
                        </div>
                    </aside>

                    {/* Main Content Area */}
                    <main className="flex-1 min-w-0">
                        {/* Engine Selector - Only for Tematica */}
                        {selectedAspect === 'tematica' && (
                            <div className="mb-6 flex flex-col sm:flex-row items-center justify-between bg-white p-4 rounded-xl shadow-sm border border-gray-100 animate-in fade-in slide-in-from-top-2 duration-500">
                                <div className="flex items-center gap-3 mb-4 sm:mb-0">
                                    <div className="p-2 bg-indigo-50 rounded-lg">
                                        <Sparkles size={20} className="text-indigo-600" />
                                    </div>
                                    <div>
                                        <h3 className="text-sm font-bold text-gray-900">Motor de Análise Base</h3>
                                        <p className="text-[10px] text-gray-500">Alterne entre a semântica de IA ou estatística de termos.</p>
                                    </div>
                                </div>
                                <div className="flex bg-gray-100 p-1 rounded-xl gap-1 w-full sm:w-fit">
                                    <button
                                        onClick={() => setEngine('ai')}
                                        className={`flex-1 sm:flex-none flex items-center justify-center gap-2 px-6 py-2 rounded-lg text-xs font-black uppercase tracking-widest transition-all border ${engine === 'ai' ? 'bg-indigo-600 text-white border-transparent shadow-md' : 'bg-white text-gray-400 border-gray-200 hover:bg-gray-50'}`}
                                    >
                                        <Sparkles size={14} />
                                        <span>OpenAI IA</span>
                                    </button>
                                    <button
                                        onClick={() => setEngine('tfidf')}
                                        className={`flex-1 sm:flex-none flex items-center justify-center gap-2 px-6 py-2 rounded-lg text-xs font-black uppercase tracking-widest transition-all border ${engine === 'tfidf' ? 'bg-indigo-600 text-white border-transparent shadow-md' : 'bg-white text-gray-400 border-gray-200 hover:bg-gray-50'}`}
                                    >
                                        <Database size={14} />
                                        <span>TF-IDF</span>
                                    </button>
                                </div>
                            </div>
                        )}
                        {renderContent()}
                    </main>
                </div>
            </div>
        </div>
    );
};

export default Analises;

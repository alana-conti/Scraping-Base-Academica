import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import NavBar from '../components/NavBar';
import DadosPPG from '../components/DadosPPG';
import PalavrasChave from '../components/PalavrasChave';
import Amostra from '../components/Amostra';
import Tematica from '../components/Tematica';
import TopicoEspecifico from '../components/TopicoEspecifico';
import CitationsAnalysis from '../components/CitationsAnalysis';
import Topologia from '../components/Topologia';
import DashboardHeader from '../components/DashboardHeader';
import GlobalFilters from '../components/GlobalFilters';
import { getAnalysisTrackingStats, getUniversities, getPpgTypesStats, logEvent } from '../services/api';
import { Tag, Database, ClipboardList, LayoutDashboard, Target, Share2, Sparkles, BookOpen, Layers, Compass } from 'lucide-react';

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
    const [dataset, setDataset] = useState('completo'); // 'completo' ou 'reduzido'

    // Qual grupo de análise é aberto (com ou sem login) — aba interna, o Umami só vê /analises
    useEffect(() => {
        logEvent('analise', { aspecto: selectedAspect });
    }, [selectedAspect]);

    const chooseEngine = (motor) => {
        setEngine(motor);
        logEvent('analise_config', { aspecto: selectedAspect, motor });
    };
    const chooseDataset = (value) => {
        setDataset(value);
        logEvent('analise_config', { aspecto: selectedAspect, dataset: value });
    };

    // Sincroniza dataset quando altera o motor de análise
    useEffect(() => {
        if (engine === 'ai' && dataset === 'pares') {
            setDataset('completo');
        }
    }, [engine, dataset]);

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
                return <Tematica filters={filters} refreshKey={refreshKey} engine={engine} dataset={dataset} />;
            case 'topologia':
                return <Topologia filters={filters} refreshKey={refreshKey} engine={engine} dataset={dataset} />;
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
                            <nav data-testid="analises-aspects" className="space-y-2">
                                <button
                                    data-testid="aspect-amostra"
                                    onClick={() => setSelectedAspect('amostra')}
                                    title="Amostra: Visão quantitativa da distribuição de teses e dissertações coletadas por universidade e programa."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'amostra'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <ClipboardList size={18} />
                                    <span>Amostra</span>
                                </button>
                                <button
                                    data-testid="aspect-dados_ppgs"
                                    onClick={() => setSelectedAspect('dados_ppgs')}
                                    title="Dados por PPG: Detalhamento institucional com produções acadêmicas, docentes e métricas por programa."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'dados_ppgs'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Database size={18} />
                                    <span>Dados por PPG</span>
                                </button>
                                <button
                                    data-testid="aspect-palavras_chave"
                                    onClick={() => setSelectedAspect('palavras_chave')}
                                    title="Palavras-chave: Frequência, nuvem de palavras e termos emergentes extraídos dos resumos."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'palavras_chave'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Tag size={18} />
                                    <span>Palavras-chave</span>
                                </button>
                                <button
                                    data-testid="aspect-tematica"
                                    onClick={() => setSelectedAspect('tematica')}
                                    title="Temática: Agrupamento semântico (K-Means), clusters e projeção 3D do espaço conceitual."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'tematica'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Share2 size={18} />
                                    <span>Temática</span>
                                </button>
                                <button
                                    data-testid="aspect-topologia"
                                    onClick={() => setSelectedAspect('topologia')}
                                    title="Topologia: Estudo das posições relativas, centralidade, densidade e integração dos trabalhos no espaço vetorial."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'topologia'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <Compass size={18} />
                                    <span>Topologia</span>
                                </button>
                                <button
                                    data-testid="aspect-referencias"
                                    onClick={() => setSelectedAspect('referencias')}
                                    title="Referências: Análise bibliométrica das citações e referências extraídas dos PDFs."
                                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-bold rounded-xl transition-all ${selectedAspect === 'referencias'
                                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                                        : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                                        }`}
                                >
                                    <BookOpen size={18} />
                                    <span>Referências</span>
                                </button>
                                <button
                                    data-testid="aspect-topico_especifico"
                                    onClick={() => setSelectedAspect('topico_especifico')}
                                    title="Tópico Específico: Filtro avançado e cesta de trabalhos para investigação aprofundada."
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
                        {/* Control Selectors - For Tematica & Topologia */}
                        {(selectedAspect === 'tematica' || selectedAspect === 'topologia') && (
                            <div className="mb-6 grid grid-cols-1 md:grid-cols-2 gap-4 animate-in fade-in slide-in-from-top-2 duration-500">
                                {/* Motor de Análise Base */}
                                <div className="flex flex-col bg-white p-5 rounded-2xl shadow-sm border border-gray-100 justify-between h-full hover:border-gray-200 hover:shadow-md transition-all duration-300 group">
                                    <div className="flex items-center gap-4 mb-5">
                                        <div className="p-3 bg-indigo-50 rounded-xl text-indigo-600 group-hover:scale-105 transition-transform duration-300">
                                            <Sparkles size={20} />
                                        </div>
                                        <div>
                                            <h3 className="text-sm font-bold text-gray-900 leading-tight">Motor de Análise Base</h3>
                                            <p className="text-[10px] text-gray-400 mt-1">Alterne entre a semântica de IA (embeddings) via OpenAI<br />ou estatística (TF-IDF).</p>
                                        </div>
                                    </div>
                                    <div className="flex bg-gray-50 p-1 rounded-xl gap-1 w-full mt-auto border border-gray-100">
                                        <button
                                            data-testid="engine-ai"
                                            onClick={() => chooseEngine('ai')}
                                            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${engine === 'ai' ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100' : 'text-gray-400 hover:text-gray-900 hover:bg-gray-100/50'}`}
                                        >
                                            <Sparkles size={12} />
                                            <span>OpenAI IA</span>
                                        </button>
                                        <button
                                            data-testid="engine-tfidf"
                                            onClick={() => chooseEngine('tfidf')}
                                            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${engine === 'tfidf' ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100' : 'text-gray-400 hover:text-gray-900 hover:bg-gray-100/50'}`}
                                        >
                                            <Database size={12} />
                                            <span>TF-IDF</span>
                                        </button>
                                    </div>
                                </div>

                                {/* Volume do Corpus */}
                                <div className="flex flex-col bg-white p-5 rounded-2xl shadow-sm border border-gray-100 justify-between h-full hover:border-gray-200 hover:shadow-md transition-all duration-300 group">
                                    <div className="flex items-center gap-4 mb-5">
                                        <div className="p-3 bg-emerald-50 rounded-xl text-emerald-600 group-hover:scale-105 transition-transform duration-300">
                                            <BookOpen size={20} />
                                        </div>
                                        <div>
                                            <h3 className="text-sm font-bold text-gray-900 leading-tight">Volume do Corpus</h3>
                                            <p className="text-[10px] text-gray-400 mt-1">
                                                {engine === 'tfidf'
                                                    ? "Considere a análise dos textos na íntegra (título + resumo), reduzidos (título + palavras-chave) ou em pares de palavras (bi-gramas para capturar expressões compostas)."
                                                    : "Considere a análise dos textos na íntegra (título + resumo) ou reduzidos (título + palavras-chave)."
                                                }
                                            </p>
                                        </div>
                                    </div>
                                    <div className="flex bg-gray-50 p-1 rounded-xl gap-1 w-full mt-auto border border-gray-100">
                                        <button
                                            data-testid="dataset-completo"
                                            onClick={() => chooseDataset('completo')}
                                            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'completo' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-100' : 'text-gray-400 hover:text-gray-900 hover:bg-gray-100/50'}`}
                                        >
                                            <BookOpen size={12} />
                                            <span>Completo</span>
                                        </button>
                                        <button
                                            data-testid="dataset-reduzido"
                                            onClick={() => chooseDataset('reduzido')}
                                            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'reduzido' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-100' : 'text-gray-400 hover:text-gray-900 hover:bg-gray-100/50'}`}
                                        >
                                            <Tag size={12} />
                                            <span>Reduzido</span>
                                        </button>
                                        {engine === 'tfidf' && (
                                            <button
                                                data-testid="dataset-pares"
                                                onClick={() => chooseDataset('pares')}
                                                className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'pares' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-100' : 'text-gray-400 hover:text-gray-900 hover:bg-gray-100/50'}`}
                                            >
                                                <Layers size={12} />
                                                <span>Pares</span>
                                            </button>
                                        )}
                                    </div>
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

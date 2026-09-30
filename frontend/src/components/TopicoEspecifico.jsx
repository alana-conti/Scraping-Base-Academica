import React, { useState, useEffect, useRef } from 'react';
import { 
    Search, CheckSquare, Square, ListPlus, Trash2, BarChart2, Loader2, X, CheckCheck, Download, 
    Image as ImageIcon, ChevronDown, ChevronUp, ExternalLink, ArrowUpRight, Info, Plus, FolderDown, Target, FileText, BookmarkPlus, Sparkles, Database
} from 'lucide-react';
import { api, getCustomTopicAnalytics, downloadCSV, downloadExcel, saveAnalysis, getSemanticSearch } from '../services/api';
import { AuthContext } from '../contexts/AuthContext';
import { useContext } from 'react';
import html2canvas from 'html2canvas';
import JSZip from 'jszip';
import { 
    BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend,
    PieChart, Pie, Cell, LineChart, Line, AreaChart, Area, LabelList
} from 'recharts';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
const Plot = createPlotlyComponent(Plotly);
import Button from './Button';
import CompletenessIndicator from './CompletenessIndicator';
import PdfCell from './PdfCell';

const TopicoEspecifico = ({ initialBasketIds, readOnly = false }) => {
    const { user } = useContext(AuthContext);
    const [savingAnalysis, setSavingAnalysis] = useState(false);
    // Busca State
    const [publications, setPublications] = useState([]);
    const [totalCount, setTotalCount] = useState(0);
    const [currentPage, setCurrentPage] = useState(1);
    const [loading, setLoading] = useState(false);
    const [expandedRow, setExpandedRow] = useState(null);
    const [searchTerm, setSearchTerm] = useState('');
    const [searchMode, setSearchMode] = useState('simple');
    const PAGE_SIZE = 50;

    const [filters, setFilters] = useState({
        universidade: '',
        ppg: '',
        titulo: '',
        autor: '',
        orientador: '',
        ano: '',
        tipo_documento: ''
    });

    // Carrinho State
    const [basket, setBasket] = useState([]); // armazena objetos inteiros para visualização
    
    // Análises State
    const [analytics, setAnalytics] = useState(null);
    const [loadingAnalytics, setLoadingAnalytics] = useState(false);
    
    // Estados para gráficos
    const [selectedKeywords, setSelectedKeywords] = useState([]);
    const [evolutionView, setEvolutionView] = useState('local'); // 'local' ou 'compare'
    const [kwSearch, setKwSearch] = useState('');
    const [showKwLabels, setShowKwLabels] = useState(false);

    // Cores para os gráficos
    const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#f97316'];
    const [loadingAll, setLoadingAll] = useState(false);

    // Refs para exportação de imagem
    const tableRef = useRef(null);
    const analyticsRef = useRef(null);
    const chartVolumeRef = useRef(null);
    const chartIesRef = useRef(null);
    const chartKeywordsRef = useRef(null);
    const chartPpgRef = useRef(null);
    const chartEvolutionRef = useRef(null);
    const chartEvolutionCompareRef = useRef(null);
    const chartThematicRef = useRef(null);

    const [exportingAll, setExportingAll] = useState(false);

    const handleExportImage = async (ref, filename) => {
        if (!ref.current) return;
        try {
            const canvas = await html2canvas(ref.current, { scale: 2, backgroundColor: '#ffffff' });
            const dataURL = canvas.toDataURL('image/png');
            const link = document.createElement('a');
            link.href = dataURL;
            link.download = filename;
            link.click();
        } catch (error) {
            console.error("Erro ao exportar imagem:", error);
        }
    };

    const handleExportIndividualCharts = async () => {
        setExportingAll(true);
        const zip = new JSZip();
        
        const charts = [
            { ref: chartVolumeRef, name: '01_volume_anual.png' },
            { ref: chartIesRef, name: '02_distribuicao_ies.png' },
            { ref: chartKeywordsRef, name: '03_palavras_chave_frequentes.png' },
            { ref: chartPpgRef, name: '04_ranking_ppgs.png' },
            { ref: chartEvolutionRef, name: '05_evolucao_temporal_recorte.png' },
            { ref: chartEvolutionCompareRef, name: '06_evolucao_temporal_global.png' },
            { ref: chartThematicRef, name: '07_mapeamento_tematico_rede.png' }
        ];

        try {
            // Aguarda renderização completa dos gráficos antes de capturar
            await new Promise(resolve => setTimeout(resolve, 500));

            for (const chart of charts) {
                if (chart.ref.current) {
                    const canvas = await html2canvas(chart.ref.current, { 
                        scale: 2, 
                        backgroundColor: '#ffffff',
                        logging: false,
                        useCORS: true
                    });
                    const imgData = canvas.toDataURL('image/png').split(',')[1];
                    zip.file(chart.name, imgData, { base64: true });
                }
            }

            const content = await zip.generateAsync({ type: 'blob' });
            const link = document.createElement('a');
            link.href = URL.createObjectURL(content);
            link.download = `analise_topico_${new Date().getTime()}.zip`;
            link.click();
        } catch (error) {
            console.error("Erro ao exportar gráficos:", error);
            alert("Ocorreu um erro ao gerar o pacote de gráficos. Tente novamente.");
        } finally {
            setExportingAll(false);
        }
    };

    const fetchData = async () => {
        setLoading(true);
        try {
            const skip = (currentPage - 1) * PAGE_SIZE;
            const activeFilters = Object.fromEntries(
                Object.entries(filters).filter(([key, value]) => value !== '' && key !== 'tipo_documento')
            );
            
            if (searchMode === 'semantic' && searchTerm.trim().length > 2) {
                // Busca Semântica com Paginação
                const response = await getSemanticSearch(
                    searchTerm,
                    filters.universidade || null,
                    filters.ppg || null,
                    PAGE_SIZE,
                    filters.tipo_documento || 'all',
                    skip
                );
                setPublications(response.data);
                setTotalCount(response.total);
            } else {
                // Busca Tradicional
                const response = await api.get('/publications/', {
                    params: {
                        skip,
                        limit: PAGE_SIZE,
                        type: filters.tipo_documento || 'all',
                        filters: Object.keys(activeFilters).length > 0 ? JSON.stringify(activeFilters) : null,
                        search: searchTerm || null
                    }
                });

                setPublications(response.data.data);
                setTotalCount(response.data.total);
            }
        } catch (error) {
            console.error("Falha ao buscar publicações", error);
        } finally {
            setLoading(false);
        }
    };

    // Load initial basket if provided
    useEffect(() => {
        if (initialBasketIds && initialBasketIds.length > 0) {
            setLoadingAll(true);
            api.get('/publications/', { params: { ids: JSON.stringify(initialBasketIds), limit: initialBasketIds.length } })
                .then(res => {
                    if (res.data && res.data.data) {
                        setBasket(res.data.data);
                    }
                })
                .catch(console.error)
                .finally(() => setLoadingAll(false));
        }
    }, [initialBasketIds]);
    
    // Auto-generate analytics once basket is loaded from state
    const initialGeneratedRef = useRef(false);
    useEffect(() => {
        if (initialBasketIds && basket.length > 0 && !initialGeneratedRef.current) {
            initialGeneratedRef.current = true;
            generateAnalytics();
        }
    }, [basket, initialBasketIds]);

    const handleKeyDown = (e) => {
        if (e.key === 'Enter') {
            setCurrentPage(1);
            fetchData();
        }
    };

    useEffect(() => {
        const timer = setTimeout(() => {
            fetchData();
        }, 300); // Debounce
        return () => clearTimeout(timer);
    }, [currentPage, filters]);

    const handleFilterChange = (key, value) => {
        setFilters(prev => ({ ...prev, [key]: value }));
        setCurrentPage(1);
    };

    const handleSearchChange = (e) => {
        setSearchTerm(e.target.value);
        setCurrentPage(1);
    };

    const toggleItem = (pub) => {
        if (basket.find(p => p.id === pub.id)) {
            setBasket(prev => prev.filter(p => p.id !== pub.id));
        } else {
            setBasket(prev => [...prev, pub]);
        }
        // Limpar analytics anteriores ao mexer no carrinho
        setAnalytics(null);
    };

    const toggleAllPage = () => {
        if (publications.length === 0) return;
        const allSelected = publications.every(pub => basket.some(p => p.id === pub.id));
        if (allSelected) {
            const currentIds = publications.map(p => p.id);
            setBasket(prev => prev.filter(p => !currentIds.includes(p.id)));
        } else {
            const toAdd = publications.filter(pub => !basket.some(p => p.id === pub.id));
            setBasket(prev => [...prev, ...toAdd]);
        }
        setAnalytics(null);
    };

    const toggleAllDatabase = async () => {
        // Se a cesta atual for maior ou igual ao totalCount esperado para a busca, assumimos que já selecionou todos e vamos deselecionar.
        if (basket.length > 0 && basket.length >= totalCount && totalCount > 0) {
            setBasket([]);
            setAnalytics(null);
            return;
        }

        setLoadingAll(true);
        try {
            const activeFilters = Object.fromEntries(
                Object.entries(filters).filter(([key, value]) => value !== '' && key !== 'tipo_documento')
            );
            
            const response = await api.get('/publications/', {
                params: {
                    skip: 0,
                    limit: 10000, // Limite alto para cobrir as 5k+ teses
                    type: filters.tipo_documento || 'all',
                    filters: Object.keys(activeFilters).length > 0 ? JSON.stringify(activeFilters) : null,
                    search: searchTerm || null
                }
            });

            // Une a cesta já existente com os resultados totais sem duplicar
            const newResults = response.data.data;
            const newMap = new Map();
            basket.forEach(p => newMap.set(p.id, p));
            newResults.forEach(p => newMap.set(p.id, p));
            
            setBasket(Array.from(newMap.values()));
            setAnalytics(null);
        } catch (error) {
            console.error("Falha ao selecionar todos os registros da busca", error);
        } finally {
            setLoadingAll(false);
        }
    };

    const removeFromBasket = (id) => {
        setBasket(prev => prev.filter(p => p.id !== id));
        setAnalytics(null);
    };

    const generateAnalytics = async () => {
        if (basket.length === 0) return;
        setLoadingAnalytics(true);
        try {
            const ids = basket.map(p => p.id);
            const data = await getCustomTopicAnalytics(ids);
            setAnalytics(data);
            
            // Define a primeira palavra-chave como ativa para o gráfico de evolução
            if (data.keywords && data.keywords.length > 0) {
                setSelectedKeywords([data.keywords[0].palavra]);
            }
        } catch (error) {
            console.error("Erro ao gerar análise customizada", error);
            alert("Não foi possível gerar a análise. Verifique sua conexão ou se a seleção é muito grande.");
        } finally {
            setLoadingAnalytics(false);
        }
    };

    const handleSaveAnalysis = async () => {
        if (!user) {
            alert("Faça login para salvar análises.");
            return;
        }
        const title = prompt("Digite um nome para salvar esta análise na sua Biblioteca Pessoal:");
        if (!title || title.trim() === "") return;
        
        setSavingAnalysis(true);
        try {
            await saveAnalysis(title, basket.map(p => p.id));
            alert("Análise salva com sucesso!");
        } catch (error) {
            console.error("Erro ao salvar análise", error);
            alert("Erro ao salvar análise.");
        } finally {
            setSavingAnalysis(false);
        }
    };

    const handleToggleKeyword = (kw) => {
        setSelectedKeywords(prev => {
            if (prev.includes(kw)) {
                if (prev.length === 1) return prev; // Não permite limpar tudo para não quebrar o gráfico
                return prev.filter(k => k !== kw);
            }
            return [...prev, kw];
        });
    };

    const handleAddKeywordFromSearch = (e) => {
        const val = e.target.value;
        setKwSearch(val);
        
        // Se a palavra digitada existe na lista de keywords da amostra
        const found = analytics?.keywords?.find(k => k.palavra === val);
        if (found) {
            if (!selectedKeywords.includes(val)) {
                setSelectedKeywords(prev => [...prev, val]);
            }
            setKwSearch(''); // Limpa a busca
        }
    };

    const totalPages = Math.ceil(totalCount / PAGE_SIZE);

    // Identificar anos pares para o eixo X do gráfico de evolução
    const rawYearsLocal = analytics?.evolution_local?.map(d => Number(d.year)).filter(y => !isNaN(y)) || [];
    const rawYearsGlobal = analytics?.evolution_global?.map(d => Number(d.year)).filter(y => !isNaN(y)) || [];
    const allYears = [...rawYearsLocal, ...rawYearsGlobal];
    const minYear = allYears.length > 0 ? Math.min(...allYears) : 0;
    const maxYear = allYears.length > 0 ? Math.max(...allYears) : 0;
    const evenYearTicks = [];
    if (minYear > 0) {
        const start = Math.ceil(minYear / 5) * 5;
        for (let y = start; y <= maxYear; y += 5) {
            evenYearTicks.push(y);
        }
        if (evenYearTicks.length === 0) {
            for (let y = minYear; y <= maxYear; y++) {
                evenYearTicks.push(y);
            }
        }
    }

    return (
        <div className="space-y-8 animate-in fade-in duration-500">
            {!readOnly ? (
                <>
                    {/* Header de Contexto */}
            <div className="bg-gradient-to-r from-indigo-50 to-blue-50 border border-indigo-100 rounded-2xl p-6 shadow-sm">
                <h2 className="text-xl font-bold text-indigo-900 mb-2">Análise de Tópico Específico</h2>
                <p className="text-gray-600">
                    Utilize a busca abaixo para procurar publicações no banco e montar uma base de análise personalizada. Após reunir as teses e dissertações desejadas, clique em "Gerar Análise do Tópico" para acessar as visualizações e métricas específicas do seu recorte.
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                
                {/* Lado Esquerdo: Busca e Resultados */}
                <div className="lg:col-span-2 space-y-4">
                    <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                        {/* Seletor de Modo de Busca */}
                        <div className="px-4 pt-4 flex items-center gap-2 border-b border-gray-50 pb-2 bg-gray-50/30">
                            <button
                                onClick={() => setSearchMode('simple')}
                                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${
                                    searchMode === 'simple' 
                                    ? 'bg-white text-indigo-700 shadow-sm border border-gray-200' 
                                    : 'text-gray-400 hover:bg-gray-50'
                                }`}
                            >
                                <Database size={14} />
                                Busca Simples
                            </button>
                            <button
                                onClick={() => setSearchMode('semantic')}
                                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${
                                    searchMode === 'semantic' 
                                    ? 'bg-white text-indigo-700 shadow-sm border border-gray-200' 
                                    : 'text-gray-400 hover:bg-gray-50'
                                }`}
                            >
                                <Sparkles size={14} className={searchMode === 'semantic' ? 'text-indigo-500' : ''} />
                                Busca Semântica (IA)
                            </button>
                        </div>

                        <div className="p-4 border-b border-gray-200 bg-gray-50 flex flex-col sm:flex-row gap-4 items-center">
                            <div className="relative flex-1 w-full group">
                                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                                    {searchMode === 'semantic' 
                                        ? <Sparkles size={18} className="text-indigo-400" />
                                        : <Search size={18} className="text-gray-400 group-focus-within:text-indigo-500 transition-colors" />
                                    }
                                </div>
                                <input
                                    type="text"
                                    placeholder={searchMode === 'semantic' 
                                        ? "Busque por conceitos (Ex: 'educação especial no ensino superior')" 
                                        : "Busca livre (título, autor, resumo)..."}
                                    className="w-full pl-10 pr-4 py-2.5 border border-gray-300 rounded-lg text-sm transition-all focus:outline-none focus:ring-2 focus:ring-indigo-50 focus:border-indigo-500"
                                    value={searchTerm}
                                    onChange={handleSearchChange}
                                    onKeyDown={handleKeyDown}
                                />
                            </div>
                            <div className="w-full sm:w-48">
                                <select className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm text-gray-700 bg-white focus:ring-2 focus:ring-indigo-500" value={filters.tipo_documento} onChange={(e) => handleFilterChange('tipo_documento', e.target.value)}>
                                    <option value="">Ambos (Tipos)</option>
                                    <option value="Tese">Apenas Teses</option>
                                    <option value="Dissertação">Apenas Dissertações</option>
                                </select>
                            </div>
                        </div>

                        {/* Tabela Simplificada */}
                        <div className="overflow-x-auto">
                            <table className="w-full text-left">
                                <thead className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase">
                                    <tr>
                                        <th className="px-4 py-3 w-20 pt-8" title="Seleção em Massa">
                                            <div className="flex gap-2 justify-center items-center">
                                                <button onClick={toggleAllPage} title="Selecionar todos desta PÁGINA" className="text-gray-400 hover:text-indigo-600 transition-colors">
                                                    {publications.length > 0 && publications.every(pub => basket.some(p => p.id === pub.id)) ? (
                                                        <CheckSquare className="text-indigo-600" size={16} />
                                                    ) : (
                                                        <Square size={16} />
                                                    )}
                                                </button>
                                                <button onClick={toggleAllDatabase} disabled={loadingAll} title="Selecionar TODOS OS RESULTADOS da busca" className="text-gray-400 hover:text-indigo-600 transition-colors disabled:opacity-50">
                                                    {loadingAll ? <Loader2 className="animate-spin text-indigo-500" size={16} /> : <CheckCheck size={18} className={(basket.length > 0 && basket.length >= totalCount && totalCount > 0) ? "text-indigo-600" : ""} />}
                                                </button>
                                            </div>
                                        </th>
                                        <th className="px-4 py-3">
                                            Título
                                            <input type="text" placeholder="Filtrar..." className="block w-full mt-1 border border-gray-300 rounded px-2 py-1 text-[10px] font-normal" value={filters.titulo} onChange={(e) => handleFilterChange('titulo', e.target.value)} />
                                        </th>
                                        <th className="px-4 py-3 w-40">
                                            Universidade
                                            <input type="text" placeholder="Filtrar..." className="block w-full mt-1 border border-gray-300 rounded px-2 py-1 text-[10px] font-normal" value={filters.universidade} onChange={(e) => handleFilterChange('universidade', e.target.value)} />
                                        </th>
                                        <th className="px-4 py-3 w-32">
                                            Ano
                                            <input type="text" placeholder="Ex: 2023" className="block w-full mt-1 border border-gray-300 rounded px-2 py-1 text-[10px] font-normal" value={filters.ano} onChange={(e) => handleFilterChange('ano', e.target.value)} />
                                        </th>
                                        <th className="px-4 py-3 w-16 text-center">PDF</th>
                                        <th className="px-4 py-3 w-10"></th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-100 text-sm">
                                    {loading ? (
                                        <tr><td colSpan="5" className="text-center py-8"><Loader2 className="animate-spin text-indigo-500 mx-auto" /></td></tr>
                                    ) : publications.length === 0 ? (
                                        <tr><td colSpan="5" className="text-center py-8 text-gray-500">Nenhuma publicação encontrada na busca atual.</td></tr>
                                    ) : (
                                        publications.map(pub => {
                                            const isSelected = basket.some(p => p.id === pub.id);
                                            return (
                                                <React.Fragment key={pub.id}>
                                                    <tr className={`hover:bg-indigo-50/50 transition-colors cursor-pointer ${isSelected ? 'bg-indigo-50/30' : ''}`} onClick={() => toggleItem(pub)}>
                                                        <td className="px-4 py-3">
                                                            {isSelected ? <CheckSquare className="text-indigo-600" size={18} /> : <Square className="text-gray-300" size={18} />}
                                                        </td>
                                                        <td className="px-4 py-3 text-gray-900 font-medium text-xs">
                                                            <div className="flex items-start gap-2">
                                                                <CompletenessIndicator pub={pub} />
                                                                <span>{pub.titulo}</span>
                                                            </div>
                                                        </td>
                                                        <td className="px-4 py-3 text-gray-500 whitespace-nowrap">
                                                            {pub.universidade} / {pub.sigla}
                                                        </td>
                                                        <td className="px-4 py-3 text-gray-500">
                                                            {pub.ano || 'S/N'}
                                                        </td>
                                                        <td className="px-4 py-3 text-center transition-all bg-white group-hover:bg-indigo-50/50">
                                                            <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                                        </td>
                                                        <td className="px-4 py-3 text-center">
                                                            <button 
                                                                onClick={(e) => { e.stopPropagation(); setExpandedRow(expandedRow === pub.id ? null : pub.id); }} 
                                                                className="text-gray-400 hover:text-indigo-600 p-1 rounded-full hover:bg-gray-100 transition-colors"
                                                            >
                                                                {expandedRow === pub.id ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
                                                            </button>
                                                        </td>
                                                    </tr>
                                                    {expandedRow === pub.id && (
                                                        <tr className="bg-indigo-50/10 shadow-inner">
                                                            <td colSpan="5" className="px-10 py-5 border-b border-gray-100">
                                                                <div className="flex flex-col gap-4 text-xs text-gray-700">
                                                                    <div className="w-full">
                                                                        <div className="flex items-center justify-between mb-2 border-b border-gray-200 pb-1">
                                                                            <p className="font-semibold text-gray-900">Resumo</p>
                                                                            {pub.tipo_documento && (
                                                                                <span className={`px-2 py-0.5 text-[10px] font-bold rounded uppercase tracking-widest border ${
                                                                                    pub.tipo_documento.toLowerCase() === 'tese' ? 'bg-blue-50 text-blue-600 border-blue-200' : 'bg-emerald-50 text-emerald-600 border-emerald-200'
                                                                                }`}>
                                                                                    {pub.tipo_documento}
                                                                                </span>
                                                                            )}
                                                                        </div>
                                                                        <p className="text-justify leading-relaxed max-h-40 overflow-y-auto pr-2 bg-white p-3 rounded border border-gray-100 shadow-sm mt-2">{pub.resumo || 'Resumo não disponibilizado na fonte.'}</p>
                                                                    </div>
                                                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-1">
                                                                        <div>
                                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Autoria</p>
                                                                            <div className="space-y-1 mt-2">
                                                                                <p><span className="font-medium text-gray-500">Autor(a):</span> {pub.autor || 'N/A'}</p>
                                                                                <p><span className="font-medium text-gray-500">Orientador(a):</span> {pub.orientador || 'N/A'}</p>
                                                                                <p><span className="font-medium text-gray-500">Coorientador(a):</span> {pub.coorientador || 'N/A'}</p>
                                                                            </div>
                                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1 mt-4">Palavras-chave</p>
                                                                            <p className="italic text-indigo-700 mt-2">{pub.palavras_chave || 'N/A'}</p>
                                                                        </div>
                                                                        <div>
                                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Acesso Externo</p>
                                                                            <div className="mt-2 text-left flex items-center gap-2">
                                                                                <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                                                                {pub.fonte_url && <a href={pub.fonte_url} target="_blank" rel="noopener noreferrer" className="w-fit text-[11px] bg-indigo-50 text-indigo-600 hover:bg-indigo-100 border border-indigo-200 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors"><ExternalLink size={12}/> Abrir no Repositório Fonte</a>}
                                                                            </div>
                                                                        </div>
                                                                    </div>
                                                                </div>
                                                            </td>
                                                        </tr>
                                                    )}
                                                </React.Fragment>
                                            );
                                        })
                                    )}
                                </tbody>
                            </table>
                        </div>

                        {/* Paginação */}
                        <div className="p-4 border-t border-gray-200 flex justify-between items-center bg-gray-50 text-sm">
                            <span className="text-gray-500">
                                Mostrando página {currentPage} de {totalPages || 1} <span className="font-normal text-xs ml-1">({totalCount} publicações disponíveis)</span>
                            </span>
                            <div className="flex gap-2">
                                <button disabled={currentPage === 1} onClick={() => setCurrentPage(prev => prev - 1)} className="px-3 py-1 border border-gray-300 rounded hover:bg-white disabled:opacity-50 transition-colors">
                                    Anterior
                                </button>
                                <button disabled={currentPage >= totalPages || loading} onClick={() => setCurrentPage(prev => prev + 1)} className="px-3 py-1 border border-gray-300 rounded hover:bg-white disabled:opacity-50 transition-colors">
                                    Próximo
                                </button>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Lado Direito: Carrinho e Gerador */}
                <div className="space-y-4">
                    <div className="bg-white rounded-xl shadow-sm border border-gray-200 sticky top-6">
                        <div className="p-4 border-b border-gray-200 bg-indigo-50/50 rounded-t-xl">
                            <div className="flex items-center justify-between">
                                <h3 className="text-sm font-bold text-gray-900 flex items-center gap-2">
                                    <ListPlus size={16} className="text-indigo-600"/> 
                                    Trabalhos Selecionados
                                </h3>
                                <div className="flex items-center gap-3">
                                    {basket.length > 0 && (
                                        <button 
                                            onClick={() => { setBasket([]); setAnalytics(null); }}
                                            className="text-xs text-red-500 hover:text-red-700 flex items-center gap-1 transition-colors"
                                            title="Remover todas as publicações"
                                        >
                                            <Trash2 size={14}/> Limpar
                                        </button>
                                    )}
                                    <span className="bg-indigo-600 text-white text-xs font-bold px-2 py-1 rounded-full">
                                        {basket.length} itens
                                    </span>
                                </div>
                            </div>
                        </div>

                        <div className="p-4 max-h-[300px] overflow-y-auto">
                            {basket.length === 0 ? (
                                <div className="text-center text-gray-400 py-8 text-sm">
                                    Sua lista está vazia.<br/>Selecione publicações na tabela ao lado.
                                </div>
                            ) : (
                                <ul className="space-y-2 bg-white p-2" ref={tableRef}>
                                    {basket.map(pub => (
                                        <li key={pub.id} className="flex justify-between items-start gap-2 text-xs bg-gray-50 p-2 rounded border border-gray-100">
                                            <span className="text-gray-700 text-[11px]" title={pub.titulo}>
                                                <span className="font-semibold">{pub.titulo}</span>
                                                <span className="text-gray-500"> - {pub.universidade} / {pub.sigla} - {pub.ano || 'S/D'}</span>
                                            </span>
                                            <button onClick={() => removeFromBasket(pub.id)} className="text-red-400 hover:text-red-600 p-0.5 shrink-0" data-html2canvas-ignore>
                                                <X size={14} />
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>

                        <div className="p-4 border-t border-gray-200 bg-gray-50 rounded-b-xl">
                            {basket.length > 0 && (
                                <div className="flex flex-wrap items-center gap-2 justify-center mb-4 border-b border-gray-200 pb-4">
                                    <span className="w-full text-center text-[10px] font-semibold text-gray-400 uppercase tracking-wider mb-1">Exportar Base</span>
                                    <button onClick={() => downloadCSV('all', null, 'id', 'asc', basket.map(p=>p.id))} className="text-[11px] bg-white border border-gray-200 text-gray-700 hover:bg-gray-100 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors shadow-sm">
                                        <Download size={12}/> CSV
                                    </button>
                                    <button onClick={() => downloadExcel('all', null, 'id', 'asc', basket.map(p=>p.id))} className="text-[11px] bg-white border border-gray-200 text-gray-700 hover:bg-emerald-50 hover:text-emerald-700 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors shadow-sm">
                                        <Download size={12}/> Excel
                                    </button>
                                </div>
                            )}
                            <div className="flex gap-2">
                                <Button 
                                    onClick={generateAnalytics} 
                                    disabled={basket.length === 0 || loadingAnalytics}
                                    className="flex-1 flex justify-center py-2 text-xs"
                                >
                                    {loadingAnalytics ? <Loader2 className="animate-spin mr-1" size={16} /> : <BarChart2 className="mr-1" size={16} />}
                                    Gerar Análise
                                </Button>
                                {analytics && (
                                    <Button 
                                        onClick={handleSaveAnalysis} 
                                        disabled={savingAnalysis}
                                        className="flex-1 flex justify-center py-2 bg-emerald-600 hover:bg-emerald-700 text-xs"
                                    >
                                        {savingAnalysis ? <Loader2 className="animate-spin mr-1" size={16} /> : <BookmarkPlus className="mr-1" size={16} />}
                                        Salvar Análise
                                    </Button>
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            </>
            ) : (
                <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                    <div className="p-4 border-b border-gray-200 bg-gray-50 flex items-center justify-between">
                        <h3 className="font-bold text-gray-700">Trabalhos na Análise ({basket.length})</h3>
                        <div className="flex gap-2">
                            <button onClick={() => downloadCSV('all', null, 'id', 'asc', basket.map(p=>p.id))} className="text-[11px] bg-white border border-gray-200 text-gray-700 hover:bg-gray-100 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors shadow-sm">
                                <Download size={12}/> CSV
                            </button>
                            <button onClick={() => downloadExcel('all', null, 'id', 'asc', basket.map(p=>p.id))} className="text-[11px] bg-white border border-gray-200 text-gray-700 hover:bg-emerald-50 hover:text-emerald-700 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors shadow-sm">
                                <Download size={12}/> Excel
                            </button>
                        </div>
                    </div>
                    <div className="overflow-x-auto max-h-96">
                        <table className="w-full text-left">
                            <thead className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase sticky top-0">
                                <tr>
                                    <th className="px-4 py-3">Título</th>
                                    <th className="px-4 py-3 w-40">Universidade / PPG</th>
                                    <th className="px-4 py-3 w-32">Ano</th>
                                    <th className="px-4 py-3 w-16 text-center">PDF</th>
                                    <th className="px-4 py-3 w-10"></th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100 text-sm">
                                {basket.map(pub => (
                                    <React.Fragment key={pub.id}>
                                    <tr className="hover:bg-indigo-50/50 transition-colors cursor-pointer" onClick={() => setExpandedRow(expandedRow === pub.id ? null : pub.id)}>
                                        <td className="px-4 py-3">
                                            <div className="font-medium text-gray-900 mb-1">{pub.titulo}</div>
                                            <div className="text-xs text-gray-500">Autor: {pub.autor}</div>
                                        </td>
                                        <td className="px-4 py-3 text-gray-500 text-xs">
                                            {pub.universidade}<br/>
                                            {pub.sigla !== 'N/A' && <span className="font-semibold">{pub.sigla}</span>}
                                        </td>
                                        <td className="px-4 py-3 text-gray-500">{pub.ano || '-'}</td>
                                        <td className="px-4 py-3 text-center" onClick={(e) => e.stopPropagation()}>
                                            <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                        </td>
                                        <td className="px-4 py-3 text-center text-gray-400">
                                            {expandedRow === pub.id ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
                                        </td>
                                    </tr>
                                    {expandedRow === pub.id && (
                                        <tr className="bg-indigo-50/10 shadow-inner">
                                            <td colSpan="5" className="px-10 py-5 border-b border-gray-100">
                                                <div className="flex flex-col gap-4 text-xs text-gray-700">
                                                    <div className="w-full">
                                                        <div className="flex items-center justify-between mb-2 border-b border-gray-200 pb-1">
                                                            <p className="font-semibold text-gray-900">Resumo</p>
                                                            {pub.tipo_documento && (
                                                                <span className={`px-2 py-0.5 text-[10px] font-bold rounded uppercase tracking-widest border ${
                                                                    pub.tipo_documento.toLowerCase() === 'tese' ? 'bg-blue-50 text-blue-600 border-blue-200' : 'bg-emerald-50 text-emerald-600 border-emerald-200'
                                                                }`}>
                                                                    {pub.tipo_documento}
                                                                </span>
                                                            )}
                                                        </div>
                                                        <p className="text-justify leading-relaxed max-h-40 overflow-y-auto pr-2 bg-white p-3 rounded border border-gray-100 shadow-sm mt-2">{pub.resumo || 'Resumo não disponibilizado na fonte.'}</p>
                                                    </div>
                                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-1">
                                                        <div>
                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Autoria</p>
                                                            <div className="space-y-1 mt-2">
                                                                <p><span className="font-medium text-gray-500">Autor(a):</span> {pub.autor || 'N/A'}</p>
                                                                <p><span className="font-medium text-gray-500">Orientador(a):</span> {pub.orientador || 'N/A'}</p>
                                                                <p><span className="font-medium text-gray-500">Coorientador(a):</span> {pub.coorientador || 'N/A'}</p>
                                                            </div>
                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1 mt-4">Palavras-chave</p>
                                                            <p className="italic text-indigo-700 mt-2">{pub.palavras_chave || 'N/A'}</p>
                                                        </div>
                                                        <div>
                                                            <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Acesso Externo</p>
                                                            <div className="mt-2 text-left flex items-center gap-2">
                                                                <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                                                {pub.fonte_url && <a href={pub.fonte_url} target="_blank" rel="noopener noreferrer" className="w-fit text-[11px] bg-indigo-50 text-indigo-600 hover:bg-indigo-100 border border-indigo-200 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors"><ExternalLink size={12}/> Abrir no Repositório Fonte</a>}
                                                            </div>
                                                        </div>
                                                    </div>
                                                </div>
                                            </td>
                                        </tr>
                                    )}
                                    </React.Fragment>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            {/* Área de Resultados do Tópico Específico */}
            {analytics && (
                <div className="space-y-6 pt-8 border-t border-gray-100 animate-in slide-in-from-bottom-8 duration-700">
                    <div className="flex items-center gap-3 mb-6">
                        <h2 className="text-2xl font-bold gap-2 text-gray-900">Resultados da Seleção</h2>
                        <span className="px-3 py-1 bg-green-100 text-green-700 rounded-full text-xs font-bold border border-green-200">
                            {analytics?.total || 0} trabalhos
                        </span>
                        {analytics?.thematic_mapping?.cohesion !== undefined && (
                            <span className="px-3 py-1 bg-indigo-100 text-indigo-700 rounded-full text-xs font-bold border border-indigo-200 flex items-center gap-1.5" title="Média de similaridade de cosseno entre todos os vetores da amostra">
                                <Target size={12} /> Coesão: {(analytics.thematic_mapping.cohesion * 100).toFixed(1)}%
                            </span>
                        )}
                        <div className="ml-auto">
                            <button 
                                onClick={handleExportIndividualCharts} 
                                disabled={exportingAll}
                                className={`text-xs px-3 py-1.5 rounded flex items-center gap-2 font-medium transition-all shadow-sm ${
                                    exportingAll 
                                        ? "bg-gray-100 text-gray-400 cursor-wait" 
                                        : "bg-indigo-600 text-white hover:bg-indigo-700 shadow-indigo-100"
                                }`}
                            >
                                {exportingAll ? (
                                    <>
                                        <Loader2 size={14} className="animate-spin"/> Compactando...
                                    </>
                                ) : (
                                    <>
                                        <FolderDown size={14}/> Baixar Pasta de Gráficos (ZIP)
                                    </>
                                )}
                            </button>
                        </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                        {/* 0. Volume de Publicações por Ano (Recuperado) */}
                        <div ref={chartVolumeRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm md:col-span-2">
                            <h3 className="text-xs font-bold text-gray-400 mb-6 uppercase tracking-widest flex items-center gap-2">
                                <BarChart2 size={14} className="text-indigo-500"/> Volume de Publicações por Ano (Frequência do Tópico)
                            </h3>
                            <div className="h-64">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart data={analytics?.anos || []} margin={{ top: 20, right: 30, left: 0, bottom: 0 }}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                                        <XAxis dataKey="ano" axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} />
                                        <YAxis axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} />
                                        <Tooltip cursor={{fill: '#f8fafc'}} />
                                        <Bar dataKey="quantidade" fill="#4f46e5" radius={[4, 4, 0, 0]} barSize={60} isAnimationActive={false}>
                                            <LabelList dataKey="quantidade" position="top" style={{ fill: '#4f46e5', fontSize: 12, fontWeight: 'bold' }} />
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>
                        
                        {/* 1. Visão Geral Institucional (Convertido para Barras) */}
                        <div ref={chartIesRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm col-span-1">
                            <h3 className="text-xs font-bold text-gray-400 mb-6 uppercase tracking-widest flex items-center gap-2">
                                <ArrowUpRight size={14} className="text-indigo-500"/> Distribuição Institucional (IES)
                            </h3>
                            <div className="h-80">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart 
                                        data={(analytics?.universidades || []).slice(0, 8)} 
                                        layout="vertical" 
                                        margin={{ left: 10, right: 40 }}
                                    >
                                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} stroke="#f0f0f0" />
                                        <XAxis type="number" hide />
                                        <YAxis 
                                            dataKey="nome" 
                                            type="category" 
                                            axisLine={false} 
                                            tickLine={false} 
                                            tick={{fill: '#4b5563', fontSize: 10}} 
                                            width={100} 
                                        />
                                        <Tooltip cursor={{fill: '#f8fafc'}} />
                                        <Bar dataKey="quantidade" fill="#0d9488" radius={[0, 4, 4, 0]} barSize={20} isAnimationActive={false}>
                                            <LabelList dataKey="quantidade" position="right" style={{ fill: '#0d9488', fontSize: 11, fontWeight: 'bold' }} />
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>

                        {/* 2. Termos e Palavras-chave (Lado a lado com IES) */}
                        <div ref={chartKeywordsRef} className="bg-white p-8 pr-14 rounded-2xl border border-gray-100 shadow-sm col-span-1" style={{ overflow: 'visible' }}>
                            <h3 className="text-xs font-bold text-gray-400 mb-6 uppercase tracking-widest flex items-center justify-between">
                                Palavras-chave Frequentes
                                <Info size={14} title="Clique nas palavras ou use a busca abaixo para comparar" className="cursor-help text-indigo-400" />
                            </h3>
                            <div className="h-80" style={{ overflow: 'visible' }}>
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart 
                                        data={(analytics.keywords || []).slice(0, 10)} 
                                        layout="vertical" 
                                        margin={{ left: 10, right: 80 }}
                                        onClick={(e) => {
                                            if (e && e.activeLabel) {
                                                handleToggleKeyword(e.activeLabel);
                                            }
                                        }}
                                        onMouseDown={(e) => {
                                            if (e && e.activeLabel) {
                                                handleToggleKeyword(e.activeLabel);
                                            }
                                        }}
                                        style={{ cursor: 'pointer' }}
                                    >
                                        <XAxis type="number" hide />
                                        <YAxis 
                                            dataKey="palavra" 
                                            type="category" 
                                            axisLine={false} 
                                            tickLine={false} 
                                            tick={({x, y, payload}) => (
                                                <g transform={`translate(${x},${y})`}>
                                                    <text x={-10} y={0} dy={4} textAnchor="end" fill="#6b7280" fontSize={11} fontWeight="normal">
                                                        {payload.value}
                                                    </text>
                                                </g>
                                            )} 
                                            width={210} 
                                        />
                                        <Tooltip cursor={{fill: '#f8fafc', stroke: '#e2e8f0', strokeWidth: 1}} />
                                        <Bar 
                                            dataKey="frequencia" 
                                            radius={[0, 4, 4, 0]} 
                                            barSize={22} 
                                            isAnimationActive={false}
                                        >
                                            <LabelList dataKey="frequencia" position="right" offset={10} style={{ fill: '#4f46e5', fontSize: 11, fontWeight: '900' }} />
                                            {(analytics.keywords || []).slice(0, 10).map((entry, index) => (
                                                <Cell 
                                                    key={`cell-${index}`} 
                                                    fill={index < 3 ? '#4f46e5' : '#818cf8'} 
                                                    fillOpacity={index < 3 ? 1 : 0.35}
                                                />
                                            ))}
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>

                        {/* 3. Programas de Pós-Graduação (Largura Total) */}
                        <div ref={chartPpgRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm md:col-span-2">
                            <h3 className="text-xs font-bold text-gray-400 mb-6 uppercase tracking-widest">Ranking de Programas (Top 15 PPGs)</h3>
                            <div className="h-96">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart 
                                        data={(analytics?.ppgs || []).map(p => ({
                                            ...p,
                                            sigla_formatada: p.universidade && p.universidade !== "N/A" ? `${p.sigla}/${p.universidade}` : p.sigla
                                        }))} 
                                        layout="vertical" 
                                        margin={{ left: 40, right: 50 }}
                                    >
                                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} stroke="#f0f0f0" />
                                        <XAxis type="number" hide />
                                        <YAxis dataKey="sigla_formatada" type="category" axisLine={false} tickLine={false} tick={{fill: '#4b5563', fontSize: 12, fontWeight: 'medium'}} width={160} />
                                        <Tooltip 
                                            cursor={{fill: '#f8fafc'}} 
                                            content={({ active, payload }) => {
                                                if (active && payload && payload.length) {
                                                    const data = payload[0].payload;
                                                    return (
                                                        <div className="bg-white p-4 rounded-xl shadow-2xl border border-gray-100 min-w-[200px]">
                                                            <p className="font-bold text-indigo-900 text-sm mb-1">{data.nome}</p>
                                                            <p className="text-xs text-gray-500 mb-2 font-medium">{data.universidade}</p>
                                                            <div className="flex items-center justify-between bg-indigo-50 px-2 py-1 rounded">
                                                                <span className="text-[10px] font-bold text-indigo-600 uppercase">Publicações</span>
                                                                <span className="font-bold text-indigo-700">{data.quantidade}</span>
                                                            </div>
                                                        </div>
                                                    );
                                                }
                                                return null;
                                            }}
                                        />
                                        <Bar dataKey="quantidade" fill="#4f46e5" radius={[0, 6, 6, 0]} barSize={25} isAnimationActive={false}>
                                            <LabelList dataKey="quantidade" position="right" style={{ fill: '#4f46e5', fontSize: 12, fontWeight: 'bold' }} />
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                        </div>

                        {/* 4. Evolução Temporal Comparativa (Largura Total) */}
                        <div ref={chartEvolutionRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm md:col-span-2">
                             <div className="flex flex-col sm:flex-row sm:items-start justify-between mb-8 gap-6">
                                <div className="flex-1">
                                    <h3 className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-4">Análise Temporal das Palavras-chave</h3>
                                    
                                    {/* Nova Barra de Busca e Seleção */}
                                    <div className="flex flex-col gap-4">
                                        <div className="relative max-w-md">
                                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={14} />
                                            <input 
                                                type="text"
                                                list="kw-suggestions"
                                                placeholder="Pesquisar e adicionar palavra à análise..."
                                                className="w-full pl-9 pr-4 py-2 bg-gray-50 border border-gray-200 rounded-xl text-sm focus:ring-2 focus:ring-indigo-500 outline-none transition-all"
                                                value={kwSearch}
                                                onChange={handleAddKeywordFromSearch}
                                            />
                                            <datalist id="kw-suggestions">
                                                {(analytics.keywords || []).map(k => (
                                                    <option key={k.palavra} value={k.palavra} />
                                                ))}
                                            </datalist>
                                        </div>

                                        <div className="flex flex-wrap gap-2">
                                            {selectedKeywords.map((kw, i) => (
                                                <span key={kw} className="bg-white text-indigo-700 px-3 py-1.5 rounded-xl text-xs font-black flex items-center gap-2 border border-indigo-100 shadow-sm animate-in zoom-in-50 duration-300">
                                                    <div className="w-2.5 h-2.5 rounded-full" style={{backgroundColor: COLORS[i % COLORS.length]}}></div>
                                                    {kw}
                                                    {selectedKeywords.length > 1 && (
                                                        <button 
                                                            onClick={() => handleToggleKeyword(kw)} 
                                                            className="text-indigo-300 hover:text-red-500 transition-colors"
                                                            title="Remover da comparação"
                                                        >
                                                            <X size={14} />
                                                        </button>
                                                    )}
                                                </span>
                                            ))}
                                        </div>
                                    </div>
                                </div>
                                <div className="flex bg-gray-100 p-1.5 rounded-xl gap-2 items-center flex-wrap">
                                    <div className="flex items-center gap-2 px-3 py-1.5 border-r border-gray-200">
                                        <input 
                                            type="checkbox" 
                                            id="showKwLabels" 
                                            checked={showKwLabels} 
                                            onChange={(e) => setShowKwLabels(e.target.checked)} 
                                            className="rounded text-indigo-600 focus:ring-indigo-500 cursor-pointer"
                                        />
                                        <label htmlFor="showKwLabels" className="text-xs font-medium text-gray-700 cursor-pointer whitespace-nowrap">
                                            Exibir valores
                                        </label>
                                    </div>
                                    <div className="flex gap-1">
                                        <button 
                                            onClick={() => setEvolutionView('local')}
                                            className={`px-4 py-1.5 text-xs font-bold rounded-lg transition-all ${evolutionView === 'local' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                                        >
                                            DENSIDADE RECORTE
                                        </button>
                                        <button 
                                            onClick={() => setEvolutionView('compare')}
                                            className={`px-4 py-1.5 text-xs font-bold rounded-lg transition-all ${evolutionView === 'compare' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                                        >
                                            BENCHMARK GLOBAL
                                        </button>
                                    </div>
                                </div>
                            </div>


                            <div className="h-[520px]">
                                <ResponsiveContainer width="100%" height="100%">
                                    {evolutionView === 'local' ? (
                                        <LineChart data={analytics?.evolution_local || []} margin={{ top: 20, right: 30, left: 10, bottom: 20 }}>
                                            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                                            <XAxis dataKey="year" type="number" domain={['dataMin', 'dataMax']} ticks={evenYearTicks} tickFormatter={(val) => val.toString()} interval={0} axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} dy={10} />
                                            <YAxis axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} />
                                            <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' }} />
                                            <Legend verticalAlign="bottom" height={36} iconType="plainline" wrapperStyle={{ paddingTop: '20px' }} />
                                            {selectedKeywords.map((kw, i) => (
                                                <Line 
                                                    key={kw}
                                                    type="monotone" 
                                                    dataKey={kw} 
                                                    stroke={COLORS[i % COLORS.length]} 
                                                    strokeWidth={1.5} 
                                                    name={kw} 
                                                    dot={{ r: 2.5, fill: COLORS[i % COLORS.length], strokeWidth: 1 }}
                                                    activeDot={{ r: 4 }}
                                                >
                                                    {showKwLabels && <LabelList dataKey={kw} position="top" fontSize={10} offset={10} fill={COLORS[i % COLORS.length]} />}
                                                </Line>
                                            ))}
                                        </LineChart>
                                    ) : (
                                        <LineChart 
                                            data={(analytics?.evolution_global || []).map(item => {
                                                const point = { year: item.year };
                                                selectedKeywords.forEach(kw => {
                                                    point[`${kw}_global`] = item.keywords?.[kw]?.total || 0;
                                                    point[`${kw}_local`] = (analytics?.evolution_local || []).find(l => l.year === item.year)?.[kw] || 0;
                                                });
                                                return point;
                                            })} 
                                            margin={{ top: 20, right: 30, left: 10, bottom: 20 }}
                                        >
                                            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                                            <XAxis dataKey="year" type="number" domain={['dataMin', 'dataMax']} ticks={evenYearTicks} tickFormatter={(val) => val.toString()} interval={0} axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} dy={10} />
                                            <YAxis axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} />
                                            <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' }} />
                                            <Legend verticalAlign="bottom" height={40} iconType="plainline" wrapperStyle={{ paddingTop: '20px' }} />
                                            {selectedKeywords.map((kw, i) => (
                                                <React.Fragment key={kw}>
                                                    <Line 
                                                        type="monotone" 
                                                        dataKey={`${kw}_global`} 
                                                        stroke={COLORS[i % COLORS.length]} 
                                                        strokeWidth={1} 
                                                        strokeDasharray="4 4" 
                                                        name={`${kw} (Global)`} 
                                                        dot={false} 
                                                    />
                                                    <Line 
                                                        type="monotone" 
                                                        dataKey={`${kw}_local`} 
                                                        stroke={COLORS[i % COLORS.length]} 
                                                        strokeWidth={1.5} 
                                                        dot={{ r: 2.5, fill: COLORS[i % COLORS.length], strokeWidth: 1 }} 
                                                        activeDot={{ r: 4 }} 
                                                        name={`${kw} (Recorte)`} 
                                                    >
                                                        {showKwLabels && <LabelList dataKey={`${kw}_local`} position="top" fontSize={10} offset={10} fill={COLORS[i % COLORS.length]} />}
                                                    </Line>
                                                </React.Fragment>
                                            ))}
                                        </LineChart>
                                    )}
                                </ResponsiveContainer>
                            </div>
                        </div>

                        {/* CONTAINER ESCONDIDO PARA EXPORTAÇÃO (BENCHMARK GLOBAL PERMANENTE) */}
                        <div className="fixed -left-[2000px] top-0 pointer-events-none" style={{ width: '1200px' }}>
                            <div ref={chartEvolutionCompareRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm" style={{ width: '1200px' }}>
                                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-6">Benchmark Global - Evolução Temporal</h3>
                                
                                <div className="flex flex-wrap justify-center gap-6 mb-6 px-4 py-2 bg-gray-50 rounded-xl border border-gray-100">
                                    <div className="flex items-center gap-2">
                                        <div className="w-6 h-0.5 bg-indigo-600"></div>
                                        <span className="text-[10px] font-bold text-gray-500 uppercase tracking-tighter">Linha Contínua: Recorte Local</span>
                                    </div>
                                    <div className="flex items-center gap-2">
                                        <div className="w-6 h-0.5 border-t-2 border-dashed border-indigo-400"></div>
                                        <span className="text-[10px] font-bold text-gray-500 uppercase tracking-tighter">Linha Pontilhada: Global (Benchmark)</span>
                                    </div>
                                </div>

                                <div className="h-[500px]">
                                    <ResponsiveContainer width="100%" height="100%">
                                        <LineChart 
                                            data={(analytics?.evolution_global || []).map(item => {
                                                const point = { year: item.year };
                                                selectedKeywords.forEach(kw => {
                                                    point[`${kw}_global`] = item.keywords?.[kw]?.total || 0;
                                                    point[`${kw}_local`] = (analytics?.evolution_local || []).find(l => l.year === item.year)?.[kw] || 0;
                                                });
                                                return point;
                                            })} 
                                            margin={{ top: 10, right: 30, left: 10, bottom: 20 }}
                                        >
                                            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                                            <XAxis dataKey="year" axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} dy={10} />
                                            <YAxis axisLine={false} tickLine={false} tick={{fill: '#6b7280', fontSize: 12}} />
                                            <Tooltip />
                                            <Legend verticalAlign="bottom" height={40} iconType="plainline" />
                                            {selectedKeywords.map((kw, i) => (
                                                <React.Fragment key={kw}>
                                                    <Line 
                                                        type="monotone" 
                                                        dataKey={`${kw}_global`} 
                                                        stroke={COLORS[i % COLORS.length]} 
                                                        strokeWidth={1} 
                                                        strokeDasharray="4 4" 
                                                        name={`${kw} (Global)`} 
                                                        dot={false} 
                                                        isAnimationActive={false}
                                                    />
                                                    <Line 
                                                        type="monotone" 
                                                        dataKey={`${kw}_local`} 
                                                        stroke={COLORS[i % COLORS.length]} 
                                                        strokeWidth={2} 
                                                        dot={{ r: 2.5, fill: COLORS[i % COLORS.length], strokeWidth: 1 }} 
                                                        name={`${kw} (Recorte)`} 
                                                        isAnimationActive={false}
                                                    />
                                                </React.Fragment>
                                            ))}
                                        </LineChart>
                                    </ResponsiveContainer>
                                </div>
                            </div>
                        </div>

                        {/* 5. Rede de Relações Semânticas (3D) */}
                        {analytics?.thematic_mapping && (
                            <div ref={chartThematicRef} className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm md:col-span-2">
                                <h3 className="text-xs font-bold text-gray-400 mb-6 uppercase tracking-widest flex items-center gap-2">
                                    <Sparkles size={14} className="text-indigo-500"/> Rede de Relações Semânticas (Mapeamento 3D)
                                </h3>
                                <div className="h-[600px] bg-gray-50 rounded-xl overflow-hidden relative">
                                    <Plot
                                        data={[
                                            // Linhas (Arestas)
                                            {
                                                type: 'scatter3d',
                                                mode: 'lines',
                                                x: (analytics.thematic_mapping.links || []).reduce((acc, link) => {
                                                    const s = analytics.thematic_mapping.points[link.source_idx];
                                                    const t = analytics.thematic_mapping.points[link.target_idx];
                                                    if (!s || !t) return acc;
                                                    return [...acc, s.x, t.x, null];
                                                }, []),
                                                y: (analytics.thematic_mapping.links || []).reduce((acc, link) => {
                                                    const s = analytics.thematic_mapping.points[link.source_idx];
                                                    const t = analytics.thematic_mapping.points[link.target_idx];
                                                    if (!s || !t) return acc;
                                                    return [...acc, s.y, t.y, null];
                                                }, []),
                                                z: (analytics.thematic_mapping.links || []).reduce((acc, link) => {
                                                    const s = analytics.thematic_mapping.points[link.source_idx];
                                                    const t = analytics.thematic_mapping.points[link.target_idx];
                                                    if (!s || !t) return acc;
                                                    return [...acc, s.z, t.z, null];
                                                }, []),
                                                line: { color: '#cbd5e1', width: 1.5 },
                                                hoverinfo: 'none',
                                                showlegend: false
                                            },
                                            // Pontos (Nós)
                                            {
                                                type: 'scatter3d',
                                                mode: 'markers',
                                                x: (analytics.thematic_mapping.points || []).map(p => p.x),
                                                y: (analytics.thematic_mapping.points || []).map(p => p.y),
                                                z: (analytics.thematic_mapping.points || []).map(p => p.z),
                                                text: (analytics.thematic_mapping.points || []).map(p => `<b>${p.titulo}</b><br>${p.universidade}<br>${p.programa}`),
                                                hoverinfo: 'text',
                                                marker: {
                                                    size: 4,
                                                    color: '#4f46e5',
                                                    opacity: 0.8,
                                                    line: { color: 'white', width: 0.5 }
                                                },
                                                name: 'Publicações'
                                            }
                                        ]}
                                        layout={{
                                            autosize: true,
                                            margin: { l: 0, r: 0, b: 0, t: 0 },
                                            scene: {
                                                xaxis: { title: 'X', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
                                                yaxis: { title: 'Y', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
                                                zaxis: { title: 'Z', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
                                                camera: { eye: { x: 1.25, y: 1.25, z: 1.25 } }
                                            },
                                            paper_bgcolor: 'rgba(0,0,0,0)',
                                            plot_bgcolor: 'rgba(0,0,0,0)',
                                            showlegend: false
                                        }}
                                        config={{ responsive: true, displayModeBar: false }}
                                        style={{ width: '100%', height: '100%' }}
                                    />
                                    <div className="absolute bottom-4 left-4 bg-white/80 backdrop-blur-sm p-3 rounded-lg border border-gray-100 text-[10px] text-gray-500 max-w-xs">
                                        <p className="font-bold mb-1 flex items-center gap-1 text-indigo-600"><Info size={12}/> Topologia da Rede</p>
                                        <p>As conexões representam similaridade semântica superior a 0.85 (OpenAI Embeddings). A proximidade espacial indica afinidade conceitual entre os trabalhos.</p>
                                    </div>
                                </div>
                            </div>
                        )}

                    </div>
                </div>
            )}
        </div>
    );
};

export default TopicoEspecifico;

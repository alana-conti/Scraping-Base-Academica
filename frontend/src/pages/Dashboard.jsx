import React, { useState, useEffect, useContext, useRef } from 'react';
import { Search, Bookmark, BookmarkCheck, Sparkles, Database, HelpCircle, CornerDownLeft } from 'lucide-react';
import axios from 'axios';
import NavBar from '../components/NavBar';
import Card from '../components/Card';
import Button from '../components/Button';
import Table from '../components/Table';
import Spinner from '../components/Spinner';
import Tabs from '../components/Tabs';
import Pagination from '../components/Pagination';
import ScrapeModal from '../components/ScrapeModal';
import CompletenessIndicator from '../components/CompletenessIndicator';
import PdfCell from '../components/PdfCell';
import { getPublications, startScrape, downloadCSV, downloadExcel, getStats, getUniversities, api, getSavedPublications, savePublication, removeSavedPublication, logSearch, getSemanticSearch } from '../services/api';
import { AuthContext } from '../contexts/AuthContext';

const Dashboard = () => {
    const { user } = useContext(AuthContext);
    const [publications, setPublications] = useState([]);
    const [stats, setStats] = useState({ total: 0, teses: 0, dissertacoes: 0 });
    const [loading, setLoading] = useState(false);
    const [activeTab, setActiveTab] = useState('all');
    const [searchTerm, setSearchTerm] = useState('');
    const [searchMode, setSearchMode] = useState('simple'); // 'simple' ou 'semantic'
    const [savedPublicationIds, setSavedPublicationIds] = useState([]);

    // Pagination State
    const [currentPage, setCurrentPage] = useState(1);
    const [totalCount, setTotalCount] = useState(0);
    const PAGE_SIZE = 50;
    const SEMANTIC_PAGE_SIZE = 15;

    // Sorting State
    const [sortConfig, setSortConfig] = useState({ key: 'id', direction: 'asc' });

    // Filters State
    const [filters, setFilters] = useState({
        id: '',
        universidade: '',
        ppg: '',
        sigla: '',
        titulo: '',
        autor: '',
        orientador: '',
        coorientador: '',
        resumo: '',
        palavras_chave: '',
        ano: '',
        status: ''
    });
    const [universities, setUniversities] = useState([]);

    // Guarda anti-corrida: paginações rápidas não podem aplicar resposta fora de ordem
    const requestIdRef = useRef(0);
    // Busca submetida aguardando o resultado para ser registrada (com nº de resultados)
    const pendingSearchLogRef = useRef(null);

    // Stats são totais globais (GET /stats sem params) — busca 1× no mount.
    // Trocar página/ordenar/filtrar não muda os totais, então não refetcha.
    const fetchStats = async () => {
        try {
            const statsData = await getStats();
            setStats(statsData);
        } catch (error) {
            console.error("Failed to fetch stats", error);
        }
    };

    const fetchPublications = async () => {
        const requestId = ++requestIdRef.current;
        setLoading(true);
        try {
            const isSemantic = searchMode === 'semantic' && searchTerm.trim().length > 2;
            const pageSize = isSemantic ? SEMANTIC_PAGE_SIZE : PAGE_SIZE;
            const skip = (currentPage - 1) * pageSize;

            const activeFilters = Object.fromEntries(
                Object.entries(filters).filter(([_, value]) => value !== '')
            );

            let data, total;
            if (isSemantic) {
                // Busca Semântica — include_ipg true pois coluna IPG visível (máx 15, corte >= 0.5)
                const response = await getSemanticSearch(
                    searchTerm,
                    filters.universidade || null,
                    filters.ppg || null,
                    SEMANTIC_PAGE_SIZE, // limit
                    activeTab, // type
                    skip,       // skip
                    { includeIpg: true }
                );
                data = response.data;
                total = response.total;
            } else {
                // Busca Tradicional (Keyword) — include_ipg true pois coluna IPG visível no Dashboard
                const response = await api.get('/publications/', {
                    params: {
                        skip,
                        limit: PAGE_SIZE,
                        type: activeTab,
                        sort_by: sortConfig.key,
                        order: sortConfig.direction,
                        filters: Object.keys(activeFilters).length > 0 ? JSON.stringify(activeFilters) : null,
                        search: searchTerm || null,
                        include_ipg: true
                    }
                });

                data = response.data.data;
                total = response.data.total;
            }

            // Resposta de navegação antiga — descarta
            if (requestIdRef.current !== requestId) return;
            setPublications(data);
            setTotalCount(total);

            const pendingTerm = pendingSearchLogRef.current;
            if (pendingTerm) {
                pendingSearchLogRef.current = null;
                logSearch(pendingTerm, {
                    mode: isSemantic ? 'semantic' : 'keyword',
                    resultCount: typeof total === 'number' ? total : null,
                    filters: activeFilters,
                });
            }

        } catch (error) {
            console.error("Failed to fetch data", error);
        } finally {
            if (requestIdRef.current === requestId) setLoading(false);
        }
    };

    // Mount: stats + publicações em paralelo (antes era sequencial)
    useEffect(() => {
        fetchStats();
        fetchPublications();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    useEffect(() => {
        fetchPublications();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [currentPage, activeTab, sortConfig, filters, searchMode]);

    const handleSearchSubmit = () => {
        pendingSearchLogRef.current = searchTerm.trim().length >= 3 ? searchTerm.trim() : null;
        setCurrentPage(1);
        fetchPublications();
    };

    const handleSearchKeyDown = (e) => {
        if (e.key === 'Enter') {
            handleSearchSubmit();
        }
    };

    useEffect(() => {
        const fetchUniversities = async () => {
            try {
                const data = await getUniversities();
                setUniversities(data);
            } catch (error) {
                console.error("Failed to fetch universities", error);
            }
        };
        fetchUniversities();
    }, []);

    useEffect(() => {
        if (user) {
            getSavedPublications().then(data => {
                setSavedPublicationIds(data.map(item => item.publication_id));
            }).catch(console.error);
        } else {
            setSavedPublicationIds([]);
        }
    }, [user]);

    const handleToggleSave = async (pubId) => {
        if (!user) {
            alert("Faça login para salvar publicações em sua Biblioteca Pessoal.");
            return;
        }

        if (savedPublicationIds.includes(pubId)) {
            try {
                await removeSavedPublication(pubId);
                setSavedPublicationIds(prev => prev.filter(id => id !== pubId));
            } catch (e) {
                console.error("Erro ao remover", e);
            }
        } else {
            try {
                await savePublication(pubId);
                setSavedPublicationIds(prev => [...prev, pubId]);
            } catch (e) {
                console.error("Erro ao salvar", e);
            }
        }
    };

    const handleTabChange = (tabId) => {
        setActiveTab(tabId);
        setCurrentPage(1);
    };

    const handleFilterChange = (key, value) => {
        setFilters(prev => ({ ...prev, [key]: value }));
        setCurrentPage(1);
    };

    const clearFilters = () => {
        setFilters({
            id: '',
            universidade: '',
            ppg: '',
            sigla: '',
            titulo: '',
            autor: '',
            orientador: '',
            coorientador: '',
            resumo: '',
            palavras_chave: '',
            ano: '',
            status: ''
        });
        setSearchTerm('');
        setCurrentPage(1);
    };

    const clearSort = () => {
        setSortConfig({ key: 'id', direction: 'asc' });
        setCurrentPage(1);
    };


    const requestSort = (key, direction) => {
        if (direction === null) {
            setSortConfig({ key: 'id', direction: 'asc' });
        } else if (direction) {
            setSortConfig({ key, direction });
        } else {
            const newDirection = sortConfig.key === key && sortConfig.direction === 'asc' ? 'desc' : 'asc';
            setSortConfig({ key, direction: newDirection });
        }
    };

    const columns = [
        {
            header: 'Salvar',
            render: (row) => {
                const isSaved = savedPublicationIds.includes(row.id);
                return (
                    <button
                        data-testid="save-publication-button"
                        onClick={(e) => { e.stopPropagation(); handleToggleSave(row.id); }}
                        className={`p-1.5 rounded-full transition-colors ${isSaved ? 'text-indigo-600 bg-indigo-50' : 'text-gray-400 hover:text-indigo-600 hover:bg-gray-100'}`}
                        title={isSaved ? "Remover da Biblioteca Pessoal" : "Adicionar à Biblioteca Pessoal"}
                    >
                        {isSaved ? <BookmarkCheck size={20} /> : <Bookmark size={20} />}
                    </button>
                );
            },
            className: 'w-16 text-center'
        },
        {
            header: 'ID',
            accessor: 'id',
            filterable: true,
            filterKey: 'id',
            sortable: true,
            sortKey: 'id',
            render: (row) => (
                <div className="flex items-center gap-2">
                    <CompletenessIndicator pub={row} />
                    <span>{row.id}</span>
                </div>
            ),
            className: 'w-24 whitespace-nowrap'
        },
        { header: 'Universidade', accessor: 'universidade', filterable: true, filterKey: 'universidade', sortable: true, sortKey: 'universidade', className: 'w-24 whitespace-nowrap' },
        {
            header: 'PPG',
            accessor: 'ppg',
            filterable: true,
            filterKey: 'ppg',
            sortable: true,
            sortKey: 'ppg',
            className: 'min-w-[200px] whitespace-normal text-xs'
        },
        { header: 'Sigla', accessor: 'sigla', filterable: true, filterKey: 'sigla', sortable: true, sortKey: 'sigla', className: 'w-24 whitespace-nowrap' },
        { header: 'Título', accessor: 'titulo', filterable: true, filterKey: 'titulo', sortable: true, sortKey: 'titulo', className: 'min-w-[300px] whitespace-normal' },
        { header: 'Autor', accessor: 'autor', filterable: true, filterKey: 'autor', sortable: true, sortKey: 'autor', className: 'min-w-[200px] whitespace-nowrap' },
        { header: 'Tipo', accessor: 'tipo_documento', className: 'w-24 whitespace-nowrap' },
        {
            header: 'ANO',
            accessor: 'ano',
            filterable: true,
            filterKey: 'ano',
            sortable: true,
            sortKey: 'ano',
            className: 'w-24 whitespace-nowrap'
        },
        { header: 'Orientador', accessor: 'orientador', filterable: true, filterKey: 'orientador', sortable: true, sortKey: 'orientador', className: 'min-w-[150px] whitespace-nowrap' },
        { header: 'Coorientador', accessor: 'coorientador', filterable: true, filterKey: 'coorientador', sortable: true, sortKey: 'coorientador', render: (row) => row.coorientador || 'N/A', className: 'min-w-[150px] whitespace-nowrap' },
        {
            header: 'Resumo',
            accessor: 'resumo',
            filterable: true,
            filterKey: 'resumo',
            sortable: true,
            sortKey: 'resumo',
            render: (row) => row.resumo ? <div className="text-xs max-h-24 overflow-y-auto" title={row.resumo}>{row.resumo}</div> : 'N/A',
            className: 'min-w-[250px] whitespace-normal'
        },
        {
            header: 'Palavras-chave',
            accessor: 'palavras_chave',
            filterable: true,
            filterKey: 'palavras_chave',
            sortable: true,
            sortKey: 'palavras_chave',
            render: (row) => row.palavras_chave ? <div className="text-xs italic text-indigo-700" title={row.palavras_chave}>{row.palavras_chave}</div> : 'N/A',
            className: 'min-w-[200px] whitespace-normal'
        },


        // New Independent Columns
        {
            header: 'Documento',
            render: (row) => <PdfCell link_pdf={row.link_pdf} caminho_local={row.caminho_local} pub_id={row.id} />,
            className: 'w-24 text-center'
        },
        {
            header: 'Repositório de Origem',
            render: (row) => (
                <a href={row.fonte_url} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:text-indigo-900 flex justify-center" title="Acessar Fonte">
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" viewBox="0 0 20 20" fill="currentColor">
                        <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
                        <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
                    </svg>
                </a>
            ),
            className: 'w-24 text-center'
        },
        {
            header: 'Referência',
            render: (row) => row.referencia ? (
                <div className="text-xs" title={row.referencia}>
                    {row.referencia}
                </div>
            ) : (
                <span className="text-gray-400 text-xs italic">N/A</span>
            ),
            className: 'min-w-[300px] whitespace-normal'
        },
        {
            header: (
                <div className="flex items-center gap-1 group relative cursor-help">
                    <span>IPG</span>
                    <HelpCircle size={14} className="text-indigo-500" />
                    <div className="absolute left-0 top-full mt-1 hidden group-hover:block w-72 p-3.5 bg-gray-900 text-white text-[11px] font-normal normal-case rounded-xl shadow-2xl z-50 leading-relaxed border border-gray-700 pointer-events-none">
                        <b>Indicador de Posição Global (IPG):</b> Similaridade de cosseno de cada publicação em relação ao Centroide Geral do campo.
                        <ul className="mt-1.5 list-disc pl-4 space-y-0.5 text-[10px] text-gray-200">
                            <li><b>Núcleo:</b> Top 20% com maior IPG (≥ P80)</li>
                            <li><b>Intermediário:</b> 60% centrais (P20 a P80)</li>
                            <li><b>Periferia:</b> Bottom 20% com menor IPG (&lt; P20)</li>
                        </ul>
                    </div>
                </div>
            ),
            accessor: 'ipg',
            sortable: true,
            sortKey: 'ipg',
            render: (row) => {
                const val = row.ipg ?? row.similarity;
                if (val !== undefined && val !== null) {
                    const num = Number(val);
                    return (
                        <span className="font-mono font-bold text-indigo-600 text-xs" title={`Indicador de Posição Global: ${num.toFixed(6)}`}>
                            {num.toFixed(4)}
                        </span>
                    );
                }
                return <span className="text-gray-400 text-xs italic">N/A</span>;
            },
            className: 'w-28 whitespace-nowrap text-center'
        },
        {
            header: 'Status',
            accessor: 'status',
            filterable: true,
            filterKey: 'status',
            sortable: true,
            sortKey: 'status',
            render: (row) => <span className="text-xs font-medium text-gray-700">{row.status || 'N/A'}</span>,
            className: 'min-w-[150px] whitespace-nowrap'
        },
    ];

    const tabs = [
        { id: 'all', label: 'Todas' },
        { id: 'Tese', label: 'Teses' },
        { id: 'Dissertação', label: 'Dissertações' },
    ];

    return (
        <>
            <NavBar />
            <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
                <div className="px-4 py-6 sm:px-0">

                    <div className="grid grid-cols-1 gap-6 mb-6 lg:grid-cols-2">

                        <Card title="Exportar">
                            <div className="flex flex-col space-y-4">
                                <Button variant="secondary" onClick={() => {
                                    const activeFilters = Object.fromEntries(
                                        Object.entries(filters).filter(([_, value]) => value !== '')
                                    );
                                    downloadCSV(
                                        activeTab,
                                        Object.keys(activeFilters).length > 0 ? activeFilters : null,
                                        sortConfig.key,
                                        sortConfig.direction,
                                        null,
                                        searchTerm
                                    );
                                }}>Download CSV</Button>
                                <Button variant="secondary" onClick={() => {
                                    const activeFilters = Object.fromEntries(
                                        Object.entries(filters).filter(([_, value]) => value !== '')
                                    );
                                    downloadExcel(
                                        activeTab,
                                        Object.keys(activeFilters).length > 0 ? activeFilters : null,
                                        sortConfig.key,
                                        sortConfig.direction,
                                        null,
                                        searchTerm
                                    );
                                }}>Download Excel</Button>
                            </div>
                        </Card>

                        <Card title="Estatísticas">
                            <div data-testid="stats-card" className="flex flex-col space-y-2">
                                <div className="flex justify-between items-center">
                                    <span className="text-gray-500">Total:</span>
                                    <span data-testid="stats-total" className="text-2xl font-bold">{stats.total}</span>
                                </div>
                                <div className="flex justify-between items-center border-t pt-2">
                                    <span className="text-gray-500">Teses:</span>
                                    <span className="font-semibold text-green-600">{stats.teses}</span>
                                </div>
                                <div className="flex justify-between items-center">
                                    <span className="text-gray-500">Dissertações:</span>
                                    <span className="font-semibold text-blue-600">{stats.dissertacoes}</span>
                                </div>
                            </div>
                        </Card>
                    </div>

                    <Card title="Dados Coletados">
                        <div className="flex flex-col space-y-4 mb-6">
                            {/* Search Mode Selector */}
                            <div className="flex items-center gap-2 border-b border-gray-50 pb-2">
                                <button
                                    data-testid="search-mode-simple"
                                    onClick={() => setSearchMode('simple')}
                                    className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${searchMode === 'simple'
                                        ? 'bg-indigo-50 text-indigo-700 shadow-sm'
                                        : 'text-gray-400 hover:bg-gray-50'
                                        }`}
                                >
                                    <Database size={14} />
                                    Busca Simples
                                </button>
                                <button
                                    data-testid="search-mode-semantic"
                                    onClick={() => setSearchMode('semantic')}
                                    className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${searchMode === 'semantic'
                                        ? 'bg-indigo-50 text-indigo-700 shadow-sm'
                                        : 'text-gray-400 hover:bg-gray-50'
                                        }`}
                                >
                                    <Sparkles size={14} className={searchMode === 'semantic' ? 'text-indigo-500' : ''} />
                                    Busca Semântica (IA)
                                </button>
                            </div>

                            {/* Integrated Search Bar */}
                            <div className="relative group">
                                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                                    {searchMode === 'semantic'
                                        ? <Sparkles size={18} className="text-indigo-400" />
                                        : <Search size={18} className="text-gray-400 group-focus-within:text-indigo-500 transition-colors" />
                                    }
                                </div>
                                <input
                                    data-testid="search-input"
                                    type="text"
                                    placeholder={searchMode === 'semantic'
                                        ? "Busque por conceitos ou combinação de palavras-chave (Ex: 'sustentabilidade urbana em SC')"
                                        : "Buscar em todo o banco (título, autor, orientador, resumo...)"}
                                    className="block w-full pl-10 pr-12 py-3 border border-gray-200 rounded-xl leading-5 bg-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-50 focus:border-indigo-500 sm:text-sm transition-all shadow-sm"
                                    value={searchTerm}
                                    onChange={(e) => {
                                        setSearchTerm(e.target.value);
                                    }}
                                    onKeyDown={handleSearchKeyDown}
                                />
                                <button
                                    data-testid="search-submit"
                                    type="button"
                                    onClick={handleSearchSubmit}
                                    aria-label="Buscar"
                                    title="Buscar (Enter)"
                                    className="absolute inset-y-0 right-2 my-auto h-8 w-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 focus:outline-none focus:ring-2 focus:ring-indigo-200 transition-colors"
                                >
                                    <CornerDownLeft size={16} />
                                </button>
                            </div>

                            {/* Tabs and Actions */}
                            <div className="flex flex-col sm:flex-row justify-between items-center gap-4">
                                <Tabs tabs={tabs} activeTab={activeTab} onTabChange={handleTabChange} />
                                <div className="flex items-center gap-2">
                                    {(sortConfig.key !== 'id' || searchTerm !== '' || Object.values(filters).some(val => val !== '')) && (
                                        <button
                                            onClick={clearFilters}
                                            className="text-xs font-medium text-gray-400 hover:text-indigo-600 transition-colors px-2 py-1"
                                        >
                                            Limpar Busca e Filtros
                                        </button>
                                    )}
                                    <Button variant="secondary" data-testid="refresh-list-button" onClick={() => { fetchStats(); fetchPublications(); }} className="text-xs py-1.5 px-3">
                                        Atualizar Lista
                                    </Button>
                                </div>
                            </div>
                        </div>

                        {loading ? (
                            <Spinner className="py-10" />
                        ) : (
                            <>
                                <Table
                                    data={publications}
                                    columns={columns}
                                    filters={filters}
                                    onFilterChange={handleFilterChange}
                                    universities={universities}
                                    sortConfig={sortConfig}
                                    onSortChange={requestSort}
                                />
                                <Pagination
                                    currentPage={currentPage}
                                    totalCount={totalCount}
                                    pageSize={searchMode === 'semantic' ? SEMANTIC_PAGE_SIZE : PAGE_SIZE}
                                    onPageChange={setCurrentPage}
                                />
                            </>
                        )}
                    </Card>

                </div>
            </div>
        </>
    );
};

export default Dashboard;

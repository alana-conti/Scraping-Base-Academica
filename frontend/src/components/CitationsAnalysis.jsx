import React, { useState, useEffect, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { 
    BookOpen, Network, List, Search, AlertCircle, Sparkles, 
    RefreshCw, Award
} from 'lucide-react';
import { 
    getCitationNetwork, getCitationsList
} from '../services/api';

const CitationsAnalysis = ({ filters, refreshKey }) => {
    const [activeTab, setActiveTab] = useState('network');
    const [networkData, setNetworkData] = useState({ nodes: [], links: [] });
    const [loadingNetwork, setLoadingNetwork] = useState(false);
    
    // References List State
    const [citations, setCitations] = useState([]);
    const [totalCitations, setTotalCitations] = useState(0);
    const [citationsPage, setCitationsPage] = useState(1);
    const [loadingList, setLoadingList] = useState(false);
    const [listFilters, setListFilters] = useState({
        author: '',
        title: '',
        type: 'all',
        year: '',
        university: ''
    });

    const fgRef = useRef();

    // Fetch network data
    const fetchNetwork = async () => {
        setLoadingNetwork(true);
        try {
            const data = await getCitationNetwork(80);
            // Standardize nodes and links format for ForceGraph2D
            if (data && data.nodes) {
                setNetworkData({
                    nodes: data.nodes.map(n => ({
                        ...n,
                        val: Math.max(3, Math.log2(n.citations + 1) * 3)
                    })),
                    links: data.links || []
                });
            }
        } catch (error) {
            console.error("Erro ao carregar rede de co-citação:", error);
        } finally {
            setLoadingNetwork(false);
        }
    };

    // Fetch citations list
    const fetchCitationsList = async (page = 1) => {
        setLoadingList(true);
        try {
            const data = await getCitationsList(page, 15, {
                ...listFilters,
                author: listFilters.author.trim(),
                title: listFilters.title.trim(),
                year: listFilters.year ? parseInt(listFilters.year) : null,
                university: listFilters.university.trim()
            });
            setCitations(data.items || []);
            setTotalCitations(data.total || 0);
        } catch (error) {
            console.error("Erro ao carregar lista de referências:", error);
        } finally {
            setLoadingList(false);
        }
    };

    useEffect(() => {
        if (activeTab === 'network') {
            fetchNetwork();
        } else if (activeTab === 'list') {
            fetchCitationsList(citationsPage);
        }
    }, [activeTab, citationsPage, refreshKey]);

    const handleSearchSubmit = (e) => {
        e.preventDefault();
        setCitationsPage(1);
        fetchCitationsList(1);
    };

    // Visual calculations for Pillar and Bridge lists
    const sortedByDegree = [...networkData.nodes].sort((a, b) => b.degree - a.degree).slice(0, 5);
    const sortedByBetweenness = [...networkData.nodes].sort((a, b) => b.betweenness - a.betweenness).slice(0, 5);

    return (
        <div className="space-y-6 animate-in fade-in duration-300">
            {/* Header com Abas Modernas (Glassmorphism e gradiente) */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 flex flex-col md:flex-row items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-xl">
                        <BookOpen size={24} />
                    </div>
                    <div>
                        <h2 className="text-lg font-black text-gray-900">Análise de Referências Bibliográficas</h2>
                        <p className="text-xs text-gray-500">Mapeamento de co-citação, redes de influência e resolução de homônimos acadêmicos.</p>
                    </div>
                </div>
                
                {/* Abas */}
                <div className="flex bg-gray-100 p-1 rounded-xl gap-1">
                    <button
                        onClick={() => setActiveTab('network')}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${
                            activeTab === 'network' 
                                ? 'bg-white text-indigo-600 shadow-sm' 
                                : 'text-gray-500 hover:text-gray-900'
                        }`}
                    >
                        <Network size={14} />
                        <span>Rede de Citações</span>
                    </button>
                    <button
                        onClick={() => setActiveTab('list')}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${
                            activeTab === 'list' 
                                ? 'bg-white text-indigo-600 shadow-sm' 
                                : 'text-gray-500 hover:text-gray-900'
                        }`}
                    >
                        <List size={14} />
                        <span>Lista de Citações</span>
                    </button>

                </div>
            </div>

            {/* TAB 1: NETWORK VIEW */}
            {activeTab === 'network' && (
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* Graph Area */}
                    <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-gray-100 p-4 relative flex flex-col justify-between" style={{ minHeight: '520px' }}>
                        <div className="absolute top-4 left-4 z-10">
                            <span className="bg-indigo-50 border border-indigo-100 text-indigo-700 text-[10px] font-black uppercase tracking-wider px-2.5 py-1 rounded-md flex items-center gap-1.5 shadow-sm">
                                <Sparkles size={11} className="animate-spin-slow" />
                                Rede Bidimensional Interativa
                            </span>
                        </div>
                        
                        {loadingNetwork ? (
                            <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
                                <RefreshCw className="animate-spin text-indigo-600 mb-3" size={32} />
                                <p className="text-sm font-medium">Renderizando grafo de co-citação...</p>
                            </div>
                        ) : networkData.nodes.length === 0 ? (
                            <div className="flex-1 flex flex-col items-center justify-center text-gray-400 p-8 text-center">
                                <AlertCircle size={40} className="text-gray-300 mb-2" />
                                <p className="text-sm font-medium">Nenhum autor citado processado ou aprovado para exibir.</p>
                                <p className="text-xs text-gray-400 mt-1 max-w-sm">Use o "Gerenciador" para extrair referências dos PDFs do seu acervo.</p>
                            </div>
                        ) : (
                            <div className="flex-1 rounded-lg overflow-hidden border border-gray-50 bg-slate-50 relative mt-8">
                                <ForceGraph2D
                                    ref={fgRef}
                                    graphData={networkData}
                                    nodeLabel="name"
                                    nodeColor={node => node.degree > 0.3 ? '#6366f1' : '#a5b4fc'}
                                    nodeVal={node => node.val}
                                    linkColor={() => '#cbd5e1'}
                                    linkWidth={link => Math.min(4, Math.max(1, link.weight * 0.5))}
                                    width={560}
                                    height={420}
                                    cooldownTicks={100}
                                    onNodeClick={node => {
                                        if (fgRef.current) {
                                            fgRef.current.centerAt(node.x, node.y, 800);
                                            fgRef.current.zoom(2.2, 800);
                                        }
                                    }}
                                />
                            </div>
                        )}
                        <div className="mt-3 text-[10px] text-gray-400 flex items-center gap-2.5">
                            <span className="w-2.5 h-2.5 rounded-full bg-indigo-600"></span> Autores Pilares
                            <span className="w-2.5 h-2.5 rounded-full bg-indigo-300"></span> Autores Periféricos
                            <span className="ml-auto font-medium">Zoom: Roda do mouse | Mover: Clique e arraste</span>
                        </div>
                    </div>

                    {/* Centrality Tables Sidebar */}
                    <div className="space-y-6">
                        {/* Pilares Científicos */}
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                            <h3 className="text-xs font-black text-gray-400 uppercase tracking-widest mb-4 flex items-center gap-2">
                                <Award size={14} className="text-amber-500" />
                                Autores Pilares (Grau)
                            </h3>
                            <div className="space-y-3">
                                {sortedByDegree.length === 0 ? (
                                    <p className="text-xs text-gray-400">Processando rede...</p>
                                ) : (
                                    sortedByDegree.map((node, i) => (
                                        <div key={node.id} className="flex items-center justify-between p-2.5 bg-slate-50 hover:bg-indigo-50 rounded-lg transition-all group">
                                            <div className="flex items-center gap-2">
                                                <span className="text-[10px] font-black text-indigo-500 w-4">{i+1}.</span>
                                                <span className="text-xs font-bold text-gray-800 group-hover:text-indigo-900 truncate max-w-[140px]">
                                                    {node.name}
                                                </span>
                                            </div>
                                            <span className="bg-indigo-100 text-indigo-700 font-extrabold text-[10px] px-2 py-0.5 rounded-md">
                                                Grau: {node.degree.toFixed(2)}
                                            </span>
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>

                        {/* Pontes Científicas */}
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                            <h3 className="text-xs font-black text-gray-400 uppercase tracking-widest mb-4 flex items-center gap-2">
                                <Network size={14} className="text-teal-500" />
                                Pontes Acadêmicas (Betweenness)
                            </h3>
                            <div className="space-y-3">
                                {sortedByBetweenness.length === 0 ? (
                                    <p className="text-xs text-gray-400">Processando rede...</p>
                                ) : (
                                    sortedByBetweenness.map((node, i) => (
                                        <div key={node.id} className="flex items-center justify-between p-2.5 bg-slate-50 hover:bg-teal-50 rounded-lg transition-all group">
                                            <div className="flex items-center gap-2">
                                                <span className="text-[10px] font-black text-teal-500 w-4">{i+1}.</span>
                                                <span className="text-xs font-bold text-gray-800 group-hover:text-teal-900 truncate max-w-[140px]">
                                                    {node.name}
                                                </span>
                                            </div>
                                            <span className="bg-teal-100 text-teal-700 font-extrabold text-[10px] px-2 py-0.5 rounded-md">
                                                Ponte: {node.betweenness.toFixed(2)}
                                            </span>
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* TAB 2: CITATIONS LIST */}
            {activeTab === 'list' && (
                <div className="space-y-6">
                    {/* Advanced Search Form */}
                    <form onSubmit={handleSearchSubmit} className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-4 items-end">
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Autor Citado</label>
                            <input
                                type="text"
                                placeholder="Filtrar por autor..."
                                value={listFilters.author}
                                onChange={e => setListFilters(prev => ({ ...prev, author: e.target.value }))}
                                className="w-full text-xs p-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-slate-50"
                            />
                        </div>
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Título Citado</label>
                            <input
                                type="text"
                                placeholder="Filtrar por título..."
                                value={listFilters.title}
                                onChange={e => setListFilters(prev => ({ ...prev, title: e.target.value }))}
                                className="w-full text-xs p-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-slate-50"
                            />
                        </div>
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Tipo</label>
                            <select
                                value={listFilters.type}
                                onChange={e => setListFilters(prev => ({ ...prev, type: e.target.value }))}
                                className="w-full text-xs p-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-slate-50"
                            >
                                <option value="all">Todos os tipos</option>
                                <option value="Artigo de Periódico">Artigo de Periódico</option>
                                <option value="Livro">Livro</option>
                                <option value="Capítulo de Livro">Capítulo de Livro</option>
                                <option value="Dissertação/Tese">Dissertação/Tese</option>
                                <option value="Trabalho em Congresso/Anais">Trabalho em Congresso/Anais</option>
                                <option value="Outros">Outros</option>
                            </select>
                        </div>
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Universidade Citada</label>
                            <input
                                type="text"
                                placeholder="Ex: UFRJ"
                                value={listFilters.university}
                                onChange={e => setListFilters(prev => ({ ...prev, university: e.target.value }))}
                                className="w-full text-xs p-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-slate-50"
                            />
                        </div>
                        <button
                            type="submit"
                            className="bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg p-2.5 text-xs font-black uppercase tracking-widest flex items-center justify-center gap-2 shadow-sm transition-all h-10 w-full"
                        >
                            <Search size={14} />
                            <span>Buscar</span>
                        </button>
                    </form>

                    {/* Table View */}
                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                        <div className="overflow-x-auto">
                            <table className="w-full text-left border-collapse">
                                <thead>
                                    <tr className="bg-slate-50 border-b border-gray-100">
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest">Autor Citado</th>
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest">Título da Obra</th>
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest text-center">Ano</th>
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest">Tipo</th>
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest">Universidade</th>
                                        <th className="p-4 text-[10px] font-black text-gray-400 uppercase tracking-widest">Origem do Acervo</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-50 text-xs">
                                    {loadingList ? (
                                        <tr>
                                            <td colSpan="6" className="p-8 text-center text-gray-400">
                                                <RefreshCw className="animate-spin text-indigo-600 inline mb-2" size={24} />
                                                <p>Carregando referências...</p>
                                            </td>
                                        </tr>
                                    ) : citations.length === 0 ? (
                                        <tr>
                                            <td colSpan="6" className="p-8 text-center text-gray-400">
                                                Nenhuma referência correspondente encontrada.
                                            </td>
                                        </tr>
                                    ) : (
                                        citations.map(c => (
                                            <tr key={c.id} className="hover:bg-slate-50/80 transition-all">
                                                <td className="p-4 font-bold text-gray-900 whitespace-nowrap">{c.primary_author}</td>
                                                <td className="p-4 text-gray-700 max-w-xs truncate" title={c.parsed_title}>{c.parsed_title}</td>
                                                <td className="p-4 text-gray-500 text-center font-bold">{c.parsed_year}</td>
                                                <td className="p-4 whitespace-nowrap">
                                                    <span className="bg-indigo-50 border border-indigo-100 text-indigo-700 text-[10px] font-extrabold px-2 py-0.5 rounded-md">
                                                        {c.publication_type}
                                                    </span>
                                                </td>
                                                <td className="p-4 text-gray-500 whitespace-nowrap">{c.university}</td>
                                                <td className="p-4 text-[10px] font-medium text-gray-400 max-w-xxs truncate" title={c.publication_title}>
                                                    {c.publication_title}
                                                </td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>

                        {/* Pagination Footer */}
                        {totalCitations > 0 && (
                            <div className="bg-slate-50 p-4 border-t border-gray-100 flex items-center justify-between text-xs text-gray-500 font-bold">
                                <span>Total de {totalCitations} citações encontradas</span>
                                <div className="flex gap-2">
                                    <button
                                        disabled={citationsPage === 1}
                                        onClick={() => setCitationsPage(p => Math.max(1, p - 1))}
                                        className="px-3 py-1.5 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-all"
                                    >
                                        Anterior
                                    </button>
                                    <span className="px-3 py-1.5 bg-indigo-50 text-indigo-700 rounded-lg">
                                        Pág. {citationsPage} de {Math.ceil(totalCitations / 15)}
                                    </span>
                                    <button
                                        disabled={citationsPage * 15 >= totalCitations}
                                        onClick={() => setCitationsPage(p => p + 1)}
                                        className="px-3 py-1.5 bg-white border border-gray-200 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-all"
                                    >
                                        Próximo
                                    </button>
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            )}


        </div>
    );
};

export default CitationsAnalysis;

import React, { useState, useEffect, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { 
    BookOpen, Network, List, Search, AlertCircle, Sparkles, 
    RefreshCw, Award, Download, Clock, Layers, X, PieChart, Building2,
    Sliders, Info, FileText, Camera, ZoomIn
} from 'lucide-react';
import { 
    getCitationNetwork, getCitationsList, getCitationAnalyticsSummary, exportCitationNetwork 
} from '../services/api';

const CitationsAnalysis = ({ filters, refreshKey }) => {
    const [activeTab, setActiveTab] = useState('network'); // 'network' | 'analytics' | 'list'
    const [networkType, setNetworkType] = useState('co_citation_authors'); // Original default: Co-citação de Autores
    const [jaccardThreshold, setJaccardThreshold] = useState(0.05);
    const [limitNodes, setLimitNodes] = useState(25); // Padrão recomendado
    const [refsPerPub, setRefsPerPub] = useState(3); // Número de referências mais próximas por trabalho
    
    // Controles de Visualização dos Nós e Física D3
    const [nodeScale, setNodeScale] = useState(0.6);
    const [repulsionForce, setRepulsionForce] = useState(-140);
    const [showExplanation, setShowExplanation] = useState(true);

    // Network state
    const [networkData, setNetworkData] = useState({ nodes: [], links: [] });
    const [loadingNetwork, setLoadingNetwork] = useState(false);
    const [selectedNode, setSelectedNode] = useState(null);

    // Analytics state
    const [analyticsSummary, setAnalyticsSummary] = useState(null);
    const [loadingAnalytics, setLoadingAnalytics] = useState(false);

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

    // Configura a física D3 no ForceGraph2D para manter os clusters centralizados
    useEffect(() => {
        if (fgRef.current && networkData.nodes.length > 0) {
            fgRef.current.d3Force('charge').strength(repulsionForce);
            fgRef.current.d3ReheatSimulation();
        }
    }, [repulsionForce, networkData, nodeScale]);

    // Fetch network data
    const fetchNetwork = async () => {
        setLoadingNetwork(true);
        try {
            const data = await getCitationNetwork({
                networkType,
                limitNodes,
                refsPerPub,
                jaccardThreshold,
                ppg: filters?.ppg,
                university: filters?.university,
                region: filters?.region
            });
            if (data && data.nodes) {
                setNetworkData({
                    nodes: data.nodes.map(n => ({
                        ...n,
                        val: n.val || Math.max(2, Math.log2((n.citations || 1) + 1) * 2.2)
                    })),
                    links: data.links || []
                });
            }
        } catch (error) {
            console.error("Erro ao carregar rede cientométrica:", error);
        } finally {
            setLoadingNetwork(false);
        }
    };

    // Fetch analytics summary
    const fetchAnalytics = async () => {
        setLoadingAnalytics(true);
        try {
            const data = await getCitationAnalyticsSummary();
            setAnalyticsSummary(data);
        } catch (error) {
            console.error("Erro ao carregar painel cientométrico:", error);
        } finally {
            setLoadingAnalytics(false);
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
                university: listFilters.university.trim() || filters?.university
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
        } else if (activeTab === 'analytics') {
            fetchAnalytics();
        } else if (activeTab === 'list') {
            fetchCitationsList(citationsPage);
        }
    }, [activeTab, networkType, jaccardThreshold, limitNodes, refsPerPub, citationsPage, refreshKey, filters]);

    const handleSearchSubmit = (e) => {
        e.preventDefault();
        setCitationsPage(1);
        fetchCitationsList(1);
    };

    const handleExportGexf = () => {
        exportCitationNetwork(networkType, 'gexf', limitNodes, jaccardThreshold);
    };

    const handleExportPng = () => {
        if (fgRef.current) {
            const canvas = document.querySelector('.force-graph-container canvas') || document.querySelector('canvas');
            if (canvas) {
                const link = document.createElement('a');
                link.download = `rede_cientometrica_${networkType}_${new Date().toISOString().slice(0, 10)}.png`;
                link.href = canvas.toDataURL('image/png');
                link.click();
            } else {
                alert("Não foi possível capturar a imagem do grafo. Tente novamente.");
            }
        }
    };

    // Métricas históricas da rede de autores (Pilares e Pontes)
    const sortedByDegree = [...networkData.nodes]
        .sort((a, b) => (b.degree !== undefined ? b.degree - a.degree : (b.citations || 0) - (a.citations || 0)))
        .slice(0, 5);

    const sortedByBetweenness = [...networkData.nodes]
        .filter(n => n.betweenness !== undefined)
        .sort((a, b) => b.betweenness - a.betweenness)
        .slice(0, 5);

    // Descrições e guias explicativos precisos por modalidade (Design Minimalista com Título Preto)
    const graphDescriptions = {
        co_citation_authors: {
            title: "Grafo de Co-citação de Autores (Influência Acadêmica)",
            summary: "Mapeia a co-ocorrência dos autores canônicos mais citados conjuntamente no acervo.",
            details: [
                "Nós (Esferas): Representam autores canônicos citados. O raio reflete o volume total de citações recebidas no acervo.",
                "Cores (Clusters): Grupos temáticos de pesquisa identificados via algoritmo Louvain.",
                "Conexões: Unem autores co-citados nos mesmos trabalhos do acervo.",
                "Seleção de Nós: Alterne a quantidade de nós ou escolha 'Todos (Sem limite)' para visualizar toda a rede."
            ]
        },
        publication_reference_bipartite: {
            title: "Grafo Bipartido Misto (Trabalhos ↔ Referências Citadas)",
            summary: "Exibe a relação entre teses/dissertações e suas referências mais próximas, destacando conexões diretas entre trabalhos em linha vermelha.",
            details: [
                "Nós Azuis (#6366f1): Teses e dissertações do acervo (inclusive trabalhos que citam outros trabalhos).",
                "Nós Verdes (#10b981): Referências bibliográficas externas citadas.",
                "Linhas em Vermelho (#ef4444): Citação direta entre trabalhos do próprio acervo (tese que citou outra tese).",
                "Controle de Referências: Selecione quantas referências mais próximas de cada trabalho serão exibidas em tela."
            ]
        },
        bibliographic_coupling_ppgs: {
            title: "Rede de Acoplamento Bibliográfico entre PPGs",
            summary: "Mapeia o alinhamento metodológico entre Programas de Pós-Graduação com base nas citações em comum.",
            details: [
                "Nós Roxos (#8b5cf6): Representam os PPGs no formato SIGLA_PPG (SIGLA_UNIVERSIDADE).",
                "Arestas: Calculadas via Índice de Jaccard sobre o conjunto de referências compartilhadas.",
                "Filtro de Jaccard: Ajuste o slider para definir o nível mínimo de sobreposição exigido para conectar dois PPGs."
            ]
        },
        co_citation_works: {
            title: "Grafo de Co-citação de Obras e Livros",
            summary: "Mapeia títulos específicos de livros e artigos de periódicos citados conjuntamente.",
            details: [
                "Nós Laranjas (#f59e0b): Obras bibliográficas (tamanho reflete a frequência de citação).",
                "Conexões: Unem obras que costumam fundamentar metodologicamente os mesmos trabalhos."
            ]
        }
    };

    const currentDescription = graphDescriptions[networkType] || graphDescriptions.co_citation_authors;

    return (
        <div className="space-y-6 animate-in fade-in duration-300">
            {/* Header com Abas Modernas (Glassmorphism e gradiente) */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 flex flex-col lg:flex-row items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-xl">
                        <BookOpen size={24} />
                    </div>
                    <div>
                        <h2 className="text-lg font-black text-gray-900">Análise de Referências Bibliográficas</h2>
                        <p className="text-xs text-gray-500">Mapeamento cientométrico de 19.324 referências extraídas de 182 PDFs de teses e dissertações do acervo.</p>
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
                        <span>Redes de Citação</span>
                    </button>

                    <button
                        onClick={() => setActiveTab('analytics')}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${
                            activeTab === 'analytics' 
                                ? 'bg-white text-indigo-600 shadow-sm' 
                                : 'text-gray-500 hover:text-gray-900'
                        }`}
                    >
                        <Clock size={14} />
                        <span>Painel &amp; Meia-Vida</span>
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
                        <span>Lista de Citações ({totalCitations || '19.324'})</span>
                    </button>
                </div>
            </div>

            {/* TAB 1: NETWORK VIEW */}
            {activeTab === 'network' && (
                <div className="space-y-4">
                    {/* Controles do Grafo (Seletor de Tipo, Filtros de Física e Exportação) */}
                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 flex flex-col gap-4">
                        <div className="flex flex-col lg:flex-row items-center justify-between gap-4">
                            <div className="flex flex-wrap items-center gap-3 w-full lg:w-auto">
                                <div className="flex items-center gap-2">
                                    <Layers size={14} className="text-indigo-600" />
                                    <span className="text-xs font-bold text-gray-700">Modalidade:</span>
                                </div>
                                <select
                                    value={networkType}
                                    onChange={(e) => setNetworkType(e.target.value)}
                                    className="text-xs p-2.5 border border-indigo-200 rounded-lg focus:ring-2 focus:ring-indigo-500 bg-indigo-50/50 font-extrabold text-indigo-900 shadow-sm"
                                >
                                    <option value="co_citation_authors">Co-citação de Autores (Grafo de Influência)</option>
                                    <option value="publication_reference_bipartite">Trabalhos ↔ Referências (Bipartido Misto)</option>
                                    <option value="bibliographic_coupling_ppgs">Acoplamento Bibliográfico de PPGs (Jaccard)</option>
                                    <option value="co_citation_works">Co-citação de Obras e Livros</option>
                                </select>

                                {/* Controles específicos para Trabalhos ↔ Referências */}
                                {networkType === 'publication_reference_bipartite' ? (
                                    <>
                                        <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                            <span className="text-[10px] font-bold text-gray-500 uppercase">Trabalhos:</span>
                                            <select
                                                value={limitNodes}
                                                onChange={(e) => setLimitNodes(parseInt(e.target.value))}
                                                className="text-xs p-1.5 border border-gray-200 rounded-lg bg-slate-50 font-bold"
                                            >
                                                <option value={5}>5 trabalhos</option>
                                                <option value={10}>10 trabalhos</option>
                                                <option value={25}>25 trabalhos (Recomendado)</option>
                                                <option value={50}>50 trabalhos</option>
                                                <option value={100}>100 trabalhos</option>
                                                <option value={0}>Todos (Sem limite)</option>
                                            </select>
                                        </div>

                                        <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                            <span className="text-[10px] font-bold text-indigo-600 uppercase">Refs. por Trabalho:</span>
                                            <select
                                                value={refsPerPub}
                                                onChange={(e) => setRefsPerPub(parseInt(e.target.value))}
                                                className="text-xs p-1.5 border border-indigo-200 rounded-lg bg-indigo-50 font-extrabold text-indigo-900"
                                            >
                                                <option value={1}>1 ref. mais próxima</option>
                                                <option value={2}>2 refs. mais próximas</option>
                                                <option value={3}>3 refs. mais próximas (Padrão)</option>
                                                <option value={5}>5 refs. mais próximas</option>
                                                <option value={10}>10 refs. mais próximas</option>
                                                <option value={15}>15 refs. mais próximas</option>
                                                <option value={20}>20 refs. mais próximas</option>
                                            </select>
                                        </div>
                                    </>
                                ) : (
                                    <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                        <span className="text-[10px] font-bold text-gray-500 uppercase">Limitar Nós:</span>
                                        <select
                                            value={limitNodes}
                                            onChange={(e) => setLimitNodes(parseInt(e.target.value))}
                                            className="text-xs p-1.5 border border-gray-200 rounded-lg bg-slate-50 font-bold"
                                        >
                                            <option value={10}>10 nós</option>
                                            <option value={25}>25 nós</option>
                                            <option value={50}>50 nós</option>
                                            <option value={100}>100 nós</option>
                                            <option value={200}>200 nós</option>
                                            <option value={500}>500 nós</option>
                                            <option value={0}>Todos (Sem limite)</option>
                                        </select>
                                    </div>
                                )}

                                {networkType === 'bibliographic_coupling_ppgs' && (
                                    <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                        <span className="text-[10px] font-bold text-gray-500 uppercase">Limiar Jaccard:</span>
                                        <input
                                            type="range"
                                            min="0.01"
                                            max="0.25"
                                            step="0.01"
                                            value={jaccardThreshold}
                                            onChange={(e) => setJaccardThreshold(parseFloat(e.target.value))}
                                            className="w-20 accent-indigo-600 cursor-pointer"
                                        />
                                        <span className="text-xs font-mono font-bold text-indigo-600">{jaccardThreshold.toFixed(2)}</span>
                                    </div>
                                )}
                            </div>

                            <div className="flex flex-wrap items-center gap-2">
                                <button
                                    onClick={() => setShowExplanation(!showExplanation)}
                                    className="flex items-center gap-1.5 text-xs font-bold text-slate-700 hover:text-black bg-slate-100 px-3 py-2 rounded-lg transition-all"
                                >
                                    <Info size={14} />
                                    <span>{showExplanation ? 'Ocultar Explicação' : 'Como Funciona?'}</span>
                                </button>
                                <button
                                    onClick={handleExportPng}
                                    className="flex items-center gap-1.5 px-3 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-lg text-xs font-bold transition-all shadow-sm"
                                    title="Baixar a imagem do grafo em formato PNG para inclusão no trabalho impresso"
                                >
                                    <Camera size={14} />
                                    <span>Baixar PNG</span>
                                </button>
                                <button
                                    onClick={handleExportGexf}
                                    className="flex items-center gap-1.5 px-3 py-2 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold transition-all shadow-sm"
                                    title="Exportar em formato XML GEXF para Gephi"
                                >
                                    <Download size={14} />
                                    <span>Gephi (.gexf)</span>
                                </button>
                            </div>
                        </div>

                        {/* Barra de Ajuste de Tamanho dos Nós e Espaçamento (Força D3) */}
                        <div className="pt-3 border-t border-gray-100 flex flex-wrap items-center justify-between gap-4 text-xs">
                            <div className="flex items-center gap-4">
                                <div className="flex items-center gap-2">
                                    <Sliders size={13} className="text-slate-400" />
                                    <span className="text-[10px] font-black text-gray-500 uppercase tracking-wider">Tamanho dos Nós:</span>
                                    <input
                                        type="range"
                                        min="0.3"
                                        max="1.2"
                                        step="0.1"
                                        value={nodeScale}
                                        onChange={(e) => setNodeScale(parseFloat(e.target.value))}
                                        className="w-24 accent-indigo-600 cursor-pointer"
                                    />
                                    <span className="font-mono text-[10px] font-bold text-gray-700">{nodeScale.toFixed(1)}x</span>
                                </div>

                                <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                    <span className="text-[10px] font-black text-gray-500 uppercase tracking-wider">Espaçamento / Repulsão:</span>
                                    <input
                                        type="range"
                                        min="-280"
                                        max="-40"
                                        step="20"
                                        value={repulsionForce}
                                        onChange={(e) => setRepulsionForce(parseInt(e.target.value))}
                                        className="w-24 accent-indigo-600 cursor-pointer"
                                    />
                                    <span className="font-mono text-[10px] font-bold text-gray-700">{Math.abs(repulsionForce)}</span>
                                </div>
                            </div>
                            <span className="text-[10px] text-gray-400 italic">Dica: Selecionar a opção 'Todos (Sem limite)' renderizará 100% dos registros do banco.</span>
                        </div>
                    </div>

                    {/* Card Explicativo com Título Minimalista Preto (Design Limpo) */}
                    {showExplanation && (
                        <div className="bg-slate-50 border border-slate-200/80 rounded-xl shadow-sm p-4 animate-in fade-in duration-300 relative">
                            <button 
                                onClick={() => setShowExplanation(false)}
                                className="absolute top-3 right-3 text-slate-400 hover:text-black transition-colors"
                            >
                                <X size={16} />
                            </button>
                            <div className="flex items-start gap-3">
                                <div className="p-2 bg-white border border-slate-200 rounded-lg text-black shrink-0 mt-0.5 shadow-sm">
                                    <FileText size={18} />
                                </div>
                                <div className="space-y-1.5 text-xs">
                                    {/* TÍTULO EM PRETO MINIMALISTA */}
                                    <h4 className="font-black text-sm text-black tracking-tight">{currentDescription.title}</h4>
                                    <p className="text-gray-600 leading-relaxed font-medium">{currentDescription.summary}</p>
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-2 border-t border-slate-200/60 text-[11px] text-gray-700">
                                        {currentDescription.details.map((item, idx) => (
                                            <div key={idx} className="flex items-start gap-1.5">
                                                <span className="text-black font-black">•</span>
                                                <span>{item}</span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}

                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                        {/* Graph Area */}
                        <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-gray-100 p-4 relative flex flex-col justify-between" style={{ minHeight: '580px' }}>
                            <div className="absolute top-4 left-4 z-10 flex items-center gap-2">
                                <span className="bg-indigo-50 border border-indigo-100 text-indigo-700 text-[10px] font-black uppercase tracking-wider px-2.5 py-1 rounded-md flex items-center gap-1.5 shadow-sm">
                                    <Sparkles size={11} className="animate-spin-slow text-indigo-600" />
                                    Visualização Bidimensional Interativa
                                </span>
                            </div>

                            {loadingNetwork ? (
                                <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
                                    <RefreshCw className="animate-spin text-indigo-600 mb-3" size={32} />
                                    <p className="text-sm font-medium">Renderizando grafo cientométrico...</p>
                                </div>
                            ) : networkData.nodes.length === 0 ? (
                                <div className="flex-1 flex flex-col items-center justify-center text-gray-400 p-8 text-center">
                                    <AlertCircle size={40} className="text-gray-300 mb-2" />
                                    <p className="text-sm font-medium">Nenhum nó encontrado para os filtros selecionados.</p>
                                    <p className="text-xs text-gray-400 mt-1 max-w-sm">Tente ajustar o número de referências por trabalho ou os filtros.</p>
                                </div>
                            ) : (
                                <div className="flex-1 rounded-lg overflow-hidden border border-gray-100 bg-slate-50 relative mt-8 force-graph-container">
                                    <ForceGraph2D
                                        ref={fgRef}
                                        graphData={networkData}
                                        nodeLabel={n => `${n.name} ${n.ppg ? `[${n.ppg}]` : ''} ${n.autor ? `(${n.autor})` : ''}`}
                                        nodeColor={n => n.color || '#6366f1'}
                                        nodeVal={n => Math.max(1.8, (n.val || 3) * nodeScale)}
                                        linkColor={link => link.color || '#cbd5e1'}
                                        linkWidth={link => link.type === 'internal_citation' ? 2.5 : Math.min(4, Math.max(0.8, (link.weight || 1) * 0.6))}
                                        width={620}
                                        height={480}
                                        cooldownTicks={160}
                                        onNodeClick={node => {
                                            setSelectedNode(node);
                                            if (fgRef.current) {
                                                fgRef.current.centerAt(node.x, node.y, 800);
                                                fgRef.current.zoom(2.5, 800);
                                            }
                                        }}
                                    />
                                </div>
                            )}

                            {/* Legenda Dinâmica baseada no tipo de rede */}
                            <div className="mt-3 text-[10px] text-gray-500 flex flex-wrap items-center gap-3 bg-slate-50 p-2.5 rounded-lg border border-gray-100">
                                <span className="font-bold text-gray-700">Legenda:</span>
                                {networkType === 'publication_reference_bipartite' && (
                                    <>
                                        <span className="flex items-center gap-1.5 font-bold text-indigo-700">
                                            <span className="w-3 h-3 rounded-full bg-[#6366f1]"></span> Trabalhos do Acervo (Esfera Azul)
                                        </span>
                                        <span className="flex items-center gap-1.5">
                                            <span className="w-3 h-3 rounded-full bg-[#10b981]"></span> Referência Externa (Verde)
                                        </span>
                                        <span className="flex items-center gap-1.5 font-black text-rose-600 bg-rose-50 border border-rose-100 px-2 py-0.5 rounded">
                                            <span className="w-4 h-0.5 bg-[#ef4444] rounded"></span> Citação Direta entre Trabalhos (Linha Vermelha)
                                        </span>
                                    </>
                                )}
                                {networkType === 'co_citation_authors' && (
                                    <>
                                        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-[#6366f1]"></span> Cluster A</span>
                                        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-[#10b981]"></span> Cluster B</span>
                                        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-[#f59e0b]"></span> Cluster C</span>
                                        <span className="ml-auto font-medium">Cores indicam comunidades Louvain</span>
                                    </>
                                )}
                                {networkType === 'bibliographic_coupling_ppgs' && (
                                    <>
                                        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-[#8b5cf6]"></span> PPG (Universidade)</span>
                                        <span className="ml-auto font-medium">Rótulos no formato SIGLA_PPG (SIGLA_UNI)</span>
                                    </>
                                )}
                                {networkType === 'co_citation_works' && (
                                    <>
                                        <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-[#f59e0b]"></span> Obras / Livros Citados</span>
                                    </>
                                )}
                            </div>
                        </div>

                        {/* Centrality / Node Details Sidebar */}
                        <div className="space-y-6">
                            {/* Drawer do Nó Selecionado */}
                            {selectedNode ? (
                                <div className="bg-slate-900 text-white rounded-xl shadow-md p-5 relative animate-in fade-in duration-200 border border-slate-800">
                                    <button 
                                        onClick={() => setSelectedNode(null)}
                                        className="absolute top-4 right-4 text-slate-400 hover:text-white"
                                    >
                                        <X size={18} />
                                    </button>
                                    <span className="text-[10px] font-black uppercase tracking-widest text-slate-300 bg-slate-800 px-2 py-0.5 rounded">
                                        {selectedNode.category || selectedNode.type || 'Nó'}
                                    </span>
                                    <h3 className="text-sm font-black mt-2 leading-snug">{selectedNode.name}</h3>
                                    {selectedNode.autor && <p className="text-xs text-slate-300 mt-1">Autor: {selectedNode.autor}</p>}
                                    {selectedNode.ppg && <p className="text-xs text-slate-300">PPG: {selectedNode.ppg}</p>}
                                    {selectedNode.ano && <p className="text-xs text-slate-400">Ano: {selectedNode.ano}</p>}

                                    <div className="mt-4 pt-3 border-t border-slate-800 grid grid-cols-2 gap-2 text-xs">
                                        <div>
                                            <span className="text-[10px] text-slate-400 uppercase block">Citações / Conexões</span>
                                            <span className="font-extrabold text-lg text-emerald-400">{selectedNode.citations || selectedNode.total_refs || selectedNode.val || 1}</span>
                                        </div>
                                        {selectedNode.degree !== undefined && (
                                            <div>
                                                <span className="text-[10px] text-slate-400 uppercase block">Grau</span>
                                                <span className="font-extrabold text-lg text-amber-400">{selectedNode.degree.toFixed(2)}</span>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            ) : (
                                <>
                                    {/* Tabelas Históricas de Autores Pilares (Grau) */}
                                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                        <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                            <Award size={14} className="text-amber-500" />
                                            Autores Pilares (Grau)
                                        </h3>
                                        <div className="space-y-3">
                                            {sortedByDegree.length === 0 ? (
                                                <p className="text-xs text-gray-400">Processando rede...</p>
                                            ) : (
                                                sortedByDegree.map((node, i) => (
                                                    <div 
                                                        key={node.id} 
                                                        onClick={() => setSelectedNode(node)}
                                                        className="flex items-center justify-between p-2.5 bg-slate-50 hover:bg-indigo-50 rounded-lg transition-all cursor-pointer group"
                                                    >
                                                        <div className="flex items-center gap-2">
                                                            <span className="text-[10px] font-black text-indigo-500 w-4">{i+1}.</span>
                                                            <span className="text-xs font-bold text-gray-800 group-hover:text-indigo-900 truncate max-w-[140px]" title={node.name}>
                                                                {node.name}
                                                            </span>
                                                        </div>
                                                        <span className="bg-indigo-100 text-indigo-700 font-extrabold text-[10px] px-2 py-0.5 rounded-md">
                                                            {node.degree !== undefined ? `Grau: ${node.degree.toFixed(2)}` : (node.citations || 1)}
                                                        </span>
                                                    </div>
                                                ))
                                            )}
                                        </div>
                                    </div>

                                    {/* Tabelas Históricas de Pontes Acadêmicas (Betweenness) */}
                                    {networkType === 'co_citation_authors' && (
                                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                            <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                                <Network size={14} className="text-teal-500" />
                                                Pontes Acadêmicas (Betweenness)
                                            </h3>
                                            <div className="space-y-3">
                                                {sortedByBetweenness.length === 0 ? (
                                                    <p className="text-xs text-gray-400">Sem métricas de intermediação.</p>
                                                ) : (
                                                    sortedByBetweenness.map((node, i) => (
                                                        <div 
                                                            key={node.id} 
                                                            onClick={() => setSelectedNode(node)}
                                                            className="flex items-center justify-between p-2.5 bg-slate-50 hover:bg-teal-50 rounded-lg transition-all cursor-pointer group"
                                                        >
                                                            <div className="flex items-center gap-2">
                                                                <span className="text-[10px] font-black text-teal-500 w-4">{i+1}.</span>
                                                                <span className="text-xs font-bold text-gray-800 group-hover:text-teal-900 truncate max-w-[140px]" title={node.name}>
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
                                    )}
                                </>
                            )}

                            {/* Estatísticas Numéricas do Grafo */}
                            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 space-y-3">
                                <h4 className="text-xs font-black text-black uppercase tracking-wider">Estatísticas da Rede</h4>
                                <div className="flex justify-between text-xs py-1.5 border-b border-gray-50">
                                    <span className="text-gray-500">Nós Visíveis</span>
                                    <span className="font-bold text-gray-900">{networkData.nodes.length}</span>
                                </div>
                                <div className="flex justify-between text-xs py-1.5 border-b border-gray-50">
                                    <span className="text-gray-500">Conexões / Arestas</span>
                                    <span className="font-bold text-gray-900">{networkData.links.length}</span>
                                </div>
                                <div className="flex justify-between text-xs py-1.5">
                                    <span className="text-gray-500">Modalidade</span>
                                    <span className="font-bold text-indigo-600 text-[11px] truncate max-w-[140px]">{networkType}</span>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* TAB 2: ANALYTICS & HALF-LIFE VIEW */}
            {activeTab === 'analytics' && (
                <div className="space-y-6 animate-in fade-in duration-300">
                    {loadingAnalytics ? (
                        <div className="bg-white rounded-xl p-12 text-center text-gray-400">
                            <RefreshCw className="animate-spin text-indigo-600 inline mb-3" size={32} />
                            <p className="text-sm font-medium">Calculando meia-vida e métricas cientométricas...</p>
                        </div>
                    ) : !analyticsSummary ? (
                        <div className="bg-white rounded-xl p-12 text-center text-gray-400">
                            <AlertCircle size={40} className="text-gray-300 mx-auto mb-2" />
                            <p className="text-sm font-medium">Dados cientométricos indisponíveis no momento.</p>
                        </div>
                    ) : (
                        <>
                            {/* Key Indicators Cards */}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 flex items-center gap-4">
                                    <div className="p-3 bg-indigo-50 text-indigo-600 rounded-xl">
                                        <Clock size={24} />
                                    </div>
                                    <div>
                                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Meia-Vida Média (Idade da Citação)</span>
                                        <p className="text-2xl font-black text-gray-900">
                                            {analyticsSummary.citation_half_life?.average_age_years || 'N/A'}{' '}
                                            <span className="text-xs font-bold text-gray-400">anos</span>
                                        </p>
                                    </div>
                                </div>

                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 flex items-center gap-4">
                                    <div className="p-3 bg-emerald-50 text-emerald-600 rounded-xl">
                                        <PieChart size={24} />
                                    </div>
                                    <div>
                                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Total de Referências Analisadas</span>
                                        <p className="text-2xl font-black text-gray-900">
                                            {analyticsSummary.total_references?.toLocaleString('pt-BR') || 0}
                                        </p>
                                    </div>
                                </div>

                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 flex items-center gap-4">
                                    <div className="p-3 bg-purple-50 text-purple-600 rounded-xl">
                                        <Building2 size={24} />
                                    </div>
                                    <div>
                                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Mediana de Recência</span>
                                        <p className="text-2xl font-black text-gray-900">
                                            {analyticsSummary.citation_half_life?.median_age_years || 'N/A'}{' '}
                                            <span className="text-xs font-bold text-gray-400">anos</span>
                                        </p>
                                    </div>
                                </div>
                            </div>

                            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                                {/* Distribuição Temporal da Idade das Citações */}
                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                    <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                        <Clock size={14} className="text-indigo-600" />
                                        Distribuição da Idade das Obras Citadas (Obsolescência)
                                    </h3>
                                    <div className="space-y-3">
                                        {analyticsSummary.citation_half_life?.age_distribution.map(item => {
                                            const total = analyticsSummary.total_references || 1;
                                            const pct = Math.round((item.quantidade / total) * 100);
                                            return (
                                                <div key={item.faixa} className="space-y-1">
                                                    <div className="flex justify-between text-xs font-bold">
                                                        <span className="text-gray-700">{item.faixa}</span>
                                                        <span className="text-indigo-600">{item.quantidade} ({pct}%)</span>
                                                    </div>
                                                    <div className="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden">
                                                        <div 
                                                            className="bg-indigo-600 h-2.5 rounded-full transition-all" 
                                                            style={{ width: `${Math.min(100, pct * 2.5)}%` }}
                                                        ></div>
                                                    </div>
                                                </div>
                                            );
                                        })}
                                    </div>
                                </div>

                                {/* Proporção por Tipo de Documento Citado */}
                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                    <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                        <PieChart size={14} className="text-emerald-600" />
                                        Tipos de Obras Citadas (Periódicos, Livros, Teses)
                                    </h3>
                                    <div className="space-y-3">
                                        {analyticsSummary.publication_types?.map(item => {
                                            const total = analyticsSummary.total_references || 1;
                                            const pct = Math.round((item.quantidade / total) * 100);
                                            return (
                                                <div key={item.tipo} className="flex items-center justify-between p-2.5 bg-slate-50 rounded-lg">
                                                    <span className="text-xs font-bold text-gray-800">{item.tipo}</span>
                                                    <span className="bg-emerald-100 text-emerald-700 font-extrabold text-[10px] px-2 py-0.5 rounded-md">
                                                        {item.quantidade} citações ({pct}%)
                                                    </span>
                                                </div>
                                            );
                                        })}
                                    </div>
                                </div>
                            </div>

                            {/* Ranking de Meia-Vida Bibliográfica por PPG */}
                            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                    <Award size={14} className="text-amber-500" />
                                    Idade Média da Citação por Programa de Pós-Graduação (PPG)
                                </h3>
                                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
                                    {analyticsSummary.citation_half_life?.ppg_half_life.map((item, idx) => (
                                        <div key={idx} className="p-3 bg-slate-50 rounded-xl border border-gray-100 flex items-center justify-between">
                                            <div>
                                                <span className="text-xs font-bold text-gray-900 block truncate max-w-[180px]" title={item.ppg}>{item.ppg}</span>
                                                <span className="text-[10px] text-gray-400">{item.total_citacoes} citações analisadas</span>
                                            </div>
                                            <span className="bg-indigo-100 text-indigo-700 font-black text-xs px-2.5 py-1 rounded-lg whitespace-nowrap">
                                                {item.idade_media} anos
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </>
                    )}
                </div>
            )}

            {/* TAB 3: CITATIONS LIST */}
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
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest">Autor Citado</th>
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest">Título da Obra</th>
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest text-center">Ano</th>
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest">Tipo</th>
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest">Universidade</th>
                                        <th className="p-4 text-[10px] font-black text-black uppercase tracking-widest">Origem do Acervo</th>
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

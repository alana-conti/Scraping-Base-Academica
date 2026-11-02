import React, { useState, useEffect, useMemo, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import {
    BookOpen, Network, Search, AlertCircle, Sparkles,
    RefreshCw, Award, Download, Clock, Layers, X, PieChart, Building2,
    Sliders, Info, FileText, Camera
} from 'lucide-react';
import {
    getCitationNetwork, getCitationsList, getCitationAnalyticsSummary, exportCitationNetwork
} from '../services/api';

const WORK_TYPE_LEGEND = [
    { type: 'Livro', label: 'Livro', color: '#f59e0b' },
    { type: 'Artigo de Periódico', label: 'Artigo de periódico', color: '#3b82f6' },
    { type: 'Capítulo de Livro', label: 'Capítulo de livro', color: '#8b5cf6' },
    { type: 'Dissertação/Tese', label: 'Dissertação / tese', color: '#14b8a6' },
    { type: 'Trabalho em Congresso/Anais', label: 'Congresso / anais', color: '#f43f5e' },
    { type: 'Outros', label: 'Outros', color: '#64748b' },
];

const CitationsAnalysis = ({ filters, refreshKey, listOnly = false, listPageSize = 15, showHeader = true }) => {
    const [activeTab, setActiveTab] = useState(listOnly ? 'list' : 'network'); // 'network' | 'analytics' | 'list'
    const [networkType, setNetworkType] = useState('publication_reference_bipartite'); // Rede inicial: Trabalhos ↔ Referências
    const [jaccardThreshold, setJaccardThreshold] = useState(0.05);
    const [minCoCitation, setMinCoCitation] = useState(2);
    const [limitNodes, setLimitNodes] = useState(25); // Padrão de nós ou trabalhos
    const [refsPerPub, setRefsPerPub] = useState(5); // Seleção da quantia de referências por trabalho

    // Controles de Visualização dos Nós e Física D3
    const [nodeScale, setNodeScale] = useState(0.6); // Nós menores por padrão
    const [repulsionForce, setRepulsionForce] = useState(-140); // Força equilibrada
    const [showExplanation, setShowExplanation] = useState(true);

    // Network state
    const [networkData, setNetworkData] = useState({ nodes: [], links: [], performanceMode: false });
    const [loadingNetwork, setLoadingNetwork] = useState(false);
    const [selectedNode, setSelectedNode] = useState(null);
    const [requestError, setRequestError] = useState('');
    const [hiddenWorkTypes, setHiddenWorkTypes] = useState([]);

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
        university: '',
        citingPublication: ''
    });

    const fgRef = useRef();

    const visibleNetworkData = useMemo(() => {
        if (networkType !== 'co_citation_works' || hiddenWorkTypes.length === 0) {
            return networkData;
        }

        const visibleNodes = networkData.nodes.filter(
            node => !hiddenWorkTypes.includes(node.pub_type)
        );
        const visibleNodeIds = new Set(visibleNodes.map(node => node.id));
        const visibleLinks = networkData.links.filter(link => {
            const sourceId = typeof link.source === 'object' ? link.source.id : link.source;
            const targetId = typeof link.target === 'object' ? link.target.id : link.target;
            return visibleNodeIds.has(sourceId) && visibleNodeIds.has(targetId);
        });

        return { ...networkData, nodes: visibleNodes, links: visibleLinks };
    }, [networkData, networkType, hiddenWorkTypes]);

    const toggleWorkType = (documentType) => {
        setHiddenWorkTypes(current => current.includes(documentType)
            ? current.filter(type => type !== documentType)
            : [...current, documentType]);
        setSelectedNode(current => current?.pub_type === documentType ? null : current);
    };

    // Configura a física D3 no ForceGraph2D para manter os clusters centralizados e sem dispersão excessiva
    useEffect(() => {
        if (fgRef.current && visibleNetworkData.nodes.length > 0 && !visibleNetworkData.performanceMode) {
            fgRef.current.d3Force('charge').strength(repulsionForce);
            fgRef.current.d3ReheatSimulation();
        }
    }, [repulsionForce, visibleNetworkData, nodeScale]);

    useEffect(() => {
        if (fgRef.current && visibleNetworkData.performanceMode && visibleNetworkData.nodes.length > 0) {
            const frame = requestAnimationFrame(() => fgRef.current.zoomToFit(0, 32));
            return () => cancelAnimationFrame(frame);
        }
    }, [visibleNetworkData]);

    // Fetch network data
    const fetchNetwork = async () => {
        setLoadingNetwork(true);
        setRequestError('');
        try {
            const data = await getCitationNetwork({
                networkType,
                limitNodes,
                refsPerPub,
                jaccardThreshold,
                minCoCitation: ['co_citation_authors', 'co_citation_works'].includes(networkType) && limitNodes >= 9999
                    ? minCoCitation
                    : 1,
                ppg: filters?.ppg,
                university: filters?.university,
                region: filters?.region
            });
            if (data && data.nodes) {
                setNetworkData({
                    nodes: data.nodes.map(n => ({
                        ...n,
                        // Tamanho do raio compacto e bem delimitado
                        val: n.val || Math.max(2, Math.log2((n.citations || 1) + 1) * 2.2)
                    })),
                    links: data.links || [],
                    performanceMode: data.performance_mode === 'overview',
                    communityMetadata: data.community_metadata || null
                });
            }
        } catch (error) {
            console.error("Erro ao carregar rede cientométrica:", error);
            setRequestError('Não foi possível carregar a rede de citações. Tente novamente.');
        } finally {
            setLoadingNetwork(false);
        }
    };

    // Fetch analytics summary
    const fetchAnalytics = async () => {
        setLoadingAnalytics(true);
        setRequestError('');
        try {
            const data = await getCitationAnalyticsSummary({
                ppg: filters?.ppg || undefined,
                university: filters?.university || undefined,
                region: filters?.region || undefined
            });
            setAnalyticsSummary(data);
        } catch (error) {
            console.error("Erro ao carregar painel cientométrico:", error);
            setRequestError('Não foi possível carregar os indicadores de referências. Tente novamente.');
        } finally {
            setLoadingAnalytics(false);
        }
    };

    // Fetch citations list
    const fetchCitationsList = async (page = 1) => {
        setLoadingList(true);
        setRequestError('');
        try {
            const data = await getCitationsList(page, listPageSize, {
                ...listFilters,
                author: listFilters.author.trim(),
                title: listFilters.title.trim(),
                year: listFilters.year ? parseInt(listFilters.year) : null,
                university: listFilters.university.trim(),
                citingPublication: listFilters.citingPublication.trim(),
                citingPpg: filters?.ppg,
                citingUniversity: filters?.university,
                citingRegion: filters?.region
            });
            setCitations(data.items || []);
            setTotalCitations(data.total || 0);
        } catch (error) {
            console.error("Erro ao carregar lista de referências:", error);
            setRequestError('Não foi possível carregar a lista de referências. Tente novamente.');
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
    }, [activeTab, networkType, jaccardThreshold, minCoCitation, limitNodes, refsPerPub, citationsPage, refreshKey, filters]);

    const handleSearchSubmit = (e) => {
        e.preventDefault();
        setCitationsPage(1);
        fetchCitationsList(1);
    };

    const handleExportGexf = () => {
        exportCitationNetwork({
            networkType,
            format: 'gexf',
            limitNodes,
            refsPerPub,
            jaccardThreshold,
            minCoCitation: ['co_citation_authors', 'co_citation_works'].includes(networkType) && limitNodes >= 9999
                ? minCoCitation
                : 1,
            ppg: filters?.ppg,
            university: filters?.university,
            region: filters?.region
        });
    };

    // Exportar visualização como Imagem PNG para o trabalho acadêmico
    const handleExportPng = () => {
        if (fgRef.current) {
            const canvas = document.querySelector('.force-graph-container canvas') || document.querySelector('canvas');
            if (canvas) {
                const link = document.createElement('a');
                link.download = `rede_cientometrica_${networkType}_${new Date().toISOString().slice(0, 10)}.png`;
                const flat = document.createElement('canvas');
                flat.width = canvas.width;
                flat.height = canvas.height;
                const ctx = flat.getContext('2d');
                ctx.fillStyle = '#ffffff';
                ctx.fillRect(0, 0, flat.width, flat.height);
                ctx.drawImage(canvas, 0, 0);
                link.href = flat.toDataURL('image/png');
                link.click();
            } else {
                alert("Não foi possível capturar a imagem do grafo. Tente novamente após o carregamento.");
            }
        }
    };

    // Métricas históricas da rede de autores (Pilares e Pontes)
    const sortedByDegree = [...visibleNetworkData.nodes]
        .sort((a, b) => networkType === 'co_citation_works'
            ? (b.citations || 0) - (a.citations || 0)
            : (b.degree !== undefined ? b.degree - a.degree : (b.citations || 0) - (a.citations || 0)))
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
                "Cores (Clusters): Comunidades identificadas por Louvain ponderado (resolução 1,0; semente 42).",
                "Conexões: Unem autores co-citados nos mesmos trabalhos do acervo.",
                "Opção Sem Limite: Escolha 'Exibir Todos os Nós' para visualizar a rede inteira sem cortes."
            ]
        },
        publication_reference_bipartite: {
            title: "Grafo Bipartido Misto (Trabalhos ↔ Referências Citadas)",
            summary: "Exibe as ligações diretas entre trabalhos do acervo e suas bibliografias com controle por referências mais próximas.",
            details: [
                "Nós Azuis (#6366f1): Teses e dissertações do acervo (mantêm a cor azul normal em todos os casos).",
                "Nós Verdes (#10b981): Referências bibliográficas citadas por esses trabalhos.",
                "Traço vermelho (#ef4444): somente indica uma citação interna entre teses ou dissertações que já estão cadastradas no banco; ambos os nós permanecem azuis.",
                "Referências por Trabalho: Escolha exatamente a quantia de referências (1, 3, 5, 10, 15 ou Todas) enviadas por cada trabalho."
            ]
        },
        bibliographic_coupling_ppgs: {
            title: "Rede de Acoplamento Bibliográfico entre PPGs",
            summary: "Mapeia o alinhamento metodológico entre Programas de Pós-Graduação com base nas citações em comum.",
            details: [
                "Nós Roxos (#8b5cf6): Representam os PPGs no formato SIGLA_PPG (SIGLA_UNIVERSIDADE).",
                "Arestas: Calculadas via Índice de Jaccard sobre o conjunto de referências compartilhadas.",
                "Filtro de Jaccard & Todos os Nós: Ajuste o limiar ou exiba todos os programas do acervo."
            ]
        },
        co_citation_works: {
            title: "Grafo de Co-citação de Obras e Livros",
            summary: "Mapeia títulos específicos de livros e artigos de periódicos citados conjuntamente.",
            details: [
                "Cores: diferenciam livros, artigos, capítulos, teses, anais e outros documentos; clique na legenda para filtrar.",
                "Conexões: Unem obras que costumam fundamentar metodologicamente os mesmos trabalhos.",
                "Visão geral: preserva todos os títulos e mostra apenas co-citações recorrentes, sem simulação de forças."
            ]
        }
    };

    const currentDescription = graphDescriptions[networkType] || graphDescriptions.co_citation_authors;

    return (
        <div className="space-y-6 animate-in fade-in duration-300">
            {/* Header com Abas Modernas (Glassmorphism e gradiente) */}
            {showHeader && <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 flex flex-col lg:flex-row items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-xl">
                        <BookOpen size={24} />
                    </div>
                    <div>
                        <h2 className="text-lg font-black text-gray-900">
                            {listOnly ? 'Consulta de Referências Bibliográficas' : 'Análise de Referências Bibliográficas'}
                        </h2>
                        <p className="text-xs text-gray-500">
                            {listOnly
                                ? 'Tabela completa, paginada e filtrável das ocorrências de citação do acervo.'
                                : 'Mapeamento cientométrico das referências extraídas de teses e dissertações do acervo.'}
                        </p>
                    </div>
                </div>

                {/* Abas */}
                {!listOnly && <div className="flex bg-gray-100 p-1 rounded-xl gap-1">
                    <button
                        onClick={() => setActiveTab('network')}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${activeTab === 'network'
                            ? 'bg-white text-indigo-600 shadow-sm'
                            : 'text-gray-500 hover:text-gray-900'
                            }`}
                    >
                        <Network size={14} />
                        <span>Redes de Citação</span>
                    </button>

                    <button
                        onClick={() => setActiveTab('analytics')}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition-all ${activeTab === 'analytics'
                            ? 'bg-white text-indigo-600 shadow-sm'
                            : 'text-gray-500 hover:text-gray-900'
                            }`}
                    >
                        <Clock size={14} />
                        <span>Painel &amp; Idade das Referências</span>
                    </button>

                </div>}
            </div>}

            {requestError && (
                <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
                    <span>{requestError}</span>
                    <button
                        onClick={() => {
                            if (activeTab === 'network') fetchNetwork();
                            if (activeTab === 'analytics') fetchAnalytics();
                            if (activeTab === 'list') fetchCitationsList(citationsPage);
                        }}
                        className="font-black underline"
                    >
                        Tentar novamente
                    </button>
                </div>
            )}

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

                                {networkType === 'publication_reference_bipartite' ? (
                                    <>
                                        <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                            <span className="text-[10px] font-bold text-gray-500 uppercase">Trabalhos:</span>
                                            <select
                                                value={limitNodes}
                                                onChange={(e) => setLimitNodes(parseInt(e.target.value))}
                                                className="text-xs p-1.5 border border-gray-200 rounded-lg bg-slate-50 font-bold"
                                            >
                                                <option value={10}>10 trabalhos</option>
                                                <option value={25}>25 trabalhos</option>
                                                <option value={50}>50 trabalhos</option>
                                                <option value={100}>100 trabalhos</option>
                                                <option value={9999}>Todos os Trabalhos (Sem Limite)</option>
                                            </select>
                                        </div>

                                        <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                            <span className="text-[10px] font-bold text-gray-500 uppercase">Refs. por Trabalho:</span>
                                            <select
                                                value={refsPerPub}
                                                onChange={(e) => setRefsPerPub(parseInt(e.target.value))}
                                                className="text-xs p-1.5 border border-indigo-200 rounded-lg bg-indigo-50 text-indigo-900 font-extrabold"
                                            >
                                                <option value={1}>1 por trabalho</option>
                                                <option value={3}>3 por trabalho</option>
                                                <option value={5}>5 por trabalho (Padrão)</option>
                                                <option value={10}>10 por trabalho</option>
                                                <option value={15}>15 por trabalho</option>
                                                <option value={9999}>Todas as Referências</option>
                                            </select>
                                        </div>
                                    </>
                                ) : (
                                    <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                        <span className="text-[10px] font-bold text-gray-500 uppercase">Nó(s):</span>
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
                                            <option value={9999}>
                                                {networkType === 'co_citation_authors'
                                                    ? 'Todos os autores (visão geral)'
                                                    : networkType === 'co_citation_works'
                                                        ? 'Todas as obras (visão geral)'
                                                        : 'Exibir Todos os Nós (Sem Limite)'}
                                            </option>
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

                                {['co_citation_authors', 'co_citation_works'].includes(networkType) && limitNodes >= 9999 && (
                                    <div className="flex items-center gap-2 border-l border-gray-200 pl-3">
                                        <span className="text-[10px] font-bold text-gray-500 uppercase">Co-citações mínimas:</span>
                                        <input
                                            type="range"
                                            min="1"
                                            max="5"
                                            step="1"
                                            value={minCoCitation}
                                            onChange={(e) => setMinCoCitation(parseInt(e.target.value))}
                                            className="w-20 accent-indigo-600 cursor-pointer"
                                        />
                                        <span className="text-xs font-mono font-bold text-indigo-600">{minCoCitation}×</span>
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
                                    title="Baixar a imagem do grafo em formato PNG para inclusão no trabalho escrito"
                                >
                                    <Camera size={14} />
                                    <span>Baixar PNG</span>
                                </button>
                                <button
                                    onClick={handleExportGexf}
                                    className="flex items-center gap-1.5 px-3 py-2 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold transition-all shadow-sm"
                                    title="Exportar em formato XML GEXF para Gephi ou VOSviewer"
                                >
                                    <Download size={14} />
                                    <span>Exportar Gephi (.gexf)</span>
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
                            <span className="text-[10px] text-gray-400 italic">
                                {['co_citation_authors', 'co_citation_works'].includes(networkType) && limitNodes >= 9999
                                    ? `Visão geral: todos os ${networkType === 'co_citation_authors' ? 'autores' : 'títulos'}, com arestas filtradas e sem simulação de forças.`
                                    : "Dica: Escolha 'Exibir Todos' se desejar carregar a base completa sem amostragem."}
                            </span>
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
                                    {networkData.performanceMode ? 'Visão Geral Otimizada' : 'Visualização Bidimensional Interativa'}
                                </span>
                            </div>

                            {loadingNetwork ? (
                                <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
                                    <RefreshCw className="animate-spin text-indigo-600 mb-3" size={32} />
                                    <p className="text-sm font-medium">Renderizando grafo cientométrico...</p>
                                </div>
                            ) : visibleNetworkData.nodes.length === 0 ? (
                                <div className="flex-1 flex flex-col items-center justify-center text-gray-400 p-8 text-center">
                                    <AlertCircle size={40} className="text-gray-300 mb-2" />
                                    <p className="text-sm font-medium">Nenhum nó encontrado para os filtros selecionados.</p>
                                    <p className="text-xs text-gray-400 mt-1 max-w-sm">Tente ajustar o limiar de Jaccard ou a modalidade da rede.</p>
                                </div>
                            ) : (
                                <div className="flex-1 rounded-lg overflow-hidden border border-gray-100 bg-slate-50 relative mt-8 force-graph-container">
                                    <ForceGraph2D
                                        ref={fgRef}
                                        graphData={visibleNetworkData}
                                        nodeLabel={n => `${n.name}${n.pub_type ? ` — ${n.pub_type}` : ''} ${n.ppg ? `[${n.ppg}]` : ''} ${n.autor ? `(${n.autor})` : ''}`}
                                        nodeColor={n => n.color || '#6366f1'}
                                        nodeVal={n => networkData.performanceMode
                                            ? Math.max(0.5, Math.min(1.6, (n.val || 3) * nodeScale * 0.45))
                                            : Math.max(1.8, (n.val || 3) * nodeScale)}
                                        linkColor={link => link.color || '#cbd5e1'}
                                        linkWidth={link => networkData.performanceMode
                                            ? 0.35
                                            : (link.type === 'internal_citation' ? 1.3 : Math.min(4, Math.max(0.8, (link.weight || 1) * 0.6)))}
                                        width={620}
                                        height={480}
                                        cooldownTicks={networkData.performanceMode ? 0 : 160}
                                        enableNodeDrag={!networkData.performanceMode}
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

                            {/* Legenda Dinâmica Minimalista e Padronizada */}
                            <div className="mt-3 text-xs text-gray-600 flex flex-wrap items-center justify-between gap-3 bg-slate-50/80 px-3.5 py-2.5 rounded-xl border border-gray-100 shadow-2xs">
                                <div className="flex flex-wrap items-center gap-4">
                                    <span className="font-bold text-gray-800 uppercase tracking-wider text-[10px]">Legenda:</span>
                                    {networkType === 'publication_reference_bipartite' && (
                                        <>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-2.5 h-2.5 rounded-full bg-[#6366f1] ring-2 ring-indigo-100"></span>
                                                Trabalhos do Acervo
                                            </span>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-2.5 h-2.5 rounded-full bg-[#10b981] ring-2 ring-emerald-100"></span>
                                                Referências Externas
                                            </span>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-4 h-0.5 rounded bg-[#ef4444]"></span>
                                                Citação Direta (Entre o Acervo)
                                            </span>
                                        </>
                                    )}
                                    {networkType === 'co_citation_authors' && (
                                        <>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-2.5 h-2.5 rounded-full bg-[#6366f1]"></span> Cluster A
                                            </span>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-2.5 h-2.5 rounded-full bg-[#10b981]"></span> Cluster B
                                            </span>
                                            <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                                <span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b]"></span> Cluster C
                                            </span>
                                        </>
                                    )}
                                    {networkType === 'bibliographic_coupling_ppgs' && (
                                        <span className="flex items-center gap-2 text-[11px] font-semibold text-gray-700">
                                            <span className="w-2.5 h-2.5 rounded-full bg-[#8b5cf6] ring-2 ring-purple-100"></span>
                                            PPG (Universidade)
                                        </span>
                                    )}
                                    {networkType === 'co_citation_works' && (
                                        <div className="flex flex-wrap items-center gap-2">
                                            {WORK_TYPE_LEGEND.map(item => {
                                                const isActive = !hiddenWorkTypes.includes(item.type);
                                                return (
                                                    <button
                                                        key={item.type}
                                                        type="button"
                                                        onClick={() => toggleWorkType(item.type)}
                                                        aria-pressed={isActive}
                                                        title={`${isActive ? 'Ocultar' : 'Exibir'} ${item.label}`}
                                                        className={`flex items-center gap-1.5 rounded-lg px-2 py-1 text-[11px] font-medium transition-all ${isActive ? 'bg-white text-gray-700 border border-gray-200 shadow-2xs' : 'text-gray-400 line-through bg-gray-100/60 border border-transparent'}`}
                                                    >
                                                        <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }}></span>
                                                        {item.label}
                                                    </button>
                                                );
                                            })}
                                        </div>
                                    )}
                                </div>

                                {/* Descritivo Secundário Discreto */}
                                {networkType === 'co_citation_authors' && (
                                    <span className="text-[10px] text-gray-400 font-medium">Comunidades Louvain ponderadas</span>
                                )}
                                {networkType === 'bibliographic_coupling_ppgs' && (
                                    <span className="text-[10px] text-gray-400 font-medium">Formato: SIGLA_PPG (UNIVERSIDADE)</span>
                                )}
                                {networkType === 'co_citation_works' && hiddenWorkTypes.length > 0 && (
                                    <button
                                        type="button"
                                        onClick={() => setHiddenWorkTypes([])}
                                        className="text-[11px] font-bold text-indigo-600 hover:text-indigo-800 transition-colors"
                                    >
                                        Exibir todos
                                    </button>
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
                                        {selectedNode.pub_type || selectedNode.category || selectedNode.type || 'Nó'}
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
                                            {networkType === 'co_citation_works' ? 'Obras mais citadas' : 'Autores Pilares (Grau)'}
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
                                                            <span className="text-[10px] font-black text-indigo-500 w-4">{i + 1}.</span>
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
                                    {networkType === 'co_citation_authors' && !networkData.performanceMode && (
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
                                                                <span className="text-[10px] font-black text-teal-500 w-4">{i + 1}.</span>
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

            {/* TAB 2: REFERENCE AGE & ANALYTICS VIEW */}
            {activeTab === 'analytics' && (
                <div className="space-y-6 animate-in fade-in duration-300">
                    {loadingAnalytics ? (
                        <div className="bg-white rounded-xl p-12 text-center text-gray-400">
                            <RefreshCw className="animate-spin text-indigo-600 inline mb-3" size={32} />
                            <p className="text-sm font-medium">Calculando idade das referências e métricas cientométricas...</p>
                        </div>
                    ) : !analyticsSummary ? (
                        <div className="bg-white rounded-xl p-12 text-center text-gray-400">
                            <AlertCircle size={40} className="text-gray-300 mx-auto mb-2" />
                            <p className="text-sm font-medium">Dados cientométricos indisponíveis no momento.</p>
                        </div>
                    ) : (
                        <>
                            <div className="bg-slate-50 border border-slate-200/80 rounded-xl shadow-sm p-4">
                                <div className="flex items-start gap-3">
                                    <div className="p-2 bg-white border border-slate-200 rounded-lg text-black shrink-0 mt-0.5 shadow-sm">
                                        <Info size={18} />
                                    </div>
                                    <div className="space-y-1.5 text-xs">
                                        <h3 className="font-black text-sm text-black tracking-tight">Como interpretar o painel de idade das referências</h3>
                                        <p className="text-gray-600 leading-relaxed font-medium">
                                            O painel mede a idade das obras no momento em que foram citadas: ano da publicação do acervo menos o ano identificado na referência. Cada ocorrência de citação é contabilizada, inclusive quando a mesma obra é reutilizada por diferentes trabalhos.
                                        </p>
                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-2 border-t border-slate-200/60 text-[11px] text-gray-700">
                                            <div className="flex items-start gap-1.5">
                                                <span className="text-black font-black">•</span>
                                                <span><strong>Média e mediana:</strong> valores menores indicam bibliografia mais recente; a mediana reduz o efeito de referências muito antigas.</span>
                                            </div>
                                            <div className="flex items-start gap-1.5">
                                                <span className="text-black font-black">•</span>
                                                <span><strong>Distribuição:</strong> apresenta apenas idades válidas entre 0 e 100 anos; citações sem ano não entram nesse cálculo.</span>
                                            </div>
                                            <div className="flex items-start gap-1.5">
                                                <span className="text-black font-black">•</span>
                                                <span><strong>Tipos e instituições:</strong> mostram a composição das fontes que fundamentam o recorte selecionado.</span>
                                            </div>
                                            <div className="flex items-start gap-1.5">
                                                <span className="text-black font-black">•</span>
                                                <span><strong>PPGs:</strong> o comparativo é exibido somente para programas com pelo menos três citações datadas.</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Key Indicators Cards */}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 flex items-center gap-4">
                                    <div className="p-3 bg-indigo-50 text-indigo-600 rounded-xl">
                                        <Clock size={24} />
                                    </div>
                                    <div>
                                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Idade Média das Referências</span>
                                        <p className="text-2xl font-black text-gray-900">
                                            {analyticsSummary.citation_age?.average_age_years || 'N/A'}{' '}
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
                                        <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Idade Mediana das Referências (P50)</span>
                                        <p className="text-2xl font-black text-gray-900">
                                            {analyticsSummary.citation_age?.median_age_years || 'N/A'}{' '}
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
                                        {analyticsSummary.citation_age?.age_distribution.map(item => {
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

                            {/* Idade média das referências por PPG */}
                            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
                                <h3 className="text-xs font-black text-black uppercase tracking-widest mb-4 flex items-center gap-2">
                                    <Award size={14} className="text-amber-500" />
                                    Idade Média da Citação por Programa de Pós-Graduação (PPG)
                                </h3>
                                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
                                    {analyticsSummary.citation_age?.ppg_reference_age.map((item, idx) => (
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

            {/* Consulta tabular exclusiva da página Referências. */}
            {listOnly && activeTab === 'list' && (
                <div data-testid="citations-list" className="space-y-6">
                    {/* Advanced Search Form */}
                    <form data-testid="citations-filters" onSubmit={handleSearchSubmit} className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4 items-end">
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Autor Citado</label>
                            <input
                                data-testid="citations-filter-author"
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
                                data-testid="citations-filter-title"
                                type="text"
                                placeholder="Filtrar por título..."
                                value={listFilters.title}
                                onChange={e => setListFilters(prev => ({ ...prev, title: e.target.value }))}
                                className="w-full text-xs p-2.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-slate-50"
                            />
                        </div>
                        <div className="space-y-1">
                            <label className="text-[10px] font-black text-gray-400 uppercase tracking-wider">Publicação Citante</label>
                            <input
                                type="text"
                                placeholder="Título da tese/dissertação..."
                                value={listFilters.citingPublication}
                                onChange={e => setListFilters(prev => ({ ...prev, citingPublication: e.target.value }))}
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
                            data-testid="citations-search-button"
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
                                            <tr key={c.id} data-testid="citation-row" className="hover:bg-slate-50/80 transition-all">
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
                                        Pág. {citationsPage} de {Math.ceil(totalCitations / listPageSize)}
                                    </span>
                                    <button
                                        disabled={citationsPage * listPageSize >= totalCitations}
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

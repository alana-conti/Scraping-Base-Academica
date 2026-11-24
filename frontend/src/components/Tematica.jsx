import React, { useState, useEffect, useMemo } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import { getThematicData, getClusters } from '../services/api';
import Card from './Card';
import Spinner from './Spinner';
import MetricasLSA from './MetricasLSA';
import { Share2, Info, Maximize2, Move3d, ChevronDown, ChevronUp, HelpCircle, Layers, Globe, Star, Users, Filter, Sparkles, Database } from 'lucide-react';


const Plot = createPlotlyComponent(Plotly);

const Tematica = ({ filters, engine = 'ai', dataset = 'completo' }) => {
    const [rawData, setRawData] = useState([]);
    const [clusterMapping, setClusterMapping] = useState({});
    const [loading, setLoading] = useState(true);
    const [clusteringLoading, setClusteringLoading] = useState(false);
    const [viewMode, setViewMode] = useState('ppg'); // 'ppg', 'regiao', 'nota', 'clusters'
    const [clusterK, setClusterK] = useState(5);
    const [showExplanation, setShowExplanation] = useState(false);

    // Filtros Locais (Específicos para o componente de Temática)
    const [localFilters, setLocalFilters] = useState({ nota: '', regiao: '' });

    useEffect(() => {
        const controller = new AbortController();
        const fetchData = async () => {
            setLoading(true);
            try {
                const data = await getThematicData(dataset, {
                    university: filters.university || undefined,
                    ppg: filters.ppg || undefined,
                    // engine fora: a resposta traz coordenadas TF-IDF e IA juntas, trocar motor não refaz o fetch
                    signal: controller.signal,
                });
                if (!controller.signal.aborted) setRawData(data);
            } catch (error) {
                if (controller.signal.aborted || error?.code === 'ERR_CANCELED' || error?.name === 'CanceledError') return;
                console.error("Erro ao buscar dados temáticos:", error);
            } finally {
                if (!controller.signal.aborted) setLoading(false);
            }
        };
        fetchData();
        return () => controller.abort();
    }, [dataset, filters.university, filters.ppg]);

    // Buscar clusters quando o K muda, o modo muda, os filtros mudam, o motor muda ou o dataset muda
    useEffect(() => {
        if (viewMode === 'clusters') {
            const fetchClusters = async () => {
                setClusteringLoading(true);
                try {
                    const mapping = await getClusters(clusterK, filters.university, filters.ppg, engine, dataset);
                    setClusterMapping(mapping);
                } catch (error) {
                    console.error("Erro ao buscar clusters:", error);
                } finally {
                    setClusteringLoading(false);
                }
            };
            fetchClusters();
        }
    }, [viewMode, clusterK, filters.university, filters.ppg, engine, dataset]);

    // Mapeamentos de Cores
    const ppgColors = useMemo(() => {
        const uniquePPGs = [...new Set(rawData.map(d => `${d.universidade}/${d.sigla}`))];
        const colorPalette = ['#636EFA', '#EF553B', '#00CC96', '#AB63FA', '#FFA15A', '#19D3F3', '#FF6692', '#B6E880', '#FF97FF', '#FECB52', '#0d0887', '#46039f', '#7201a8', '#9c179e', '#bd3786', '#d8576b', '#ed7953', '#fb9f3a', '#fdca26', '#f0f921'];
        const mapping = {};
        uniquePPGs.forEach((ppgKey, i) => mapping[ppgKey] = colorPalette[i % colorPalette.length]);
        return mapping;
    }, [rawData]);

    const regionColors = {
        'NORTE': '#0055d4',
        'NORDESTE': '#ff8c00',
        'CENTRO-OESTE': '#00a86b',
        'SUDESTE': '#d11141',
        'SUL': '#6a0dad',
        'N/A': '#d1d5db'
    };

    const notaColors = {
        '3': '#0055d4',
        '4': '#ff8c00',
        '5': '#00a86b',
        '6': '#d11141',
        '7': '#6a0dad',
        'N/A': '#d1d5db'
    };

    const clusterColors = ['#0055d4', '#ff8c00', '#00a86b', '#d11141', '#6a0dad', '#bc5090', '#2f4f4f'];

    // Opções únicas para filtros locais
    const availableRegions = useMemo(() => [...new Set(rawData.map(d => d.regiao).filter(Boolean))].sort(), [rawData]);
    const availableNotas = useMemo(() => [...new Set(rawData.map(d => d.nota_capes).filter(Boolean))].sort(), [rawData]);

    // Aplicar filtros locais + engine (university/ppg já filtrados server-side via ?university=&ppg= — fallback client mantido)
    const filteredData = useMemo(() => {
        return rawData.filter(item => {
            const matchesUniv = !filters.university || item.universidade === filters.university;
            const matchesPpg = !filters.ppg || item.programa === filters.ppg;
            const matchesLocalReg = !localFilters.regiao || item.regiao === localFilters.regiao;
            const matchesLocalNota = !localFilters.nota || String(item.nota_capes) === String(localFilters.nota);

            // Se o motor for IA, garantir que o item tenha dados de IA
            if (engine === 'ai' && (!item.x_ia && !item.y_ia && !item.z_ia)) return false;

            return matchesUniv && matchesPpg && matchesLocalReg && matchesLocalNota;
        });
    }, [rawData, filters, localFilters, engine]);

    // Preparar dados para o Plotly
    const plotData = useMemo(() => {
        if (filteredData.length === 0) return [];

        const groups = {};
        let getGroupKey, getGroupName, getColors;

        if (viewMode === 'ppg') {
            getGroupKey = (d) => `${d.universidade}/${d.sigla}`;
            getGroupName = (key) => key;
            getColors = ppgColors;
        } else if (viewMode === 'regiao') {
            getGroupKey = (d) => d.regiao || 'N/A';
            getGroupName = (key) => `Região ${key}`;
            getColors = regionColors;
        } else if (viewMode === 'nota') {
            getGroupKey = (d) => d.nota_capes || 'N/A';
            getGroupName = (key) => `Nota ${key}`;
            getColors = notaColors;
        } else if (viewMode === 'clusters') {
            getGroupKey = (d) => clusterMapping[d.id] ?? 'unclustered';
            getGroupName = (key) => key === 'unclustered' ? 'Não Agrupado' : `Cluster ${parseInt(key) + 1}`;
            getColors = clusterColors;
        }

        filteredData.forEach(d => {
            const key = getGroupKey(d);
            if (!groups[key]) groups[key] = [];
            groups[key].push(d);
        });

        return Object.entries(groups).map(([key, points]) => ({
            name: getGroupName(key),
            x: points.map(d => engine === 'ai' ? d.x_ia : d.x),
            y: points.map(d => engine === 'ai' ? d.y_ia : d.y),
            z: points.map(d => engine === 'ai' ? d.z_ia : d.z),
            mode: 'markers',
            type: 'scatter3d',
            marker: {
                size: 3.5,
                color: Array.isArray(getColors) ? getColors[key % getColors.length] : getColors[key],
                opacity: 0.8
            },
            text: points.map(d => {
                const sim = engine === 'ai' ? d.similaridade_ia : d.similaridade;
                return `<span style="font-size: 10px;"><b>${d.titulo}</b><br>Universidade: ${d.universidade}<br>Programa: ${d.programa}<br>Nota: ${d.nota_capes} | Região: ${d.regiao}<br>Similaridade (${engine.toUpperCase()}): ${parseFloat(sim || 0).toFixed(4)}</span>`;
            }),
            hoverinfo: 'text',
            hoverlabel: { font: { size: 10 }, bgcolor: 'white', bordercolor: Array.isArray(getColors) ? getColors[key % getColors.length] : getColors[key] }
        }));
    }, [filteredData, ppgColors, regionColors, notaColors, viewMode, clusterMapping, clusterColors, engine]);

    const layout = {
        autosize: true,
        height: 600,
        margin: { l: 0, r: 0, b: 80, t: 0 },
        scene: {
            xaxis: { title: 'X', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
            yaxis: { title: 'Y', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
            zaxis: { title: 'Z', showgrid: true, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
            camera: { eye: { x: 1.25, y: 1.25, z: 1.25 } }
        },
        legend: {
            orientation: 'h',
            yanchor: 'top',
            y: -0.05,
            xanchor: 'center',
            x: 0.5,
            font: { size: 9 },
            bgcolor: 'rgba(255,255,255,0.5)',
        },
        paper_bgcolor: '#ffffff',
        plot_bgcolor: '#ffffff',
    };

    const ViewButton = ({ mode, label, icon: Icon, activeColor }) => (
        <button
            onClick={() => setViewMode(mode)}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-[10px] font-black uppercase tracking-widest transition-all ${viewMode === mode ? `${activeColor} text-white shadow-md` : 'bg-gray-100 text-gray-400 hover:bg-gray-200'}`}
        >
            <Icon size={14} />
            <span>{label}</span>
        </button>
    );

    // Spinner de tela cheia só no 1º carregamento: recarregar sem desmontar mantém MetricasLSA/Plotly montados
    if (loading && rawData.length === 0) return <Spinner className="py-20" />;

    return (
        <div className="space-y-6" data-testid="tematica-root">
            <Card title={
                <div className="flex flex-col gap-4 w-full">
                    <div className="flex flex-col lg:flex-row lg:items-center justify-between w-full gap-4">
                        <div className="flex items-center gap-3">
                            <Share2 size={20} className="text-indigo-600" />
                            <div className="flex flex-col">
                                <span className="font-bold text-gray-900 leading-none">Mapeamento Espacial Temático</span>
                                <span className="text-[10px] text-gray-400 font-medium mt-1">Navegação em 3D de Publicações</span>
                            </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-3 lg:justify-end">
                            <div className="flex flex-wrap gap-2">
                                <ViewButton mode="ppg" label="Institucional" icon={Users} activeColor="bg-indigo-600" />
                                <ViewButton mode="regiao" label="Por Região" icon={Globe} activeColor="bg-blue-600" />
                                <ViewButton mode="nota" label="Por Nota" icon={Star} activeColor="bg-amber-500" />
                                <ViewButton mode="clusters" label="Clusters" icon={Layers} activeColor="bg-emerald-600" />
                            </div>
                        </div>
                    </div>
                </div>
            }>
                <div className="space-y-4">
                    <div className="flex justify-between items-center">
                        <button
                            onClick={() => setShowExplanation(!showExplanation)}
                            className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 hover:text-indigo-700 transition-colors w-fit group"
                        >
                            <HelpCircle size={12} className="group-hover:rotate-12 transition-transform" />
                            <span>O que estamos analisando?</span>
                            {showExplanation ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                    </div>

                    {showExplanation && (
                        <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300">
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                {engine === 'ai'
                                    ? "O motor de **IA (OpenAI)** utiliza modelos de linguagem para entender o significado real das palavras, agrupando trabalhos que tratam do mesmo assunto mesmo usando termos diferentes."
                                    : dataset === 'pares'
                                        ? "O motor **Estatístico (TF-IDF) por Pares de Palavras (2-grams)** considera tanto as palavras isoladas quanto pares de palavras adjacentes (bi-gramas), capturando expressões compostas e o contexto local de forma mais rica."
                                        : "O motor **Estatístico (TF-IDF)** baseia-se na frequência de palavras idênticas entre os documentos, sendo mais preciso para termos técnicos específicos."
                                }
                                <br />
                                {viewMode === 'ppg' && " As cores representam cada Programa de Pós-Graduação, mostrando a dispersão temática por curso."}
                                {viewMode === 'regiao' && " As cores dividem a base por regiões geográficas, revelando polos de concentração temática."}
                                {viewMode === 'nota' && " As cores seguem a escala CAPES, correlacionando o desempenho do programa com suas temáticas."}
                                {viewMode === 'clusters' && " O algoritmo K-Means identifica grupos temáticos puros, independente da origem institucional."}
                            </p>
                        </div>
                    )}

                    <div className="space-y-4">

                        {viewMode === 'clusters' && (
                            <div className="bg-emerald-50 p-4 rounded-xl border border-emerald-100 flex flex-col gap-4 animate-in fade-in zoom-in-95 duration-300">
                                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                    <div className="flex items-center gap-3">
                                        <Layers size={20} className="text-emerald-600" />
                                        <div>
                                            <h4 className="text-sm font-bold text-emerald-900">Configuração de Agrupamento ({engine.toUpperCase()})</h4>
                                            <p className="text-[10px] text-emerald-700 flex items-center gap-1">
                                                <Info size={10} /> O algoritmo está analisando a proximidade vetorial baseada no motor {engine === 'ai' ? 'OpenAI' : 'TF-IDF'}.
                                            </p>
                                        </div>
                                    </div>
                                    <div className="flex items-center gap-4 bg-white px-4 py-2 rounded-lg shadow-sm border border-emerald-100 min-w-[300px]">
                                        <span className="text-xs font-bold text-gray-500 whitespace-nowrap">Clusters: {clusterK}</span>
                                        <input
                                            type="range" min="2" max="7" value={clusterK}
                                            onChange={(e) => setClusterK(parseInt(e.target.value))}
                                            className="w-full h-2 bg-emerald-100 rounded-lg appearance-none cursor-pointer accent-emerald-600"
                                        />
                                    </div>
                                </div>

                                {/* Filtros Internos de Agrupamento */}
                                <div className="flex flex-wrap items-center gap-4 border-t border-emerald-100 pt-4 mt-2">
                                    <div className="flex items-center gap-2">
                                        <Filter size={14} className="text-emerald-500" />
                                        <span className="text-[10px] font-black text-emerald-700 uppercase tracking-widest">Refinar Amostra:</span>
                                    </div>

                                    <div className="flex items-center gap-4">
                                        <select
                                            value={localFilters.regiao}
                                            onChange={(e) => setLocalFilters(prev => ({ ...prev, regiao: e.target.value }))}
                                            className="bg-white border border-emerald-100 text-emerald-800 text-[10px] font-bold rounded-lg focus:ring-emerald-500 focus:border-emerald-500 block p-1.5 outline-none"
                                        >
                                            <option value="">Todas as Regiões</option>
                                            {availableRegions.map(reg => <option key={reg} value={reg}>{reg}</option>)}
                                        </select>

                                        <select
                                            value={localFilters.nota}
                                            onChange={(e) => setLocalFilters(prev => ({ ...prev, nota: e.target.value }))}
                                            className="bg-white border border-emerald-100 text-emerald-800 text-[10px] font-bold rounded-lg focus:ring-emerald-500 focus:border-emerald-500 block p-1.5 outline-none"
                                        >
                                            <option value="">Todas as Notas</option>
                                            {availableNotas.map(nota => <option key={nota} value={nota}>Nota {nota}</option>)}
                                        </select>

                                        {(localFilters.regiao || localFilters.nota) && (
                                            <button
                                                onClick={() => setLocalFilters({ nota: '', regiao: '' })}
                                                className="text-[10px] font-bold text-red-500 hover:underline"
                                            >
                                                Limpar Refinamento
                                            </button>
                                        )}
                                    </div>
                                </div>
                            </div>
                        )}

                        <div className="relative bg-white rounded-2xl border border-gray-100 overflow-hidden shadow-inner h-[600px] flex items-center justify-center">
                            {(clusteringLoading || loading) && (
                                <div className="absolute inset-0 bg-white/50 backdrop-blur-[1px] z-10 flex items-center justify-center">
                                    <Spinner />
                                </div>
                            )}
                            {filteredData.length > 0 ? (
                                <Plot
                                    data={plotData} layout={layout}
                                    config={{ responsive: true, displayModeBar: true }}
                                    style={{ width: '100%', height: '100%' }}
                                    useResizeHandler={true}
                                />
                            ) : (
                                <div className="text-center text-gray-400">
                                    <Move3d size={48} className="mx-auto mb-4 opacity-20" />
                                    <p>Nenhum dado encontrado para o motor {engine.toUpperCase()}.</p>
                                    <p className="text-[10px] mt-2">Certifique-se de que o processamento de IA foi concluído no painel admin.</p>
                                </div>
                            )}
                            <div className="absolute top-4 left-4 flex flex-col gap-2 pointer-events-none">
                                <div className="bg-white/90 backdrop-blur-sm p-2 rounded-lg border border-gray-200 shadow-sm text-[10px] font-bold text-gray-500 flex items-center gap-2">
                                    <Maximize2 size={12} /> Explore o mapa 3D usando as ferramentas de navegação
                                </div>
                            </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                                <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Amostra</span>
                                <div className="text-2xl font-bold text-gray-900">{filteredData.length}</div>
                                <p className="text-[10px] text-gray-500">Publicações renderizadas</p>
                            </div>
                            <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                                <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Segmentação</span>
                                <div className="text-2xl font-bold text-gray-900">{viewMode.toUpperCase()}</div>
                                <p className="text-[10px] text-gray-500">Critério atual de cores</p>
                            </div>
                            <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                                <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Base Lógica</span>
                                <div className="text-2xl font-bold text-indigo-600">
                                    {engine === 'ai' ? 'OPENAI IA' : 'TF-IDF'}
                                </div>
                                <p className="text-[10px] text-gray-500">{engine === 'ai' ? 'Significado semântico' : 'Frequência de termos'}</p>
                            </div>
                        </div>
                    </div>
                </div>
            </Card>

            <MetricasLSA filters={filters} engine={engine} dataset={dataset} />
        </div>
    );
};

export default Tematica;

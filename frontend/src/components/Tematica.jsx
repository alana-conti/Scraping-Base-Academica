import React, { useState, useEffect, useMemo } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import { getThematicData, getClusters } from '../services/api';
import Card from './Card';
import Spinner from './Spinner';
import { Share2, Info, Maximize2, Move3d, ChevronDown, ChevronUp, HelpCircle, Layers } from 'lucide-react';

const Plot = createPlotlyComponent(Plotly);

const Tematica = ({ filters }) => {
    const [rawData, setRawData] = useState([]);
    const [clusterMapping, setClusterMapping] = useState({});
    const [loading, setLoading] = useState(true);
    const [clusteringLoading, setClusteringLoading] = useState(false);
    const [viewMode, setViewMode] = useState('institucional'); // 'institucional' ou 'clusters'
    const [clusterK, setClusterK] = useState(5);
    const [showExplanation, setShowExplanation] = useState(false);

    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                const data = await getThematicData();
                setRawData(data);
            } catch (error) {
                console.error("Erro ao buscar dados temáticos:", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, []);

    // Buscar clusters quando o K muda, o modo muda ou os filtros mudam
    useEffect(() => {
        if (viewMode === 'clusters') {
            const fetchClusters = async () => {
                setClusteringLoading(true);
                try {
                    // Se houver filtros de universidade/ppg, faz o clustering local
                    const mapping = await getClusters(clusterK, filters.university, filters.ppg);
                    setClusterMapping(mapping);
                } catch (error) {
                    console.error("Erro ao buscar clusters:", error);
                } finally {
                    setClusteringLoading(false);
                }
            };
            fetchClusters();
        }
    }, [viewMode, clusterK, filters.university, filters.ppg]);

    // Mapeamento de Cores por PPG (Universidade/Sigla)
    const ppgColors = useMemo(() => {
        const uniquePPGs = [...new Set(rawData.map(d => `${d.universidade}/${d.sigla}`))];
        const colorPalette = [
            '#636EFA', '#EF553B', '#00CC96', '#AB63FA', '#FFA15A', '#19D3F3', '#FF6692', '#B6E880', '#FF97FF', '#FECB52',
            '#0d0887', '#46039f', '#7201a8', '#9c179e', '#bd3786', '#d8576b', '#ed7953', '#fb9f3a', '#fdca26', '#f0f921'
        ];
        const mapping = {};
        uniquePPGs.forEach((ppgKey, i) => {
            mapping[ppgKey] = colorPalette[i % colorPalette.length];
        });
        return mapping;
    }, [rawData]);

    // Mapeamento de Cores por Cluster
    const clusterColors = useMemo(() => {
        const colorPalette = [
            '#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#FDCB6E', '#6C5CE7', '#A8E6CF', '#FF8B94', '#D4A5A5'
        ];
        return colorPalette;
    }, []);

    // Aplicar filtros globais
    const filteredData = useMemo(() => {
        return rawData.filter(item => {
            const matchesUniv = !filters.university || item.universidade === filters.university;
            const matchesPpg = !filters.ppg || item.programa === filters.ppg;
            return matchesUniv && matchesPpg;
        });
    }, [rawData, filters]);

    // Preparar dados para o Plotly
    const plotData = useMemo(() => {
        if (filteredData.length === 0) return [];

        if (viewMode === 'institucional') {
            const groups = {};
            filteredData.forEach(d => {
                const key = `${d.universidade}/${d.sigla}`;
                if (!groups[key]) groups[key] = [];
                groups[key].push(d);
            });

            return Object.entries(groups).map(([ppgKey, points]) => ({
                name: ppgKey,
                x: points.map(d => d.x),
                y: points.map(d => d.y),
                z: points.map(d => d.z),
                mode: 'markers',
                type: 'scatter3d',
                marker: {
                    size: 3.5,
                    color: ppgColors[ppgKey],
                    opacity: 0.8
                },
                text: points.map(d => `<span style="font-size: 10px;"><b>${d.titulo}</b><br>Universidade: ${d.universidade}<br>Programa: ${d.programa}<br>Simil: ${parseFloat(d.similaridade).toFixed(4)}</span>`),
                hoverinfo: 'text',
                hoverlabel: { font: { size: 10 }, bgcolor: 'white', bordercolor: ppgColors[ppgKey] }
            }));
        } else {
            // Agrupamento por Cluster (K-means)
            const groups = {};
            filteredData.forEach(d => {
                const cId = clusterMapping[d.id];
                if (cId === undefined) return;
                if (!groups[cId]) groups[cId] = [];
                groups[cId].push(d);
            });

            return Object.entries(groups).map(([cId, points]) => ({
                name: `Cluster ${parseInt(cId) + 1}`,
                x: points.map(d => d.x),
                y: points.map(d => d.y),
                z: points.map(d => d.z),
                mode: 'markers',
                type: 'scatter3d',
                marker: {
                    size: 4,
                    color: clusterColors[cId % clusterColors.length],
                    opacity: 0.8,
                    symbol: 'circle'
                },
                text: points.map(d => `<span style="font-size: 10px;"><b>${d.titulo}</b><br>Universidade: ${d.universidade}<br>Cluster: ${parseInt(cId) + 1}</span>`),
                hoverinfo: 'text',
                hoverlabel: { font: { size: 10 }, bgcolor: 'white', bordercolor: clusterColors[cId % clusterColors.length] }
            }));
        }
    }, [filteredData, ppgColors, viewMode, clusterMapping, clusterColors]);

    const layout = {
        autosize: true,
        height: 600,
        margin: { l: 0, r: 0, b: 80, t: 0 },
        scene: {
            xaxis: { title: 'Eixo X', showgrid: true, zeroline: false, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
            yaxis: { title: 'Eixo Y', showgrid: true, zeroline: false, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
            zaxis: { title: 'Eixo Z', showgrid: true, zeroline: false, backgroundcolor: 'rgb(250, 250, 250)', showbackground: true },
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
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
    };

    if (loading) return <Spinner className="py-20" />;

    return (
        <div className="space-y-6">
            <Card title={
                <div className="flex items-center justify-between w-full">
                    <div className="flex items-center gap-3">
                        <Share2 size={20} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Análise de Clusters Temáticos 3D</span>
                    </div>
                    <div className="flex gap-2">
                        <button
                            onClick={() => setViewMode('institucional')}
                            className={`px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-widest transition-all ${viewMode === 'institucional' ? 'bg-indigo-600 text-white shadow-md' : 'bg-gray-100 text-gray-400 hover:bg-gray-200'}`}
                        >
                            Institucional
                        </button>
                        <button
                            onClick={() => setViewMode('clusters')}
                            className={`px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-widest transition-all ${viewMode === 'clusters' ? 'bg-emerald-600 text-white shadow-md' : 'bg-gray-100 text-gray-400 hover:bg-gray-200'}`}
                        >
                            Agrupamento Temático
                        </button>
                    </div>
                </div>
            }>
                <div className="space-y-4">
                    <button
                        onClick={() => setShowExplanation(!showExplanation)}
                        className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 hover:text-indigo-700 transition-colors w-fit group"
                    >
                        <HelpCircle size={12} className="group-hover:rotate-12 transition-transform" />
                        <span>O que estamos analisando nesta sessão?</span>
                        {showExplanation ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                    </button>

                    {showExplanation && (
                        <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300">
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                {viewMode === 'institucional' ? (
                                    "Esta visualização espacial representa a 'proximidade semântica' entre as publicações. A escala de cores reflete a Universidade/Programa, permitindo identificar como os temas de pesquisa se distribuem institucionalmente."
                                ) : (
                                    filters.university || filters.ppg ? 
                                    `Agrupamento Local: Analisando padrões temáticos específicos dentro de ${filters.ppg || filters.university}. O algoritmo identifica sub-áreas de pesquisa internas a esta seleção.` :
                                    "O Agrupamento Temático Global utiliza o algoritmo K-Means para identificar padrões ocultos na base completa. Publicações no mesmo cluster compartilham conceitos similares, independente da universidade."
                                )}
                            </p>
                        </div>
                    )}

                    {viewMode === 'clusters' && (
                        <div className="bg-emerald-50 p-4 rounded-xl border border-emerald-100 flex flex-col md:flex-row md:items-center justify-between gap-4 animate-in fade-in zoom-in-95 duration-300">
                            <div className="flex items-center gap-3">
                                <Layers size={20} className="text-emerald-600" />
                                <div>
                                    <h4 className="text-sm font-bold text-emerald-900">Configuração de Agrupamento</h4>
                                    <p className="text-[10px] text-emerald-700">Ajuste o número de clusters para refinar a análise temática</p>
                                </div>
                            </div>
                            <div className="flex items-center gap-4 bg-white px-4 py-2 rounded-lg shadow-sm border border-emerald-100 min-w-[300px]">
                                <span className="text-xs font-bold text-gray-500 whitespace-nowrap">Clusters: {clusterK}</span>
                                <input
                                    type="range"
                                    min="2"
                                    max="7"
                                    value={clusterK}
                                    onChange={(e) => setClusterK(parseInt(e.target.value))}
                                    className="w-full h-2 bg-emerald-100 rounded-lg appearance-none cursor-pointer accent-emerald-600"
                                />
                            </div>
                        </div>
                    )}

                    <div className="relative bg-white rounded-2xl border border-gray-100 overflow-hidden shadow-inner h-[600px] flex items-center justify-center">
                        {clusteringLoading && (
                            <div className="absolute inset-0 bg-white/50 backdrop-blur-[1px] z-10 flex items-center justify-center">
                                <Spinner />
                            </div>
                        )}
                        {filteredData.length > 0 ? (
                            <Plot
                                data={plotData}
                                layout={layout}
                                config={{ responsive: true, displayModeBar: true }}
                                style={{ width: '100%', height: '100%' }}
                                useResizeHandler={true}
                            />
                        ) : (
                            <div className="text-center text-gray-400">
                                <Move3d size={48} className="mx-auto mb-4 opacity-20" />
                                <p>Nenhum dado encontrado para os filtros selecionados.</p>
                            </div>
                        )}

                        <div className="absolute top-4 left-4 flex flex-col gap-2 pointer-events-none">
                            <div className="bg-white/90 backdrop-blur-sm p-2 rounded-lg border border-gray-200 shadow-sm text-[10px] font-bold text-gray-500 flex items-center gap-2">
                                <Maximize2 size={12} /> Explore os clusters usando as ferramentas de navegação
                            </div>
                        </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                            <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Amostra Visível</span>
                            <div className="text-2xl font-bold text-gray-900">{filteredData.length}</div>
                            <p className="text-[10px] text-gray-500">Trabalhos acadêmicos processados</p>
                        </div>
                        <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                            <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Método</span>
                            <div className="text-2xl font-bold text-gray-900">{viewMode === 'institucional' ? 'Filiação' : `K-Means (${clusterK})`}</div>
                            <p className="text-[10px] text-gray-500">Critério de colorização espacial</p>
                        </div>
                        <div className="p-4 rounded-xl bg-gray-50 border border-gray-100">
                            <span className="text-[10px] uppercase font-black text-gray-400 tracking-widest">Eixo Principal</span>
                            <div className="text-2xl font-bold text-gray-900">TF-IDF + LSA</div>
                            <p className="text-[10px] text-gray-500">Base vetorial de similaridade</p>
                        </div>
                    </div>
                </div>
            </Card>
        </div>
    );
};

export default Tematica;

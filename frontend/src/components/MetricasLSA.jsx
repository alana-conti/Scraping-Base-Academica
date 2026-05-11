import React, { useState, useEffect, useRef } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import ForceGraph2D from 'react-force-graph-2d';
import { getIntraClusterMetrics, getInterClusterMetrics } from '../services/api';
import Card from './Card';
import Spinner from './Spinner';
import { HelpCircle, ChevronUp, ChevronDown, ChevronLeft, ChevronRight, Network, BarChart3, Binary, FileImage } from 'lucide-react';
import html2canvas from 'html2canvas';

const Plot = createPlotlyComponent(Plotly);

const MetricasLSA = ({ filters = {}, engine = 'tfidf' }) => {
    const [intraData, setIntraData] = useState([]);
    const [interData, setInterData] = useState({ nodes: [], links: [], matrix: [], labels: [] });
    const [loadingIntra, setLoadingIntra] = useState(true);
    const [loadingInter, setLoadingInter] = useState(true);

    const [showIntraExp, setShowIntraExp] = useState(false);
    const [showInterExp, setShowInterExp] = useState(false);
    
    // Estado do Carrossel Inter-Cluster (0: Grafo, 1: Heatmap)
    const [currentInterSlide, setCurrentInterSlide] = useState(0);
    const [showHeatmapValues, setShowHeatmapValues] = useState(false);
    
    // Referências para Download de Imagens
    const intraRef = useRef(null);
    const heatmapRef = useRef(null);

    // Força para redimensionar o grafo ao renderizar
    const graphRef = useRef(null);
    const containerRef = useRef(null);
    const [graphWidth, setGraphWidth] = useState(800);

    const handleDownload = async (ref, filename) => {
        if (!ref.current) return;
        try {
            const canvas = await html2canvas(ref.current, { backgroundColor: '#ffffff', scale: 2 });
            const dataUrl = canvas.toDataURL('image/png');
            const link = document.createElement('a');
            link.download = filename;
            link.href = dataUrl;
            link.click();
        } catch (error) {
            console.error("Erro ao exportar a imagem", error);
        }
    };

    useEffect(() => {
        const fetchMetrics = async () => {
            setLoadingIntra(true);
            setLoadingInter(true);
            try {
                const intra = await getIntraClusterMetrics(filters.university, filters.ppg, engine);
                setIntraData(intra);
            } catch (error) {
                console.error("Erro ao buscar métricas intra-cluster", error);
            } finally {
                setLoadingIntra(false);
            }

            try {
                const inter = await getInterClusterMetrics(filters.university, filters.ppg, engine);
                setInterData(inter);
            } catch (error) {
                console.error("Erro ao buscar métricas inter-cluster", error);
            } finally {
                setLoadingInter(false);
            }
        };

        fetchMetrics();
    }, [filters.university, filters.ppg, engine]);

    // Atualiza a largura do grafo com base no container e ajusta a física
    useEffect(() => {
        if (containerRef.current) {
            setGraphWidth(containerRef.current.offsetWidth);
            const handleResize = () => {
                if (containerRef.current) {
                    setGraphWidth(containerRef.current.offsetWidth);
                }
            };
            window.addEventListener('resize', handleResize);
            
            // Ajuste fino da Física D3 para evitar sobreposição
            if (graphRef.current) {
                // Aumentar drasticamente a repulsão (Antigravidade)
                graphRef.current.d3Force('charge').strength(-400);
                // Aumentar a distância padrão das conexões
                graphRef.current.d3Force('link').distance(80);
            }
            
            return () => window.removeEventListener('resize', handleResize);
        }
    }, [loadingInter, interData]);

    const intraPlotData = [{
        type: 'bar',
        x: intraData.map(d => d.cohesion),
        y: intraData.map(d => d.ppg),
        orientation: 'h',
        marker: {
            color: intraData.map(d => d.cohesion),
            colorscale: 'Viridis',
            reversescale: true,
            showscale: true,
            colorbar: { title: 'Coesão' }
        },
        text: intraData.map(d => d.cohesion.toFixed(4)),
        textposition: 'auto',
        customdata: intraData.map(d => d.size),
        hovertemplate: '<b>%{y}</b><br>Coesão: %{x:.4f}<br>Total de Trabalhos: <b>%{customdata}</b><extra></extra>'
    }];

    const intraLayout = {
        autosize: true,
        height: max(400, intraData.length * 25),
        margin: { l: 250, r: 20, t: 30, b: 50 },
        xaxis: { title: 'Grau de Coesão (Similaridade de Cosseno)', range: [0, 1] },
        yaxis: { title: 'Programas de Pós-Graduação (PPGs)', automargin: true }
    };

    // Fallback if data length is huge
    function max(a, b) { return a > b ? a : b; }

    const heatmapTextColors = interData.matrix ? interData.matrix.map(row => 
        row.map(val => {
            if (val >= 0.99) return 'rgba(0,0,0,0)';
            if (val >= 0.70) return '#ffffff'; // white text
            return '#1f2937'; // black text
        })
    ) : undefined;

    const interHeatmapData = [{
        z: interData.matrix,
        x: interData.labels,
        y: interData.labels,
        type: 'heatmap',
        colorscale: 'Blues',
        reversescale: true,
        hoverongaps: false,
        texttemplate: showHeatmapValues ? '%{z:.2f}' : undefined,
        textfont: { size: 7, color: heatmapTextColors, family: 'Inter, sans-serif' }
    }];

    const interHeatmapLayout = {
        autosize: true,
        height: 600,
        margin: { l: 200, r: 20, t: 50, b: 150 },
        xaxis: { title: 'Correlação (Eixo X)', tickangle: -45, automargin: true },
        yaxis: { title: 'Correlação (Eixo Y)', automargin: true }
    };

    return (
        <div className="mt-8 space-y-6">
            <h2 className="text-xl font-bold text-gray-900 flex items-center gap-2 mb-6">
                <Binary className="text-indigo-600" />
                Métricas Algorítmicas LSA (Latent Semantic Analysis)
            </h2>

            {/* INTRA-CLUSTER */}
            <Card title={
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center w-full gap-4">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-emerald-100 rounded-lg">
                            <BarChart3 className="text-emerald-700" size={20} />
                        </div>
                        <div>
                            <h3 className="text-sm font-bold text-gray-800">Coesão Temática (Intra-Cluster)</h3>
                        </div>
                    </div>
                    <button 
                        onClick={() => handleDownload(intraRef, 'grafico_coesao_intra_cluster.png')}
                        className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-md text-sm font-medium transition-colors flex items-center gap-2 shadow-sm whitespace-nowrap"
                    >
                        <FileImage size={16} /> <span className="text-xs font-bold">Baixar Gráfico</span>
                    </button>
                </div>
            }>
                <div className="space-y-4">
                    <button
                        onClick={() => setShowIntraExp(!showIntraExp)}
                        className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 hover:text-indigo-700 transition-colors w-fit group"
                    >
                        <HelpCircle size={12} className="group-hover:rotate-12 transition-transform" />
                        <span>O que estamos analisando nesta sessão?</span>
                        {showIntraExp ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                    </button>

                    {showIntraExp && (
                        <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300">
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                <strong>Coesão Temática (Similaridade Intra-Cluster):</strong> Esta métrica avalia o grau de aderência e homogeneidade de pesquisa dentro do ambiente endógeno de um mesmo PPG. Determinada pela média aritmética pontual da distância de cosseno pairwise (par a par) entre a totalidade dos vetores de publicações pertencentes internamente aquela subpopulação. PPGs com indicativos próximos a 1.0 sinalizam afunilamento disciplinar consistente, enquanto valores menores indicam dispersão vocabular.
                            </p>
                        </div>
                    )}

                    {loadingIntra ? (
                        <div className="h-64 flex items-center justify-center"><Spinner /></div>
                    ) : intraData.length === 0 ? (
                        <div className="h-64 flex items-center justify-center text-gray-500">Dados insuficientes para cálculo intra-cluster.</div>
                    ) : (
                        <div className="w-full bg-white rounded-xl border border-gray-100 relative" ref={intraRef}>
                            <div className="overflow-x-auto pt-2">
                                <Plot
                                    data={intraPlotData}
                                    layout={intraLayout}
                                    config={{ responsive: true, displayModeBar: false }}
                                    style={{ width: '100%' }}
                                    useResizeHandler={true}
                                />
                            </div>
                        </div>
                    )}
                </div>
            </Card>

            {/* INTER-CLUSTER */}
            <Card title={
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center w-full gap-4">
                    <div className="flex flex-col md:flex-row items-start md:items-center gap-4">
                        <div className="flex items-center gap-3">
                            <div className="p-2 bg-blue-100 rounded-lg">
                                <Network className="text-blue-700" size={20} />
                            </div>
                            <div>
                                <h3 className="text-sm font-bold text-gray-800">Proximidade Semântica (Inter-Cluster)</h3>
                            </div>
                        </div>
                        
                        <div className="flex items-center gap-2 bg-gray-50 px-3 py-1 rounded-full border border-gray-200">
                            <button
                                onClick={() => setCurrentInterSlide(prev => (prev === 0 ? 1 : 0))}
                                className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                            >
                                <ChevronLeft size={18} />
                            </button>
                            <span className="text-[10px] font-black text-gray-500 uppercase tracking-widest min-w-[140px] text-center">
                                {currentInterSlide === 0 ? "Matriz de Correlação" : "Grafo de Simbiose"}
                            </span>
                            <button
                                onClick={() => setCurrentInterSlide(prev => (prev === 0 ? 1 : 0))}
                                className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                            >
                                <ChevronRight size={18} />
                            </button>
                        </div>
                    </div>
                    
                    <div className="flex items-center gap-2">
                        {currentInterSlide === 0 && (
                            <button 
                                onClick={() => setShowHeatmapValues(!showHeatmapValues)}
                                className={`px-2 py-1.5 text-[10px] font-bold rounded transition-colors shadow-sm border ${showHeatmapValues ? 'bg-indigo-50 text-indigo-700 border-indigo-200' : 'bg-gray-50 text-gray-500 border-gray-200 hover:bg-gray-100'}`}
                            >
                                {showHeatmapValues ? 'Ocultar Valores' : 'Exibir Valores'}
                            </button>
                        )}
                        <button 
                            onClick={() => handleDownload(currentInterSlide === 0 ? heatmapRef : containerRef, currentInterSlide === 0 ? 'heatmap_correlacao.png' : 'grafo_simbiose.png')}
                            className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-md text-sm font-medium transition-colors flex items-center gap-2 shadow-sm whitespace-nowrap"
                        >
                            <FileImage size={16} /> <span className="text-xs font-bold">Baixar Gráfico</span>
                        </button>
                    </div>
                </div>
            }>
                <div className="space-y-4">
                    <button
                        onClick={() => setShowInterExp(!showInterExp)}
                        className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 hover:text-indigo-700 transition-colors w-fit group"
                    >
                        <HelpCircle size={12} className="group-hover:rotate-12 transition-transform" />
                        <span>O que estamos analisando nesta sessão?</span>
                        {showInterExp ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                    </button>

                    {showInterExp && (
                        <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300">
                            <p className="text-[11px] text-indigo-700 leading-relaxed mb-2">
                                <strong>Proximidade Semântica (Extra-Cluster):</strong> Mensura a atração em macroescala, descobrindo as semelhanças e "simbioses" acadêmicas entre domínios de PPGs distintos. Cada agrupamento foi reduzido espacialmente a seu "centro de massa" (Centróide - a média de todos os vetores constituintes).
                            </p>
                            <p className="text-[11px] text-indigo-700 leading-relaxed mb-2">
                                <strong>Mapa de Correlação (Heatmap):</strong> Aferido por arranjo de matrizes cartesianas exibindo a Similaridade Cosseno cruzada sob forma gráfica bidimensional e de densidade.
                            </p>
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                <strong>Grafo Dinâmico Força-Dirigido:</strong> Uma rede estatística complexa. Os Vértices são as Universidades/PPGs dimensionadas pela capacidade do acervo acadêmico. As arestas materializam o grau da distância vetorial, estabelecendo distâncias encurtadas para representar semelhanças altas sob uma gravidade Barnes-Hut interativa.
                            </p>
                        </div>
                    )}

                    {loadingInter ? (
                        <div className="h-64 flex items-center justify-center"><Spinner /></div>
                    ) : interData.nodes.length === 0 ? (
                        <div className="h-64 flex items-center justify-center text-gray-500">Dados insuficientes para correlação inter-cluster.</div>
                    ) : (
                        <div className="animate-in fade-in zoom-in-95 duration-500">
                            {currentInterSlide === 0 ? (
                                /* Heatmap */
                                <div className="w-full bg-white rounded-xl border border-gray-100 p-2 relative group" ref={heatmapRef}>
                                    <h3 className="text-sm font-bold text-gray-700 text-center mt-2 mb-4">Matriz de Correlação Semântica</h3>
                                    <div className="overflow-x-auto">
                                        <Plot
                                            data={interHeatmapData}
                                            layout={interHeatmapLayout}
                                            config={{ responsive: true, displayModeBar: false }}
                                            style={{ width: '100%', height: '600px' }}
                                            useResizeHandler={true}
                                        />
                                    </div>
                                </div>
                            ) : (
                                /* Force Graph */
                                <div className="w-full bg-white rounded-xl border border-gray-100 p-4" ref={containerRef}>
                                    <p className="text-[10px] text-center text-gray-400 mb-4 uppercase font-bold tracking-widest">
                                        Mova, aproxime ou afaste os nós interagindo com o mapa.
                                    </p>
                                    <div className="border border-gray-200 rounded-lg overflow-hidden bg-gray-50 flex items-center justify-center" style={{ height: '600px' }}>
                                        <ForceGraph2D
                                            ref={graphRef}
                                            width={graphWidth}
                                            height={600}
                                            nodeAutoColorBy="group"
                                            graphData={interData}
                                            nodeLabel={node => `
                                                <div style="background: rgba(255, 255, 255, 0.9); padding: 4px 8px; border-radius: 4px; color: #374151; font-family: sans-serif; border: 1px solid #f3f4f6;">
                                                    <div style="font-size: 11px; font-weight: 600;">${node.full_name || node.name} (${node.group})</div>
                                                    <div style="font-size: 10px; color: #6b7280; margin-top: 2px;">Trabalhos na Sessão: <b>${node.count || 0}</b></div>
                                                </div>
                                            `}
                                            nodeVal={node => Math.sqrt(node.val) * 1.5}
                                            linkWidth={link => Math.pow(link.weight, 3) * 4}
                                            linkColor={link => `rgba(99, 102, 241, ${link.weight * 0.6})`}
                                            linkDirectionalParticles={link => link.weight > 0.65 ? 2 : 0} 
                                            linkDirectionalParticleSpeed={link => link.weight * 0.01}
                                            linkDirectionalParticleWidth={2}
                                            nodeCanvasObject={(node, ctx, globalScale) => {
                                                const label = node.name.split('/')[0];
                                                const fontSize = 14 / globalScale;
                                                
                                                const nodeR = Math.sqrt(node.val) * 1.8;

                                                ctx.beginPath();
                                                ctx.arc(node.x, node.y, nodeR, 0, 2 * Math.PI, false);
                                                ctx.fillStyle = node.color || '#10b981';
                                                ctx.fill();
                                                ctx.strokeStyle = '#ffffff';
                                                ctx.lineWidth = 1.5 / globalScale;
                                                ctx.stroke();

                                                ctx.font = `bold ${fontSize}px Inter, sans-serif`;
                                                ctx.textAlign = 'center';
                                                ctx.textBaseline = 'top';
                                                
                                                const textY = node.y + nodeR + (3 / globalScale);
                                                
                                                ctx.strokeStyle = 'rgba(255, 255, 255, 0.9)';
                                                ctx.lineWidth = 4 / globalScale;
                                                ctx.strokeText(label, node.x, textY);
                                                
                                                ctx.fillStyle = '#4b5563'; 
                                                ctx.fillText(label, node.x, textY);
                                            }}
                                            d3Force="charge"
                                        />
                                    </div>
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </Card>
        </div>
    );
};

export default MetricasLSA;

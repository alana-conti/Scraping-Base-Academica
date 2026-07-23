import React, { useState, useEffect, useRef, useMemo } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import ForceGraph2D from 'react-force-graph-2d';
import { getIntraClusterMetrics, getInterClusterMetrics } from '../services/api';
import Card from './Card';
import Spinner from './Spinner';
import { HelpCircle, ChevronUp, ChevronDown, ChevronLeft, ChevronRight, Network, BarChart3, Binary, FileImage, Globe, Star, Palette } from 'lucide-react';
import html2canvas from 'html2canvas';

const Plot = createPlotlyComponent(Plotly);

const MetricasLSA = ({ filters = {}, engine = 'tfidf', dataset = 'completo' }) => {
    const [intraData, setIntraData] = useState([]);
    const [interData, setInterData] = useState({ nodes: [], links: [], matrix: [], labels: [] });
    const [loadingIntra, setLoadingIntra] = useState(true);
    const [loadingInter, setLoadingInter] = useState(true);

    const [showIntraExp, setShowIntraExp] = useState(false);
    const [showInterExp, setShowInterExp] = useState(false);

    // Estado de coloração do gráfico Intra-Cluster ('default', 'regiao', 'nota')
    const [intraColorMode, setIntraColorMode] = useState('default');
    const [intraGroupBy, setIntraGroupBy] = useState('ppg'); // 'ppg', 'regiao', 'nota'

    // Estado do Carrossel Intra-Cluster (0: Barras de Coesão, 1: Dispersão Coesão x Idade)
    const [currentIntraSlide, setCurrentIntraSlide] = useState(0);

    // Estado do Carrossel Inter-Cluster (0: Matriz, 1: Grafo)
    const [currentInterSlide, setCurrentInterSlide] = useState(0);
    const [showHeatmapValues, setShowHeatmapValues] = useState(false);
    const [interGroupBy, setInterGroupBy] = useState('ppg'); // 'ppg', 'regiao', 'nota'
    const [interColorMode, setInterColorMode] = useState('regiao'); // 'default', 'regiao', 'nota'

    // Referências para Download de Imagens
    const intraRef = useRef(null);
    const heatmapRef = useRef(null);
    const highestRef = useRef(null);
    const lowestRef = useRef(null);

    // Força para redimensionar o grafo ao renderizar
    const graphRef = useRef(null);
    const containerRef = useRef(null);
    const [graphWidth, setGraphWidth] = useState(800);

    const ppgSimilarities = useMemo(() => {
        if (!interData || !interData.nodes || interData.nodes.length < 2 || !interData.matrix) {
            return { highest: [], lowest: [] };
        }

        const nodes = interData.nodes;
        const matrix = interData.matrix;
        const list = [];

        for (let i = 0; i < nodes.length; i++) {
            for (let j = i + 1; j < nodes.length; j++) {
                const val = matrix[i][j];
                list.push({
                    value: val,
                    ppg1: nodes[i],
                    ppg2: nodes[j]
                });
            }
        }

        // Ordenar por valor decrescente
        const sorted = [...list].sort((a, b) => b.value - a.value);

        return {
            highest: sorted.slice(0, 5),
            lowest: [...sorted].reverse().slice(0, 5)
        };
    }, [interData]);

    const handleDownload = async (ref, filename) => {
        if (!ref.current) return;
        try {
            // Se houver um gráfico do Plotly no container, e não houver legenda HTML ativa abaixo dele
            // (ou seja, nos modos padrão ou nos slides de dispersão), usamos a exportação nativa do Plotly.
            // Isso garante 100% de qualidade e fidelidade das escalas de cores (linearGradient/defs) e grades.
            const plotlyEl = ref.current.querySelector('.js-plotly-plot');
            if (plotlyEl && (currentIntraSlide > 0 || intraColorMode === 'default' || filename.includes('heatmap'))) {
                await Plotly.downloadImage(plotlyEl, {
                    format: 'png',
                    width: plotlyEl.offsetWidth || 1000,
                    height: plotlyEl.offsetHeight || 550,
                    filename: filename.replace('.png', '')
                });
                return;
            }

            // Fallback para html2canvas nos cenários de grafos D3 ou gráficos com legendas HTML customizadas embaixo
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
                const intra = await getIntraClusterMetrics(filters.university, filters.ppg, engine, dataset, intraGroupBy);
                setIntraData(intra);
            } catch (error) {
                console.error("Erro ao buscar métricas intra-cluster", error);
            } finally {
                setLoadingIntra(false);
            }

            try {
                const inter = await getInterClusterMetrics(filters.university, filters.ppg, engine, dataset, interGroupBy);
                setInterData(inter);
            } catch (error) {
                console.error("Erro ao buscar métricas inter-cluster", error);
            } finally {
                setLoadingInter(false);
            }
        };

        fetchMetrics();
    }, [filters.university, filters.ppg, engine, dataset, interGroupBy, intraGroupBy]);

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
                const isPPG = interGroupBy === 'ppg';
                // Aumentar drasticamente a repulsão (Antigravidade)
                graphRef.current.d3Force('charge').strength(isPPG ? -900 : -450);
                // Aumentar a distância padrão das conexões
                graphRef.current.d3Force('link').distance(isPPG ? 160 : 90);
                // Forçar reaquecimento da simulação para redesenhar posições limpas
                graphRef.current.d3ReheatSimulation();
            }

            return () => window.removeEventListener('resize', handleResize);
        }
    }, [loadingInter, interData]);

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

    const getIntraMarker = () => {
        if (intraGroupBy === 'regiao' || intraColorMode === 'regiao') {
            return {
                color: intraData.map(d => regionColors[(d.regiao || 'N/A').toUpperCase()] || '#d1d5db'),
                showscale: false
            };
        } else if (intraGroupBy === 'nota' || intraColorMode === 'nota') {
            return {
                color: intraData.map(d => {
                    const cleanNota = (d.nota || 'N/A').replace('Nota ', '');
                    return notaColors[cleanNota] || '#d1d5db';
                }),
                showscale: false
            };
        } else {
            return {
                color: intraData.map(d => d.cohesion),
                colorscale: 'Viridis',
                reversescale: true,
                showscale: true,
                colorbar: { title: 'Coesão' }
            };
        }
    };

    const intraPlotData = [{
        type: 'bar',
        x: intraData.map(d => d.cohesion),
        y: intraData.map(d => d.ppg),
        orientation: 'h',
        marker: getIntraMarker(),
        text: intraData.map(d => d.cohesion.toFixed(4)),
        textposition: 'auto',
        customdata: intraData.map(d => [d.size, d.regiao || 'N/A', d.nota || 'N/A']),
        hovertemplate: intraGroupBy === 'regiao'
            ? '<b>%{y}</b><br>Coesão Intra-Região: %{x:.4f}<br>Total de Trabalhos: <b>%{customdata[0]}</b><extra></extra>'
            : intraGroupBy === 'nota'
                ? '<b>%{y}</b><br>Coesão Intra-Nota: %{x:.4f}<br>Total de Trabalhos: <b>%{customdata[0]}</b><extra></extra>'
                : '<b>%{y}</b><br>Coesão Intra-PPG: %{x:.4f}<br>Região: <b>%{customdata[1]}</b><br>Nota CAPES: <b>%{customdata[2]}</b><br>Total de Trabalhos: <b>%{customdata[0]}</b><extra></extra>'
    }];

    const intraLayout = {
        autosize: true,
        height: Math.max(400, intraData.length * (intraGroupBy === 'ppg' ? 25 : 55)),
        margin: { l: intraGroupBy === 'ppg' ? 250 : 150, r: 20, t: 30, b: 50 },
        xaxis: { title: 'Grau de Coesão (Similaridade de Cosseno)', range: [0, 1] },
        yaxis: {
            title: intraGroupBy === 'regiao'
                ? 'Regiões'
                : (intraGroupBy === 'nota' ? 'Notas CAPES' : 'Programas de Pós-Graduação (PPGs)'),
            automargin: true
        }
    };

    const ppgColors = useMemo(() => {
        const uniquePPGs = [...new Set(intraData.map(d => d.ppg))];
        const colorPalette = [
            '#636EFA', '#EF553B', '#00CC96', '#AB63FA', '#FFA15A',
            '#19D3F3', '#FF6692', '#B6E880', '#FF97FF', '#FECB52',
            '#0d0887', '#46039f', '#7201a8', '#9c179e', '#bd3786',
            '#d8576b', '#ed7953', '#fb9f3a', '#fdca26', '#f0f921',
            '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
            '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf'
        ];
        const mapping = {};
        uniquePPGs.forEach((ppg, i) => {
            mapping[ppg] = colorPalette[i % colorPalette.length];
        });
        return mapping;
    }, [intraData]);

    const scatterPoints = useMemo(() => {
        return intraData.filter(d => d.ano_criacao !== null && d.ano_criacao !== undefined);
    }, [intraData]);

    const scatterPlotData = useMemo(() => {
        if (scatterPoints.length === 0) return [];

        const groups = {};
        let getGroupKey, getGroupName, getColors;

        if (intraColorMode === 'default') {
            getGroupKey = (d) => d.ppg;
            getGroupName = (key) => key;
            getColors = ppgColors;
        } else if (intraColorMode === 'regiao') {
            getGroupKey = (d) => d.regiao || 'N/A';
            getGroupName = (key) => key;
            getColors = regionColors;
        } else if (intraColorMode === 'nota') {
            getGroupKey = (d) => d.nota || 'N/A';
            getGroupName = (key) => `Nota ${key}`;
            getColors = notaColors;
        }

        scatterPoints.forEach(d => {
            const key = getGroupKey(d);
            if (!groups[key]) groups[key] = [];
            groups[key].push(d);
        });

        return Object.entries(groups).map(([key, points]) => {
            const color = getColors[key] || (getColors[key.toUpperCase()] || '#d1d5db');
            return {
                name: getGroupName(key),
                x: points.map(d => 2026 - d.ano_criacao),
                y: points.map(d => d.cohesion),
                mode: 'markers',
                type: 'scatter',
                marker: {
                    size: 12,
                    color: color,
                    opacity: 0.85,
                    line: { width: 1.5, color: '#ffffff' }
                },
                text: points.map(d => d.ppg),
                customdata: points.map(d => [d.size, d.regiao || 'N/A', d.nota || 'N/A', d.ano_criacao, 2026 - d.ano_criacao]),
                hovertemplate: '<b>%{text}</b><br>Idade: <b>%{customdata[4]} anos</b> (Criado em %{customdata[3]})<br>Coesão: <b>%{y:.4f}</b><br>Região: <b>%{customdata[1]}</b><br>Nota CAPES: <b>%{customdata[2]}</b><br>Total de Trabalhos: <b>%{customdata[0]}</b><extra></extra>'
            };
        });
    }, [scatterPoints, intraColorMode, ppgColors, regionColors, notaColors]);

    const trendLineData = useMemo(() => {
        if (scatterPoints.length < 2) return null;

        const xValues = scatterPoints.map(d => 2026 - d.ano_criacao);
        const yValues = scatterPoints.map(d => d.cohesion);
        const n = scatterPoints.length;

        let sumX = 0, sumY = 0, sumXY = 0, sumXX = 0;
        for (let i = 0; i < n; i++) {
            sumX += xValues[i];
            sumY += yValues[i];
            sumXY += xValues[i] * yValues[i];
            sumXX += xValues[i] * xValues[i];
        }

        const denominator = (n * sumXX - sumX * sumX);
        if (denominator === 0) return null;

        const slope = (n * sumXY - sumX * sumY) / denominator;
        const intercept = (sumY - slope * sumX) / n;

        const minX = Math.min(...xValues);
        const maxX = Math.max(...xValues);

        return {
            x: [minX, maxX],
            y: [slope * minX + intercept, slope * maxX + intercept],
            slope,
            intercept
        };
    }, [scatterPoints]);

    const finalScatterPlotData = useMemo(() => {
        const traces = [...scatterPlotData];
        if (trendLineData) {
            traces.push({
                type: 'scatter',
                mode: 'lines',
                x: trendLineData.x,
                y: trendLineData.y,
                name: 'Linha de Tendência',
                line: {
                    color: 'rgba(79, 70, 229, 0.65)',
                    width: 1.2,
                    dash: 'dash'
                },
                hoverinfo: 'text',
                text: `Tendência: y = ${trendLineData.slope.toFixed(4)}x + ${trendLineData.intercept.toFixed(4)}`,
                showlegend: true
            });
        }
        return traces;
    }, [scatterPlotData, trendLineData]);

    const scatterLayout = {
        autosize: true,
        height: 500,
        margin: { l: 80, r: 20, t: 35, b: 80 },
        xaxis: {
            title: 'Idade do Programa (Anos desde a Criação)',
            showgrid: true,
            zeroline: false,
            range: [0, 60],
            tickvals: [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60],
            ticktext: ['5', '10', '15', '20', '25', '30', '35', '40', '45', '50', '55', '60']
        },
        yaxis: { title: 'Grau de Coesão (Similaridade de Cosseno)', range: [0, 1], showgrid: true },
        hovermode: 'closest',
        legend: {
            orientation: 'h',
            yanchor: 'top',
            y: -0.15,
            xanchor: 'center',
            x: 0.5,
            font: { size: 9 },
            bgcolor: 'rgba(255,255,255,0.5)',
        },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(250, 250, 250, 0.7)',
    };

    const ageGradePlotData = useMemo(() => {
        if (scatterPoints.length === 0) return [];

        if (intraColorMode === 'nota') {
            // Modo "Por Similaridade": traço único com escala de cores contínua e barra lateral
            return [{
                name: 'Programas',
                x: scatterPoints.map(d => parseInt(d.nota) || 0),
                y: scatterPoints.map(d => 2026 - d.ano_criacao),
                mode: 'markers',
                type: 'scatter',
                marker: {
                    size: 14,
                    color: scatterPoints.map(d => d.cohesion),
                    colorscale: 'Viridis',
                    reversescale: true,
                    showscale: true,
                    colorbar: { title: 'Coesão' },
                    opacity: 0.9,
                    line: { width: 1.5, color: '#ffffff' }
                },
                text: scatterPoints.map(d => d.ppg),
                customdata: scatterPoints.map(d => [d.size, d.regiao || 'N/A', d.nota || 'N/A', d.ano_criacao, d.cohesion]),
                hovertemplate: '<b>%{text}</b><br>Nota CAPES: <b>%{x}</b><br>Idade: <b>%{y} anos</b> (Criado em %{customdata[3]})<br>Coesão: <b>%{customdata[4]:.4f}</b><br>Região: <b>%{customdata[1]}</b><extra></extra>'
            }];
        }

        // Modos "Por Programa" ou "Por Região": múltiplos traces agrupados com legendas correspondentes
        const groups = {};
        let getGroupKey, getGroupName, getColors;

        if (intraColorMode === 'default') {
            getGroupKey = (d) => d.ppg;
            getGroupName = (key) => key;
            getColors = ppgColors;
        } else { // 'regiao'
            getGroupKey = (d) => d.regiao || 'N/A';
            getGroupName = (key) => key;
            getColors = regionColors;
        }

        scatterPoints.forEach(d => {
            const key = getGroupKey(d);
            if (!groups[key]) groups[key] = [];
            groups[key].push(d);
        });

        return Object.entries(groups).map(([key, points]) => {
            const color = getColors[key] || (getColors[key.toUpperCase()] || '#d1d5db');
            return {
                name: getGroupName(key),
                x: points.map(d => parseInt(d.nota) || 0),
                y: points.map(d => 2026 - d.ano_criacao),
                mode: 'markers',
                type: 'scatter',
                marker: {
                    size: 14,
                    color: color,
                    opacity: 0.85,
                    line: { width: 1.5, color: '#ffffff' }
                },
                text: points.map(d => d.ppg),
                customdata: points.map(d => [d.size, d.regiao || 'N/A', d.nota || 'N/A', d.ano_criacao, d.cohesion]),
                hovertemplate: '<b>%{text}</b><br>Nota CAPES: <b>%{x}</b><br>Idade: <b>%{y} anos</b> (Criado em %{customdata[3]})<br>Coesão: <b>%{customdata[4]:.4f}</b><br>Região: <b>%{customdata[1]}</b><extra></extra>'
            };
        });
    }, [scatterPoints, intraColorMode, ppgColors, regionColors, notaColors]);

    const ageGradeLayout = {
        autosize: true,
        height: 500,
        margin: { l: 80, r: 20, t: 35, b: 80 },
        xaxis: { 
            title: 'Nota CAPES', 
            showgrid: true, 
            zeroline: false,
            range: [2.5, 7.5],
            tickvals: [3, 4, 5, 6, 7]
        },
        yaxis: { 
            title: 'Idade do Programa (Anos desde a Criação)', 
            showgrid: true,
            range: [0, 60],
            tickvals: [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
        },
        hovermode: 'closest',
        legend: {
            orientation: 'h',
            yanchor: 'top',
            y: -0.15,
            xanchor: 'center',
            x: 0.5,
            font: { size: 9 },
            bgcolor: 'rgba(255,255,255,0.5)',
        },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(250, 250, 250, 0.7)',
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
                <div className="flex items-center justify-between w-full">
                    <div className="flex items-center gap-3 shrink-0">
                        <div className="p-2 bg-emerald-100 rounded-lg">
                            <BarChart3 className="text-emerald-700" size={20} />
                        </div>
                        <div>
                            <h3 className="text-sm font-bold text-gray-800">Coesão Temática (Intra-Cluster)</h3>
                        </div>
                    </div>

                    <button
                        onClick={() => {
                            let filename = 'grafico_coesao_intra_cluster.png';
                            if (currentIntraSlide === 1) filename = 'dispersao_coesao_vs_idade.png';
                            if (currentIntraSlide === 2) filename = 'dispersao_idade_vs_nota.png';
                            handleDownload(intraRef, filename);
                        }}
                        className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors flex items-center gap-2 shadow-sm whitespace-nowrap"
                    >
                        <FileImage size={16} /> <span>Baixar Gráfico</span>
                    </button>
                </div>
            }>
                <div className="space-y-4">
                    {/* Subheader Toolbar */}
                    <div className="flex flex-col sm:flex-row items-center justify-between bg-slate-50 border border-slate-200/60 rounded-xl p-3 gap-3">
                        {intraGroupBy === 'ppg' ? (
                            <div className="flex items-center gap-2 bg-white px-3 py-1.5 rounded-xl border border-gray-200 shadow-sm">
                                <button
                                    onClick={() => setCurrentIntraSlide(prev => (prev === 0 ? 2 : prev - 1))}
                                    className="p-1 hover:bg-gray-100 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronLeft size={18} />
                                </button>
                                <span className="text-[10px] font-black text-gray-700 uppercase tracking-widest min-w-[170px] text-center">
                                    {currentIntraSlide === 0 && "Coesão por Programa"}
                                    {currentIntraSlide === 1 && "Dispersão: Coesão x Idade"}
                                    {currentIntraSlide === 2 && "Dispersão: Idade x Nota"}
                                </span>
                                <button
                                    onClick={() => setCurrentIntraSlide(prev => (prev === 2 ? 0 : prev + 1))}
                                    className="p-1 hover:bg-gray-100 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronRight size={18} />
                                </button>
                            </div>
                        ) : (
                            <div className="flex items-center bg-white px-3 py-1.5 rounded-xl border border-gray-200 shadow-sm">
                                <span className="text-[10px] font-black text-gray-700 uppercase tracking-widest min-w-[170px] text-center">
                                    {intraGroupBy === 'regiao' ? "Coesão por Região" : "Coesão por Nota CAPES"}
                                </span>
                            </div>
                        )}

                        <div className="flex flex-wrap items-center gap-3">
                            {/* Agrupar por Selector */}
                            <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-200 shadow-sm">
                                <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest px-2">Agrupar:</span>
                                <button
                                    onClick={() => setIntraGroupBy('ppg')}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraGroupBy === 'ppg' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    PPGs
                                </button>
                                <button
                                    onClick={() => { setIntraGroupBy('regiao'); setCurrentIntraSlide(0); }}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraGroupBy === 'regiao' ? 'bg-blue-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    Regiões
                                </button>
                                <button
                                    onClick={() => { setIntraGroupBy('nota'); setCurrentIntraSlide(0); }}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraGroupBy === 'nota' ? 'bg-amber-500 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    Notas CAPES
                                </button>
                            </div>

                            {/* Colorir por (apenas no agrupamento por ppg) */}
                            {intraGroupBy === 'ppg' && (
                                <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-200 shadow-sm">
                                    <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest px-2">Colorir por:</span>
                                    <button
                                        onClick={() => setIntraColorMode('default')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraColorMode === 'default' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Palette size={12} />
                                        <span>{currentIntraSlide === 0 ? "Padrão" : "Por Programa"}</span>
                                    </button>
                                    <button
                                        onClick={() => setIntraColorMode('regiao')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraColorMode === 'regiao' ? 'bg-blue-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Globe size={12} />
                                        <span>{currentIntraSlide === 0 ? "Região" : "Por Região"}</span>
                                    </button>
                                    <button
                                        onClick={() => setIntraColorMode('nota')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${intraColorMode === 'nota' ? 'bg-amber-500 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Star size={12} />
                                        <span>{currentIntraSlide === 2 ? "Por Similaridade" : "Nota CAPES"}</span>
                                    </button>
                                </div>
                            )}
                        </div>
                    </div>

                    <div className="flex items-center justify-between border-b border-gray-100 pb-2">
                        <button
                            onClick={() => setShowIntraExp(!showIntraExp)}
                            className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 hover:text-indigo-700 transition-colors w-fit group"
                        >
                            <HelpCircle size={12} className="group-hover:rotate-12 transition-transform" />
                            <span>O que estamos analisando nesta sessão?</span>
                            {showIntraExp ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                    </div>

                    {showIntraExp && (
                        <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300">
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                <strong>Coesão Temática (Similaridade Intra-Cluster):</strong> Esta métrica avalia o grau de aderência e homogeneidade de pesquisa dentro do ambiente endógeno de um mesmo PPG, Região Geográfica ou Nota CAPES. Determinada pela média aritmética pontual da distância de cosseno pairwise (par a par) entre a totalidade dos vetores de publicações pertencentes internamente àquela subpopulação. Valores próximos a 1.0 sinalizam afunilamento disciplinar consistente, enquanto valores menores indicam dispersão vocabular.
                            </p>
                        </div>
                    )}

                    {loadingIntra ? (
                        <div className="h-64 flex items-center justify-center"><Spinner /></div>
                    ) : intraData.length === 0 ? (
                        <div className="h-64 flex items-center justify-center text-gray-500">Dados insuficientes para cálculo intra-cluster.</div>
                    ) : (
                        <div className="w-full bg-white rounded-xl border border-gray-100 relative p-4 animate-in fade-in zoom-in-95 duration-500" ref={intraRef}>
                            <h3 className="text-sm font-bold text-gray-700 text-center mt-2 mb-4">
                                {currentIntraSlide === 0 && (intraGroupBy === 'regiao' ? "Coesão Temática por Região" : (intraGroupBy === 'nota' ? "Coesão Temática por Nota CAPES" : "Coesão Temática por PPG"))}
                                {currentIntraSlide === 1 && "Coesão Temática vs. Idade do Programa"}
                                {currentIntraSlide === 2 && "Idade do Programa vs. Nota CAPES"}
                            </h3>
                            <div className="overflow-x-auto pt-2">
                                {currentIntraSlide === 0 && (
                                    <Plot
                                        data={intraPlotData}
                                        layout={intraLayout}
                                        config={{ responsive: true, displayModeBar: false }}
                                        style={{ width: '100%' }}
                                        useResizeHandler={true}
                                    />
                                )}
                                {currentIntraSlide === 1 && (
                                    <Plot
                                        data={finalScatterPlotData}
                                        layout={scatterLayout}
                                        config={{ responsive: true, displayModeBar: false }}
                                        style={{ width: '100%', height: '500px' }}
                                        useResizeHandler={true}
                                    />
                                )}
                                {currentIntraSlide === 2 && (
                                    <Plot
                                        data={ageGradePlotData}
                                        layout={ageGradeLayout}
                                        config={{ responsive: true, displayModeBar: false }}
                                        style={{ width: '100%', height: '500px' }}
                                        useResizeHandler={true}
                                    />
                                )}
                            </div>

                            {currentIntraSlide === 0 && intraColorMode === 'regiao' && (
                                <div className="flex flex-wrap items-center justify-center gap-4 mt-4 bg-gray-50 p-3 rounded-xl border border-gray-100/80">
                                    <span className="text-[9px] font-black text-gray-400 uppercase tracking-wider">Regiões:</span>
                                    {Object.entries(regionColors).map(([region, color]) => (
                                        <div key={region} className="flex items-center gap-1.5 text-[10px] font-bold text-gray-600">
                                            <span className="w-2.5 h-2.5 rounded-full shadow-inner" style={{ backgroundColor: color }}></span>
                                            <span>{region}</span>
                                        </div>
                                    ))}
                                </div>
                            )}

                            {currentIntraSlide === 0 && intraColorMode === 'nota' && (
                                <div className="flex flex-wrap items-center justify-center gap-4 mt-4 bg-gray-50 p-3 rounded-xl border border-gray-100/80">
                                    <span className="text-[9px] font-black text-gray-400 uppercase tracking-wider">Notas CAPES:</span>
                                    {Object.entries(notaColors).map(([nota, color]) => (
                                        <div key={nota} className="flex items-center gap-1.5 text-[10px] font-bold text-gray-600">
                                            <span className="w-2.5 h-2.5 rounded-full shadow-inner" style={{ backgroundColor: color }}></span>
                                            <span>Nota {nota}</span>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </Card>

            {/* INTER-CLUSTER */}
            <Card title={
                <div className="flex items-center justify-between w-full">
                    <div className="flex items-center gap-3 shrink-0">
                        <div className="p-2 bg-blue-100 rounded-lg">
                            <Network className="text-blue-700" size={20} />
                        </div>
                        <div>
                            <h3 className="text-sm font-bold text-gray-800">Proximidade Semântica (Inter-Cluster)</h3>
                        </div>
                    </div>

                    <button
                        onClick={() => handleDownload(currentInterSlide === 0 ? heatmapRef : containerRef, currentInterSlide === 0 ? 'heatmap_correlacao.png' : 'grafo_simbiose.png')}
                        className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors flex items-center gap-2 shadow-sm whitespace-nowrap"
                    >
                        <FileImage size={16} /> <span>Baixar Gráfico</span>
                    </button>
                </div>
            }>
                <div className="space-y-4">
                    {/* Subheader Toolbar */}
                    <div className="flex flex-col sm:flex-row items-center justify-between bg-slate-50 border border-slate-200/60 rounded-xl p-3 gap-3">
                        {/* Seletor do Gráfico (Centralizado/Esquerda) */}
                        <div className="flex items-center gap-2 bg-white px-3 py-1.5 rounded-xl border border-gray-200 shadow-sm">
                            <button
                                onClick={() => setCurrentInterSlide(prev => (prev === 0 ? 1 : 0))}
                                className="p-1 hover:bg-gray-100 rounded-full transition-colors text-gray-500"
                            >
                                <ChevronLeft size={18} />
                            </button>
                            <span className="text-[10px] font-black text-gray-700 uppercase tracking-widest min-w-[150px] text-center">
                                {currentInterSlide === 0 ? "Matriz de Correlação" : "Grafo de Simbiose"}
                            </span>
                            <button
                                onClick={() => setCurrentInterSlide(prev => (prev === 0 ? 1 : 0))}
                                className="p-1 hover:bg-gray-100 rounded-full transition-colors text-gray-500"
                            >
                                <ChevronRight size={18} />
                            </button>
                        </div>

                        {/* Controles de Agrupamento e Exibição */}
                        <div className="flex flex-wrap items-center gap-3">
                            <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-200 shadow-sm">
                                <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest px-2">Agrupar:</span>
                                <button
                                    onClick={() => setInterGroupBy('ppg')}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interGroupBy === 'ppg' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    PPGs
                                </button>
                                <button
                                    onClick={() => setInterGroupBy('regiao')}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interGroupBy === 'regiao' ? 'bg-blue-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    Regiões
                                </button>
                                <button
                                    onClick={() => setInterGroupBy('nota')}
                                    className={`px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interGroupBy === 'nota' ? 'bg-amber-500 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                >
                                    Notas CAPES
                                </button>
                            </div>

                            {/* Colorir por - only visible when grouping by ppg and on ForceGraph slide */}
                            {interGroupBy === 'ppg' && currentInterSlide === 1 && (
                                <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-200 shadow-sm">
                                    <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest px-2">Colorir por:</span>
                                    <button
                                        onClick={() => setInterColorMode('default')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interColorMode === 'default' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Palette size={12} />
                                        <span>Padrão</span>
                                    </button>
                                    <button
                                        onClick={() => setInterColorMode('regiao')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interColorMode === 'regiao' ? 'bg-blue-600 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Globe size={12} />
                                        <span>Região</span>
                                    </button>
                                    <button
                                        onClick={() => setInterColorMode('nota')}
                                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${interColorMode === 'nota' ? 'bg-amber-500 text-white shadow-sm' : 'text-gray-500 hover:bg-gray-100'}`}
                                    >
                                        <Star size={12} />
                                        <span>Nota CAPES</span>
                                    </button>
                                </div>
                            )}

                            {currentInterSlide === 0 && (
                                <button
                                    onClick={() => setShowHeatmapValues(!showHeatmapValues)}
                                    className={`px-3 py-1.5 text-[10px] font-bold rounded-xl transition-colors shadow-sm border ${showHeatmapValues ? 'bg-indigo-50 text-indigo-700 border-indigo-200' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50'}`}
                                >
                                    {showHeatmapValues ? 'Ocultar Valores' : 'Exibir Valores'}
                                </button>
                            )}
                        </div>
                    </div>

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
                                <strong>Proximidade Semântica (Extra-Cluster):</strong> Mensura a atração em macroescala, descobrindo as semelhanças e "simbioses" acadêmicas entre domínios de PPGs, Regiões ou Notas CAPES distintos. Cada agrupamento foi reduzido espacialmente a seu "centro de massa" (Centróide - a média de todos os vetores constituintes).
                            </p>
                            <p className="text-[11px] text-indigo-700 leading-relaxed mb-2">
                                <strong>Mapa de Correlação (Heatmap):</strong> Aferido por arranjo de matrizes cartesianas exibindo a Similaridade Cosseno cruzada sob forma gráfica bidimensional e de densidade.
                            </p>
                            <p className="text-[11px] text-indigo-700 leading-relaxed">
                                <strong>Grafo Dinâmico Força-Dirigido:</strong> Uma rede estatística complexa. Os Vértices são os PPGs, Regiões ou Notas CAPES dimensionados pela capacidade do acervo acadêmico. As arestas materializam o grau da distância vetorial, estabelecendo distâncias encurtadas para representar semelhanças altas sob uma gravidade Barnes-Hut interativa.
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
                                    <h3 className="text-sm font-bold text-gray-700 text-center mt-2 mb-4">
                                        {interGroupBy === 'regiao' && "Matriz de Correlação Semântica por Região"}
                                        {interGroupBy === 'nota' && "Matriz de Correlação Semântica por Nota CAPES"}
                                        {interGroupBy === 'ppg' && "Matriz de Correlação Semântica entre PPGs"}
                                    </h3>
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
                                            graphData={interData}
                                            nodeLabel={node => `
                                                <div style="background: rgba(255, 255, 255, 0.9); padding: 4px 8px; border-radius: 4px; color: #374151; font-family: sans-serif; border: 1px solid #f3f4f6;">
                                                    <div style="font-size: 11px; font-weight: 600;">${node.full_name || node.name}</div>
                                                    <div style="font-size: 10px; color: #6b7280; margin-top: 2px;">Região: <b>${node.regiao || 'N/A'}</b> | Nota CAPES: <b>${node.nota || 'N/A'}</b></div>
                                                    <div style="font-size: 10px; color: #6b7280; margin-top: 2px;">Trabalhos na Sessão: <b>${node.count || 0}</b></div>
                                                </div>
                                            `}
                                            nodeVal={node => Math.sqrt(node.val) * 1.8}
                                            linkWidth={link => Math.pow(link.weight, 5) * 1.5 + 0.2}
                                            linkColor={link => `rgba(99, 102, 241, ${link.weight * 0.5})`}
                                            linkDirectionalArrowLength={interGroupBy === 'ppg' ? 3.5 : 0}
                                            linkDirectionalArrowRelPos={1}
                                            linkCurvature={interGroupBy === 'ppg' ? 0.15 : 0}
                                            linkDirectionalParticles={link => link.weight > 0.65 ? 2 : 0}
                                            linkDirectionalParticleSpeed={link => link.weight * 0.01}
                                            linkDirectionalParticleWidth={1.5}
                                            nodeCanvasObject={(node, ctx, globalScale) => {
                                                const label = node.name;
                                                const fontSize = 11 / globalScale;

                                                const nodeR = Math.sqrt(node.val) * 2.1;

                                                let fillColor = '#10b981';
                                                if (interGroupBy === 'regiao') {
                                                    fillColor = regionColors[node.name.toUpperCase()] || '#0055d4';
                                                } else if (interGroupBy === 'nota') {
                                                    const cleanNota = node.name.replace('Nota ', '');
                                                    fillColor = notaColors[cleanNota] || '#ff8c00';
                                                } else {
                                                    // interGroupBy === 'ppg'
                                                    if (interColorMode === 'regiao') {
                                                        fillColor = regionColors[(node.regiao || 'N/A').toUpperCase()] || '#10b981';
                                                    } else if (interColorMode === 'nota') {
                                                        const cleanNota = (node.nota || 'N/A').replace('Nota ', '');
                                                        fillColor = notaColors[cleanNota] || '#10b981';
                                                    } else {
                                                        fillColor = '#4f46e5';
                                                    }
                                                }

                                                ctx.beginPath();
                                                ctx.arc(node.x, node.y, nodeR, 0, 2 * Math.PI, false);
                                                ctx.fillStyle = fillColor;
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

                            {/* Afinidades Semânticas Extremas (Maiores e Menores Similaridades) */}
                            {ppgSimilarities.highest.length > 0 && (
                                <div className="flex flex-col gap-6 mt-6 animate-in fade-in slide-in-from-bottom-2 duration-500">
                                    {/* Card Maiores Similaridades */}
                                    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden p-5 flex flex-col justify-between hover:border-gray-200 hover:shadow-md transition-all duration-300" ref={highestRef}>
                                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
                                            <div className="flex items-center gap-3">
                                                <div className="p-2 bg-emerald-50 rounded-xl text-emerald-600">
                                                    <ChevronUp size={18} />
                                                </div>
                                                <div>
                                                    <h4 className="text-sm font-bold text-gray-900 leading-tight">
                                                        {interGroupBy === 'regiao' && "Top 5 Maiores Afinidades Semânticas por Região"}
                                                        {interGroupBy === 'nota' && "Top 5 Maiores Afinidades Semânticas por Nota CAPES"}
                                                        {interGroupBy === 'ppg' && "Top 5 Maiores Afinidades Semânticas entre PPGs"}
                                                    </h4>
                                                    <p className="text-[10px] text-gray-400 mt-0.5">As maiores similaridades inter-cluster observadas.</p>
                                                </div>
                                            </div>
                                            <button
                                                data-html2canvas-ignore
                                                onClick={() => handleDownload(highestRef, 'maiores_afinidades_semanticas.png')}
                                                className="px-3 py-1.5 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 rounded-lg text-[10px] font-black uppercase tracking-wider transition-all flex items-center gap-1.5 shadow-sm border border-emerald-200 w-fit cursor-pointer"
                                            >
                                                <FileImage size={13} />
                                                <span>Baixar Tabela</span>
                                            </button>
                                        </div>
                                        
                                        <div className="overflow-x-auto border border-gray-100 rounded-xl">
                                            <table className="min-w-full divide-y divide-gray-100">
                                                <thead className="bg-gray-50">
                                                    <tr className="divide-x divide-gray-100">
                                                        <th className="px-3 py-2 text-center text-[9px] font-black text-gray-500 uppercase tracking-widest bg-emerald-50/20 text-emerald-800 w-16">Sim.</th>
                                                        <th className="px-3 py-2 text-left text-[9px] font-black text-gray-400 uppercase tracking-widest w-36">PPG 1</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-12">Nota</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-16">Região</th>
                                                        <th className="px-3 py-2 text-left text-[9px] font-black text-gray-400 uppercase tracking-widest w-36">PPG 2</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-12">Nota</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-16">Região</th>
                                                    </tr>
                                                </thead>
                                                <tbody className="bg-white divide-y divide-gray-100 text-[10px]">
                                                    {ppgSimilarities.highest.map((item, idx) => (
                                                        <tr key={idx} className="hover:bg-gray-50/50 transition-colors divide-x divide-gray-100">
                                                            <td className="px-3 py-2.5 text-center font-mono font-bold bg-emerald-50/10 text-emerald-700">
                                                                {item.value.toFixed(4)}
                                                            </td>
                                                            <td className="px-3 py-2.5 font-bold text-gray-800">
                                                                {item.ppg1.name}
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center">
                                                                <span className="px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-600 font-bold text-[9px]">
                                                                    {item.ppg1.nota || 'N/A'}
                                                                </span>
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center text-gray-500 font-medium">
                                                                {item.ppg1.regiao || 'N/A'}
                                                            </td>
                                                            <td className="px-3 py-2.5 font-bold text-gray-800">
                                                                {item.ppg2.name}
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center">
                                                                <span className="px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-600 font-bold text-[9px]">
                                                                    {item.ppg2.nota || 'N/A'}
                                                                </span>
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center text-gray-500 font-medium">
                                                                {item.ppg2.regiao || 'N/A'}
                                                            </td>
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    </div>

                                    {/* Card Menores Similaridades */}
                                    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden p-5 flex flex-col justify-between hover:border-gray-200 hover:shadow-md transition-all duration-300" ref={lowestRef}>
                                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
                                            <div className="flex items-center gap-3">
                                                <div className="p-2 bg-rose-50 rounded-xl text-rose-600">
                                                    <ChevronDown size={18} />
                                                </div>
                                                <div>
                                                    <h4 className="text-sm font-bold text-gray-900 leading-tight">Top 5 Menores Afinidades Semânticas</h4>
                                                    <p className="text-[10px] text-gray-400 mt-0.5">As menores similaridades inter-cluster observadas entre PPGs.</p>
                                                </div>
                                            </div>
                                            <button
                                                data-html2canvas-ignore
                                                onClick={() => handleDownload(lowestRef, 'menores_afinidades_semanticas.png')}
                                                className="px-3 py-1.5 bg-rose-50 text-rose-700 hover:bg-rose-100 rounded-lg text-[10px] font-black uppercase tracking-wider transition-all flex items-center gap-1.5 shadow-sm border border-rose-200 w-fit cursor-pointer"
                                            >
                                                <FileImage size={13} />
                                                <span>Baixar Tabela</span>
                                            </button>
                                        </div>
                                        
                                        <div className="overflow-x-auto border border-gray-100 rounded-xl">
                                            <table className="min-w-full divide-y divide-gray-100">
                                                <thead className="bg-gray-50">
                                                    <tr className="divide-x divide-gray-100">
                                                        <th className="px-3 py-2 text-center text-[9px] font-black text-gray-500 uppercase tracking-widest bg-rose-50/20 text-rose-800 w-16">Sim.</th>
                                                        <th className="px-3 py-2 text-left text-[9px] font-black text-gray-400 uppercase tracking-widest w-36">PPG 1</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-12">Nota</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-16">Região</th>
                                                        <th className="px-3 py-2 text-left text-[9px] font-black text-gray-400 uppercase tracking-widest w-36">PPG 2</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-12">Nota</th>
                                                        <th className="px-2 py-2 text-center text-[9px] font-black text-gray-400 uppercase tracking-widest w-16">Região</th>
                                                    </tr>
                                                </thead>
                                                <tbody className="bg-white divide-y divide-gray-100 text-[10px]">
                                                    {ppgSimilarities.lowest.map((item, idx) => (
                                                        <tr key={idx} className="hover:bg-gray-50/50 transition-colors divide-x divide-gray-100">
                                                            <td className="px-3 py-2.5 text-center font-mono font-bold bg-rose-50/10 text-rose-700">
                                                                {item.value.toFixed(4)}
                                                            </td>
                                                            <td className="px-3 py-2.5 font-bold text-gray-800">
                                                                {item.ppg1.name}
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center">
                                                                <span className="px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-600 font-bold text-[9px]">
                                                                    {item.ppg1.nota || 'N/A'}
                                                                </span>
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center text-gray-500 font-medium">
                                                                {item.ppg1.regiao || 'N/A'}
                                                            </td>
                                                            <td className="px-3 py-2.5 font-bold text-gray-800">
                                                                {item.ppg2.name}
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center">
                                                                <span className="px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-600 font-bold text-[9px]">
                                                                    {item.ppg2.nota || 'N/A'}
                                                                </span>
                                                            </td>
                                                            <td className="px-2 py-2.5 text-center text-gray-500 font-medium">
                                                                {item.ppg2.regiao || 'N/A'}
                                                            </td>
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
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

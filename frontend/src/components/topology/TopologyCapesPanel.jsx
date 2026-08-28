import React, { useState, useMemo, useEffect } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import Card from '../Card';
import { Award, ShieldCheck, Sliders, Target, BarChart2 } from 'lucide-react';
import HelpTooltip from './HelpTooltip';
import TopologyProximity3DContainer from './TopologyProximity3DContainer';

const Plot = createPlotlyComponent(Plotly);

// Cores para as Notas CAPES (escala de excelência de alto contraste)
const CAPES_COLORS = {
    'Nota 3': '#F97316', // Laranja vibrante
    'Nota 4': '#EF4444', // Vermelho vibrante
    'Nota 5': '#10B981', // Verde Esmeralda
    'Nota 6': '#0284C7', // Azul Sky
    'Nota 7': '#8B5CF6', // Roxo/Púrpura de Excelência
};



const TopologyCapesPanel = ({ groups = [], documents = [], thresholdMethod = 'mean' }) => {
    const [centroidMode, setCentroidMode] = useState('obs'); // 'obs' | 'bal' | 'sub'
    const [densityMode, setDensityMode] = useState('global'); // 'global' | 'intragroup' | 'intergroup'
    const [groupLabelOffsets, setGroupLabelOffsets] = useState({});
    const [labelLayoutRevision, setLabelLayoutRevision] = useState(0);
    const [labelDisplayMode, setLabelDisplayMode] = useState('auto'); // 'none' | 'auto'
    const [highlightedCapes, setHighlightedCapes] = useState('');
    const [hiddenGroups, setHiddenGroups] = useState(new Set());

    // Estado para a Nota CAPES selecionada
    const [selectedCapes, setSelectedCapes] = useState('');

    useEffect(() => {
        if (groups.length > 0 && !selectedCapes) {
            setSelectedCapes(groups[0].group_key);
        }
    }, [groups, selectedCapes]);

    const handleLegendClick = (event) => {
        const traceName = event.data[event.curveNumber]?.name;
        if (!traceName) return false;

        setHiddenGroups(prev => {
            const next = new Set(prev);
            if (next.has(traceName)) {
                next.delete(traceName);
            } else {
                next.add(traceName);
            }
            return next;
        });
        return false;
    };

    const handleLegendDoubleClick = (event) => {
        const clickedName = event.data[event.curveNumber]?.name;
        if (!clickedName) return false;

        setHiddenGroups(() => {
            const next = new Set();
            groups.forEach(g => {
                if (g.group_key !== clickedName) {
                    next.add(g.group_key);
                }
            });
            return next;
        });
        return false;
    };

    const getCentralityVal = (g, mode = centroidMode) => {
        if (mode === 'bal') return g.centralidade_balanceada ?? g.centralidade_media;
        if (mode === 'sub') return g.centralidade_amostrada ?? g.centralidade_media;
        return g.centralidade_observada ?? g.centralidade_media;
    };

    const getDensityVal = (g) => {
        if (densityMode === 'intragroup') return g.densidade_intragrupo_media ?? g.densidade_media ?? 0;
        if (densityMode === 'intergroup') return g.densidade_intergrupo_media ?? g.densidade_media ?? 0;
        return g.densidade_media ?? 0;
    };

    const getGroupQuadrant = (g) => {
        const centroidKey = centroidMode === 'bal' ? 'bal' : centroidMode === 'sub' ? 'sub' : 'obs';
        const densityKey = densityMode === 'intragroup' ? 'intragroup' : densityMode === 'intergroup' ? 'intergroup' : 'global';
        return g[`quadrante_grupo_${centroidKey}_${densityKey}`] || g[`quadrante_grupo_${centroidKey}_global`] || 'indeterminado';
    };

    const getThreshold = (values) => {
        if (thresholdMethod === 'mean') {
            return values.reduce((sum, value) => sum + value, 0) / (values.length || 1);
        }
        const sorted = [...values].sort((a, b) => a - b);
        const middle = Math.floor(sorted.length / 2);
        return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
    };

    const getDocDensityVal = (d) => {
        if (densityMode === 'intragroup') return d.densidade_intragrupo_nc;
        if (densityMode === 'intergroup') return d.densidade_intergrupo_nc;
        return d.densidade_local ?? 0;
    };

    const getCentroidModeLabel = (mode = centroidMode) => {
        if (mode === 'bal') return '2. Balanceado (Média das Médias)';
        if (mode === 'sub') return '3. Amostrado (Monte Carlo / Bootstrap)';
        return '1. Observado (Estrutura Bruta Total)';
    };

    const parseCapesGrade = (key) => {
        if (!key) return 0;
        const match = String(key).match(/\d+/);
        return match ? parseInt(match[0], 10) : 0;
    };

    // Ordenação dos estratos CAPES do maior para o menor (Nota 7 -> Nota 3)
    const sortedGroups = useMemo(() => {
        return [...groups].sort((a, b) => parseCapesGrade(b.group_key) - parseCapesGrade(a.group_key));
    }, [groups]);

    // Dados para o Gráfico de Dispersão 2D com os 4 Quadrantes por Nota CAPES
    const { scatter2DTraces, scatter2DLayout, draggableLabelKeys = [] } = useMemo(() => {
        if (!sortedGroups || sortedGroups.length === 0) return { scatter2DTraces: [], scatter2DLayout: {}, draggableLabelKeys: [] };

        const cents = sortedGroups.map(g => getCentralityVal(g, centroidMode));
        const denss = sortedGroups.map(g => getDensityVal(g));

        const meanC = getThreshold(cents);
        const meanD = getThreshold(denss);

        const quadConfig = {
            nucleo_consolidado: 'Q1 — Núcleo Consolidado',
            nucleo_heterogeneo: 'Q2 — Núcleo Heterogêneo',
            especialidade_consolidada: 'Q3 — Especialidade Consolidada',
            periferia_dispersa: 'Q4 — Periferia Dispersa',
        };

        const extraAnnotations = [];
        const capesCalloutAnnotations = [];
        const draggableLabelKeys = [];
        const extraAnnotationKeys = [];

        if (labelDisplayMode !== 'none') {
            const coords = sortedGroups.map(g => ({
                cVal: getCentralityVal(g, centroidMode),
                dVal: getDensityVal(g)
            }));

            sortedGroups.forEach((g, idx) => {
                const { cVal, dVal } = coords[idx];
                const color = CAPES_COLORS[g.group_key] || '#6366F1';
                const isHighlighted = highlightedCapes && g.group_key === highlightedCapes;

                if (isHighlighted || hiddenGroups.has(g.group_key)) return;

                const dx = (cVal - meanC) || ((idx + 1) * 0.01);
                const dy = (dVal - meanD) || ((idx + 1) * 0.01);
                const angle = Math.atan2(dy, dx);

                const radius = 18;
                const ax = Math.cos(angle) * radius;
                const ay = -Math.sin(angle) * radius;
                const savedOffset = groupLabelOffsets[g.group_key];

                capesCalloutAnnotations.push({
                    x: cVal,
                    y: dVal,
                    text: `<b>${g.group_key}</b>`,
                    showarrow: true,
                    arrowhead: 0,
                    arrowwidth: 1.5,
                    arrowcolor: color,
                    ax: savedOffset?.ax ?? ax,
                    ay: savedOffset?.ay ?? ay,
                    font: { size: 9, color: '#0F172A', family: 'Inter, sans-serif' },
                    bgcolor: 'rgba(255, 255, 255, 0.95)',
                    bordercolor: color,
                    borderpad: 2,
                    borderwidth: 1.5,
                });
                draggableLabelKeys.push(g.group_key);
            });
        }

        const traces = sortedGroups.map((g) => {
            const cVal = getCentralityVal(g, centroidMode);
            const dVal = getDensityVal(g);
            const quadrant = getGroupQuadrant(g);
            const qLabel = quadConfig[quadrant] || (quadrant === 'indeterminado' ? 'Sem dados suficientes' : quadrant.replace(/_/g, ' '));
            const color = CAPES_COLORS[g.group_key] || '#6366F1';
            const isHighlighted = highlightedCapes && g.group_key === highlightedCapes;

            if (isHighlighted) {
                const savedOffset = groupLabelOffsets[g.group_key];
                extraAnnotations.push({
                    x: cVal,
                    y: dVal,
                    text: `<b>${g.group_key}</b>`,
                    showarrow: true,
                    arrowhead: 2,
                    ax: savedOffset?.ax ?? 0,
                    ay: savedOffset?.ay ?? -35,
                    font: { color: '#FFFFFF', size: 11, family: 'Inter, sans-serif' },
                    bgcolor: '#4F46E5',
                    bordercolor: '#312E81',
                    borderpad: 4,
                });
                extraAnnotationKeys.push(g.group_key);
            }

            const densLabel = densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global';

            return {
                name: g.group_key,
                x: [cVal],
                y: [dVal],
                mode: 'markers',
                type: 'scatter',
                visible: hiddenGroups.has(g.group_key) ? 'legendonly' : true,
                text: [g.group_key],
                marker: {
                    size: isHighlighted ? 26 : Math.max(16, Math.min(24, 12 + Math.sqrt(g.total_docs || 1) * 0.18)),
                    color: color,
                    opacity: isHighlighted ? 1 : 0.9,
                    line: { width: isHighlighted ? 3 : 2, color: isHighlighted ? '#1E1B4B' : '#FFFFFF' }
                },
                hoverinfo: 'text',
                hovertext: [
                    `<span style="font-size:11px;"><b>${g.group_key}</b><br>` +
                    `Centralidade (${getCentroidModeLabel(centroidMode)}): <b>${cVal.toFixed(4)}</b><br>` +
                    `Densidade (${densLabel}): <b>${dVal.toFixed(4)}</b><br>` +
                    `Quadrante Predominante: <b>${qLabel}</b><br>` +
                    `Total de Trabalhos: <b>${g.total_docs}</b><br>` +
                    `IPLNC Médio: <b>${(g.ipl_medio ?? cVal).toFixed(4)}</b><br>` +
                    `Núcleo Global (Top 20%): <b>${g.participacao_nucleo_global ?? 0}%</b> | Periferia: <b>${g.participacao_periferia_global ?? 0}%</b><br>` +
                    `Integração Média: <b>${((g.integracao_media ?? 0) * 100).toFixed(1)}%</b> | Homofilia: <b>${((g.homofilia_media ?? 0) * 100).toFixed(1)}%</b></span>`
                ]
            };
        });

        const baseAnnotations = [
            {
                x: 0.98, y: 0.98, xref: 'paper', yref: 'paper', xanchor: 'right', yanchor: 'top',
                text: '<b>Q1: Núcleo Consolidado</b>',
                showarrow: false, font: { color: '#4F46E5', size: 10 },
                bgcolor: 'rgba(238, 242, 255, 0.9)', bordercolor: '#C7D2FE', borderpad: 5
            },
            {
                x: 0.98, y: 0.02, xref: 'paper', yref: 'paper', xanchor: 'right', yanchor: 'bottom',
                text: '<b>Q2: Núcleo Heterogêneo</b>',
                showarrow: false, font: { color: '#0284C7', size: 10 },
                bgcolor: 'rgba(240, 249, 255, 0.9)', bordercolor: '#BAE6FD', borderpad: 5
            },
            {
                x: 0.02, y: 0.98, xref: 'paper', yref: 'paper', xanchor: 'left', yanchor: 'top',
                text: '<b>Q3: Especialidade Consolidada</b>',
                showarrow: false, font: { color: '#059669', size: 10 },
                bgcolor: 'rgba(236, 253, 245, 0.9)', bordercolor: '#A7F3D0', borderpad: 5
            },
            {
                x: 0.02, y: 0.02, xref: 'paper', yref: 'paper', xanchor: 'left', yanchor: 'bottom',
                text: '<b>Q4: Periferia Dispersa</b>',
                showarrow: false, font: { color: '#D97706', size: 10 },
                bgcolor: 'rgba(254, 243, 199, 0.9)', bordercolor: '#FDE68A', borderpad: 5
            },
        ];

        const densTitle = densityMode === 'intragroup' ? 'INTRAGRUPO' : densityMode === 'intergroup' ? 'INTERGRUPO' : 'GLOBAL';

        const layout = {
            autosize: true,
            height: 520,
            uirevision: `${centroidMode}-${densityMode}-${labelDisplayMode}-${Array.from(hiddenGroups).sort().join(',')}-${labelLayoutRevision}`,
            margin: { l: 60, r: 40, b: 80, t: 30 },
            xaxis: {
                title: {
                    text: '<b>CENTRALIDADE MÉDIA DA NOTA CAPES</b>',
                    font: { size: 12, color: '#1E293B', family: 'Inter, sans-serif' }
                },
                showgrid: true,
                zeroline: false
            },
            yaxis: {
                title: {
                    text: `<b>DENSIDADE MÉDIA DA NOTA CAPES (${densTitle})</b>`,
                    font: { size: 12, color: '#1E293B', family: 'Inter, sans-serif' }
                },
                showgrid: true,
                zeroline: false
            },
            shapes: [
                {
                    type: 'line',
                    x0: meanC, x1: meanC, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#6366F1', width: 1.5, dash: 'dashdot' },
                },
                {
                    type: 'line',
                    x0: 0, x1: 1, xref: 'paper', y0: meanD, y1: meanD,
                    line: { color: '#6366F1', width: 1.5, dash: 'dashdot' },
                },
            ],
            annotations: [...baseAnnotations, ...capesCalloutAnnotations, ...extraAnnotations],
            legend: { orientation: 'h', y: -0.20, x: 0.5, xanchor: 'center', font: { size: 11 }, itemsizing: 'constant' },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(255,255,255,1)',
        };

        return { scatter2DTraces: traces, scatter2DLayout: layout, draggableLabelKeys: [...draggableLabelKeys, ...extraAnnotationKeys] };
    }, [groups, centroidMode, densityMode, thresholdMethod, groupLabelOffsets, labelLayoutRevision, labelDisplayMode, highlightedCapes, hiddenGroups]);

    const handleGroupLabelRelayout = (event) => {
        const annotationUpdates = Object.entries(event).map(([path, value]) => {
            const match = path.match(/^annotations\[(\d+)\]\.(x|y|ax|ay)$/);
            return match ? { index: Number(match[1]), property: match[2], value } : null;
        }).filter(Boolean);

        if (annotationUpdates.length === 0) return;

        const validUpdates = annotationUpdates.filter(({ index, property }) => (
            draggableLabelKeys[index - 4] && (property === 'ax' || property === 'ay')
        ));

        if (validUpdates.length === 0) return;

        setGroupLabelOffsets((current) => {
            const next = { ...current };
            validUpdates.forEach(({ index, property, value }) => {
                const groupKey = draggableLabelKeys[index - 4];
                next[groupKey] = { ...next[groupKey], [property]: value };
            });
            return next;
        });
    };

    // Publicações da Nota CAPES selecionada
    const selectedCapesDocs = useMemo(() => {
        if (!selectedCapes || !documents || documents.length === 0) return [];
        return documents
            .filter(d => d.nota_capes === selectedCapes || `Nota ${d.nota_capes}` === selectedCapes)
            .filter(d => densityMode === 'global' || getDocDensityVal(d) != null);
    }, [documents, selectedCapes, densityMode]);

    const capesDocsScatterData = useMemo(() => {
        if (!selectedCapesDocs || selectedCapesDocs.length === 0) return { traces: [], layout: {} };

        const ipls = selectedCapesDocs.map(d => d.ipl_nc ?? d.centralidade_global ?? 0);
        const denss = selectedCapesDocs.map(d => getDocDensityVal(d));

        const meanIPL = ipls.reduce((a, b) => a + b, 0) / (ipls.length || 1);
        const meanDens = denss.reduce((a, b) => a + b, 0) / (denss.length || 1);

        const quadColors = {
            nucleo_consolidado: '#4F46E5',
            nucleo_heterogeneo: '#0284C7',
            especialidade_consolidada: '#059669',
            periferia_dispersa: '#D97706',
        };

        const trace = {
            x: ipls,
            y: denss,
            mode: 'markers',
            type: 'scatter',
            text: selectedCapesDocs.map(d => d.titulo),
            marker: {
                size: 10,
                color: selectedCapesDocs.map(d => quadColors[d.tipologia_quadrante] || '#6366F1'),
                opacity: 0.8,
                line: { width: 1, color: '#FFFFFF' }
            },
            hoverinfo: 'text',
            hovertext: selectedCapesDocs.map(d =>
                `<span style="font-size:11px;"><b>${d.titulo}</b><br>` +
                `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano})<br>` +
                `PPG: <b>${d.sigla_ppg || d.ppg}</b> (${d.sigla_uni || d.universidade || 'N/A'}) · Nota ${d.nota_capes}<br>` +
                `IPLNC (Posição Local na Nota CAPES): <b>${(d.ipl_nc ?? d.centralidade_global ?? 0).toFixed(4)}</b><br>` +
                `Densidade (${densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global'}): <b>${(getDocDensityVal(d) ?? 0).toFixed(4)}</b></span>`
            )
        };

        const densLabel = densityMode === 'intragroup' ? 'INTRAGRUPO' : densityMode === 'intergroup' ? 'INTERGRUPO' : 'GLOBAL';

        const layout = {
            autosize: true,
            height: 440,
            margin: { l: 60, r: 30, b: 60, t: 30 },
            xaxis: {
                title: {
                    text: `<b>POSIÇÃO LOCAL NA NOTA CAPES (IPLNC — Média: ${meanIPL.toFixed(4)})</b>`,
                    font: { size: 11, color: '#1E293B', family: 'Inter, sans-serif' }
                },
                showgrid: true,
                zeroline: false
            },
            yaxis: {
                title: {
                    text: `<b>DENSIDADE DA PUBLICAÇÃO (${densLabel} — Média: ${meanDens.toFixed(4)})</b>`,
                    font: { size: 11, color: '#1E293B', family: 'Inter, sans-serif' }
                },
                showgrid: true,
                zeroline: false
            },
            shapes: [
                {
                    type: 'line',
                    x0: meanIPL, x1: meanIPL, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#A855F7', width: 1.5, dash: 'dashdot' },
                },
                {
                    type: 'line',
                    x0: 0, x1: 1, xref: 'paper', y0: meanDens, y1: meanDens,
                    line: { color: '#A855F7', width: 1.5, dash: 'dashdot' },
                },
            ],
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(255,255,255,1)',
        };

        return { traces: [trace], layout };
    }, [selectedCapesDocs, densityMode]);

    // Dados para o Gráfico Dinâmico por Nota CAPES
    const maxCapesValue = Math.max(
        1,
        ...sortedGroups.flatMap((g) => [getCentralityVal(g), g.ipl_medio ?? 0, getDensityVal(g)])
    );

    const chartData = useMemo(() => {
        if (!sortedGroups || sortedGroups.length === 0) return [];
        const densLabel = densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global';
        const valueLabelStyle = { size: 10, color: '#0F172A', family: 'Inter, sans-serif' };

        return [
            {
                x: sortedGroups.map(g => g.group_key),
                y: sortedGroups.map(g => getCentralityVal(g)),
                text: sortedGroups.map(g => getCentralityVal(g).toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: `Centralidade (${getCentroidModeLabel()})`,
                type: 'bar',
                marker: { color: centroidMode === 'bal' ? '#0EA5E9' : centroidMode === 'sub' ? '#F59E0B' : '#4F46E5' },
            },
            {
                x: sortedGroups.map(g => g.group_key),
                y: sortedGroups.map(g => g.ipl_medio),
                text: sortedGroups.map(g => (g.ipl_medio ?? 0).toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: 'Posição Local (IPLNC)',
                type: 'bar',
                marker: { color: '#8B5CF6' },
            },
            {
                x: sortedGroups.map(g => g.group_key),
                y: sortedGroups.map(g => getDensityVal(g)),
                text: sortedGroups.map(g => getDensityVal(g).toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: `Densidade ${densLabel}`,
                type: 'bar',
                marker: { color: densityMode === 'intragroup' ? '#10B981' : densityMode === 'intergroup' ? '#0284C7' : '#059669' },
            },
        ];
    }, [sortedGroups, centroidMode, densityMode]);

    const chartLayout = {
        autosize: true,
        height: 420,
        barmode: 'group',
        margin: { l: 50, r: 30, b: 70, t: 30 },
        xaxis: {
            tickfont: { size: 12, color: '#1E293B', weight: 'bold' },
        },
        yaxis: {
            title: 'Índice (0 a 1)',
            range: [0, maxCapesValue * 1.15],
            tickformat: '.2f',
        },
        legend: {
            orientation: 'h',
            y: -0.22,
            x: 0.5,
            xanchor: 'center',
            font: { size: 11 },
        },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(255,255,255,1)',
    };

    return (
        <div className="space-y-6">
            {/* Seletores de Técnica de Centroide e Modo de Densidade */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col justify-between gap-3">
                    <div className="flex items-center gap-2">
                        <Sliders size={18} className="text-indigo-600" />
                        <div>
                            <h4 className="font-bold text-gray-900 text-xs">Técnica do Centroide (Notas CAPES)</h4>
                            <p className="text-[11px] text-gray-500">Calcula o polo do estrato de avaliação CAPES.</p>
                        </div>
                    </div>

                    <div className="flex items-center gap-1 bg-gray-100 p-1 rounded-xl w-full">
                        <button
                            onClick={() => setCentroidMode('obs')}
                            className={`flex-1 px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'obs' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Observado: Média simples de todas as publicações do corpus (reflete o volume real de trabalhos, mas pode ser influenciado por estratos com mais publicações)."
                        >
                            1. Observado
                        </button>
                        <button
                            onClick={() => setCentroidMode('bal')}
                            className={`flex-1 px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'bal' ? 'bg-sky-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Balanceado: Média não ponderada dos centroides dos estratos CAPES (atribui peso igual a cada nota da avaliação)."
                        >
                            2. Balanceado
                        </button>
                        <button
                            onClick={() => setCentroidMode('sub')}
                            className={`flex-1 px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'sub' ? 'bg-amber-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Amostrado (Monte Carlo): Subamostragem iterativa de 10 publicações por nota CAPES em 20 iterações (neutraliza diferenças de volume entre notas)."
                        >
                            3. Monte Carlo
                        </button>
                    </div>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col justify-between gap-3">
                    <div className="flex items-center gap-2">
                        <BarChart2 size={18} className="text-emerald-600" />
                        <div>
                            <h4 className="font-bold text-gray-900 text-xs">Modo de Densidade Semântica (CAPES)</h4>
                            <p className="text-[11px] text-gray-500">Define o escopo de adensamento das notas CAPES.</p>
                        </div>
                    </div>

                    <div className="flex items-center gap-1 bg-gray-100 p-1 rounded-xl w-full">
                        <button
                            onClick={() => setDensityMode('global')}
                            className={`flex-1 px-2 py-1.5 text-[10px] font-bold rounded-lg transition-all ${densityMode === 'global' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Densidade Global: Média das similaridades considerando os k vizinhos mais próximos em todo o corpus de publicações."
                        >
                            1. Global (Corpus)
                        </button>
                        <button
                            onClick={() => setDensityMode('intragroup')}
                            className={`flex-1 px-2 py-1.5 text-[10px] font-bold rounded-lg transition-all ${densityMode === 'intragroup' ? 'bg-emerald-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Densidade Intragrupo: Média das similaridades considerando apenas os vizinhos k-NN pertencentes ao mesmo estrato CAPES."
                        >
                            2. Intragrupo (Mesma Nota)
                        </button>
                        <button
                            onClick={() => setDensityMode('intergroup')}
                            className={`flex-1 px-2 py-1.5 text-[10px] font-bold rounded-lg transition-all ${densityMode === 'intergroup' ? 'bg-sky-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Densidade Intergrupo: Média das similaridades considerando apenas os vizinhos k-NN pertencentes a outros estratos CAPES."
                        >
                            3. Intergrupo (Outras Notas)
                        </button>
                    </div>
                </div>
            </div>

            {/* Mapa Teórico dos 4 Quadrantes por Nota CAPES */}
            <Card title={
                <div className="flex flex-wrap md:flex-row items-start md:items-center justify-between gap-3 w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <Award size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Topologia dos Estratos CAPES nos 4 Quadrantes</span>
                        <HelpTooltip text="Posiciona os estratos de avaliação da CAPES (Notas 3 a 7) no plano 2D de Centralidade vs. Densidade." title="Topologia dos Estratos CAPES" />
                    </div>

                    <div className="flex items-center gap-2">
                        <select
                            value={highlightedCapes}
                            onChange={(e) => setHighlightedCapes(e.target.value)}
                            className="text-[11px] font-semibold bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1 text-gray-700 focus:outline-none cursor-pointer"
                        >
                            <option value="">Destacar Nota CAPES...</option>
                            {groups.map(g => (
                                <option key={g.group_key} value={g.group_key}>{g.group_key}</option>
                            ))}
                        </select>
                    </div>
                </div>
            }>
                <div className="w-full h-[480px]">
                    {scatter2DTraces.length > 0 ? (
                        <Plot
                            data={scatter2DTraces}
                            layout={scatter2DLayout}
                            config={{
                                responsive: true,
                                displayModeBar: true,
                                editable: true,
                                edits: {
                                    annotationPosition: false,
                                    annotationTail: true,
                                    annotationText: false,
                                    axisTitleText: false,
                                    colorbarPosition: false,
                                    colorbarTitleText: false,
                                    legendPosition: false,
                                    legendText: false,
                                    shapePosition: false,
                                    titleText: false,
                                },
                            }}
                            onLegendClick={handleLegendClick}
                            onLegendDoubleClick={handleLegendDoubleClick}
                            onRelayout={handleGroupLabelRelayout}
                            style={{ width: '100%', height: '100%' }}
                            useResizeHandler={true}
                        />
                    ) : null}
                </div>
            </Card>

            {/* Publicações da Nota CAPES Selecionada */}
            <Card title={
                <div className="flex flex-wrap sm:flex-row items-start sm:items-center justify-between gap-4 w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <Target size={18} className="text-purple-600" />
                        <span className="font-bold text-gray-900">Publicações do Estrato CAPES Selecionado</span>
                        <HelpTooltip text="Dispersão individual dos trabalhos pertencentes à nota CAPES selecionada, comparando o alinhamento local (IPLNC) com a densidade." title="Publicações por Nota CAPES" />
                    </div>

                    <div className="flex items-center gap-2 w-full sm:w-auto">
                        <span className="text-xs text-gray-500 font-semibold whitespace-nowrap">Nota CAPES:</span>
                        <select
                            value={selectedCapes}
                            onChange={(e) => setSelectedCapes(e.target.value)}
                            className="w-full sm:w-56 text-xs font-bold bg-purple-50 border border-purple-200 rounded-xl px-3 py-1.5 text-purple-900 focus:outline-none cursor-pointer"
                        >
                            {groups.map(g => (
                                <option key={g.group_key} value={g.group_key}>
                                    {g.group_key} ({g.total_docs} trabalhos)
                                </option>
                            ))}
                        </select>
                    </div>
                </div>
            }>
                <div className="space-y-3">
                    <div className="w-full h-[440px]">
                        {capesDocsScatterData.traces.length > 0 ? (
                            <Plot
                                data={capesDocsScatterData.traces}
                                layout={capesDocsScatterData.layout}
                                config={{ responsive: true, displayModeBar: true }}
                                style={{ width: '100%', height: '100%' }}
                                useResizeHandler={true}
                            />
                        ) : null}
                    </div>

                    {/* Legenda explicativa das cores da Tipologia Cognitiva */}
                    <div className="pt-3 border-t border-gray-100 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-[11px] text-gray-500">
                        <span className="font-bold text-gray-700">Legenda de Cores (Tipologia Cognitiva):</span>
                        <div className="flex flex-wrap items-center gap-3 text-[10px]">
                            <span className="flex items-center gap-1.5 font-medium text-gray-700">
                                <span className="w-2.5 h-2.5 rounded-full bg-[#4F46E5]"></span>
                                <b>Q1:</b> Núcleo Consolidado
                            </span>
                            <span className="flex items-center gap-1.5 font-medium text-gray-700">
                                <span className="w-2.5 h-2.5 rounded-full bg-[#0284C7]"></span>
                                <b>Q2:</b> Núcleo Heterogêneo
                            </span>
                            <span className="flex items-center gap-1.5 font-medium text-gray-700">
                                <span className="w-2.5 h-2.5 rounded-full bg-[#059669]"></span>
                                <b>Q3:</b> Especialidade Consolidada
                            </span>
                            <span className="flex items-center gap-1.5 font-medium text-gray-700">
                                <span className="w-2.5 h-2.5 rounded-full bg-[#D97706]"></span>
                                <b>Q4:</b> Periferia Dispersa
                            </span>
                        </div>
                    </div>
                </div>
            </Card>

            {/* Análise de Proximidade ao Centroide do Estrato CAPES Selecionado (3D & Histograma 2D) */}
            {selectedCapes && (
                <TopologyProximity3DContainer
                    documents={documents}
                    centroidType="capes"
                    selectedGroupKey={selectedCapes}
                />
            )}

            {/* Gráfico Comparativo por Nota CAPES */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <BarChart2 size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Comparativo dos Estratos CAPES</span>
                        <HelpTooltip text="Gráfico de barras relacionando Centralidade, Posição Local (IPLNC) e Densidade entre as notas de avaliação CAPES." title="Comparativo dos Estratos CAPES" />
                    </div>
                </div>
            }>
                <div className="w-full h-[420px]">
                    {chartData.length > 0 ? (
                        <Plot
                            data={chartData}
                            layout={chartLayout}
                            config={{ responsive: true, displayModeBar: false }}
                            style={{ width: '100%', height: '100%' }}
                            useResizeHandler={true}
                        />
                    ) : null}
                </div>
            </Card>

            {/* Painel de Métricas Sintéticas de Desempenho CAPES */}
            <Card title={
                <div className="flex flex-wrap items-center gap-2">
                    <ShieldCheck size={18} className="text-indigo-600" />
                    <span className="font-bold text-gray-900">Matriz de Desempenho e Coesão Cognitiva por Nota CAPES</span>
                    <HelpTooltip text="Tabela analítica relacionando notas CAPES com centroides, densidades intragrupo/intergrupo, integração e presença no Núcleo vs. Periferia Globais." title="Matriz de Desempenho CAPES" />
                </div>
            }>
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                        <thead>
                            <tr className="border-b border-gray-100 bg-gray-50/50 text-gray-400 font-bold uppercase tracking-wider">
                                <th className="p-3">Estrato CAPES</th>
                                <th className="p-3 text-center">Trabalhos</th>
                                <th className="p-3 text-right">IPLNC</th>
                                <th className={`p-3 text-right ${centroidMode === 'obs' ? 'bg-indigo-100/70 border-b-2 border-indigo-600' : 'bg-indigo-50/30'} font-bold text-indigo-700`}>Centroide Observado</th>
                                <th className={`p-3 text-right ${centroidMode === 'bal' ? 'bg-sky-100/70 border-b-2 border-sky-600' : 'bg-sky-50/30'} font-bold text-sky-700`}>Centroide Balanceado</th>
                                <th className={`p-3 text-right ${centroidMode === 'sub' ? 'bg-amber-100/70 border-b-2 border-amber-600' : 'bg-amber-50/30'} font-bold text-amber-700`}>Centroide Amostrado</th>
                                <th className="p-3 text-right">Densidade Global</th>
                                <th className="p-3 text-right bg-emerald-50/40 font-bold text-emerald-800">Densidade Intragrupo</th>
                                <th className="p-3 text-right bg-sky-50/40 font-bold text-sky-800">Densidade Intergrupo</th>
                                <th className="p-3 text-right font-bold text-emerald-600">Integração</th>
                                <th className="p-3 text-right font-bold text-amber-600">Homofilia</th>
                                <th className="p-3 text-center font-bold text-indigo-700">Núcleo (Top 20%)</th>
                                <th className="p-3 text-center font-bold text-amber-700">Periferia (Bottom 20%)</th>
                                <th className="p-3 text-center">Predominância</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 font-medium text-gray-700">
                            {sortedGroups.map((group, idx) => {
                                const obsVal = group.centralidade_observada ?? group.centralidade_media ?? 0;
                                const balVal = group.centralidade_balanceada ?? group.centralidade_media ?? 0;
                                const subVal = group.centralidade_amostrada ?? group.centralidade_media ?? 0;

                                return (
                                    <tr key={idx} className="hover:bg-indigo-50/30 transition-colors">
                                        <td className="p-3 font-bold text-gray-900">{group.group_key}</td>
                                        <td className="p-3 text-center text-gray-500">{group.total_docs}</td>
                                        <td className="p-3 text-right font-mono font-bold text-purple-600">
                                            {(group.ipl_medio ?? group.centralidade_media).toFixed(4)}
                                        </td>
                                        <td className={`p-3 text-right font-mono font-bold text-indigo-600 ${centroidMode === 'obs' ? 'bg-indigo-50/70' : ''}`}>
                                            {obsVal.toFixed(4)}
                                        </td>
                                        <td className={`p-3 text-right font-mono font-bold text-sky-600 ${centroidMode === 'bal' ? 'bg-sky-50/70' : ''}`}>
                                            {balVal.toFixed(4)}
                                        </td>
                                        <td className={`p-3 text-right font-mono font-bold text-amber-600 ${centroidMode === 'sub' ? 'bg-amber-50/70' : ''}`}>
                                            {subVal.toFixed(4)}
                                        </td>
                                        <td className="p-3 text-right font-mono text-gray-600">{(group.densidade_media ?? 0).toFixed(4)}</td>
                                        <td className="p-3 text-right font-mono font-bold text-emerald-700 bg-emerald-50/20">{group.densidade_intragrupo_media == null ? 'N/D' : group.densidade_intragrupo_media.toFixed(4)}</td>
                                        <td className="p-3 text-right font-mono font-bold text-sky-700 bg-sky-50/20">{group.densidade_intergrupo_media == null ? 'N/D' : group.densidade_intergrupo_media.toFixed(4)}</td>
                                        <td className="p-3 text-right font-mono font-bold text-emerald-600">{((group.integracao_media ?? 0) * 100).toFixed(1)}%</td>
                                        <td className="p-3 text-right font-mono font-bold text-amber-600">{((group.homofilia_media ?? 0) * 100).toFixed(1)}%</td>
                                        <td className="p-3 text-center">
                                            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-extrabold bg-indigo-50 text-indigo-700 border border-indigo-200">
                                                {group.participacao_nucleo_global ?? 0}%
                                            </span>
                                        </td>
                                        <td className="p-3 text-center">
                                            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-extrabold bg-amber-50 text-amber-700 border border-amber-200">
                                                {group.participacao_periferia_global ?? 0}%
                                            </span>
                                        </td>
                                        <td className="p-3 text-center">
                                            {(() => {
                                                const quadConfig = {
                                                    nucleo_consolidado: { label: 'Q1 — Núcleo Consolidado', badge: 'bg-indigo-100 text-indigo-800 border-indigo-200' },
                                                    nucleo_heterogeneo: { label: 'Q2 — Núcleo Heterogêneo', badge: 'bg-sky-100 text-sky-800 border-sky-200' },
                                                    especialidade_consolidada: { label: 'Q3 — Especialidade Consolidada', badge: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
                                                    periferia_dispersa: { label: 'Q4 — Periferia Dispersa', badge: 'bg-amber-100 text-amber-800 border-amber-200' },
                                                };
                                                const quadrant = getGroupQuadrant(group);
                                                const info = quadConfig[quadrant] || {
                                                    label: quadrant === 'indeterminado' ? 'N/D' : quadrant.replace(/_/g, ' '),
                                                    badge: 'bg-gray-100 text-gray-700 border-gray-200'
                                                };
                                                return (
                                                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-extrabold border ${info.badge}`}>
                                                        {info.label}
                                                    </span>
                                                );
                                            })()}
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            </Card>
        </div>
    );
};

export default TopologyCapesPanel;

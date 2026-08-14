import React, { useState, useMemo } from 'react';
import Plot from 'react-plotly.js';

const quadColors = {
    nucleo_consolidado: '#4F46E5',
    nucleo_heterogeneo: '#0284C7',
    especialidade_consolidada: '#059669',
    periferia_dispersa: '#D97706',
};

const quadLabels = {
    nucleo_consolidado: 'Q1: Núcleo Consolidado',
    nucleo_heterogeneo: 'Q2: Núcleo Heterogêneo',
    especialidade_consolidada: 'Q3: Especialidade Consolidada',
    periferia_dispersa: 'Q4: Periferia Dispersa',
};

const zoneColors = {
    nucleo: '#4F46E5',       // Indigo (Top 20%)
    intermediario: '#0284C7', // Sky (60% Centrais)
    periferia: '#D97706',    // Amber (Bottom 20%)
};

const zoneLabels = {
    nucleo: 'Núcleo (Top 20% com maior alinhamento)',
    intermediario: 'Zona Intermediária (60% centrais)',
    periferia: 'Periferia (Bottom 20% mais distantes)',
};

/**
 * Kernel Density Estimation (KDE) simples com kernel gaussiano para suavização da curva
 */
function computeKDE(values, grid, bandwidth = 0.03) {
    if (!values || values.length === 0) return grid.map(() => 0);
    const n = values.length;
    return grid.map(x => {
        let sum = 0;
        for (let i = 0; i < n; i++) {
            const u = (x - values[i]) / bandwidth;
            sum += Math.exp(-0.5 * u * u) / (bandwidth * Math.sqrt(2 * Math.PI));
        }
        return sum / n;
    });
}

/**
 * Alternativa 3: Gráfico de Espectro de Distância & Distribuição KDE
 * 
 * Exibe a curva de densidade contínua da distância ao centroide (KDE),
 * sobreposta à distribuição individual dos trabalhos (BeeSwarm / StripPlot).
 * Permite comparar a curva de um Grupo específico contra a Curva Global do Campo.
 */
export default function TopologyDistanceDistributionChart({
    documents = [],
    centroidType = 'global',
    selectedGroupKey = '',
}) {
    // 'zones' (3 Zonas IPG/IPL: Núcleo 20%, Intermediária 60%, Periferia 20%) | 'quadrants' (4 Quadrantes)
    const [colorMode, setColorMode] = useState('zones');

    const { traces, layout, stats } = useMemo(() => {
        if (!documents || documents.length === 0) return { traces: [], layout: {}, stats: null };

        // 1. Distâncias de todas as publicações ao centroide global para a curva de referência
        const globalDistances = documents.map(d => Math.max(0, 1 - (d.ipg ?? d.centralidade_global ?? 0)));

        // 2. Filtrar publicações do grupo selecionado
        let groupDocs = documents;
        if (centroidType === 'ppg' && selectedGroupKey) {
            groupDocs = documents.filter(d => d.ppg_key === selectedGroupKey || d.sigla_ppg === selectedGroupKey || d.ppg === selectedGroupKey);
        } else if (centroidType === 'regiao' && selectedGroupKey) {
            groupDocs = documents.filter(d => d.regiao === selectedGroupKey || d.regiao_uf === selectedGroupKey);
        } else if (centroidType === 'capes' && selectedGroupKey) {
            groupDocs = documents.filter(d => d.nota_capes === selectedGroupKey || `Nota ${d.nota_capes}` === selectedGroupKey);
        }

        const isGroupMode = centroidType !== 'global' && selectedGroupKey && groupDocs.length > 0;

        const docsToPlot = isGroupMode ? groupDocs : documents;

        // Extrair similaridades e calcular percentis P20 e P80 para enquadramento nas 3 Zonas
        const sortedSims = docsToPlot.map(d => {
            if (centroidType === 'ppg') return d.ipl_ppg ?? d.centralidade_global ?? 0;
            if (centroidType === 'regiao') return d.ipl_rg ?? d.centralidade_global ?? 0;
            if (centroidType === 'capes') return d.ipl_nc ?? d.centralidade_global ?? 0;
            return d.ipg ?? d.centralidade_global ?? 0;
        }).sort((a, b) => a - b);

        const p20Idx = Math.floor(sortedSims.length * 0.20);
        const p80Idx = Math.floor(sortedSims.length * 0.80);
        const p20Val = sortedSims[p20Idx] ?? sortedSims[0];
        const p80Val = sortedSims[p80Idx] ?? sortedSims[sortedSims.length - 1];

        const targetDistances = docsToPlot.map(d => {
            let sim = 0;
            if (centroidType === 'ppg') sim = d.ipl_ppg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'regiao') sim = d.ipl_rg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'capes') sim = d.ipl_nc ?? d.centralidade_global ?? 0;
            else sim = d.ipg ?? d.centralidade_global ?? 0;
            return Math.max(0, 1 - sim);
        });

        // Grid X para interpolação da curva KDE
        const gridX = [];
        const step = 0.005;
        const maxDist = Math.max(...globalDistances, ...targetDistances, 0.4);
        for (let x = 0; x <= maxDist + 0.05; x += step) {
            gridX.push(parseFloat(x.toFixed(4)));
        }

        const globalKdeY = computeKDE(globalDistances, gridX);
        const groupKdeY = isGroupMode ? computeKDE(targetDistances, gridX) : [];

        const plotlyTraces = [];

        // Trace 1: Curva KDE do Grupo Selecionado (se aplicável) ou do Campo
        if (isGroupMode) {
            plotlyTraces.push({
                x: gridX,
                y: groupKdeY,
                mode: 'lines',
                type: 'scatter',
                name: `Densidade: ${selectedGroupKey}`,
                fill: 'tozeroy',
                fillcolor: 'rgba(124, 58, 237, 0.15)',
                line: { color: '#7C3AED', width: 2.5 }
            });

            // Trace 2: Curva de referência Global
            plotlyTraces.push({
                x: gridX,
                y: globalKdeY,
                mode: 'lines',
                type: 'scatter',
                name: 'Referência Média Global',
                line: { color: '#94A3B8', width: 2, dash: 'dash' }
            });
        } else {
            plotlyTraces.push({
                x: gridX,
                y: globalKdeY,
                mode: 'lines',
                type: 'scatter',
                name: 'Densidade do Campo DR',
                fill: 'tozeroy',
                fillcolor: 'rgba(79, 70, 229, 0.12)',
                line: { color: '#4F46E5', width: 2.5 }
            });
        }

        // Trace 3: Pontos individuais de publicação com agrupamento conforme colorMode
        const grouped = colorMode === 'zones'
            ? { nucleo: [], intermediario: [], periferia: [] }
            : { nucleo_consolidado: [], nucleo_heterogeneo: [], especialidade_consolidada: [], periferia_dispersa: [] };

        docsToPlot.forEach((d, idx) => {
            const dist = targetDistances[idx];
            const sim = 1 - dist;
            const yJitter = (Math.sin(idx * 7.5) * 0.15) - 0.25;

            let zoneKey = 'intermediario';
            if (sim >= p80Val) zoneKey = 'nucleo';
            else if (sim < p20Val) zoneKey = 'periferia';

            const item = { ...d, dist, sim, zoneKey, yJitter };
            const key = colorMode === 'zones' ? zoneKey : (d.tipologia_quadrante || 'periferia_dispersa');

            if (grouped[key]) grouped[key].push(item);
            else if (colorMode === 'zones') grouped.periferia.push(item);
            else grouped.periferia_dispersa.push(item);
        });

        Object.keys(grouped).forEach(gKey => {
            const list = grouped[gKey];
            if (list.length === 0) return;

            const label = colorMode === 'zones' ? zoneLabels[gKey] : quadLabels[gKey];
            const color = colorMode === 'zones' ? zoneColors[gKey] : quadColors[gKey];

            plotlyTraces.push({
                x: list.map(d => d.dist),
                y: list.map(d => d.yJitter),
                mode: 'markers',
                type: 'scatter',
                name: label,
                marker: {
                    size: 8,
                    color,
                    opacity: 0.8,
                    line: { width: 1, color: '#FFFFFF' }
                },
                hoverinfo: 'text',
                hovertext: list.map(d =>
                    `<span style="font-size:11px;"><b>${d.titulo}</b><br>` +
                    `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano})<br>` +
                    `PPG: <b>${d.sigla_ppg || d.ppg}</b> (${d.sigla_uni || d.universidade || 'N/A'})<br>` +
                    `Distância ao Centroide: <b>${d.dist.toFixed(4)}</b> (Similaridade S = ${d.sim.toFixed(4)})<br>` +
                    `Zona: <b>${d.zoneKey === 'nucleo' ? 'Núcleo ≥ P80' : d.zoneKey === 'periferia' ? 'Periferia < P20' : 'Intermediário'}</b></span>`
                )
            });
        });

        // Linhas de corte verticais para P80 e P20 no espectro de distância
        const shapes = [
            {
                type: 'line',
                x0: 1 - p80Val, x1: 1 - p80Val, y0: 0, y1: 1, yref: 'paper',
                line: { color: '#4F46E5', width: 2, dash: 'dash' }
            },
            {
                type: 'line',
                x0: 1 - p20Val, x1: 1 - p20Val, y0: 0, y1: 1, yref: 'paper',
                line: { color: '#D97706', width: 2, dash: 'dash' }
            }
        ];

        const annotations = [
            {
                x: (1 - p80Val) / 2, y: 0.95, xref: 'x', yref: 'paper',
                text: `<b>NÚCLEO (Top 20%)</b>`,
                showarrow: false,
                font: { size: 10, color: '#4F46E5' },
                bgcolor: 'rgba(238, 242, 255, 0.9)',
                borderpad: 2
            },
            {
                x: (1 - p80Val + 1 - p20Val) / 2, y: 0.95, xref: 'x', yref: 'paper',
                text: `<b>ZONA INTERMEDIÁRIA</b>`,
                showarrow: false,
                font: { size: 10, color: '#0284C7' },
                bgcolor: 'rgba(240, 249, 255, 0.9)',
                borderpad: 2
            },
            {
                x: (1 - p20Val + maxDist) / 2, y: 0.95, xref: 'x', yref: 'paper',
                text: `<b>PERIFERIA (Bottom 20%)</b>`,
                showarrow: false,
                font: { size: 10, color: '#D97706' },
                bgcolor: 'rgba(254, 243, 199, 0.9)',
                borderpad: 2
            }
        ];

        const pLayout = {
            autosize: true,
            height: 440,
            margin: { l: 50, r: 30, b: 50, t: 30 },
            xaxis: {
                title: { text: '<b>DISTÂNCIA AO CENTROIDE (1 - Cosseno)</b>', font: { size: 11, color: '#1E293B' } },
                showgrid: true,
                zeroline: true,
                zerolinecolor: '#E2E8F0'
            },
            yaxis: {
                title: { text: '<b>DENSIDADE PROBABILÍSTICA (KDE)</b>', font: { size: 11, color: '#1E293B' } },
                showgrid: true,
                zeroline: false
            },
            shapes,
            annotations,
            legend: {
                orientation: 'h',
                x: 0,
                y: -0.15,
                font: { size: 11 }
            }
        };

        const mean = (targetDistances.reduce((a, b) => a + b, 0) / targetDistances.length).toFixed(4);
        const sorted = [...targetDistances].sort((a, b) => a - b);
        const median = sorted[Math.floor(sorted.length / 2)].toFixed(4);

        const coreCount = docsToPlot.filter(d => {
            const sim = centroidType === 'ppg' ? (d.ipl_ppg ?? d.centralidade_global ?? 0) : centroidType === 'regiao' ? (d.ipl_rg ?? d.centralidade_global ?? 0) : centroidType === 'capes' ? (d.ipl_nc ?? d.centralidade_global ?? 0) : (d.ipg ?? d.centralidade_global ?? 0);
            return sim >= p80Val;
        }).length;

        const interCount = docsToPlot.filter(d => {
            const sim = centroidType === 'ppg' ? (d.ipl_ppg ?? d.centralidade_global ?? 0) : centroidType === 'regiao' ? (d.ipl_rg ?? d.centralidade_global ?? 0) : centroidType === 'capes' ? (d.ipl_nc ?? d.centralidade_global ?? 0) : (d.ipg ?? d.centralidade_global ?? 0);
            return sim >= p20Val && sim < p80Val;
        }).length;

        const periCount = docsToPlot.filter(d => {
            const sim = centroidType === 'ppg' ? (d.ipl_ppg ?? d.centralidade_global ?? 0) : centroidType === 'regiao' ? (d.ipl_rg ?? d.centralidade_global ?? 0) : centroidType === 'capes' ? (d.ipl_nc ?? d.centralidade_global ?? 0) : (d.ipg ?? d.centralidade_global ?? 0);
            return sim < p20Val;
        }).length;

        return {
            traces: plotlyTraces,
            layout: pLayout,
            stats: {
                total: targetDistances.length,
                mean,
                median,
                p20Val: p20Val.toFixed(4),
                p80Val: p80Val.toFixed(4),
                coreCount,
                interCount,
                periCount,
                min: sorted[0].toFixed(4),
                max: sorted[sorted.length - 1].toFixed(4)
            }
        };
    }, [documents, centroidType, selectedGroupKey, colorMode]);

    if (!traces || traces.length === 0) {
        return (
            <div className="flex items-center justify-center h-[350px] text-gray-400 text-xs">
                Sem dados suficientes para gerar a curva de distribuição de distância.
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {/* Seletor de Modo de Cores */}
            <div className="flex flex-wrap items-center justify-between gap-2 p-2 bg-indigo-50/50 rounded-xl border border-indigo-100 text-xs">
                <span className="font-bold text-indigo-900">Coloração/Classificação dos Pontos:</span>
                <div className="flex items-center gap-1 bg-white p-1 rounded-lg border border-indigo-200 text-[11px] font-bold">
                    <button
                        onClick={() => setColorMode('zones')}
                        className={`px-2.5 py-1 rounded-md transition-all ${colorMode === 'zones' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        🌐 3 Zonas (Top 20% Núcleo, Intermediário, Periferia)
                    </button>
                    <button
                        onClick={() => setColorMode('quadrants')}
                        className={`px-2.5 py-1 rounded-md transition-all ${colorMode === 'quadrants' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        🧩 4 Quadrantes Teóricos (Q1 a Q4)
                    </button>
                </div>
            </div>

            {stats && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                    <div className="p-2.5 rounded-lg bg-indigo-50/60 border border-indigo-100 flex flex-col">
                        <span className="text-[10px] text-indigo-600 font-bold uppercase">Núcleo (Top 20% ≥ P80)</span>
                        <span className="text-base font-extrabold text-indigo-900">
                            {stats.coreCount} <span className="text-xs font-semibold text-indigo-700">({((stats.coreCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">S ≥ {stats.p80Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-blue-50/60 border border-blue-100 flex flex-col">
                        <span className="text-[10px] text-blue-600 font-bold uppercase">Zona Intermediária (60%)</span>
                        <span className="text-base font-extrabold text-blue-900">
                            {stats.interCount} <span className="text-xs font-semibold text-blue-700">({((stats.interCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">{stats.p20Val} a {stats.p80Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-amber-50/60 border border-amber-100 flex flex-col">
                        <span className="text-[10px] text-amber-600 font-bold uppercase">Periferia (Bottom 20% &lt; P20)</span>
                        <span className="text-base font-extrabold text-amber-900">
                            {stats.periCount} <span className="text-xs font-semibold text-amber-700">({((stats.periCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">S &lt; {stats.p20Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-purple-50/60 border border-purple-100 flex flex-col">
                        <span className="text-[10px] text-purple-600 font-bold uppercase">Distância Média</span>
                        <span className="text-base font-extrabold text-purple-900">{stats.mean}</span>
                        <span className="text-[10px] text-gray-500 font-medium">Mediana = {stats.median}</span>
                    </div>
                </div>
            )}

            <div className="w-full h-[440px]">
                <Plot
                    data={traces}
                    layout={layout}
                    config={{ responsive: true, displayModeBar: true }}
                    style={{ width: '100%', height: '100%' }}
                    useResizeHandler={true}
                />
            </div>
        </div>
    );
}

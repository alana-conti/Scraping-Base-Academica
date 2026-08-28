import React, { useState, useMemo } from 'react';
import Plot from 'react-plotly.js';

// Cores para os 4 Quadrantes
const quadColors = {
    nucleo_consolidado: '#4F46E5',       // Indigo Q1
    nucleo_heterogeneo: '#0284C7',       // Sky Q2
    especialidade_consolidada: '#059669', // Emerald Q3
    periferia_dispersa: '#D97706',       // Amber Q4
};

const quadLabels = {
    nucleo_consolidado: 'Q1: Núcleo Consolidado',
    nucleo_heterogeneo: 'Q2: Núcleo Heterogêneo',
    especialidade_consolidada: 'Q3: Especialidade Consolidada',
    periferia_dispersa: 'Q4: Periferia Dispersa',
};

// Cores para as 3 Zonas de Posição (IPG / IPL)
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
 * Gráfico de Proximidade e Posição do Centroide
 * 
 * Permite visualizar o posicionamento das publicações conforme:
 * 1. As 3 Zonas de Posição (IPG/IPL — Top 20% Núcleo, 60% Intermediária, Bottom 20% Periferia).
 * 2. A Tipologia dos 4 Quadrantes (Q1, Q2, Q3, Q4).
 * 3. Alternância entre Modo Absoluto (Coordenadas Reais) e Modo Alvo Radial.
 */
export default function TopologyTargetRadialChart({
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    // 'absolute' (Coordenadas Reais IPG/IPL vs Densidade) | 'relative' (Alvo Radial)
    const [coordinateMode, setCoordinateMode] = useState('absolute');
    // 'zones' (3 Zonas IPG/IPL: Núcleo 20%, Intermediária 60%, Periferia 20%) | 'quadrants' (4 Quadrantes)
    const [colorMode, setColorMode] = useState('zones');

    const { traces, layout, stats } = useMemo(() => {
        if (!documents || documents.length === 0) {
            return { traces: [], layout: {}, stats: null };
        }

        // Filtrar publicações se for um grupo específico
        let docs = documents;
        if (centroidType === 'ppg' && selectedGroupKey) {
            docs = documents.filter(d => d.ppg_key === selectedGroupKey || d.sigla_ppg === selectedGroupKey || d.ppg === selectedGroupKey);
        } else if (centroidType === 'regiao' && selectedGroupKey) {
            docs = documents.filter(d => d.regiao === selectedGroupKey || d.regiao_uf === selectedGroupKey);
        } else if (centroidType === 'capes' && selectedGroupKey) {
            docs = documents.filter(d => d.nota_capes === selectedGroupKey || `Nota ${d.nota_capes}` === selectedGroupKey);
        }

        if (docs.length === 0) {
            return { traces: [], layout: {}, stats: null };
        }

        // Extrair similaridades e calcular percentis P20 e P80
        const sortedSims = docs.map(d => {
            if (centroidType === 'ppg') return d.ipl_ppg ?? d.centralidade_global ?? 0;
            if (centroidType === 'regiao') return d.ipl_rg ?? d.centralidade_global ?? 0;
            if (centroidType === 'capes') return d.ipl_nc ?? d.centralidade_global ?? 0;
            return d.ipg ?? d.centralidade_global ?? 0;
        }).sort((a, b) => a - b);

        const p20Idx = Math.floor(sortedSims.length * 0.20);
        const p80Idx = Math.floor(sortedSims.length * 0.80);
        const p20Val = sortedSims[p20Idx] ?? sortedSims[0];
        const p80Val = sortedSims[p80Idx] ?? sortedSims[sortedSims.length - 1];

        // Processar documentos com a classificação exata das 3 Zonas
        const processedDocs = docs.map(d => {
            let sim = 0;
            if (centroidType === 'ppg') sim = d.ipl_ppg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'regiao') sim = d.ipl_rg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'capes') sim = d.ipl_nc ?? d.centralidade_global ?? 0;
            else sim = d.ipg ?? d.centralidade_global ?? 0;

            const distance = Math.max(0, 1 - sim);
            const density = d.densidade_local ?? d.densidade_global ?? 0.70;

            // Enquadramento exato nas 3 Zonas por similaridade/percentil
            let zoneKey = 'intermediario';
            if (sim >= p80Val) zoneKey = 'nucleo';
            else if (sim < p20Val) zoneKey = 'periferia';

            // Projeção angular PCA
            const xPca = d.coords_3d?.[0] ?? 0;
            const yPca = d.coords_3d?.[1] ?? 0;
            const theta = Math.atan2(yPca, xPca);

            const xTarget = distance * Math.cos(theta);
            const yTarget = distance * Math.sin(theta);

            return {
                ...d,
                sim,
                distance,
                density,
                zoneKey,
                xTarget,
                yTarget
            };
        });

        const meanSim = processedDocs.reduce((a, b) => a + b.sim, 0) / processedDocs.length;
        const meanDens = processedDocs.reduce((a, b) => a + b.density, 0) / processedDocs.length;
        const meanDist = 1 - meanSim;

        const centroidRealX = meanSim;
        const centroidRealY = meanDens;

        // Anéis de distância baseados EXATAMENTE nos limites P80 (Núcleo) e P20 (Periferia)
        const ringCore = parseFloat((1 - p80Val).toFixed(4));
        const ringPeri = parseFloat((1 - p20Val).toFixed(4));

        // Agrupamento dos dados conforme a opção de coloração ativa
        const grouped = colorMode === 'zones'
            ? { nucleo: [], intermediario: [], periferia: [] }
            : { nucleo_consolidado: [], nucleo_heterogeneo: [], especialidade_consolidada: [], periferia_dispersa: [] };

        processedDocs.forEach(d => {
            const key = colorMode === 'zones' ? d.zoneKey : (d.tipologia_quadrante || 'periferia_dispersa');
            if (grouped[key]) grouped[key].push(d);
            else if (colorMode === 'zones') grouped.periferia.push(d);
            else grouped.periferia_dispersa.push(d);
        });

        const plotlyTraces = [];

        if (coordinateMode === 'absolute') {
            // MODO ABSOLUTO: Eixo X = Similaridade Real, Eixo Y = Densidade Real
            Object.keys(grouped).forEach(gKey => {
                const list = grouped[gKey];
                if (list.length === 0) return;

                const label = colorMode === 'zones' ? zoneLabels[gKey] : quadLabels[gKey];
                const color = colorMode === 'zones' ? zoneColors[gKey] : quadColors[gKey];

                plotlyTraces.push({
                    x: list.map(d => d.sim),
                    y: list.map(d => d.density),
                    mode: 'markers',
                    type: 'scatter',
                    name: label,
                    marker: {
                        size: 9,
                        color,
                        opacity: 0.85,
                        line: { width: 1, color: '#FFFFFF' }
                    },
                    hoverinfo: 'text',
                    hovertext: list.map(d =>
                        `<span style="font-size:11px; font-family:Inter,sans-serif;">` +
                        `<b>${d.titulo}</b><br>` +
                        `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano || 'N/A'})<br>` +
                        `PPG: <b>${d.sigla_ppg || d.ppg || 'N/A'}</b> (${d.sigla_uni || d.universidade || 'N/A'})<br>` +
                        `Nota CAPES: <b>${d.nota_capes || 'N/A'}</b> | Região: <b>${d.regiao || 'N/A'}</b><br>` +
                        `Similaridade (${centroidType === 'global' ? 'IPG' : 'IPL'}): <b>${d.sim.toFixed(4)}</b> (Percentil: <b>P${d.centralidade_percentil ?? 'N/A'}%</b>)<br>` +
                        `Distância ao Centroide: <b>${d.distance.toFixed(4)}</b><br>` +
                        `Densidade Semântica: <b>${d.density.toFixed(4)}</b><br>` +
                        `Enquadramento: <b>${d.zoneKey === 'nucleo' ? 'Núcleo (Top 20%)' : d.zoneKey === 'periferia' ? 'Periferia (Bottom 20%)' : 'Zona Intermediária'}</b></span>`
                    ),
                    hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: color }
                });
            });

            // Ponto Central do Centroide Real
            const centroidTitle = centroidType === 'global' ? 'Centroide Geral' : `Centroide de ${selectedGroupKey}`;
            plotlyTraces.push({
                x: [centroidRealX],
                y: [centroidRealY],
                mode: 'markers+text',
                type: 'scatter',
                name: centroidTitle,
                text: [`★ ${centroidTitle.toUpperCase()}`],
                textposition: 'top center',
                textfont: { size: 11, color: '#0F172A', family: 'Inter, sans-serif', weight: 'bold' },
                marker: {
                    size: 18,
                    symbol: 'star',
                    color: '#EC4899',
                    line: { width: 2, color: '#831843' }
                },
                hoverinfo: 'text',
                hovertext: [`<b>${centroidTitle}</b><br>Valor Médio de Similaridade: <b>${centroidRealX.toFixed(4)}</b><br>Densidade Média: <b>${centroidRealY.toFixed(4)}</b>`]
            });

            // Faixas verticais e linhas de limite exatas para as 3 Zonas no Modo Absoluto
            const shapes = [
                // Linha de Limite do Núcleo (P80)
                {
                    type: 'line',
                    x0: p80Val, x1: p80Val, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#4F46E5', width: 2, dash: 'dash' }
                },
                // Linha de Limite da Periferia (P20)
                {
                    type: 'line',
                    x0: p20Val, x1: p20Val, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#D97706', width: 2, dash: 'dash' }
                },
                // Linha do Centroide Médio
                {
                    type: 'line',
                    x0: centroidRealX, x1: centroidRealX, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#EC4899', width: 1.5, dash: 'dashdot' }
                },
                // Linha de Limite Teórico 1.0
                {
                    type: 'line',
                    x0: 1.0, x1: 1.0, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#94A3B8', width: 1, dash: 'dot' }
                }
            ];

            const annotations = [
                {
                    x: (p80Val + 1.0) / 2, y: 0.96, xref: 'x', yref: 'paper',
                    text: `<b>NÚCLEO (S ≥ ${p80Val.toFixed(4)})</b>`,
                    showarrow: false,
                    font: { size: 10, color: '#4F46E5' },
                    bgcolor: 'rgba(238, 242, 255, 0.9)',
                    borderpad: 3
                },
                {
                    x: (p20Val + p80Val) / 2, y: 0.96, xref: 'x', yref: 'paper',
                    text: `<b>INTERMEDIÁRIO (${p20Val.toFixed(4)} a ${p80Val.toFixed(4)})</b>`,
                    showarrow: false,
                    font: { size: 10, color: '#0284C7' },
                    bgcolor: 'rgba(240, 249, 255, 0.9)',
                    borderpad: 3
                },
                {
                    x: p20Val / 2, y: 0.96, xref: 'x', yref: 'paper',
                    text: `<b>PERIFERIA (S < ${p20Val.toFixed(4)})</b>`,
                    showarrow: false,
                    font: { size: 10, color: '#D97706' },
                    bgcolor: 'rgba(254, 243, 199, 0.9)',
                    borderpad: 3
                }
            ];

            const simLabel = centroidType === 'ppg' ? 'IPLPPG' : centroidType === 'regiao' ? 'IPLRG' : centroidType === 'capes' ? 'IPLNC' : 'IPG (CENTRALIDADE)';

            const pLayout = {
                autosize: true,
                height: 480,
                margin: { l: 60, r: 40, b: 50, t: 40 },
                xaxis: {
                    title: { text: `<b>EIXO DE SIMILARIDADE DE POSIÇÃO (${simLabel} — Média = ${centroidRealX.toFixed(4)})</b>`, font: { size: 11, color: '#1E293B' } },
                    showgrid: true,
                    zeroline: false
                },
                yaxis: {
                    title: { text: `<b>DENSIDADE SEMÂNTICA (Média = ${centroidRealY.toFixed(4)})</b>`, font: { size: 11, color: '#1E293B' } },
                    showgrid: true,
                    zeroline: false
                },
                shapes,
                annotations,
                legend: { orientation: 'h', x: 0, y: -0.15, font: { size: 11 } }
            };

            const coreCount = processedDocs.filter(d => d.zoneKey === 'nucleo').length;
            const interCount = processedDocs.filter(d => d.zoneKey === 'intermediario').length;
            const periCount = processedDocs.filter(d => d.zoneKey === 'periferia').length;

            return {
                traces: plotlyTraces,
                layout: pLayout,
                stats: {
                    total: processedDocs.length,
                    centroidRealX: centroidRealX.toFixed(4),
                    centroidRealY: centroidRealY.toFixed(4),
                    meanSim: meanSim.toFixed(4),
                    meanDist: meanDist.toFixed(4),
                    p20Val: p20Val.toFixed(4),
                    p80Val: p80Val.toFixed(4),
                    coreCount,
                    interCount,
                    periCount
                }
            };
        } else {
            // MODO RELATIVO (Alvo Radial): Raio = Distância (1 - S), Ângulo = PCA
            Object.keys(grouped).forEach(gKey => {
                const list = grouped[gKey];
                if (list.length === 0) return;

                const label = colorMode === 'zones' ? zoneLabels[gKey] : quadLabels[gKey];
                const color = colorMode === 'zones' ? zoneColors[gKey] : quadColors[gKey];

                plotlyTraces.push({
                    x: list.map(d => d.xTarget),
                    y: list.map(d => d.yTarget),
                    mode: 'markers',
                    type: 'scatter',
                    name: label,
                    marker: {
                        size: 9,
                        color,
                        opacity: 0.85,
                        line: { width: 1, color: '#FFFFFF' }
                    },
                    hoverinfo: 'text',
                    hovertext: list.map(d =>
                        `<span style="font-size:11px; font-family:Inter,sans-serif;">` +
                        `<b>${d.titulo}</b><br>` +
                        `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano || 'N/A'})<br>` +
                        `PPG: <b>${d.sigla_ppg || d.ppg || 'N/A'}</b> (${d.sigla_uni || d.universidade || 'N/A'})<br>` +
                        `Nota CAPES: <b>${d.nota_capes || 'N/A'}</b> | Região: <b>${d.regiao || 'N/A'}</b><br>` +
                        `Similaridade (${centroidType === 'global' ? 'IPG' : 'IPL'}): <b>${d.sim.toFixed(4)}</b> (Percentil: <b>P${d.centralidade_percentil ?? 'N/A'}%</b>)<br>` +
                        `Distância ao Centroide: <b>${d.distance.toFixed(4)}</b><br>` +
                        `Densidade Semântica: <b>${(d.densidade_local ?? d.density ?? 0).toFixed(4)}</b><br>` +
                        `Zona: <b>${d.zoneKey === 'nucleo' ? 'Núcleo (Top 20%)' : d.zoneKey === 'periferia' ? 'Periferia (Bottom 20%)' : 'Zona Intermediária'}</b></span>`
                    ),
                    hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: color }
                });
            });

            const centroidTitle = centroidType === 'global' ? 'Centroide Geral' : `Centroide de ${selectedGroupKey}`;
            plotlyTraces.push({
                x: [0],
                y: [0],
                mode: 'markers+text',
                type: 'scatter',
                name: centroidTitle,
                text: [`★ ${centroidTitle.toUpperCase()}`],
                textposition: 'top center',
                textfont: { size: 11, color: '#0F172A', family: 'Inter, sans-serif', weight: 'bold' },
                marker: {
                    size: 16,
                    symbol: 'star',
                    color: '#EC4899',
                    line: { width: 2, color: '#831843' }
                },
                hoverinfo: 'text',
                hovertext: [`<b>${centroidTitle}</b><br>Origem do Alvo (Distância = 0.0000)`]
            });

            // Anéis concêntricos exatos nas distâncias do Núcleo (ringCore) e Periferia (ringPeri)
            const shapes = [
                // Anel 1: Núcleo (r = ringCore)
                {
                    type: 'circle',
                    xref: 'x', yref: 'y',
                    x0: -ringCore, y0: -ringCore, x1: ringCore, y1: ringCore,
                    fillcolor: 'rgba(79, 70, 229, 0.06)',
                    line: { color: '#4F46E5', width: 2, dash: 'dash' }
                },
                // Anel 2: Limite da Periferia (r = ringPeri)
                {
                    type: 'circle',
                    xref: 'x', yref: 'y',
                    x0: -ringPeri, y0: -ringPeri, x1: ringPeri, y1: ringPeri,
                    fillcolor: 'rgba(2, 132, 199, 0.03)',
                    line: { color: '#D97706', width: 2, dash: 'dash' }
                },
                {
                    type: 'line',
                    x0: -ringPeri * 1.15, x1: ringPeri * 1.15, y0: 0, y1: 0,
                    line: { color: '#CBD5E1', width: 1, dash: 'dot' }
                },
                {
                    type: 'line',
                    x0: 0, x1: 0, y0: -ringPeri * 1.15, y1: ringPeri * 1.15,
                    line: { color: '#CBD5E1', width: 1, dash: 'dot' }
                }
            ];

            const annotations = [
                {
                    x: 0, y: ringCore, xref: 'x', yref: 'y',
                    text: `<b>Núcleo (Distância ≤ ${ringCore} | S ≥ ${p80Val.toFixed(4)})</b>`,
                    showarrow: false,
                    font: { size: 10, color: '#4F46E5' },
                    bgcolor: 'rgba(255, 255, 255, 0.9)',
                    borderpad: 2
                },
                {
                    x: 0, y: ringPeri, xref: 'x', yref: 'y',
                    text: `<b>Periferia (Distância > ${ringPeri} | S < ${p20Val.toFixed(4)})</b>`,
                    showarrow: false,
                    font: { size: 10, color: '#D97706' },
                    bgcolor: 'rgba(255, 255, 255, 0.9)',
                    borderpad: 2
                }
            ];

            const maxExtent = ringPeri * 1.15;

            const pLayout = {
                autosize: true,
                height: 480,
                margin: { l: 40, r: 40, b: 40, t: 30 },
                xaxis: {
                    title: { text: '<b>PROJEÇÃO DIREÇÃO VETORIAL (Eixo X)</b>', font: { size: 10, color: '#64748B' } },
                    range: [-maxExtent, maxExtent],
                    showgrid: false,
                    zeroline: false
                },
                yaxis: {
                    title: { text: '<b>PROJEÇÃO DIREÇÃO VETORIAL (Eixo Y)</b>', font: { size: 10, color: '#64748B' } },
                    range: [-maxExtent, maxExtent],
                    scaleanchor: 'x',
                    scaleratio: 1,
                    showgrid: false,
                    zeroline: false
                },
                shapes,
                annotations,
                legend: { orientation: 'h', x: 0, y: -0.12, font: { size: 11 } }
            };

            const coreCount = processedDocs.filter(d => d.zoneKey === 'nucleo').length;
            const interCount = processedDocs.filter(d => d.zoneKey === 'intermediario').length;
            const periCount = processedDocs.filter(d => d.zoneKey === 'periferia').length;

            return {
                traces: plotlyTraces,
                layout: pLayout,
                stats: {
                    total: processedDocs.length,
                    centroidRealX: centroidRealX.toFixed(4),
                    centroidRealY: centroidRealY.toFixed(4),
                    meanSim: meanSim.toFixed(4),
                    meanDist: meanDist.toFixed(4),
                    p20Val: p20Val.toFixed(4),
                    p80Val: p80Val.toFixed(4),
                    coreCount,
                    interCount,
                    periCount
                }
            };
        }
    }, [documents, centroidType, selectedGroupKey, coordinateMode, colorMode]);

    if (!traces || traces.length === 0) {
        return (
            <div className="flex items-center justify-center h-[350px] text-gray-400 text-xs">
                Sem dados de publicações suficientes para gerar a análise de proximidade.
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {/* Seletor de Modo de Coordenadas e Modo de Cores */}
            <div className="flex flex-wrap items-center justify-between gap-3 p-2 bg-indigo-50/50 rounded-xl border border-indigo-100 text-xs">
                {/* Agrupamento por 3 Zonas vs 4 Quadrantes */}
                <div className="flex items-center gap-2">
                    <span className="font-bold text-indigo-900">Coloração/Classificação:</span>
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

                {/* Modo Absoluto vs Modo Relativo */}
                <div className="flex items-center gap-2">
                    <span className="font-bold text-indigo-900">Geometria do Gráfico:</span>
                    <div className="flex items-center gap-1 bg-white p-1 rounded-lg border border-indigo-200 text-[11px] font-bold">
                        <button
                            onClick={() => setCoordinateMode('absolute')}
                            className={`px-2.5 py-1 rounded-md transition-all ${coordinateMode === 'absolute' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                        >
                            📍 Faixas Absolutas (Faixas X)
                        </button>
                        <button
                            onClick={() => setCoordinateMode('relative')}
                            className={`px-2.5 py-1 rounded-md transition-all ${coordinateMode === 'relative' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                        >
                            🎯 Alvo Radial Concêntrico
                        </button>
                    </div>
                </div>
            </div>

            {/* Painel Descritivo com Contagem 100% Sincronizada */}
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
                        <span className="text-[10px] text-purple-600 font-bold uppercase">Similaridade Média</span>
                        <span className="text-base font-extrabold text-purple-900">S = {stats.meanSim}</span>
                        <span className="text-[10px] text-gray-500 font-medium">Dist. Média = {stats.meanDist}</span>
                    </div>
                </div>
            )}

            <div className="w-full h-[480px]">
                <Plot
                    data={traces}
                    layout={layout}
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
                        }
                    }}
                    style={{ width: '100%', height: '100%' }}
                    useResizeHandler={true}
                />
            </div>
        </div>
    );
}

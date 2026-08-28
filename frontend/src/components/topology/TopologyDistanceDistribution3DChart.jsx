import React, { useMemo } from 'react';
import Plot from 'react-plotly.js';

const zoneColors = {
    nucleo: '#4F46E5',       // Indigo (Top 20% Núcleo)
    intermediario: '#0284C7', // Sky (60% Centrais)
    periferia: '#D97706',    // Amber (Bottom 20% Periferia)
};

const zoneLabels = {
    nucleo: 'Núcleo (Top 20% com maior alinhamento)',
    intermediario: 'Zona Intermediária (60% centrais)',
    periferia: 'Periferia (Bottom 20% mais distantes)',
};

/**
 * Distribuição 3D — Espaço Tridimensional de Similaridade, Densidade e Variabilidade
 * 
 * Eixo X: Similaridade Cosseno ao Centroide (IPG / IPL).
 * Eixo Y: Densidade Semântica Local (k-NN).
 * Eixo Z: Componente Tridimensional de Variabilidade (PCA 3).
 * Planos 3D Truncados de Corte marcam visualmente a fronteira do Núcleo (P80) e Periferia (P20).
 */
export default function TopologyDistanceDistribution3DChart({
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    const { traces, layout, stats } = useMemo(() => {
        if (!documents || documents.length === 0) return { traces: [], layout: {}, stats: null };

        // 1. Filtrar publicações se for grupo específico
        let docs = documents;
        if (centroidType === 'ppg' && selectedGroupKey) {
            docs = documents.filter(d => d.ppg_key === selectedGroupKey || d.sigla_ppg === selectedGroupKey || d.ppg === selectedGroupKey);
        } else if (centroidType === 'regiao' && selectedGroupKey) {
            docs = documents.filter(d => d.regiao === selectedGroupKey || d.regiao_uf === selectedGroupKey);
        } else if (centroidType === 'capes' && selectedGroupKey) {
            docs = documents.filter(d => d.nota_capes === selectedGroupKey || `Nota ${d.nota_capes}` === selectedGroupKey);
        }

        if (docs.length === 0) return { traces: [], layout: {}, stats: null };

        // Extrair similaridades e quantis P20 e P80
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
            const zVar = d.coords_3d?.[2] ?? 0;

            let zoneKey = 'intermediario';
            if (sim >= p80Val) zoneKey = 'nucleo';
            else if (sim < p20Val) zoneKey = 'periferia';

            return {
                ...d,
                sim,
                distance,
                density,
                zVar,
                zoneKey
            };
        });

        const meanSim = processedDocs.reduce((a, b) => a + b.sim, 0) / processedDocs.length;
        const meanDens = processedDocs.reduce((a, b) => a + b.density, 0) / processedDocs.length;
        const meanZ = processedDocs.reduce((a, b) => a + b.zVar, 0) / processedDocs.length;

        // Agrupar por 3 Zonas
        const grouped = { nucleo: [], intermediario: [], periferia: [] };
        processedDocs.forEach(d => {
            if (grouped[d.zoneKey]) grouped[d.zoneKey].push(d);
            else grouped.periferia.push(d);
        });

        const plotlyTraces = [];

        // Min/Max de Y e Z para construir os planos verticais 3D de corte
        const minY = Math.min(...processedDocs.map(d => d.density));
        const maxY = Math.max(...processedDocs.map(d => d.density));
        const minZ = Math.min(...processedDocs.map(d => d.zVar));
        const maxZ = Math.max(...processedDocs.map(d => d.zVar));

        // 1. Plano 3D de Corte do Núcleo (X = P80) — Renderizado PRIMEIRO para ficar ao fundo
        plotlyTraces.push({
            x: [[p80Val, p80Val], [p80Val, p80Val]],
            y: [[minY, maxY], [minY, maxY]],
            z: [[minZ, minZ], [maxZ, maxZ]],
            type: 'surface',
            name: `Plano Núcleo (S = ${p80Val.toFixed(4)})`,
            showscale: false,
            opacity: 0.20,
            colorscale: [[0, '#4F46E5'], [1, '#4F46E5']],
            hoverinfo: 'skip'
        });

        // 2. Plano 3D de Corte da Periferia (X = P20) — Renderizado SEGUNDO no fundo
        plotlyTraces.push({
            x: [[p20Val, p20Val], [p20Val, p20Val]],
            y: [[minY, maxY], [minY, maxY]],
            z: [[minZ, minZ], [maxZ, maxZ]],
            type: 'surface',
            name: `Plano Periferia (S = ${p20Val.toFixed(4)})`,
            showscale: false,
            opacity: 0.20,
            colorscale: [[0, '#D97706'], [1, '#D97706']],
            hoverinfo: 'skip'
        });

        // 3. Trace do Ponto do Centroide Real em 3D
        const centroidTitle = centroidType === 'global' ? 'Centroide Geral' : `Centroide de ${selectedGroupKey}`;
        plotlyTraces.push({
            x: [meanSim],
            y: [meanDens],
            z: [meanZ],
            mode: 'markers+text',
            type: 'scatter3d',
            name: centroidTitle,
            text: [`★ ${centroidTitle.toUpperCase()}`],
            textposition: 'top center',
            textfont: { size: 12, color: '#0F172A', family: 'Inter, sans-serif', weight: 'bold' },
            marker: {
                size: 10,
                symbol: 'diamond',
                color: '#EC4899',
                line: { width: 2, color: '#831843' }
            },
            hoverinfo: 'text',
            hovertext: [`<b>${centroidTitle}</b><br>Similaridade Média: <b>${meanSim.toFixed(4)}</b><br>Densidade Média: <b>${meanDens.toFixed(4)}</b>`]
        });

        // 4. Traces dos pontos das 3 Zonas no Espaço 3D — Renderizados POR ÚLTIMO para garantir que fiquem no topo
        Object.keys(grouped).forEach(gKey => {
            const list = grouped[gKey];
            if (list.length === 0) return;

            plotlyTraces.push({
                x: list.map(d => d.sim),
                y: list.map(d => d.density),
                z: list.map(d => d.zVar),
                mode: 'markers',
                type: 'scatter3d',
                name: zoneLabels[gKey],
                marker: {
                    size: 6,
                    color: zoneColors[gKey],
                    opacity: 0.85,
                    line: { width: 0.5, color: '#FFFFFF' }
                },
                hoverinfo: 'text',
                hovertext: list.map(d =>
                    `<span style="font-size:11px; font-family:Inter,sans-serif;">` +
                    `<b>${d.titulo}</b><br>` +
                    `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano || 'N/A'})<br>` +
                    `PPG: <b>${d.sigla_ppg || d.ppg || 'N/A'}</b> (${d.sigla_uni || d.universidade || 'N/A'})<br>` +
                    `Nota CAPES: <b>${d.nota_capes || 'N/A'}</b> | Região: <b>${d.regiao || 'N/A'}</b><br>` +
                    `Similaridade (Eixo X): <b>${d.sim.toFixed(4)}</b> (Percentil: <b>P${d.centralidade_percentil ?? 'N/A'}%</b>)<br>` +
                    `Densidade Semântica (Eixo Y): <b>${d.density.toFixed(4)}</b><br>` +
                    `Variabilidade PCA 3 (Eixo Z): <b>${d.zVar.toFixed(4)}</b><br>` +
                    `Zona: <b>${d.zoneKey === 'nucleo' ? 'Núcleo (Top 20% ≥ P80)' : d.zoneKey === 'periferia' ? 'Periferia (Bottom 20% < P20)' : 'Zona Intermediária'}</b></span>`
                ),
                hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: zoneColors[gKey], namelength: -1 }
            });
        });

        const simLabel = centroidType === 'ppg' ? 'IPLPPG' : centroidType === 'regiao' ? 'IPLRG' : centroidType === 'capes' ? 'IPLNC' : 'IPG (CENTRALIDADE)';

        const pLayout = {
            autosize: true,
            height: 520,
            margin: { l: 20, r: 20, b: 20, t: 30 },
            hovermode: 'closest',
            hoverlabel: {
                bgcolor: '#FFFFFF',
                bordercolor: '#312E81',
                font: { family: 'Inter, sans-serif', size: 11, color: '#0F172A' },
                align: 'left',
                namelength: -1
            },
            scene: {
                xaxis: { title: `Similaridade (${simLabel})`, gridcolor: '#E2E8F0' },
                yaxis: { title: 'Densidade Semântica', gridcolor: '#E2E8F0' },
                zaxis: { title: 'Variabilidade PCA 3', gridcolor: '#E2E8F0' },
                camera: {
                    eye: { x: 1.5, y: 1.5, z: 1.3 }
                }
            },
            legend: { orientation: 'h', x: 0, y: -0.05, font: { size: 11 } }
        };

        const coreCount = processedDocs.filter(d => d.zoneKey === 'nucleo').length;
        const interCount = processedDocs.filter(d => d.zoneKey === 'intermediario').length;
        const periCount = processedDocs.filter(d => d.zoneKey === 'periferia').length;

        return {
            traces: plotlyTraces,
            layout: pLayout,
            stats: {
                total: processedDocs.length,
                meanSim: meanSim.toFixed(4),
                meanDens: meanDens.toFixed(4),
                p20Val: p20Val.toFixed(4),
                p80Val: p80Val.toFixed(4),
                coreCount,
                interCount,
                periCount
            }
        };
    }, [documents, centroidType, selectedGroupKey]);

    if (!traces || traces.length === 0) {
        return (
            <div className="flex items-center justify-center h-[380px] text-gray-400 text-xs">
                Sem dados de publicações suficientes para renderizar a Distribuição 3D.
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {stats && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                    <div className="p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-200 flex flex-col">
                        <span className="text-[10px] text-indigo-600 font-bold uppercase">Núcleo (Top 20% ≥ P80)</span>
                        <span className="text-base font-extrabold text-indigo-950">
                            {stats.coreCount} <span className="text-xs font-semibold text-indigo-700">({((stats.coreCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">S ≥ {stats.p80Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-blue-50/70 border border-blue-200 flex flex-col">
                        <span className="text-[10px] text-blue-600 font-bold uppercase">Zona Intermediária (60%)</span>
                        <span className="text-base font-extrabold text-blue-950">
                            {stats.interCount} <span className="text-xs font-semibold text-blue-700">({((stats.interCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">{stats.p20Val} a {stats.p80Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-amber-50/70 border border-amber-200 flex flex-col">
                        <span className="text-[10px] text-amber-600 font-bold uppercase">Periferia (Bottom 20% &lt; P20)</span>
                        <span className="text-base font-extrabold text-amber-950">
                            {stats.periCount} <span className="text-xs font-semibold text-amber-700">({((stats.periCount / stats.total) * 100).toFixed(1)}%)</span>
                        </span>
                        <span className="text-[10px] text-gray-500 font-medium">S &lt; {stats.p20Val}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-purple-50/70 border border-purple-200 flex flex-col">
                        <span className="text-[10px] text-purple-600 font-bold uppercase">Similaridade Média</span>
                        <span className="text-base font-extrabold text-purple-950">S = {stats.meanSim}</span>
                        <span className="text-[10px] text-gray-500 font-medium">Densidade = {stats.meanDens}</span>
                    </div>
                </div>
            )}

            <div className="w-full h-[520px]">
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

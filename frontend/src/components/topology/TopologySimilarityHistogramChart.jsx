import React, { useMemo } from 'react';
import Plot from 'react-plotly.js';

const zoneColors = {
    nucleo: '#4F46E5',       // Indigo (Top 20% Núcleo)
    intermediario: '#0284C7', // Sky (60% Centrais)
    periferia: '#D97706',    // Amber (Bottom 20% Periferia)
};

/**
 * Suavização Gaussiana simples (KDE) para gerar a linha de tendência de dispersão
 */
function computeSmoothedTrend(counts, windowSize = 2) {
    if (!counts || counts.length === 0) return [];
    const n = counts.length;
    const smoothed = [];

    for (let i = 0; i < n; i++) {
        let sum = 0;
        let weightSum = 0;
        for (let j = -windowSize; j <= windowSize; j++) {
            const idx = i + j;
            if (idx >= 0 && idx < n) {
                const weight = Math.exp(-0.5 * Math.pow(j / (windowSize / 2), 2));
                sum += counts[idx] * weight;
                weightSum += weight;
            }
        }
        smoothed.push(parseFloat((sum / weightSum).toFixed(2)));
    }
    return smoothed;
}

/**
 * Histograma 2D de Similaridade com o Centroide (Geral ou de Grupo)
 * 
 * Suporta modo Global (IPG) e modo de Grupo (PPG, Região, Nota CAPES).
 * No modo Grupo, sobrepõe a Linha de Dispersão Global Pontilhada de referência para comparação visual imediata.
 */
export default function TopologySimilarityHistogramChart({
    summary = null,
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    const { traces, layout, stats } = useMemo(() => {
        const allDocs = documents || [];
        if (allDocs.length === 0 && (!summary || !summary.similarity_histogram)) {
            return { traces: [], layout: {}, stats: null };
        }

        // Filtrar publicações se for um grupo específico
        let targetDocs = allDocs;
        if (centroidType === 'ppg' && selectedGroupKey) {
            targetDocs = allDocs.filter(d => d.ppg_key === selectedGroupKey || d.sigla_ppg === selectedGroupKey || d.ppg === selectedGroupKey);
        } else if (centroidType === 'regiao' && selectedGroupKey) {
            targetDocs = allDocs.filter(d => d.regiao === selectedGroupKey || d.regiao_uf === selectedGroupKey);
        } else if (centroidType === 'capes' && selectedGroupKey) {
            targetDocs = allDocs.filter(d => d.nota_capes === selectedGroupKey || `Nota ${d.nota_capes}` === selectedGroupKey);
        }

        const isGroupMode = centroidType !== 'global' && selectedGroupKey && targetDocs.length > 0;
        const docs = isGroupMode ? targetDocs : allDocs;

        // Extrair similaridades de interesse
        const targetSims = docs.map(d => {
            if (centroidType === 'ppg') return d.ipl_ppg ?? d.centralidade_global ?? 0;
            if (centroidType === 'regiao') return d.ipl_rg ?? d.centralidade_global ?? 0;
            if (centroidType === 'capes') return d.ipl_nc ?? d.centralidade_global ?? 0;
            return d.ipg ?? d.centralidade_global ?? 0;
        }).filter(s => s > 0);

        const globalSims = allDocs.map(d => d.ipg ?? d.centralidade_global ?? 0).filter(s => s > 0);
        const total = targetSims.length || 1;

        if (targetSims.length === 0) {
            return { traces: [], layout: {}, stats: null };
        }

        // Ordenar para estatísticas e quantis
        const sortedSims = [...targetSims].sort((a, b) => a - b);
        const p20Idx = Math.floor(sortedSims.length * 0.20);
        const p80Idx = Math.floor(sortedSims.length * 0.80);
        const p20Val = sortedSims[p20Idx] ?? 0.60;
        const p80Val = sortedSims[p80Idx] ?? 0.77;

        const meanSim = targetSims.reduce((a, b) => a + b, 0) / targetSims.length;

        // Desvio Padrão
        const variance = targetSims.length > 1
            ? targetSims.reduce((a, b) => a + Math.pow(b - meanSim, 2), 0) / (targetSims.length - 1)
            : 0;
        const stdDev = Math.sqrt(variance);

        // Mediana
        const medianSim = sortedSims[Math.floor(sortedSims.length / 2)];

        // Passo estrito de 0.02
        const binSize = 0.02;
        const minS = Math.min(...(globalSims.length > 0 ? globalSims : sortedSims));
        const startBin = Math.floor(minS / binSize) * binSize;

        const bins = [];
        let curr = startBin;
        while (curr < 1.00) {
            const bMin = parseFloat(curr.toFixed(2));
            const bMax = parseFloat(Math.min(curr + binSize, 1.00).toFixed(2));
            bins.push({ bMin, bMax });
            curr += binSize;
        }

        // Frequências do grupo (ou do campo)
        const histogramData = bins.map(({ bMin, bMax }) => {
            const count = sortedSims.filter(s => bMax >= 0.999 ? (s >= bMin && s <= bMax) : (s >= bMin && s < bMax)).length;
            const perc = parseFloat(((count / total) * 100).toFixed(2));
            const mid = (bMin + bMax) / 2;

            let zona = 'intermediario';
            if (mid >= p80Val) zona = 'nucleo';
            else if (mid < p20Val) zona = 'periferia';

            return {
                bin_label: `${bMin.toFixed(2)} - ${bMax.toFixed(2)}`,
                min_sim: bMin,
                max_sim: bMax,
                count,
                percentage: perc,
                zona,
                zona_label: zona === 'nucleo' ? 'Núcleo (Top 20%)' : zona === 'periferia' ? 'Periferia (Bottom 20%)' : 'Zona Intermediária (60%)'
            };
        });

        // Frequências globais para a Linha de Referência Pontilhada
        const globalScale = isGroupMode ? (docs.length / allDocs.length) : 1.0;
        const globalCounts = bins.map(({ bMin, bMax }) => {
            const rawCount = globalSims.filter(s => bMax >= 0.999 ? (s >= bMin && s <= bMax) : (s >= bMin && s < bMax)).length;
            return parseFloat((rawCount * globalScale).toFixed(2));
        });
        const globalTrend = computeSmoothedTrend(globalCounts, 2);

        const targetCounts = histogramData.map(d => d.count);
        const groupTrend = computeSmoothedTrend(targetCounts, 2);

        const plotlyTraces = [];

        // Trace 1: Se for modo de grupo, adicionar a Linha Global de Referência PONTILHADA primeiro (no fundo)
        if (isGroupMode) {
            plotlyTraces.push({
                x: histogramData.map(d => d.bin_label),
                y: globalTrend,
                mode: 'lines',
                type: 'scatter',
                name: 'Referência Média Global (Linha Pontilhada)',
                line: {
                    color: '#64748B',
                    width: 2.2,
                    dash: 'dash',
                    shape: 'spline'
                },
                hoverinfo: 'text',
                hovertext: histogramData.map((d, i) =>
                    `<span style="font-size:11px;"><b>Referência Média Global (Campo Nacional)</b><br>` +
                    `Faixa: <b>${d.bin_label}</b><br>` +
                    `Frequência Esperada: <b>${globalTrend[i]} publicações</b></span>`
                )
            });
        }

        // Trace 2: Linha de Tendência / Dispersão do Grupo (Roxo)
        plotlyTraces.push({
            x: histogramData.map(d => d.bin_label),
            y: groupTrend,
            mode: 'lines',
            type: 'scatter',
            name: isGroupMode ? `Linha de Dispersão: ${selectedGroupKey}` : 'Linha de Dispersão (KDE)',
            line: {
                color: '#7C3AED',
                width: 3,
                shape: 'spline'
            },
            hoverinfo: 'text',
            hovertext: histogramData.map((d, i) =>
                `<span style="font-size:11px;"><b>Tendência do Grupo (${selectedGroupKey || 'Campo'})</b><br>` +
                `Faixa: <b>${d.bin_label}</b><br>` +
                `Frequência Estimada: <b>${groupTrend[i]} publicações</b></span>`
            )
        });

        // Separar barras em 3 traces distintas para exibir 3 quadrados coloridos na legenda
        const nucleoCounts = histogramData.map(d => d.zona === 'nucleo' ? d.count : null);
        const interCounts = histogramData.map(d => d.zona === 'intermediario' ? d.count : null);
        const periferiaCounts = histogramData.map(d => d.zona === 'periferia' ? d.count : null);

        // Trace 3: Barras do Núcleo (Top 20% - Indigo)
        plotlyTraces.push({
            x: histogramData.map(d => d.bin_label),
            y: nucleoCounts,
            type: 'bar',
            name: 'Núcleo (Top 20%)',
            marker: {
                color: zoneColors.nucleo,
                opacity: 0.85,
                line: { width: 0.5, color: '#FFFFFF' }
            },
            hoverinfo: 'text',
            hovertext: histogramData.map(d => d.zona === 'nucleo' ?
                `<span style="font-size:11px;"><b>Faixa de Similaridade: ${d.bin_label}</b><br>` +
                `Publicações no Núcleo: <b>${d.count}</b><br>` +
                `Proporção: <b>${d.percentage}%</b><br>` +
                `Enquadramento: <b>${d.zona_label}</b></span>` : null
            )
        });

        // Trace 4: Barras da Zona Intermediária (60% Centrais - Sky Blue)
        plotlyTraces.push({
            x: histogramData.map(d => d.bin_label),
            y: interCounts,
            type: 'bar',
            name: 'Zona Intermediária (60%)',
            marker: {
                color: zoneColors.intermediario,
                opacity: 0.85,
                line: { width: 0.5, color: '#FFFFFF' }
            },
            hoverinfo: 'text',
            hovertext: histogramData.map(d => d.zona === 'intermediario' ?
                `<span style="font-size:11px;"><b>Faixa de Similaridade: ${d.bin_label}</b><br>` +
                `Publicações Intermediárias: <b>${d.count}</b><br>` +
                `Proporção: <b>${d.percentage}%</b><br>` +
                `Enquadramento: <b>${d.zona_label}</b></span>` : null
            )
        });

        // Trace 5: Barras da Periferia (Bottom 20% - Amber/Laranja)
        plotlyTraces.push({
            x: histogramData.map(d => d.bin_label),
            y: periferiaCounts,
            type: 'bar',
            name: 'Periferia (Bottom 20%)',
            marker: {
                color: zoneColors.periferia,
                opacity: 0.85,
                line: { width: 0.5, color: '#FFFFFF' }
            },
            hoverinfo: 'text',
            hovertext: histogramData.map(d => d.zona === 'periferia' ?
                `<span style="font-size:11px;"><b>Faixa de Similaridade: ${d.bin_label}</b><br>` +
                `Publicações na Periferia: <b>${d.count}</b><br>` +
                `Proporção: <b>${d.percentage}%</b><br>` +
                `Enquadramento: <b>${d.zona_label}</b></span>` : null
            )
        });

        // Trace 6: Rótulos Numéricos de Frequência das Barras (Trazidos para a FRENTE)
        plotlyTraces.push({
            x: histogramData.map(d => d.bin_label),
            y: targetCounts,
            text: targetCounts.map(c => c > 0 ? `${c}` : ''),
            mode: 'text',
            type: 'scatter',
            name: 'Rótulos de Frequência',
            textposition: 'top center',
            textfont: { size: 9.5, color: '#0F172A', weight: 'bold', family: 'Inter, sans-serif' },
            showlegend: false,
            hoverinfo: 'none',
        });

        const simTypeLabel = centroidType === 'ppg' ? 'IPLPPG' : centroidType === 'regiao' ? 'IPLRG' : centroidType === 'capes' ? 'IPLNC' : 'IPG';
        const groupTitleStr = isGroupMode ? ` — Grupo: ${selectedGroupKey}` : '';

        const pLayout = {
            autosize: true,
            height: 460,
            barmode: 'overlay',
            margin: { l: 50, r: 30, b: 70, t: 30 },
            xaxis: {
                title: { text: `<b>FAIXA DE SIMILARIDADE COSSENO (${simTypeLabel} PASSO 0,02${groupTitleStr})</b>`, font: { size: 11, color: '#1E293B' } },
                tickangle: -45,
                tickfont: { size: 9, color: '#475569' },
                showgrid: true
            },
            yaxis: {
                title: { text: '<b>QUANTIDADE DE PUBLICAÇÕES (FREQUÊNCIA)</b>', font: { size: 11, color: '#1E293B' } },
                showgrid: true,
                zeroline: true
            },
            legend: { orientation: 'h', x: 0, y: -0.28, font: { size: 11 } }
        };

        return {
            traces: plotlyTraces,
            layout: pLayout,
            stats: {
                total,
                meanSim: meanSim.toFixed(4),
                medianSim: medianSim.toFixed(4),
                stdDev: stdDev.toFixed(4),
                p20Val: p20Val.toFixed(4),
                p80Val: p80Val.toFixed(4),
                binCount: histogramData.length,
                isGroupMode
            }
        };
    }, [summary, documents, centroidType, selectedGroupKey]);

    if (!traces || traces.length === 0) {
        return (
            <div className="flex items-center justify-center h-[350px] text-gray-400 text-xs">
                Sem dados de publicações suficientes para gerar o Histograma de Similaridade.
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {stats && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                    <div className="p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-200 flex flex-col">
                        <span className="text-[10px] text-indigo-600 font-bold uppercase">Similaridade Média (μ)</span>
                        <span className="text-base font-extrabold text-indigo-950">S = {stats.meanSim}</span>
                        <span className="text-[10px] text-gray-500 font-medium">Mediana = {stats.medianSim}</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-blue-50/70 border border-blue-200 flex flex-col">
                        <span className="text-[10px] text-blue-600 font-bold uppercase">Desvio Padrão (σ)</span>
                        <span className="text-base font-extrabold text-blue-950">σ = {stats.stdDev}</span>
                        <span className="text-[10px] text-gray-500 font-medium">Dispersão do Grupo</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-purple-50/70 border border-purple-200 flex flex-col">
                        <span className="text-[10px] text-purple-600 font-bold uppercase">Resolução / Faixas</span>
                        <span className="text-base font-extrabold text-purple-950">{stats.binCount} intervalos</span>
                        <span className="text-[10px] text-purple-700 font-medium">Passo de 0,02</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200 flex flex-col">
                        <span className="text-[10px] text-emerald-600 font-bold uppercase">Publicações do Grupo</span>
                        <span className="text-base font-extrabold text-emerald-950">{stats.total} trabalhos</span>
                        <span className="text-[10px] text-gray-500 font-medium">{stats.isGroupMode ? 'Amostra do Grupo' : '100% do Campo'}</span>
                    </div>
                </div>
            )}

            <div className="w-full h-[460px]">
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

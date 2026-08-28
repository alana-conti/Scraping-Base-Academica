import React, { useState, useMemo } from 'react';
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
 * Função utilitária para gerar os pontos de uma esfera 3D em Plotly
 */
function createSphereMesh(radius, centerX = 0, centerY = 0, centerZ = 0, nTheta = 24, nPhi = 24) {
    const x = [];
    const y = [];
    const z = [];

    for (let i = 0; i <= nTheta; i++) {
        const theta = (i * Math.PI) / nTheta;
        const xRow = [];
        const yRow = [];
        const zRow = [];

        for (let j = 0; j <= nPhi; j++) {
            const phi = (j * 2 * Math.PI) / nPhi;
            xRow.push(centerX + radius * Math.sin(theta) * Math.cos(phi));
            yRow.push(centerY + radius * Math.sin(theta) * Math.sin(phi));
            zRow.push(centerZ + radius * Math.cos(theta));
        }

        x.push(xRow);
        y.push(yRow);
        z.push(zRow);
    }

    return { x, y, z };
}

/**
 * Alvo 3D — Esferas Concêntricas de Proximidade ao Centroide em 3D
 * 
 * Posiciona o Centroide no ponto 3D (0,0,0).
 * O raio r de cada ponto é a Distância ao Centroide (1 - Similaridade).
 * A direção tridimensional (X, Y, Z) é derivada da vetorização PCA 3D.
 * Duas esferas aramadas 3D (Wireframe Meshes) marcam o limite do Núcleo (Top 20%) e da Periferia (Bottom 20%).
 */
export default function TopologyTargetRadial3DChart({
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    const [showSpheres, setShowSpheres] = useState(true);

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

        // Processar coordenadas tridimensionais (r * vetor_unitario)
        const processedDocs = docs.map(d => {
            let sim = 0;
            if (centroidType === 'ppg') sim = d.ipl_ppg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'regiao') sim = d.ipl_rg ?? d.centralidade_global ?? 0;
            else if (centroidType === 'capes') sim = d.ipl_nc ?? d.centralidade_global ?? 0;
            else sim = d.ipg ?? d.centralidade_global ?? 0;

            const distance = Math.max(0.01, 1 - sim);

            // Vetor 3D PCA normalizado
            const cX = d.coords_3d?.[0] ?? 0;
            const cY = d.coords_3d?.[1] ?? 0;
            const cZ = d.coords_3d?.[2] ?? 0;
            const norm = Math.sqrt(cX * cX + cY * cY + cZ * cZ) || 1;

            const uX = cX / norm;
            const uY = cY / norm;
            const uZ = cZ / norm;

            const x3D = distance * uX;
            const y3D = distance * uY;
            const z3D = distance * uZ;

            let zoneKey = 'intermediario';
            if (sim >= p80Val) zoneKey = 'nucleo';
            else if (sim < p20Val) zoneKey = 'periferia';

            return {
                ...d,
                sim,
                distance,
                zoneKey,
                x3D,
                y3D,
                z3D
            };
        });

        const meanSim = processedDocs.reduce((a, b) => a + b.sim, 0) / processedDocs.length;
        const ringCore = parseFloat((1 - p80Val).toFixed(4));
        const ringPeri = parseFloat((1 - p20Val).toFixed(4));

        // Agrupar por 3 Zonas
        const grouped = { nucleo: [], intermediario: [], periferia: [] };
        processedDocs.forEach(d => {
            if (grouped[d.zoneKey]) grouped[d.zoneKey].push(d);
            else grouped.periferia.push(d);
        });

        const plotlyTraces = [];

        // 1. Esferas Aramadas 3D da Zona (Renderizadas PRIMEIRO no fundo para que os pontos e o hover fiquem POR CIMA)
        if (showSpheres) {
            const coreSphere = createSphereMesh(ringCore);
            plotlyTraces.push({
                x: coreSphere.x,
                y: coreSphere.y,
                z: coreSphere.z,
                type: 'surface',
                name: `Esfera Núcleo (S ≥ ${p80Val.toFixed(4)})`,
                showscale: false,
                opacity: 0.12,
                colorscale: [[0, '#4F46E5'], [1, '#4F46E5']],
                hoverinfo: 'skip'
            });

            const periSphere = createSphereMesh(ringPeri);
            plotlyTraces.push({
                x: periSphere.x,
                y: periSphere.y,
                z: periSphere.z,
                type: 'surface',
                name: `Esfera Periferia (S < ${p20Val.toFixed(4)})`,
                showscale: false,
                opacity: 0.07,
                colorscale: [[0, '#D97706'], [1, '#D97706']],
                hoverinfo: 'skip'
            });
        }

        // 2. Trace do Ponto Central do Centroide (Estrela 3D na Origem 0,0,0)
        const centroidTitle = centroidType === 'global' ? 'Centroide Geral' : `Centroide de ${selectedGroupKey}`;
        plotlyTraces.push({
            x: [0],
            y: [0],
            z: [0],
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
            hovertext: [`<b>${centroidTitle}</b><br>Origem do Alvo 3D (Distância = 0.0000 | Similaridade = 1.0000)`]
        });

        // 3. Traces das 3 Zonas de Pontos de Publicação em 3D (Renderizados POR ÚLTIMO para garantir a sobreposição das legendas)
        Object.keys(grouped).forEach(gKey => {
            const list = grouped[gKey];
            if (list.length === 0) return;

            plotlyTraces.push({
                x: list.map(d => d.x3D),
                y: list.map(d => d.y3D),
                z: list.map(d => d.z3D),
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
                    `Similaridade (${centroidType === 'global' ? 'IPG' : 'IPL'}): <b>${d.sim.toFixed(4)}</b> (Percentil: <b>P${d.centralidade_percentil ?? 'N/A'}%</b>)<br>` +
                    `Distância ao Centroide: <b>${d.distance.toFixed(4)}</b><br>` +
                    `Densidade Semântica: <b>${(d.densidade_local ?? d.density ?? 0).toFixed(4)}</b><br>` +
                    `Zona 3D: <b>${d.zoneKey === 'nucleo' ? 'Núcleo (Top 20% ≥ P80)' : d.zoneKey === 'periferia' ? 'Periferia (Bottom 20% < P20)' : 'Zona Intermediária'}</b>` +
                    `</span>`
                ),
                hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: zoneColors[gKey], namelength: -1 }
            });
        });

        const maxExtent = ringPeri * 1.2;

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
                xaxis: { title: 'Eixo X 3D', range: [-maxExtent, maxExtent], gridcolor: '#E2E8F0' },
                yaxis: { title: 'Eixo Y 3D', range: [-maxExtent, maxExtent], gridcolor: '#E2E8F0' },
                zaxis: { title: 'Eixo Z 3D', range: [-maxExtent, maxExtent], gridcolor: '#E2E8F0' },
                camera: {
                    eye: { x: 1.4, y: 1.4, z: 1.2 }
                },
                aspectmode: 'cube'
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
                p20Val: p20Val.toFixed(4),
                p80Val: p80Val.toFixed(4),
                coreCount,
                interCount,
                periCount
            }
        };
    }, [documents, centroidType, selectedGroupKey, showSpheres]);

    if (!traces || traces.length === 0) {
        return (
            <div className="flex items-center justify-center h-[380px] text-gray-400 text-xs">
                Sem dados de publicações suficientes para renderizar o Alvo 3D.
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {/* Controles de Visualização 3D */}
            <div className="flex flex-wrap items-center justify-between gap-3 p-2 bg-indigo-50/50 rounded-xl border border-indigo-100 text-xs">
                <div className="flex items-center gap-2">
                    <span className="font-bold text-indigo-900">Visualização Tridimensional:</span>
                    <span className="text-[11px] text-gray-500 font-medium">Origem (0,0,0) é o Centroide</span>
                </div>
                <button
                    onClick={() => setShowSpheres(prev => !prev)}
                    className={`px-3 py-1 rounded-lg text-[11px] font-bold transition-all flex items-center gap-1.5 ${showSpheres ? 'bg-indigo-600 text-white shadow-xs' : 'bg-white border border-indigo-200 text-indigo-700 hover:bg-indigo-50'}`}
                >
                    <span>🌐 Esferas 3D de Fronteira:</span>
                    <span className="uppercase font-black">{showSpheres ? 'EXIBIR (ON)' : 'OCULTAR (OFF)'}</span>
                </button>
            </div>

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
                        <span className="text-[10px] text-gray-500 font-medium">Centroide em (0,0,0)</span>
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

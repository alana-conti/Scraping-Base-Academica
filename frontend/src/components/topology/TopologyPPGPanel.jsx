import React, { useState, useMemo, useEffect } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import Card from '../Card';
import { Building2, ArrowUpDown, Search, BarChart2, Sliders, Compass, Target } from 'lucide-react';
import HelpTooltip from './HelpTooltip';
import TopologyProximity3DContainer from './TopologyProximity3DContainer';

const Plot = createPlotlyComponent(Plotly);

// Paleta de cores para os subgrupos de PPGs
const PPG_COLORS = [
    '#4F46E5', '#0284C7', '#059669', '#D97706', '#7C3AED',
    '#DB2777', '#2563EB', '#0D9488', '#16A34A', '#CA8A04',
    '#9333EA', '#E11D48', '#4338CA', '#0369A1', '#047857',
    '#B45309', '#6D28D9', '#BE185D', '#1D4ED8', '#0F766E',
    '#15803D', '#A16207', '#7E22CE', '#B91C1C'
];

const REGION_COLORS = {
    'Sul': '#6366F1',          // Indigo (idêntico ao TopologyRegionPanel)
    'Sudeste': '#0284C7',      // Sky
    'Nordeste': '#10B981',     // Emerald
    'Centro-Oeste': '#F59E0B', // Amber
    'Norte': '#EC4899',        // Pink
    'N/A': '#64748B',
};

const CAPES_COLORS = {
    'Nota 3': '#F97316', // Laranja vibrante (idêntico ao TopologyCapesPanel)
    '3': '#F97316',
    'Nota 4': '#EF4444', // Vermelho vibrante
    '4': '#EF4444',
    'Nota 5': '#10B981', // Verde Esmeralda
    '5': '#10B981',
    'Nota 6': '#0284C7', // Azul Sky
    '6': '#0284C7',
    'Nota 7': '#8B5CF6', // Roxo/Púrpura de Excelência
    '7': '#8B5CF6',
    'N/A': '#64748B',
};




const TopologyPPGPanel = ({ groups = [], documents = [], thresholdMethod = 'mean' }) => {
    const [searchTerm, setSearchTerm] = useState('');
    const [centroidMode, setCentroidMode] = useState('obs'); // 'obs' | 'bal' | 'sub'
    const [densityMode, setDensityMode] = useState('global'); // 'global' | 'intragroup' | 'intergroup'
    const [ppgColorMode, setPpgColorMode] = useState('ppg'); // 'ppg' | 'regiao' | 'nota_capes'
    const [sortField, setSortField] = useState('centralidade_observada');
    const [sortAsc, setSortAsc] = useState(false);
    const [groupLabelOffsets, setGroupLabelOffsets] = useState({});
    const [labelLayoutRevision, setLabelLayoutRevision] = useState(0);

    // Estado para o gráfico de publicações do PPG selecionado
    const [selectedPPG, setSelectedPPG] = useState('');

    const getGroupRegion = (g) => {
        if (g.regiao && g.regiao !== 'N/A') return g.regiao;
        const matchDoc = documents.find(d => d.ppg_key === g.group_key || d.sigla_ppg === g.group_key || d.ppg === g.group_key);
        return matchDoc?.regiao || 'N/A';
    };

    const getGroupCapes = (g) => {
        if (g.nota_capes && g.nota_capes !== 'N/A') return String(g.nota_capes);
        const matchDoc = documents.find(d => d.ppg_key === g.group_key || d.sigla_ppg === g.group_key || d.ppg === g.group_key);
        return matchDoc?.nota_capes ? String(matchDoc.nota_capes) : 'N/A';
    };

    const getGroupColor = (g, idx) => {
        if (ppgColorMode === 'regiao') {
            const reg = getGroupRegion(g);
            return REGION_COLORS[reg] || '#6366F1';
        }
        if (ppgColorMode === 'nota_capes') {
            const capes = getGroupCapes(g);
            return CAPES_COLORS[capes] || '#6366F1';
        }
        return PPG_COLORS[idx % PPG_COLORS.length];
    };


    useEffect(() => {
        if (groups.length > 0 && !selectedPPG) {
            setSelectedPPG(groups[0].group_key);
        }
    }, [groups, selectedPPG]);

    // Seleção da propriedade de centralidade conforme a técnica ativada
    const getCentralityProp = (mode = centroidMode) => {
        if (mode === 'bal') return 'centralidade_balanceada';
        if (mode === 'sub') return 'centralidade_amostrada';
        return 'centralidade_observada';
    };

    const getCentralityVal = (g, mode = centroidMode) => {
        const prop = getCentralityProp(mode);
        return g[prop] ?? g.centralidade_observada ?? g.centralidade_media ?? 0;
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
        if (densityMode === 'intragroup') return d.densidade_intragrupo_ppg;
        if (densityMode === 'intergroup') return d.densidade_intergrupo_ppg;
        return d.densidade_local ?? 0;
    };

    const getCentroidModeLabel = (mode = centroidMode) => {
        if (mode === 'bal') return '2. Balanceado (Média das Médias)';
        if (mode === 'sub') return '3. Amostrado (Monte Carlo / Bootstrap)';
        return '1. Observado (Estrutura Bruta Total)';
    };

    // Alternar técnica e atualizar a ordenação da tabela para a técnica escolhida
    const handleCentroidModeChange = (mode) => {
        setCentroidMode(mode);
        setSortField(getCentralityProp(mode));
        setSortAsc(false);
    };

    // Filtrar e ordenar a lista de PPGs
    const filteredGroups = useMemo(() => {
        return groups
            .filter(g => g.group_key.toLowerCase().includes(searchTerm.toLowerCase()))
            .sort((a, b) => {
                let valA = a[sortField] ?? getCentralityVal(a, centroidMode);
                let valB = b[sortField] ?? getCentralityVal(b, centroidMode);
                if (typeof valA === 'string') {
                    return sortAsc ? valA.localeCompare(valB) : valB.localeCompare(valA);
                }
                return sortAsc ? (valA ?? 0) - (valB ?? 0) : (valB ?? 0) - (valA ?? 0);
            });
    }, [groups, searchTerm, sortField, sortAsc, centroidMode]);

    const handleSort = (field) => {
        if (sortField === field) {
            setSortAsc(!sortAsc);
        } else {
            setSortField(field);
            setSortAsc(false);
        }
    };

    const [labelDisplayMode, setLabelDisplayMode] = useState('auto'); // 'none' | 'auto'
    const [highlightedPPG, setHighlightedPPG] = useState('');
    const [hiddenGroups, setHiddenGroups] = useState(new Set());

    useEffect(() => {
        setHiddenGroups(new Set());
    }, [ppgColorMode]);

    const isHiddenInMode = (g) => {
        if (ppgColorMode === 'regiao') {
            const reg = getGroupRegion(g);
            return hiddenGroups.has(`Região ${reg}`);
        }
        if (ppgColorMode === 'nota_capes') {
            const capes = getGroupCapes(g);
            const label = capes !== 'N/A' ? `Nota ${capes}` : 'Sem Nota';
            return hiddenGroups.has(label);
        }
        return hiddenGroups.has(g.group_key);
    };

    const handleLegendClick = (event) => {
        if (!event || event.curveNumber === undefined) return false;
        const traceName = scatter2DTraces[event.curveNumber]?.name || event.data?.[event.curveNumber]?.name;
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
            if (ppgColorMode === 'regiao') {
                const regionOrder = ['Sul', 'Sudeste', 'Nordeste', 'Norte', 'Centro-Oeste', 'N/A'];
                regionOrder.forEach(r => {
                    const regName = `Região ${r}`;
                    if (regName !== clickedName) next.add(regName);
                });
            } else if (ppgColorMode === 'nota_capes') {
                ['Nota 3', 'Nota 4', 'Nota 5', 'Nota 6', 'Nota 7', 'Sem Nota'].forEach(n => {
                    if (n !== clickedName) next.add(n);
                });
            } else {
                groups.forEach(g => {
                    if (g.group_key !== clickedName) {
                        next.add(g.group_key);
                    }
                });
            }
            return next;
        });
        return false;
    };

    // Dados para o Gráfico de Dispersão 2D com os 4 Quadrantes coloridos por PPG
    const { scatter2DTraces, scatter2DLayout, draggableLabelKeys = [] } = useMemo(() => {
        if (!groups || groups.length === 0) return { scatter2DTraces: [], scatter2DLayout: {}, draggableLabelKeys: [] };

        const cents = groups.map(g => getCentralityVal(g, centroidMode));
        const denss = groups.map(g => getDensityVal(g));

        const meanC = getThreshold(cents);
        const meanD = getThreshold(denss);

        const quadConfig = {
            nucleo_consolidado: 'Q1 — Núcleo Consolidado',
            nucleo_heterogeneo: 'Q2 — Núcleo Heterogêneo',
            especialidade_consolidada: 'Q3 — Especialidade Consolidada',
            periferia_dispersa: 'Q4 — Periferia Dispersa',
        };

        const extraAnnotations = [];
        const ppgCalloutAnnotations = [];
        const draggableLabelKeys = [];
        const extraAnnotationKeys = [];

        if (labelDisplayMode !== 'none') {
            const coords = groups.map(g => ({
                cVal: getCentralityVal(g, centroidMode),
                dVal: getDensityVal(g)
            }));

            groups.forEach((g, idx) => {
                const { cVal, dVal } = coords[idx];
                const color = getGroupColor(g, idx);
                const isHighlighted = highlightedPPG && g.group_key === highlightedPPG;

                if (isHighlighted || isHiddenInMode(g)) return;


                let nearbyCount = 0;
                coords.forEach((other, oIdx) => {
                    if (oIdx !== idx) {
                        const dist = Math.hypot((other.cVal - cVal) * 50, (other.dVal - dVal) * 50);
                        if (dist < 1.2) nearbyCount++;
                    }
                });

                const dx = (cVal - meanC) || ((idx + 1) * 0.01);
                const dy = (dVal - meanD) || ((idx + 1) * 0.01);
                const angle = Math.atan2(dy, dx);

                const radius = nearbyCount === 0 ? 12 : (12 + (idx % 3) * 7);
                const ax = Math.cos(angle) * radius;
                const ay = -Math.sin(angle) * radius;
                const savedOffset = groupLabelOffsets[g.group_key];

                ppgCalloutAnnotations.push({
                    x: cVal,
                    y: dVal,
                    text: `<b>${g.group_key}</b>`,
                    showarrow: true,
                    arrowhead: 0,
                    arrowwidth: 1,
                    arrowcolor: color,
                    ax: savedOffset?.ax ?? ax,
                    ay: savedOffset?.ay ?? ay,
                    font: { size: 6.5, color: '#0F172A', family: 'Inter, sans-serif' },
                    bgcolor: 'rgba(255, 255, 255, 0.95)',
                    bordercolor: color,
                    borderpad: 1,
                    borderwidth: 1,
                });
                draggableLabelKeys.push(g.group_key);
            });
        }

        let traces = [];

        if (ppgColorMode === 'regiao') {
            const regionGroupsMap = {};
            groups.forEach((g, idx) => {
                const reg = getGroupRegion(g);
                if (!regionGroupsMap[reg]) regionGroupsMap[reg] = [];
                regionGroupsMap[reg].push({ g, idx });
            });

            const regionOrder = ['Sul', 'Sudeste', 'Nordeste', 'Norte', 'Centro-Oeste', 'N/A'];
            const sortedRegions = Object.keys(regionGroupsMap).sort((a, b) => {
                const idxA = regionOrder.indexOf(a);
                const idxB = regionOrder.indexOf(b);
                return (idxA !== -1 ? idxA : 99) - (idxB !== -1 ? idxB : 99);
            });

            traces = sortedRegions.map(reg => {
                const groupItems = regionGroupsMap[reg];
                const cVals = groupItems.map(item => getCentralityVal(item.g, centroidMode));
                const dVals = groupItems.map(item => getDensityVal(item.g));
                const color = REGION_COLORS[reg] || '#6366F1';
                const densLabel = densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global';

                const hoverTexts = groupItems.map(item => {
                    const g = item.g;
                    const cVal = getCentralityVal(g, centroidMode);
                    const dVal = getDensityVal(g);
                    const quadrant = getGroupQuadrant(g);
                    const qLabel = quadConfig[quadrant] || (quadrant === 'indeterminado' ? 'Sem dados suficientes' : quadrant.replace(/_/g, ' '));
                    const capesVal = getGroupCapes(g);
                    return `<span style="font-size:11px;"><b>${g.group_key}</b><br>` +
                        `Região: <b>${reg}</b> | Nota CAPES: <b>${capesVal}</b><br>` +
                        `Centralidade (${getCentroidModeLabel(centroidMode)}): <b>${cVal.toFixed(4)}</b><br>` +
                        `Densidade (${densLabel}): <b>${dVal.toFixed(4)}</b><br>` +
                        `Quadrante Predominante: <b>${qLabel}</b><br>` +
                        `Total de Publicações: <b>${g.total_docs}</b><br>` +
                        `IPL Médio (IPLPPG): <b>${(g.ipl_medio ?? cVal).toFixed(4)}</b><br>` +
                        `Núcleo Global (Top 20%): <b>${g.participacao_nucleo_global ?? 0}%</b> | Periferia: <b>${g.participacao_periferia_global ?? 0}%</b><br>` +
                        `Integração Média: <b>${((g.integracao_media ?? 0) * 100).toFixed(1)}%</b> | Homofilia: <b>${((g.homofilia_media ?? 0) * 100).toFixed(1)}%</b></span>`;
                });

                const sizes = groupItems.map(item => {
                    const isHighlighted = highlightedPPG && item.g.group_key === highlightedPPG;
                    return isHighlighted ? 22 : Math.max(10, Math.min(18, 10 + Math.sqrt(item.g.total_docs || 1) * 0.25));
                });

                const traceName = `Região ${reg}`;
                return {
                    name: traceName,
                    x: cVals,
                    y: dVals,
                    mode: 'markers',
                    type: 'scatter',
                    visible: hiddenGroups.has(traceName) ? 'legendonly' : true,
                    text: groupItems.map(item => item.g.group_key),
                    marker: {
                        size: sizes,
                        color: color,
                        opacity: 0.9,
                        line: { width: 1.5, color: '#FFFFFF' }
                    },
                    hoverinfo: 'text',
                    hovertext: hoverTexts,
                };
            });
        } else if (ppgColorMode === 'nota_capes') {
            const capesGroupsMap = {};
            groups.forEach((g, idx) => {
                const capes = getGroupCapes(g);
                const label = capes !== 'N/A' ? `Nota ${capes}` : 'Sem Nota';
                if (!capesGroupsMap[label]) capesGroupsMap[label] = { capes, items: [] };
                capesGroupsMap[label].items.push({ g, idx });
            });

            const sortedCapesLabels = Object.keys(capesGroupsMap).sort((a, b) => a.localeCompare(b));

            traces = sortedCapesLabels.map(capesLabel => {
                const groupObj = capesGroupsMap[capesLabel];
                const groupItems = groupObj.items;
                const cVals = groupItems.map(item => getCentralityVal(item.g, centroidMode));
                const dVals = groupItems.map(item => getDensityVal(item.g));
                const color = CAPES_COLORS[groupObj.capes] || '#6366F1';
                const densLabel = densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global';

                const hoverTexts = groupItems.map(item => {
                    const g = item.g;
                    const cVal = getCentralityVal(g, centroidMode);
                    const dVal = getDensityVal(g);
                    const quadrant = getGroupQuadrant(g);
                    const qLabel = quadConfig[quadrant] || (quadrant === 'indeterminado' ? 'Sem dados suficientes' : quadrant.replace(/_/g, ' '));
                    const regVal = getGroupRegion(g);
                    return `<span style="font-size:11px;"><b>${g.group_key}</b><br>` +
                        `Nota CAPES: <b>${groupObj.capes}</b> | Região: <b>${regVal}</b><br>` +
                        `Centralidade (${getCentroidModeLabel(centroidMode)}): <b>${cVal.toFixed(4)}</b><br>` +
                        `Densidade (${densLabel}): <b>${dVal.toFixed(4)}</b><br>` +
                        `Quadrante Predominante: <b>${qLabel}</b><br>` +
                        `Total de Publicações: <b>${g.total_docs}</b><br>` +
                        `IPL Médio (IPLPPG): <b>${(g.ipl_medio ?? cVal).toFixed(4)}</b><br>` +
                        `Núcleo Global (Top 20%): <b>${g.participacao_nucleo_global ?? 0}%</b> | Periferia: <b>${g.participacao_periferia_global ?? 0}%</b><br>` +
                        `Integração Média: <b>${((g.integracao_media ?? 0) * 100).toFixed(1)}%</b> | Homofilia: <b>${((g.homofilia_media ?? 0) * 100).toFixed(1)}%</b></span>`;
                });

                const sizes = groupItems.map(item => {
                    const isHighlighted = highlightedPPG && item.g.group_key === highlightedPPG;
                    return isHighlighted ? 22 : Math.max(10, Math.min(18, 10 + Math.sqrt(item.g.total_docs || 1) * 0.25));
                });

                return {
                    name: capesLabel,
                    x: cVals,
                    y: dVals,
                    mode: 'markers',
                    type: 'scatter',
                    visible: hiddenGroups.has(capesLabel) ? 'legendonly' : true,
                    text: groupItems.map(item => item.g.group_key),
                    marker: {
                        size: sizes,
                        color: color,
                        opacity: 0.9,
                        line: { width: 1.5, color: '#FFFFFF' }
                    },
                    hoverinfo: 'text',
                    hovertext: hoverTexts,
                };
            });
        }
 else {
            traces = groups.map((g, idx) => {
                const cVal = getCentralityVal(g, centroidMode);
                const dVal = getDensityVal(g);
                const quadrant = getGroupQuadrant(g);
                const qLabel = quadConfig[quadrant] || (quadrant === 'indeterminado' ? 'Sem dados suficientes' : quadrant.replace(/_/g, ' '));
                const color = PPG_COLORS[idx % PPG_COLORS.length];
                const isHighlighted = highlightedPPG && g.group_key === highlightedPPG;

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
                        size: isHighlighted ? 22 : Math.max(10, Math.min(18, 10 + Math.sqrt(g.total_docs || 1) * 0.25)),
                        color: color,
                        opacity: isHighlighted ? 1 : 0.9,
                        line: { width: isHighlighted ? 3 : 1.5, color: isHighlighted ? '#4F46E5' : '#FFFFFF' }
                    },
                    hoverinfo: 'text',
                    hovertext: [
                        `<span style="font-size:11px;"><b>${g.group_key}</b><br>` +
                        `Centralidade (${getCentroidModeLabel(centroidMode)}): <b>${cVal.toFixed(4)}</b><br>` +
                        `Densidade (${densLabel}): <b>${dVal.toFixed(4)}</b><br>` +
                        `Quadrante Predominante: <b>${qLabel}</b><br>` +
                        `Total de Publicações: <b>${g.total_docs}</b><br>` +
                        `IPL Médio (IPLPPG): <b>${(g.ipl_medio ?? cVal).toFixed(4)}</b><br>` +
                        `Núcleo Global (Top 20%): <b>${g.participacao_nucleo_global ?? 0}%</b> | Periferia: <b>${g.participacao_periferia_global ?? 0}%</b><br>` +
                        `Integração Média: <b>${((g.integracao_media ?? 0) * 100).toFixed(1)}%</b> | Homofilia: <b>${((g.homofilia_media ?? 0) * 100).toFixed(1)}%</b></span>`
                    ]
                };
            });
        }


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
        const legendY = ppgColorMode === 'ppg' ? -0.22 : -0.18;
        const marginB = ppgColorMode === 'ppg' ? 110 : 80;

        const layout = {
            autosize: true,
            height: 520,
            showlegend: true,
            uirevision: `${centroidMode}-${densityMode}-${ppgColorMode}-${labelDisplayMode}-${Array.from(hiddenGroups).sort().join(',')}-${labelLayoutRevision}`,
            margin: { l: 60, r: 40, b: marginB, t: 30 },
            xaxis: {
                title: {
                    text: '<b>CENTRALIDADE MÉDIA DO PPG</b>',
                    font: { size: 12, color: '#1E293B', family: 'Inter, sans-serif' }
                },
                showgrid: true,
                zeroline: false
            },
            yaxis: {
                title: {
                    text: `<b>DENSIDADE MÉDIA DO PPG (${densTitle})</b>`,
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
            annotations: [...baseAnnotations, ...ppgCalloutAnnotations, ...extraAnnotations],
            legend: {
                showlegend: true,
                orientation: 'h',
                y: legendY,
                x: 0.5,
                xanchor: 'center',
                font: { size: 11 },
                itemsizing: 'constant'
            },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(255,255,255,1)',
        };


        return { scatter2DTraces: traces, scatter2DLayout: layout, draggableLabelKeys: [...draggableLabelKeys, ...extraAnnotationKeys] };
    }, [groups, centroidMode, densityMode, ppgColorMode, thresholdMethod, groupLabelOffsets, labelLayoutRevision, labelDisplayMode, highlightedPPG, hiddenGroups]);


    const handleGroupLabelRelayout = (event) => {
        const annotationUpdates = Object.entries(event).map(([path, value]) => {
            const match = path.match(/^annotations\[(\d+)\]\.(x|y|ax|ay)$/);
            return match ? { index: Number(match[1]), property: match[2], value } : null;
        }).filter(Boolean);

        if (annotationUpdates.length === 0) return;

        const validUpdates = annotationUpdates.filter(({ index, property }) => (
            draggableLabelKeys[index - 4] && (property === 'ax' || property === 'ay')
        ));
        const attemptedToMoveFixedLabel = validUpdates.length !== annotationUpdates.length;

        if (attemptedToMoveFixedLabel) {
            setLabelLayoutRevision((revision) => revision + 1);
        }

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

    // Publicações do PPG selecionado para o gráfico de Posição Local (IPLPPG vs. Densidade Local)
    const selectedPPGDocs = useMemo(() => {
        if (!selectedPPG || !documents || documents.length === 0) return [];
        return documents
            .filter(d => d.ppg_key === selectedPPG || d.sigla_ppg === selectedPPG || d.ppg === selectedPPG)
            .filter(d => densityMode === 'global' || getDocDensityVal(d) != null);
    }, [documents, selectedPPG, densityMode]);

    const ppgDocsScatterData = useMemo(() => {
        if (!selectedPPGDocs || selectedPPGDocs.length === 0) return { traces: [], layout: {} };

        const ipls = selectedPPGDocs.map(d => d.ipl_ppg ?? d.centralidade_global ?? 0);
        const denss = selectedPPGDocs.map(d => getDocDensityVal(d));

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
            text: selectedPPGDocs.map(d => d.titulo),
            marker: {
                size: 11,
                color: selectedPPGDocs.map(d => quadColors[d.tipologia_quadrante] || '#6366F1'),
                opacity: 0.85,
                line: { width: 1.5, color: '#FFFFFF' }
            },
            hoverinfo: 'text',
            hovertext: selectedPPGDocs.map(d =>
                `<span style="font-size:11px;"><b>${d.titulo}</b><br>` +
                `Autor: <b>${d.autor || 'N/A'}</b> (${d.ano})<br>` +
                `IPLPPG (Posição Local no PPG): <b>${(d.ipl_ppg ?? d.centralidade_global ?? 0).toFixed(4)}</b><br>` +
                `Densidade (${densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global'}): <b>${(getDocDensityVal(d) ?? 0).toFixed(4)}</b><br>` +
                `Quadrante: <b>${d.tipologia_quadrante ? d.tipologia_quadrante.replace(/_/g, ' ') : 'N/A'}</b></span>`
            )
        };

        const densLabel = densityMode === 'intragroup' ? 'INTRAGRUPO' : densityMode === 'intergroup' ? 'INTERGRUPO' : 'GLOBAL';

        const layout = {
            autosize: true,
            height: 460,
            margin: { l: 60, r: 30, b: 60, t: 30 },
            xaxis: {
                title: {
                    text: `<b>POSIÇÃO LOCAL NO PPG (IPLPPG — Média: ${meanIPL.toFixed(4)})</b>`,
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
    }, [selectedPPGDocs, densityMode]);

    // Dados para o Gráfico Dinâmico de Perfil Topológico por PPG
    const barChartData = useMemo(() => {
        if (!groups || groups.length === 0) return [];

        const sortedPPGs = [...groups].sort((a, b) => getCentralityVal(b) - getCentralityVal(a));
        const valueLabelStyle = { size: 28, color: '#0F172A', family: 'Inter, sans-serif' };
        const densLabel = densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global';

        return [
            {
                x: sortedPPGs.map(g => g.group_key),
                y: sortedPPGs.map(g => getCentralityVal(g)),
                text: sortedPPGs.map(g => getCentralityVal(g).toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: `Centralidade (${getCentroidModeLabel()})`,
                type: 'bar',
                marker: { color: centroidMode === 'bal' ? '#0EA5E9' : centroidMode === 'sub' ? '#F59E0B' : '#4F46E5' },
            },
            {
                x: sortedPPGs.map(g => g.group_key),
                y: sortedPPGs.map(g => g.ipl_medio),
                text: sortedPPGs.map(g => g.ipl_medio.toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: 'Posição Local (IPLPPG)',
                type: 'bar',
                marker: { color: '#8B5CF6' },
            },
            {
                x: sortedPPGs.map(g => g.group_key),
                y: sortedPPGs.map(g => getDensityVal(g)),
                text: sortedPPGs.map(g => getDensityVal(g).toFixed(4)),
                textposition: 'outside',
                textangle: -90,
                textfont: valueLabelStyle,
                cliponaxis: false,
                name: `Densidade ${densLabel}`,
                type: 'bar',
                marker: { color: densityMode === 'intragroup' ? '#10B981' : densityMode === 'intergroup' ? '#0284C7' : '#059669' },
            },
        ];
    }, [groups, centroidMode, densityMode]);

    const profilePPGKeys = [...groups]
        .sort((a, b) => getCentralityVal(a) - getCentralityVal(b))
        .map(g => g.group_key);
    const maxProfileValue = Math.max(
        1,
        ...groups.flatMap((g) => [getCentralityVal(g), g.ipl_medio ?? 0, getDensityVal(g)])
    );
    const barChartHeight = Math.max(540, groups.length * 30 + 100);

    const barChartLayout = {
        autosize: true,
        height: barChartHeight,
        barmode: 'group',
        margin: { l: 60, r: 30, b: 200, t: 20 },
        xaxis: {
            categoryorder: 'array',
            categoryarray: profilePPGKeys,
            tickangle: -45,
            tickfont: { size: 10, color: '#1E293B' },
            automargin: true,
        },
        yaxis: {
            title: 'Índice (0 a 1)',
            range: [0, maxProfileValue * 1.10],
            tickformat: '.2f',
        },
        legend: {
            orientation: 'h',
            y: -0.24,
            yanchor: 'top',
            x: 0.5,
            xanchor: 'center',
            font: { size: 12 },
        },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(255,255,255,1)',
    };

    return (
        <div className="space-y-6">
            {/* Seletores de Técnica de Centroide e Modo de Densidade */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {/* Seletor da Técnica do Centroide */}
                <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col justify-between gap-3">
                    <div className="flex items-center gap-2">
                        <Sliders size={18} className="text-indigo-600" />
                        <div>
                            <h4 className="font-bold text-gray-900 text-xs">Técnica do Centroide (PPGs)</h4>
                            <p className="text-[11px] text-gray-500">Referência de centralidade no espaço vetorial.</p>
                        </div>
                    </div>

                    <div className="flex items-center gap-1 bg-gray-100 p-1 rounded-xl w-full">
                        <button
                            onClick={() => handleCentroidModeChange('obs')}
                            className={`flex-1 px-2.5 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'obs' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Observado: Média simples de todas as publicações do corpus (reflete o volume real de trabalhos, mas pode ser influenciado por grupos com maior volume)."
                        >
                            1. Observado
                        </button>
                        <button
                            onClick={() => handleCentroidModeChange('bal')}
                            className={`flex-1 px-2.5 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'bal' ? 'bg-sky-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Balanceado: Média não ponderada dos centroides dos subgrupos (atribui peso igual a cada PPG, eliminando a distorção por volume desigual)."
                        >
                            2. Balanceado
                        </button>
                        <button
                            onClick={() => handleCentroidModeChange('sub')}
                            className={`flex-1 px-2.5 py-1.5 text-[11px] font-bold rounded-lg transition-all ${centroidMode === 'sub' ? 'bg-amber-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Centroide Amostrado (Monte Carlo): Subamostragem iterativa de 10 publicações por grupo em 20 iterações (reduz assimetrias de tamanho do programa)."
                        >
                            3. Monte Carlo
                        </button>
                    </div>
                </div>

                {/* Seletor do Modo de Densidade (Global vs. Intragrupo vs. Intergrupo) */}
                <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col justify-between gap-3">
                    <div className="flex items-center gap-2">
                        <BarChart2 size={18} className="text-emerald-600" />
                        <div>
                            <h4 className="font-bold text-gray-900 text-xs">Modo de Densidade Semântica (PPGs)</h4>
                            <p className="text-[11px] text-gray-500">Define o escopo dos k vizinhos para o adensamento.</p>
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
                            title="Densidade Intragrupo: Média das similaridades considerando apenas os vizinhos k-NN pertencentes ao mesmo PPG."
                        >
                            2. Intragrupo (Mesmo PPG)
                        </button>
                        <button
                            onClick={() => setDensityMode('intergroup')}
                            className={`flex-1 px-2 py-1.5 text-[10px] font-bold rounded-lg transition-all ${densityMode === 'intergroup' ? 'bg-sky-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                            title="Densidade Intergrupo: Média das similaridades considerando apenas os vizinhos k-NN pertencentes a outros PPGs (conectividade externa)."
                        >
                            3. Intergrupo (Outros PPGs)
                        </button>
                    </div>
                </div>
            </div>

            {/* Mapa Teórico dos 4 Quadrantes por PPG */}
            <Card title={
                <div className="flex flex-wrap md:flex-row items-start md:items-center justify-between gap-3 w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <Compass size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Mapa Teórico dos 4 Quadrantes por PPG ({densityMode === 'intragroup' ? 'Densidade Intragrupo' : densityMode === 'intergroup' ? 'Densidade Intergrupo' : 'Densidade Global'})</span>
                        <HelpTooltip text="Posiciona cada Programa de Pós-Graduação (PPG) no plano 2D de Centralidade no Campo vs. Densidade Semântica." title="Mapa Teórico dos PPGs" />
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                        {/* Seletor de Coloração dos PPGs */}
                        <div className="flex items-center gap-1 bg-gray-100 p-0.5 rounded-lg text-[10px] font-bold">
                            <span className="text-gray-500 font-semibold px-1 text-[9px]">Colorir por:</span>
                            <button
                                onClick={() => setPpgColorMode('ppg')}
                                className={`px-2 py-1 rounded-md transition-all ${ppgColorMode === 'ppg' ? 'bg-white text-indigo-600 shadow-xs' : 'text-gray-500 hover:text-gray-900'}`}
                                title="Colorir com paleta individual por PPG"
                            >
                                PPG
                            </button>
                            <button
                                onClick={() => setPpgColorMode('regiao')}
                                className={`px-2 py-1 rounded-md transition-all ${ppgColorMode === 'regiao' ? 'bg-white text-indigo-600 shadow-xs' : 'text-gray-500 hover:text-gray-900'}`}
                                title="Colorir de acordo com a Região Geográfica do PPG"
                            >
                                Região
                            </button>
                            <button
                                onClick={() => setPpgColorMode('nota_capes')}
                                className={`px-2 py-1 rounded-md transition-all ${ppgColorMode === 'nota_capes' ? 'bg-white text-indigo-600 shadow-xs' : 'text-gray-500 hover:text-gray-900'}`}
                                title="Colorir de acordo com a Nota CAPES do PPG"
                            >
                                Nota
                            </button>
                        </div>

                        <select
                            value={highlightedPPG}
                            onChange={(e) => setHighlightedPPG(e.target.value)}
                            className="text-[11px] font-semibold bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1 text-gray-700 focus:outline-none focus:ring-1 focus:ring-indigo-500 cursor-pointer"
                        >
                            <option value="">Destacar um PPG no gráfico...</option>
                            {groups.map(g => (
                                <option key={g.group_key} value={g.group_key}>{g.group_key}</option>
                            ))}
                        </select>

                        <div className="flex items-center gap-1 bg-gray-100 p-0.5 rounded-lg text-[10px] font-bold">
                            <button
                                onClick={() => setLabelDisplayMode('none')}
                                className={`px-2 py-1 rounded-md transition-all ${labelDisplayMode === 'none' ? 'bg-white text-indigo-600 shadow-xs' : 'text-gray-500 hover:text-gray-900'}`}
                            >
                                Marcadores
                            </button>
                            <button
                                onClick={() => setLabelDisplayMode('auto')}
                                className={`px-2 py-1 rounded-md transition-all ${labelDisplayMode === 'auto' ? 'bg-white text-indigo-600 shadow-xs' : 'text-gray-500 hover:text-gray-900'}`}
                            >
                                Rótulos
                            </button>
                        </div>
                    </div>

                </div>
            }>
                <p className="mb-3 text-xs text-gray-500">Arraste os rótulos dos PPGs diretamente no gráfico para reposicioná-los.</p>
                <div className="w-full h-[520px]">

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



            {/* Distribuição das Publicações em Relação ao Centroide do PPG Selecionado */}
            <Card title={
                <div className="flex flex-wrap sm:flex-row items-start sm:items-center justify-between gap-4 w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <Target size={18} className="text-purple-600" />
                        <span className="font-bold text-gray-900">Distribuição das Publicações em Relação ao Centroide do PPG Selecionado</span>
                        <HelpTooltip text="Exibe a dispersão das teses e dissertações do PPG selecionado comparando o alinhamento com seu centroide interno (IPLPPG) e a densidade local." title="Dispersão do PPG Selecionado" />
                    </div>

                    <div className="flex items-center gap-2 w-full sm:w-auto">
                        <span className="text-xs text-gray-500 font-semibold whitespace-nowrap">Selecionar PPG:</span>
                        <select
                            value={selectedPPG}
                            onChange={(e) => setSelectedPPG(e.target.value)}
                            className="w-full sm:w-64 text-xs font-bold bg-purple-50 border border-purple-200 rounded-xl px-3 py-1.5 text-purple-900 focus:outline-none focus:ring-2 focus:ring-purple-500 cursor-pointer"
                        >
                            {groups.map(g => (
                                <option key={g.group_key} value={g.group_key}>
                                    {g.group_key} ({g.total_docs} teses/dissertações)
                                </option>
                            ))}
                        </select>
                    </div>
                </div>
            }>
                <div className="space-y-3">
                    <div className="flex items-center justify-between bg-purple-50/50 p-3 rounded-xl border border-purple-100 text-xs text-purple-900 font-medium">
                        <div>
                            Analisando <b>{selectedPPGDocs.length} publicações</b> do programa <b>{selectedPPG}</b>.
                        </div>
                        <div className="flex items-center gap-4 text-[11px] font-bold">
                            <span className="text-purple-700">IPLPPG Médio: {((selectedPPGDocs.reduce((a, b) => a + (b.ipl_ppg ?? 0), 0) / (selectedPPGDocs.length || 1))).toFixed(4)}</span>
                            <span className="text-emerald-700">Densidade Média ({densityMode === 'intragroup' ? 'Intragrupo' : densityMode === 'intergroup' ? 'Intergrupo' : 'Global'}): {((selectedPPGDocs.reduce((a, b) => a + getDocDensityVal(b), 0) / (selectedPPGDocs.length || 1))).toFixed(4)}</span>
                        </div>
                    </div>

                    <div className="w-full h-[460px]">
                        {ppgDocsScatterData.traces.length > 0 && selectedPPGDocs.length > 0 ? (
                            <Plot
                                data={ppgDocsScatterData.traces}
                                layout={ppgDocsScatterData.layout}
                                config={{ responsive: true, displayModeBar: true }}
                                style={{ width: '100%', height: '100%' }}
                                useResizeHandler={true}
                            />
                        ) : (
                            <div className="flex items-center justify-center h-full text-gray-400">
                                Nenhuma publicação encontrada para o PPG selecionado.
                            </div>
                        )}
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

            {/* Análise de Proximidade ao Centroide do PPG Selecionado (3D & Histograma 2D) */}
            {selectedPPG && (
                <TopologyProximity3DContainer
                    documents={documents}
                    centroidType="ppg"
                    selectedGroupKey={selectedPPG}
                />
            )}

            {/* Gráfico Comparativo de Todos os PPGs */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <BarChart2 size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Perfil Topológico por PPG ({groups.length}) — <span className="text-indigo-600">{getCentroidModeLabel()}</span></span>
                        <HelpTooltip text="Gráfico comparativo em barras dos índices de Centralidade, Posição Local (IPLPPG) e Densidade de cada PPG, com valores no topo das barras." title="Perfil Comparativo dos PPGs" />
                    </div>
                </div>
            }>
                <div className="w-full" style={{ height: `${barChartHeight}px` }}>
                    {barChartData.length > 0 ? (
                        <Plot
                            data={barChartData}
                            layout={barChartLayout}
                            config={{ responsive: true, displayModeBar: false }}
                            style={{ width: '100%', height: '100%' }}
                            useResizeHandler={true}
                        />
                    ) : null}
                </div>
            </Card>

            {/* Tabela de PPGs */}
            <Card title={
                <div className="flex flex-wrap sm:flex-row items-center justify-between w-full gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                        <Building2 size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Programas de Pós-Graduação ({filteredGroups.length})</span>
                        <HelpTooltip text="Tabela completa de dados agrupados por PPG, incluindo centroides observado/balanceado/amostrado, densidades intragrupo/intergrupo e participação no Núcleo e Periferia Globais." title="Tabela de Dados por PPG" />
                    </div>

                    <div className="relative w-full sm:w-64">
                        <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                        <input
                            type="text"
                            placeholder="Buscar PPG ou Universidade..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            className="w-full pl-9 pr-3 py-1.5 text-xs bg-gray-50 border border-gray-200 rounded-lg focus:outline-none focus:border-indigo-500"
                        />
                    </div>
                </div>
            }>
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                        <thead>
                            <tr className="border-b border-gray-100 bg-gray-50/50 text-gray-400 font-bold uppercase tracking-wider">
                                <th className="p-3 cursor-pointer hover:text-indigo-600" onClick={() => handleSort('group_key')}>
                                    <div className="flex items-center gap-1">PPG / Instituição <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-indigo-600 text-center" onClick={() => handleSort('total_docs')}>
                                    <div className="flex items-center justify-center gap-1">Docs <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-indigo-600 text-right" onClick={() => handleSort('ipl_medio')}>
                                    <div className="flex items-center justify-end gap-1">IPLPPG <ArrowUpDown size={12} /></div>
                                </th>
                                <th className={`p-3 cursor-pointer hover:text-indigo-600 text-right ${centroidMode === 'obs' ? 'bg-indigo-100/70 border-b-2 border-indigo-600' : 'bg-indigo-50/30'}`} onClick={() => handleSort('centralidade_observada')}>
                                    <div className="flex items-center justify-end gap-1 font-bold text-indigo-700">Centroide Observado <ArrowUpDown size={12} /></div>
                                </th>
                                <th className={`p-3 cursor-pointer hover:text-indigo-600 text-right ${centroidMode === 'bal' ? 'bg-sky-100/70 border-b-2 border-sky-600' : 'bg-sky-50/30'}`} onClick={() => handleSort('centralidade_balanceada')}>
                                    <div className="flex items-center justify-end gap-1 font-bold text-sky-700">Centroide Balanceado <ArrowUpDown size={12} /></div>
                                </th>
                                <th className={`p-3 cursor-pointer hover:text-indigo-600 text-right ${centroidMode === 'sub' ? 'bg-amber-100/70 border-b-2 border-amber-600' : 'bg-amber-50/30'}`} onClick={() => handleSort('centralidade_amostrada')}>
                                    <div className="flex items-center justify-end gap-1 font-bold text-amber-700">Centroide Amostrado <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-indigo-600 text-right" onClick={() => handleSort('densidade_media')}>
                                    <div className="flex items-center justify-end gap-1">Densidade Global <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-emerald-600 text-right bg-emerald-50/40" onClick={() => handleSort('densidade_intragrupo_media')}>
                                    <div className="flex items-center justify-end gap-1 text-emerald-800 font-bold">Densidade Intragrupo <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-sky-600 text-right bg-sky-50/40" onClick={() => handleSort('densidade_intergrupo_media')}>
                                    <div className="flex items-center justify-end gap-1 text-sky-800 font-bold">Densidade Intergrupo <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-indigo-600 text-center" onClick={() => handleSort('participacao_nucleo_global')}>
                                    <div className="flex items-center justify-center gap-1 text-indigo-700 font-bold">Núcleo (Top 20%) <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 cursor-pointer hover:text-amber-600 text-center" onClick={() => handleSort('participacao_periferia_global')}>
                                    <div className="flex items-center justify-center gap-1 text-amber-700 font-bold">Periferia (Bottom 20%) <ArrowUpDown size={12} /></div>
                                </th>
                                <th className="p-3 text-center">Quadrante do Grupo</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 font-medium text-gray-700">
                            {filteredGroups.map((group, idx) => {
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

export default TopologyPPGPanel;

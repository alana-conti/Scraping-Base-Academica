import React, { useMemo, useState } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import Card from '../Card';
import MetricCard from '../MetricCard';
import { Compass, Target, Network, Layers, PieChart, Info, HelpCircle, Search, Globe, ChevronLeft, ChevronRight, Filter, RotateCcw, BarChart2 } from 'lucide-react';
import HelpTooltip from './HelpTooltip';
import TopologyProximity3DContainer from './TopologyProximity3DContainer';

const Plot = createPlotlyComponent(Plotly);

const TopologyFieldPanel = ({ summary, documents = [] }) => {
    const [chartView, setChartView] = useState('2d'); // '2d' | '3d' | 'category_volume'
    const [categoryDimension, setCategoryDimension] = useState('regiao'); // 'regiao' | 'nota_capes' | 'ppg'
    const [barStackMode, setBarStackMode] = useState('relative'); // 'relative' (%) | 'absolute' (qtd)
    const [selectedRegion, setSelectedRegion] = useState('all');
    const [selectedCapes, setSelectedCapes] = useState('all');
    const [selectedPpg, setSelectedPpg] = useState('all');
    const [searchTerm, setSearchTerm] = useState('');
    const [currentPage, setCurrentPage] = useState(1);
    const pageSize = 10;

    const counts = summary?.typology_distribution || {
        nucleo_consolidado: 0,
        nucleo_heterogeneo: 0,
        especialidade_consolidada: 0,
        periferia_dispersa: 0,
    };

    const total = summary?.total_documents || documents.length || 1;

    // Listas únicas para os filtros categóricos
    const regionsList = useMemo(() => {
        const set = new Set();
        documents.forEach(d => { if (d.regiao && d.regiao !== 'N/A') set.add(d.regiao); });
        return Array.from(set).sort();
    }, [documents]);

    const capesList = useMemo(() => {
        const set = new Set();
        documents.forEach(d => { if (d.nota_capes && d.nota_capes !== 'N/A') set.add(String(d.nota_capes)); });
        return Array.from(set).sort((a, b) => a.localeCompare(b));
    }, [documents]);

    const ppgList = useMemo(() => {
        const set = new Set();
        documents.forEach(d => {
            const label = d.ppg_key || (d.sigla_ppg && d.sigla_ppg !== 'N/A' ? `${d.sigla_ppg} (${d.sigla_uni})` : d.ppg);
            if (label && label !== 'N/A') set.add(label);
        });
        return Array.from(set).sort();
    }, [documents]);

    // Publicações filtradas para os gráficos 2D e 3D
    const filteredChartDocs = useMemo(() => {
        return documents.filter(doc => {
            if (selectedRegion !== 'all' && doc.regiao !== selectedRegion) return false;
            if (selectedCapes !== 'all' && String(doc.nota_capes) !== selectedCapes && `Nota ${doc.nota_capes}` !== selectedCapes) return false;
            if (selectedPpg !== 'all') {
                const docPpgLabel = doc.ppg_key || (doc.sigla_ppg && doc.sigla_ppg !== 'N/A' ? `${doc.sigla_ppg} (${doc.sigla_uni})` : doc.ppg);
                if (docPpgLabel !== selectedPpg && doc.ppg !== selectedPpg && doc.sigla_ppg !== selectedPpg) return false;
            }
            return true;
        });
    }, [documents, selectedRegion, selectedCapes, selectedPpg]);

    const hasActiveFilters = selectedRegion !== 'all' || selectedCapes !== 'all' || selectedPpg !== 'all';

    const clearFilters = () => {
        setSelectedRegion('all');
        setSelectedCapes('all');
        setSelectedPpg('all');
    };

    // Cálculo ou fallback da distribuição por 3 Zonas da Posição Global
    const posCounts = useMemo(() => {
        if (summary?.posicao_global_distribution) {
            return summary.posicao_global_distribution;
        }
        let n = 0, i = 0, p = 0;
        documents.forEach(d => {
            const z = d.posicao_global_zona || (d.centralidade_percentil >= 80 ? 'nucleo' : d.centralidade_percentil >= 20 ? 'intermediario' : 'periferia');
            if (z === 'nucleo') n++;
            else if (z === 'intermediario') i++;
            else p++;
        });
        return { nucleo: n, intermediario: i, periferia: p };
    }, [summary, documents]);

    // Cores e rótulos para a Tipologia (4 Quadrantes)
    const typologyColors = {
        nucleo_consolidado: '#4F46E5',    // Indigo 600
        nucleo_heterogeneo: '#0284C7',    // Sky 600
        especialidade_consolidada: '#059669', // Emerald 600
        periferia_dispersa: '#D97706',    // Amber 600
    };

    const typologyColorsDark = {
        nucleo_consolidado: '#1E1B4B',    // Dark Indigo
        nucleo_heterogeneo: '#0C4A6E',    // Dark Sky
        especialidade_consolidada: '#064E3B', // Dark Emerald
        periferia_dispersa: '#451A03',    // Dark Amber
    };

    const typologyLabels = {
        nucleo_consolidado: 'Núcleo Consolidado (Q1)',
        nucleo_heterogeneo: 'Núcleo Heterogêneo (Q2)',
        especialidade_consolidada: 'Especialidade Consolidada (Q3)',
        periferia_dispersa: 'Periferia Dispersa (Q4)',
    };

    // Dados para o Scatter Plot Plotly 2D (Centralidade vs Densidade)
    const scatter2DData = useMemo(() => {
        if (!filteredChartDocs || filteredChartDocs.length === 0) return [];

        const groups = {
            nucleo_consolidado: [],
            nucleo_heterogeneo: [],
            especialidade_consolidada: [],
            periferia_dispersa: [],
        };

        filteredChartDocs.forEach(doc => {
            const quad = doc.tipologia_quadrante || 'periferia_dispersa';
            if (groups[quad]) {
                groups[quad].push(doc);
            }
        });

        return Object.entries(groups).map(([quadKey, points]) => ({
            name: typologyLabels[quadKey],
            x: points.map(p => p.centralidade_global),
            y: points.map(p => p.densidade_local),
            mode: 'markers',
            type: 'scatter',
            marker: {
                size: 6,
                color: typologyColors[quadKey],
                opacity: 0.75,
            },
            text: points.map(p => (
                `<span style="font-size: 11px; font-family: Inter, sans-serif;"><b>${p.titulo}</b><br>` +
                `Autor: <b>${p.autor || 'N/A'}</b> (${p.ano || 'N/A'})<br>` +
                `PPG: <b>${p.sigla_ppg || p.ppg || 'N/A'}</b> (${p.sigla_uni || p.universidade || 'N/A'})<br>` +
                `Nota CAPES: <b>${p.nota_capes || 'N/A'}</b> | Região: <b>${p.regiao || 'N/A'}</b><br>` +
                `IPG (Centralidade): <b>${p.centralidade_global}</b> (Percentil: <b>P${p.centralidade_percentil}%</b>)<br>` +
                `Densidade Local: <b>${p.densidade_local}</b><br>` +
                `Integração: <b>${(p.integracao * 100).toFixed(1)}%</b></span>`
            )),
            hoverinfo: 'text',
            hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: typologyColors[quadKey] }
        }));
    }, [filteredChartDocs]);

    // Dados para o Scatter Plot Plotly 3D (Espaço Vetorial PCA)
    const scatter3DData = useMemo(() => {
        if (!filteredChartDocs || filteredChartDocs.length === 0) return [];

        const groups = {
            nucleo_consolidado: [],
            nucleo_heterogeneo: [],
            especialidade_consolidada: [],
            periferia_dispersa: [],
        };

        filteredChartDocs.forEach(doc => {
            const quad = doc.tipologia_quadrante || 'periferia_dispersa';
            if (groups[quad]) {
                groups[quad].push(doc);
            }
        });

        return Object.entries(groups).map(([quadKey, points]) => ({
            name: typologyLabels[quadKey],
            x: points.map(p => p.coords_3d ? p.coords_3d[0] : 0),
            y: points.map(p => p.coords_3d ? p.coords_3d[1] : 0),
            z: points.map(p => p.coords_3d ? p.coords_3d[2] : 0),
            mode: 'markers',
            type: 'scatter3d',
            marker: {
                size: 4,
                color: typologyColors[quadKey],
                opacity: 0.8,
            },
            text: points.map(p => (
                `<span style="font-size: 11px; font-family: Inter, sans-serif;"><b>${p.titulo}</b><br>` +
                `Autor: <b>${p.autor || 'N/A'}</b> (${p.ano || 'N/A'})<br>` +
                `PPG: <b>${p.sigla_ppg || p.ppg || 'N/A'}</b> (${p.sigla_uni || p.universidade || 'N/A'})<br>` +
                `Nota CAPES: <b>${p.nota_capes || 'N/A'}</b> | Região: <b>${p.regiao || 'N/A'}</b><br>` +
                `IPG (Centralidade): <b>${p.centralidade_global}</b><br>` +
                `Densidade Local: <b>${p.densidade_local}</b></span>`
            )),
            hoverinfo: 'text',
            hoverlabel: { font: { size: 11, family: 'Inter, sans-serif' }, bgcolor: '#FFFFFF', bordercolor: typologyColors[quadKey] }
        }));
    }, [filteredChartDocs]);

    // Gráfico de Barras Empilhadas de Distribuição dos 4 Quadrantes por Categoria
    const categoryVolumeChartData = useMemo(() => {
        if (!documents || documents.length === 0) return { traces: [], layout: {} };

        const groupMap = {};
        documents.forEach(doc => {
            let catKey = 'Outros';
            if (categoryDimension === 'regiao') catKey = doc.regiao || 'N/A';
            else if (categoryDimension === 'nota_capes') catKey = doc.nota_capes ? `Nota ${doc.nota_capes}` : 'Sem Nota';
            else catKey = doc.sigla_ppg && doc.sigla_ppg !== 'N/A' ? `${doc.sigla_ppg} (${doc.sigla_uni})` : (doc.ppg || 'N/A');

            if (!groupMap[catKey]) {
                groupMap[catKey] = {
                    nucleo_consolidado: 0,
                    nucleo_heterogeneo: 0,
                    especialidade_consolidada: 0,
                    periferia_dispersa: 0,
                    total: 0
                };
            }
            const quad = doc.tipologia_quadrante || 'periferia_dispersa';
            if (groupMap[catKey][quad] !== undefined) {
                groupMap[catKey][quad]++;
            }
            groupMap[catKey].total++;
        });

        // Ordenar categorias por total descrescente (ou por Nota 7 -> Nota 3 se for nota_capes)
        const sortedCategories = Object.keys(groupMap).sort((a, b) => {
            if (categoryDimension === 'nota_capes') {
                const numA = parseInt(String(a).replace(/\D/g, ''), 10) || 0;
                const numB = parseInt(String(b).replace(/\D/g, ''), 10) || 0;
                return numB - numA;
            }
            return groupMap[b].total - groupMap[a].total;
        });
        const displayCategories = categoryDimension === 'ppg' ? sortedCategories.slice(0, 15) : sortedCategories;

        const quadKeys = ['nucleo_consolidado', 'nucleo_heterogeneo', 'especialidade_consolidada', 'periferia_dispersa'];
        const isRelative = barStackMode === 'relative';

        const traces = quadKeys.map(quadKey => {
            const yValues = displayCategories.map(catKey => {
                const count = groupMap[catKey][quadKey] || 0;
                const tot = groupMap[catKey].total || 1;
                return isRelative ? parseFloat(((count / tot) * 100).toFixed(2)) : count;
            });

            const textValues = displayCategories.map(catKey => {
                const count = groupMap[catKey][quadKey] || 0;
                const tot = groupMap[catKey].total || 1;
                if (count === 0) return '';
                if (isRelative) {
                    const perc = ((count / tot) * 100).toFixed(1);
                    return parseFloat(perc) > 2 ? `${perc}%` : '';
                }
                return count > 1 ? `${count}` : '';
            });

            const hoverTexts = displayCategories.map(catKey => {
                const count = groupMap[catKey][quadKey] || 0;
                const tot = groupMap[catKey].total || 1;
                const perc = ((count / tot) * 100).toFixed(1);
                return `<b>${catKey}</b><br>${typologyLabels[quadKey]}: <b>${count}</b> (${perc}%)<br>Total no Grupo: ${tot}`;
            });

            return {
                x: displayCategories,
                y: yValues,
                text: textValues,
                textposition: 'inside',
                textfont: { size: 9, color: typologyColorsDark[quadKey], weight: 'bold' },
                name: typologyLabels[quadKey],
                type: 'bar',
                marker: { color: typologyColors[quadKey] },
                hoverinfo: 'text',
                hovertext: hoverTexts,
            };
        });

        // Rótulos do Total Absoluto da Categoria no topo de cada barra empilhada
        const maxVol = Math.max(...displayCategories.map(catKey => groupMap[catKey].total));
        const totalTopY = displayCategories.map(catKey => {
            if (isRelative) return 103;
            return groupMap[catKey].total + (maxVol * 0.03);
        });

        const totalTexts = displayCategories.map(catKey => {
            const tot = groupMap[catKey].total;
            return `<b>${tot.toLocaleString()}</b>`;
        });

        traces.push({
            x: displayCategories,
            y: totalTopY,
            text: totalTexts,
            mode: 'text',
            type: 'scatter',
            name: 'Total da Categoria',
            textposition: 'top center',
            textfont: { size: categoryDimension === 'ppg' ? 9 : 11, color: '#0F172A', weight: 'bold' },
            showlegend: false,
            hoverinfo: 'none',
        });

        const layout = {
            autosize: true,
            height: categoryDimension === 'ppg' ? 640 : 540,
            margin: { l: 50, r: 30, b: categoryDimension === 'ppg' ? 200 : 90, t: 40 },
            barmode: 'stack',
            xaxis: {
                title: {
                    text: `<b>${categoryDimension === 'regiao' ? 'REGIÃO GEOGRÁFICA' : categoryDimension === 'nota_capes' ? 'ESTRATO DE NOTA CAPES' : 'PROGRAMAS DE PÓS-GRADUAÇÃO (TOP 15 PPGs)'}</b>`,
                    font: { size: 11, color: '#1E293B' },
                    standoff: categoryDimension === 'ppg' ? 25 : 10
                },
                tickangle: categoryDimension === 'ppg' ? -90 : 0,
                tickfont: { size: categoryDimension === 'ppg' ? 8.5 : 10, color: '#334155', weight: 'bold' },
                automargin: true,
            },
            yaxis: {
                title: {
                    text: isRelative ? '<b>PROPORÇÃO NA CATEGORIA (%)</b>' : '<b>VOLUME DE PUBLICAÇÕES</b>',
                    font: { size: 11, color: '#1E293B' }
                },
                range: isRelative ? [0, 114] : undefined,
                showgrid: true,
            },
            legend: {
                orientation: 'h',
                y: categoryDimension === 'ppg' ? -0.55 : -0.28,
                x: 0.5,
                xanchor: 'center',
                font: { size: 10 }
            },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(255,255,255,1)',
        };

        return { traces, layout };
    }, [documents, categoryDimension, barStackMode]);


    // Gráfico de Rosca das 3 Zonas da Posição Global
    const globalPositionDonutData = useMemo(() => ([
        {
            values: [posCounts.nucleo, posCounts.intermediario, posCounts.periferia],
            labels: ['Núcleo Global (Top 20%)', 'Zona Intermediária (60% Centrais)', 'Periferia Global (Bottom 20%)'],
            type: 'pie',
            hole: 0.55,
            marker: {
                colors: ['#4F46E5', '#3B82F6', '#F59E0B'],
            },
            textinfo: 'percent',
            textposition: 'inside',
            hoverinfo: 'label+value+percent',
        }
    ]), [posCounts]);

    const globalPositionDonutLayout = {
        autosize: true,
        height: 220,
        margin: { l: 15, r: 15, b: 15, t: 15 },
        showlegend: false,
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
    };

    const threshCent = summary?.thresholds?.threshold_centrality ?? 0.5;
    const threshDens = summary?.thresholds?.threshold_density ?? 0.5;
    const methodUsed = summary?.thresholds?.method_used === 'mean' ? 'Média' : 'Mediana';

    const scatterLayout2D = {
        autosize: true,
        height: 520,
        margin: { l: 60, r: 30, b: 60, t: 40 },
        xaxis: {
            title: {
                text: '<b>CENTRALIDADE GLOBAL (IPG)</b>',
                font: { size: 12, color: '#1E293B', family: 'Inter, sans-serif' }
            },
            showgrid: true,
            zeroline: false
        },
        yaxis: {
            title: {
                text: '<b>DENSIDADE LOCAL (k-NN)</b>',
                font: { size: 12, color: '#1E293B', family: 'Inter, sans-serif' }
            },
            showgrid: true,
            zeroline: false
        },
        shapes: [
            {
                type: 'line',
                x0: threshCent,
                x1: threshCent,
                y0: 0,
                y1: 1,
                yref: 'paper',
                line: { color: '#6366F1', width: 1.5, dash: 'dashdot' },
            },
            {
                type: 'line',
                x0: 0,
                x1: 1,
                xref: 'paper',
                y0: threshDens,
                y1: threshDens,
                line: { color: '#6366F1', width: 1.5, dash: 'dashdot' },
            },
        ],
        annotations: [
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
        ],
        legend: { orientation: 'h', y: -0.18, x: 0.5, xanchor: 'center', font: { size: 10 } },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(255,255,255,1)',
    };

    const scatterLayout3D = {
        autosize: true,
        height: 520,
        margin: { l: 0, r: 0, b: 0, t: 30 },
        scene: {
            xaxis: { title: 'Componente PCA 1' },
            yaxis: { title: 'Componente PCA 2' },
            zaxis: { title: 'Componente PCA 3' },
            camera: { eye: { x: 1.5, y: 1.5, z: 1.2 } },
        },
        legend: { orientation: 'h', y: -0.1, x: 0.5, xanchor: 'center', font: { size: 10 } },
        paper_bgcolor: 'rgba(0,0,0,0)',
    };

    // Filtragem para a Tabela de Publicações com IPG
    const filteredDocs = useMemo(() => {
        if (!searchTerm) return documents;
        const term = searchTerm.toLowerCase();
        return documents.filter(doc =>
            doc.titulo?.toLowerCase().includes(term) ||
            doc.ppg?.toLowerCase().includes(term) ||
            doc.sigla_uni?.toLowerCase().includes(term) ||
            doc.autor?.toLowerCase().includes(term)
        );
    }, [documents, searchTerm]);

    const totalPages = Math.ceil(filteredDocs.length / pageSize) || 1;
    const paginatedDocs = useMemo(() => {
        const start = (currentPage - 1) * pageSize;
        return filteredDocs.slice(start, start + pageSize);
    }, [filteredDocs, currentPage]);

    return (
        <div className="space-y-6">
            {/* Metricas Principais do Campo */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <MetricCard
                    title="Publicações Analisadas"
                    value={summary?.total_documents || 0}
                    icon={Compass}
                    color="indigo"
                    subtitle="Base vetorial completa"
                    tooltip="Quantidade total de teses e dissertações processadas neste espaço vetorial com embeddings semânticos ou TF-IDF."
                />
                <MetricCard
                    title="Centralidade Média"
                    value={(summary?.field_centrality_mean || 0).toFixed(4)}
                    icon={Target}
                    color="blue"
                    subtitle="Proximidade ao centroide"
                    tooltip="Similaridade de cosseno média das publicações em relação ao centroide global do campo. Quanto maior, mais alinhado à pauta hegemônica."
                />
                <MetricCard
                    title="Densidade Média"
                    value={(summary?.field_density_mean || 0).toFixed(4)}
                    icon={Network}
                    color="emerald"
                    subtitle="Concentração da vizinhança"
                    tooltip="Média da similaridade de cosseno das publicações com seus k vizinhos mais próximos (k-NN). Indica o grau de especialização e agrupação local."
                />
                <MetricCard
                    title="Integração Global"
                    value={`${((summary?.field_integration_mean || 0) * 100).toFixed(1)}%`}
                    icon={Layers}
                    color="amber"
                    subtitle="Vizinhos de outros programas"
                    tooltip="Proporção média dos k vizinhos mais próximos de cada trabalho que pertencem a OUTROS programas ou regiões. Avalia o intercâmbio acadêmico."
                />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div className="rounded-xl border border-blue-100 bg-blue-50/50 p-3 text-blue-950">
                    <span className="font-bold">Centralidade:</span> média {(summary?.field_centrality_mean || 0).toFixed(4)} · mediana {(summary?.field_centrality_median || 0).toFixed(4)} · IQR {(summary?.field_centrality_iqr || 0).toFixed(4)}
                </div>
                <div className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-3 text-emerald-950">
                    <span className="font-bold">Densidade:</span> média {(summary?.field_density_mean || 0).toFixed(4)} · mediana {(summary?.field_density_median || 0).toFixed(4)} · IQR {(summary?.field_density_iqr || 0).toFixed(4)}
                </div>
            </div>

            {/* Painel da Posição Global no Corpus Teórico (3 Zonas & IPG) */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <Globe size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Estrutura Teórica Global — Posição em 3 Zonas (IPG)</span>
                        <HelpTooltip text="Classificação percentual das publicações do corpus em 3 quantis de centralidade: Núcleo Global (Top 20% com maior alinhamento), Zona Intermediária (60% centrais) e Periferia Global (Bottom 20% mais distantes)." title="3 Zonas Globais (IPG)" />
                    </div>
                </div>
            }>
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
                    {/* Cartões das 3 Posições Globais */}
                    <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-3 gap-4">
                        {/* Núcleo Global (Top 20%) */}
                        <div className="p-4 rounded-xl bg-indigo-50/70 border border-indigo-200 flex flex-col justify-between shadow-sm">
                            <div>
                                <span className="text-[10px] font-black text-indigo-600 uppercase tracking-widest">Núcleo Global</span>
                                <div className="text-3xl font-black text-indigo-950 mt-1">{posCounts.nucleo}</div>
                                <p className="text-[11px] text-indigo-700 font-semibold mt-1">Top 20% com maior IPG (≥ P80)</p>
                            </div>
                            <div className="text-xs font-bold text-indigo-600 mt-3 pt-2 border-t border-indigo-100 flex items-center justify-between">
                                <span>Proporção no Corpus</span>
                                <span>{((posCounts.nucleo / total) * 100).toFixed(1)}%</span>
                            </div>
                        </div>

                        {/* Zona Intermediária (60% Centrais) */}
                        <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200 flex flex-col justify-between shadow-sm">
                            <div>
                                <span className="text-[10px] font-black text-blue-600 uppercase tracking-widest">Zona Intermediária</span>
                                <div className="text-3xl font-black text-blue-950 mt-1">{posCounts.intermediario}</div>
                                <p className="text-[11px] text-blue-700 font-semibold mt-1">60% Centrais (P20 a P80)</p>
                            </div>
                            <div className="text-xs font-bold text-blue-600 mt-3 pt-2 border-t border-blue-100 flex items-center justify-between">
                                <span>Proporção no Corpus</span>
                                <span>{((posCounts.intermediario / total) * 100).toFixed(1)}%</span>
                            </div>
                        </div>

                        {/* Periferia Global (Bottom 20%) */}
                        <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200 flex flex-col justify-between shadow-sm">
                            <div>
                                <span className="text-[10px] font-black text-amber-600 uppercase tracking-widest">Periferia Global</span>
                                <div className="text-3xl font-black text-amber-950 mt-1">{posCounts.periferia}</div>
                                <p className="text-[11px] text-amber-700 font-semibold mt-1">Bottom 20% com menor IPG (&lt; P20)</p>
                            </div>
                            <div className="text-xs font-bold text-amber-600 mt-3 pt-2 border-t border-amber-100 flex items-center justify-between">
                                <span>Proporção no Corpus</span>
                                <span>{((posCounts.periferia / total) * 100).toFixed(1)}%</span>
                            </div>
                        </div>
                    </div>

                    {/* Gráfico Donut de Proporção Global */}
                    <div className="flex flex-col items-center justify-center p-2 bg-gray-50/50 rounded-xl border border-gray-100">
                        <Plot
                            data={globalPositionDonutData}
                            layout={globalPositionDonutLayout}
                            config={{ responsive: true, displayModeBar: false }}
                            style={{ width: '100%', height: '200px' }}
                            useResizeHandler={true}
                        />
                        <span className="text-[10px] font-bold text-gray-500 uppercase tracking-wider mt-1">Distribuição no Corpus Teórico</span>
                    </div>
                </div>

                {/* Análise Espacial & Frequência de Similaridade (IPG) */}
                <TopologyProximity3DContainer
                    summary={summary}
                    documents={documents}
                    centroidType="global"
                />
            </Card>

            {/* Painel da Tipologia (4 Quadrantes) */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full">
                    <div className="flex flex-wrap items-center gap-2">
                        <PieChart size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Distribuição da Tipologia Cognitiva</span>
                        <HelpTooltip text="Mapeia a quantidade e proporção de trabalhos categorizados nos 4 Quadrantes Teóricos (Q1 Núcleo Consolidado, Q2 Núcleo Heterogêneo, Q3 Especialidade Consolidada e Q4 Periferia Dispersa)." title="Tipologia dos 4 Quadrantes" />
                    </div>
                </div>
            }>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
                    <div
                        className="p-4 rounded-xl bg-indigo-50/60 border border-indigo-100 flex flex-col justify-between hover:shadow-md transition-all cursor-help group relative"
                        title="Núcleo Consolidado (Q1): Trabalhos com Alta Centralidade e Alta Densidade Local."
                    >
                        <div>
                            <span className="text-[10px] font-black text-indigo-500 uppercase tracking-widest">Q1 — Núcleo Consolidado</span>
                            <div className="text-2xl font-black text-indigo-900 mt-1">{counts.nucleo_consolidado}</div>
                            <p className="text-[10px] text-indigo-600 font-medium mt-1">Alta centralidade + Alta densidade</p>
                        </div>
                        <div className="text-[10px] font-bold text-indigo-400 mt-2 text-right">
                            {((counts.nucleo_consolidado / total) * 100).toFixed(1)}%
                        </div>
                    </div>

                    <div
                        className="p-4 rounded-xl bg-sky-50/60 border border-sky-100 flex flex-col justify-between hover:shadow-md transition-all cursor-help group relative"
                        title="Núcleo Heterogêneo (Q2): Trabalhos com Alta Centralidade e Baixa Densidade Local."
                    >
                        <div>
                            <span className="text-[10px] font-black text-sky-500 uppercase tracking-widest">Q2 — Núcleo Heterogêneo</span>
                            <div className="text-2xl font-black text-sky-900 mt-1">{counts.nucleo_heterogeneo}</div>
                            <p className="text-[10px] text-sky-600 font-medium mt-1">Alta centralidade + Baixa densidade</p>
                        </div>
                        <div className="text-[10px] font-bold text-sky-400 mt-2 text-right">
                            {((counts.nucleo_heterogeneo / total) * 100).toFixed(1)}%
                        </div>
                    </div>

                    <div
                        className="p-4 rounded-xl bg-emerald-50/60 border border-emerald-100 flex flex-col justify-between hover:shadow-md transition-all cursor-help group relative"
                        title="Especialidade Consolidada (Q3): Trabalhos com Baixa Centralidade e Alta Densidade Local."
                    >
                        <div>
                            <span className="text-[10px] font-black text-emerald-500 uppercase tracking-widest">Q3 — Especialidade Consolidada</span>
                            <div className="text-2xl font-black text-emerald-900 mt-1">{counts.especialidade_consolidada}</div>
                            <p className="text-[10px] text-emerald-600 font-medium mt-1">Baixa centralidade + Alta densidade</p>
                        </div>
                        <div className="text-[10px] font-bold text-emerald-400 mt-2 text-right">
                            {((counts.especialidade_consolidada / total) * 100).toFixed(1)}%
                        </div>
                    </div>

                    <div
                        className="p-4 rounded-xl bg-amber-50/60 border border-amber-100 flex flex-col justify-between hover:shadow-md transition-all cursor-help group relative"
                        title="Periferia Dispersa (Q4): Trabalhos com Baixa Centralidade e Baixa Densidade Local."
                    >
                        <div>
                            <span className="text-[10px] font-black text-amber-500 uppercase tracking-widest">Q4 — Periferia Dispersa</span>
                            <div className="text-2xl font-black text-amber-900 mt-1">{counts.periferia_dispersa}</div>
                            <p className="text-[10px] text-amber-600 font-medium mt-1">Baixa centralidade + Baixa densidade</p>
                        </div>
                        <div className="text-[10px] font-bold text-amber-400 mt-2 text-right">
                            {((counts.periferia_dispersa / total) * 100).toFixed(1)}%
                        </div>
                    </div>
                </div>

                {/* Explicação teórica dos 4 quadrantes */}
                <div className="p-4 bg-gray-50 rounded-xl border border-gray-100 text-[11px] text-gray-600 leading-relaxed flex items-start gap-3">
                    <Info size={16} className="text-indigo-500 flex-shrink-0 mt-0.5" />
                    <div>
                        <b>Estrutura do Espaço Topológico:</b> As publicações do <b>Núcleo Consolidado (Q1)</b> representam a agenda hegemônica e padronizada do campo. O <b>Núcleo Heterogêneo (Q2)</b> reúne temas centrais explorados de maneira diversa. As <b>Especialidades Consolidadas (Q3)</b> indicam nichos acadêmicos altamente coesos e focados. A <b>Periferia Dispersa (Q4)</b> agrupa trabalhos exploratórios ou distantes do centro ideológico.
                    </div>
                </div>
            </Card>

            {/* Grafico Scatter de Dispersao Topologica & Distribuição por Categoria */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                        <Compass size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">
                            {chartView === '2d'
                                ? 'Mapa Teórico dos 4 Quadrantes (Centralidade vs. Densidade)'
                                : chartView === '3d'
                                    ? 'Espaço Vetorial Cognitivo 3D (Projeção PCA)'
                                    : 'Distribuição dos 4 Quadrantes por Categoria'}
                        </span>
                        <HelpTooltip
                            text="Visualização gráfica do campo semântico. Filtre as publicações exibidas no gráfico por Região, Nota CAPES ou PPG, ou alterne para a visão de barras empilhadas para comparar o volume nos 4 Quadrantes."
                            title="Mapa de Dispersão Semântica & Distribuição"
                        />
                    </div>

                    <div className="flex items-center gap-1 bg-gray-100 p-1 rounded-xl">
                        <button
                            onClick={() => setChartView('2d')}
                            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all ${chartView === '2d' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}
                        >
                            2D Teórico
                        </button>
                        <button
                            onClick={() => setChartView('3d')}
                            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all ${chartView === '3d' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}
                        >
                            3D Espacial PCA
                        </button>
                        <button
                            onClick={() => setChartView('category_volume')}
                            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1 ${chartView === 'category_volume' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-800'}`}
                        >
                            <BarChart2 size={13} />
                            <span>Volume por Categoria</span>
                        </button>
                    </div>
                </div>
            }>
                <div className="space-y-4">
                    {/* Barra de Filtros para 2D e 3D */}
                    {chartView !== 'category_volume' ? (
                        <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-gray-50/80 rounded-xl border border-gray-200 text-xs">
                            <div className="flex flex-wrap items-center gap-3">
                                <div className="flex items-center gap-1.5 font-bold text-gray-700">
                                    <Filter size={14} className="text-indigo-600" />
                                    <span>Filtrar Pontos no Gráfico:</span>
                                </div>

                                {/* Filtro por Região */}
                                <div className="flex items-center gap-1">
                                    <span className="text-gray-500 font-semibold">Região:</span>
                                    <select
                                        value={selectedRegion}
                                        onChange={(e) => setSelectedRegion(e.target.value)}
                                        className="bg-white border border-gray-300 rounded-lg px-2 py-1 font-bold text-gray-800 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                                    >
                                        <option value="all">Todas as Regiões</option>
                                        {regionsList.map(r => (
                                            <option key={r} value={r}>{r}</option>
                                        ))}
                                    </select>
                                </div>

                                {/* Filtro por Nota CAPES */}
                                <div className="flex items-center gap-1">
                                    <span className="text-gray-500 font-semibold">Nota CAPES:</span>
                                    <select
                                        value={selectedCapes}
                                        onChange={(e) => setSelectedCapes(e.target.value)}
                                        className="bg-white border border-gray-300 rounded-lg px-2 py-1 font-bold text-gray-800 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                                    >
                                        <option value="all">Todas as Notas</option>
                                        {capesList.map(c => (
                                            <option key={c} value={c}>Nota {c}</option>
                                        ))}
                                    </select>
                                </div>

                                {/* Filtro por PPG */}
                                <div className="flex items-center gap-1 max-w-xs">
                                    <span className="text-gray-500 font-semibold">PPG:</span>
                                    <select
                                        value={selectedPpg}
                                        onChange={(e) => setSelectedPpg(e.target.value)}
                                        className="bg-white border border-gray-300 rounded-lg px-2 py-1 font-bold text-gray-800 focus:outline-none focus:ring-1 focus:ring-indigo-500 truncate w-44"
                                    >
                                        <option value="all">Todos os PPGs</option>
                                        {ppgList.map(p => (
                                            <option key={p} value={p}>{p}</option>
                                        ))}
                                    </select>
                                </div>

                                {hasActiveFilters && (
                                    <button
                                        onClick={clearFilters}
                                        className="flex items-center gap-1 text-indigo-600 hover:text-indigo-800 font-bold bg-indigo-50 px-2.5 py-1 rounded-lg border border-indigo-200 transition-all"
                                        title="Limpar todos os filtros"
                                    >
                                        <RotateCcw size={12} />
                                        <span>Limpar Filtros</span>
                                    </button>
                                )}
                            </div>

                            <div className="text-[11px] font-semibold text-gray-500">
                                Mostrando <b className="text-indigo-900">{filteredChartDocs.length}</b> de <b>{documents.length}</b> publicações
                                {hasActiveFilters && ` (${((filteredChartDocs.length / documents.length) * 100).toFixed(1)}%)`}
                            </div>
                        </div>
                    ) : (
                        /* Controles de Categoria para o Gráfico de Barras Empilhadas */
                        <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-gray-50/80 rounded-xl border border-gray-200 text-xs">
                            <div className="flex items-center gap-2">
                                <span className="font-bold text-gray-700">Agrupar por:</span>
                                <div className="flex items-center gap-1 bg-white p-1 rounded-lg border border-gray-300">
                                    <button
                                        onClick={() => setCategoryDimension('regiao')}
                                        className={`px-2.5 py-1 rounded-md font-bold transition-all ${categoryDimension === 'regiao' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                                    >
                                        Região Geográfica
                                    </button>
                                    <button
                                        onClick={() => setCategoryDimension('nota_capes')}
                                        className={`px-2.5 py-1 rounded-md font-bold transition-all ${categoryDimension === 'nota_capes' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                                    >
                                        Nota CAPES
                                    </button>
                                    <button
                                        onClick={() => setCategoryDimension('ppg')}
                                        className={`px-2.5 py-1 rounded-md font-bold transition-all ${categoryDimension === 'ppg' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                                    >
                                        PPG (Top 15)
                                    </button>
                                </div>
                            </div>

                            <div className="flex items-center gap-2">
                                <span className="font-bold text-gray-700">Modo de Exibição:</span>
                                <div className="flex items-center gap-1 bg-white p-1 rounded-lg border border-gray-300">
                                    <button
                                        onClick={() => setBarStackMode('relative')}
                                        className={`px-2.5 py-1 rounded-md font-bold transition-all ${barStackMode === 'relative' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                                    >
                                        Proporção (%)
                                    </button>
                                    <button
                                        onClick={() => setBarStackMode('absolute')}
                                        className={`px-2.5 py-1 rounded-md font-bold transition-all ${barStackMode === 'absolute' ? 'bg-indigo-600 text-white shadow-xs' : 'text-gray-600 hover:text-gray-900'}`}
                                    >
                                        Volume Absoluto (Qtd)
                                    </button>
                                </div>
                            </div>
                        </div>
                    )}

                    <div className={`relative w-full ${chartView === 'category_volume' && categoryDimension === 'ppg' ? 'h-[640px]' : 'h-[520px]'}`}>
                        {chartView === '2d' ? (
                            scatter2DData.length > 0 ? (
                                <Plot
                                    data={scatter2DData}
                                    layout={scatterLayout2D}
                                    config={{ responsive: true, displayModeBar: true }}
                                    style={{ width: '100%', height: '100%' }}
                                    useResizeHandler={true}
                                />
                            ) : (
                                <div className="flex items-center justify-center h-full text-gray-400">
                                    Nenhuma publicação encontrada para os filtros selecionados.
                                </div>
                            )
                        ) : chartView === '3d' ? (
                            scatter3DData.length > 0 ? (
                                <Plot
                                    data={scatter3DData}
                                    layout={scatterLayout3D}
                                    config={{ responsive: true, displayModeBar: true }}
                                    style={{ width: '100%', height: '100%' }}
                                    useResizeHandler={true}
                                />
                            ) : (
                                <div className="flex items-center justify-center h-full text-gray-400">
                                    Nenhuma publicação encontrada para os filtros selecionados.
                                </div>
                            )
                        ) : (
                            categoryVolumeChartData.traces.length > 0 ? (
                                <Plot
                                    data={categoryVolumeChartData.traces}
                                    layout={categoryVolumeChartData.layout}
                                    config={{ responsive: true, displayModeBar: true }}
                                    style={{ width: '100%', height: '100%' }}
                                    useResizeHandler={true}
                                />
                            ) : (
                                <div className="flex items-center justify-center h-full text-gray-400">
                                    Nenhum dado de categoria disponível.
                                </div>
                            )
                        )}
                    </div>
                </div>
            </Card>


            {/* Tabela Principal de Publicações com IPG e IPLs */}
            <Card title={
                <div className="flex flex-wrap items-center justify-between w-full gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                        <Globe size={18} className="text-indigo-600" />
                        <span className="font-bold text-gray-900">Tabela de Publicações — Indicadores de Posição Global (IPG) e Posição Local (IPLs)</span>
                        <HelpTooltip text="Lista detalhada de publicações contendo o Indicador de Posição Global (IPG) e os Índices de Posição Local em relação ao próprio PPG (IPLPPG), Região (IPLRG) e Nota CAPES (IPLNC)." title="Tabela de Publicações e Posições" />
                    </div>

                    <div className="relative w-full sm:w-64">
                        <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                        <input
                            type="text"
                            placeholder="Buscar por título, PPG ou instituição..."
                            value={searchTerm}
                            onChange={(e) => { setSearchTerm(e.target.value); setCurrentPage(1); }}
                            className="w-full pl-9 pr-3 py-1.5 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all"
                        />
                    </div>
                </div>
            }>
                <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                        <thead>
                            <tr className="border-b border-gray-200 bg-gray-50/50 text-[11px] font-bold text-gray-500 uppercase tracking-wider">
                                <th className="p-3">Publicação</th>
                                <th className="p-3">PPG/Instituição</th>
                                <th className="p-3">
                                    <div className="flex items-center gap-1 group relative cursor-help">
                                        <span>IPG</span>
                                        <HelpCircle size={13} className="text-indigo-500" />
                                        <div className="absolute left-0 top-full mt-1 hidden group-hover:block w-72 p-3 bg-gray-900 text-white text-[11px] font-normal normal-case rounded-xl shadow-2xl z-50 leading-relaxed border border-gray-700 pointer-events-none">
                                            <b>Indicador de Posição Global (IPG):</b> Similaridade de cosseno em relação ao Centroide Geral do campo.
                                        </div>
                                    </div>
                                </th>
                                <th className="p-3">
                                    <div className="flex items-center gap-1 group relative cursor-help">
                                        <span>IPLPPG</span>
                                        <HelpCircle size={13} className="text-purple-500" />
                                        <div className="absolute left-0 top-full mt-1 hidden group-hover:block w-72 p-3 bg-gray-900 text-white text-[11px] font-normal normal-case rounded-xl shadow-2xl z-50 leading-relaxed border border-gray-700 pointer-events-none">
                                            <b>Índice de Posição Local por PPG (IPLPPG):</b> Similaridade de cosseno em relação ao Centroide do próprio Programa de Pós-Graduação da publicação.
                                        </div>
                                    </div>
                                </th>
                                <th className="p-3">
                                    <div className="flex items-center gap-1 group relative cursor-help">
                                        <span>IPLRG</span>
                                        <HelpCircle size={13} className="text-emerald-500" />
                                        <div className="absolute left-0 top-full mt-1 hidden group-hover:block w-72 p-3 bg-gray-900 text-white text-[11px] font-normal normal-case rounded-xl shadow-2xl z-50 leading-relaxed border border-gray-700 pointer-events-none">
                                            <b>Índice de Posição Local por Região Geográfica (IPLRG):</b> Similaridade de cosseno em relação ao Centroide da própria Região Geográfica da publicação.
                                        </div>
                                    </div>
                                </th>
                                <th className="p-3">
                                    <div className="flex items-center gap-1 group relative cursor-help">
                                        <span>IPLNC</span>
                                        <HelpCircle size={13} className="text-amber-500" />
                                        <div className="absolute left-0 top-full mt-1 hidden group-hover:block w-72 p-3 bg-gray-900 text-white text-[11px] font-normal normal-case rounded-xl shadow-2xl z-50 leading-relaxed border border-gray-700 pointer-events-none">
                                            <b>Índice de Posição Local por Nota CAPES (IPLNC):</b> Similaridade de cosseno em relação ao Centroide do próprio Estrato de Nota CAPES da publicação.
                                        </div>
                                    </div>
                                </th>
                                <th className="p-3 text-center">Posição no Campo</th>
                                <th className="p-3 text-right">Percentil Relativo</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 text-xs text-gray-700">
                            {paginatedDocs.length > 0 ? (
                                paginatedDocs.map((doc, idx) => {
                                    const ipgVal = doc.ipg ?? doc.centralidade_global ?? 0;
                                    const iplPpg = doc.ipl_ppg ?? ipgVal;
                                    const iplRg = doc.ipl_rg ?? ipgVal;
                                    const iplNc = doc.ipl_nc ?? ipgVal;
                                    const percVal = doc.centralidade_percentil ?? 0;
                                    const ppgDisplay = doc.sigla_ppg && doc.sigla_ppg !== 'N/A' ? doc.sigla_ppg : doc.ppg;

                                    let badgeColor = 'bg-amber-100 text-amber-800 border-amber-200';
                                    let zoneName = 'Periferia';
                                    const zonaKey = doc.posicao_global_zona || (percVal >= 80 ? 'nucleo' : percVal >= 20 ? 'intermediario' : 'periferia');
                                    if (zonaKey === 'nucleo') {
                                        badgeColor = 'bg-indigo-100 text-indigo-800 border-indigo-200';
                                        zoneName = 'Núcleo';
                                    } else if (zonaKey === 'intermediario') {
                                        badgeColor = 'bg-blue-100 text-blue-800 border-blue-200';
                                        zoneName = 'Intermediário';
                                    }


                                    return (
                                        <tr key={doc.id || idx} className="hover:bg-indigo-50/30 transition-colors">
                                            <td className="p-3 font-semibold text-gray-900 max-w-md whitespace-normal break-words leading-relaxed" title={doc.titulo}>
                                                {doc.titulo}
                                            </td>
                                            <td className="p-3 text-gray-600 whitespace-nowrap">
                                                <span className="font-bold text-gray-800" title={doc.ppg}>{ppgDisplay}</span>
                                                <span className="text-gray-400 ml-1">({doc.sigla_uni})</span>
                                            </td>
                                            <td className="p-3 font-mono font-bold text-indigo-600">
                                                {ipgVal.toFixed(4)}
                                            </td>
                                            <td className="p-3 font-mono font-bold text-purple-600">
                                                {iplPpg.toFixed(4)}
                                            </td>
                                            <td className="p-3 font-mono font-bold text-emerald-600">
                                                {iplRg.toFixed(4)}
                                            </td>
                                            <td className="p-3 font-mono font-bold text-amber-600">
                                                {iplNc.toFixed(4)}
                                            </td>
                                            <td className="p-3 text-center">
                                                <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${badgeColor}`}>
                                                    {zoneName}
                                                </span>
                                            </td>
                                            <td className="p-3 text-right font-mono font-semibold text-gray-600">
                                                {percVal.toFixed(1)}%
                                            </td>
                                        </tr>
                                    );
                                })
                            ) : (
                                <tr>
                                    <td colSpan={8} className="p-6 text-center text-gray-400">
                                        Nenhuma publicação encontrada para o filtro informado.
                                    </td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </div>

                {/* Paginação da Tabela */}
                {totalPages > 1 && (
                    <div className="flex items-center justify-between pt-4 mt-2 border-t border-gray-100 text-xs text-gray-500">
                        <span>
                            Mostrando {((currentPage - 1) * pageSize) + 1} até {Math.min(currentPage * pageSize, filteredDocs.length)} de {filteredDocs.length} publicações
                        </span>
                        <div className="flex items-center gap-1">
                            <button
                                disabled={currentPage === 1}
                                onClick={() => setCurrentPage(prev => Math.max(prev - 1, 1))}
                                className="p-1.5 rounded-lg border border-gray-200 hover:bg-gray-100 disabled:opacity-40 disabled:hover:bg-transparent transition-all"
                            >
                                <ChevronLeft size={16} />
                            </button>
                            <span className="px-3 font-bold text-gray-700">Página {currentPage} de {totalPages}</span>
                            <button
                                disabled={currentPage === totalPages}
                                onClick={() => setCurrentPage(prev => Math.min(prev + 1, totalPages))}
                                className="p-1.5 rounded-lg border border-gray-200 hover:bg-gray-100 disabled:opacity-40 disabled:hover:bg-transparent transition-all"
                            >
                                <ChevronRight size={16} />
                            </button>
                        </div>
                    </div>
                )}

                {/* Legenda explicativa por extenso no rodapé da tabela */}
                <div className="mt-4 pt-3 border-t border-gray-100 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-[11px] text-gray-500">
                    <div className="flex items-center gap-1 text-gray-700 font-bold">
                        <HelpCircle size={14} className="text-indigo-500" />
                        <span>Legenda IPG:</span>
                    </div>
                    <div className="flex flex-wrap items-center gap-4 text-[10px]">
                        <span className="flex items-center gap-1.5">
                            <span className="w-2.5 h-2.5 rounded-full bg-indigo-600"></span>
                            <b>Núcleo:</b> Núcleo Global (Top 20% | ≥ P80)
                        </span>
                        <span className="flex items-center gap-1.5">
                            <span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span>
                            <b>Intermediário:</b> Zona Intermediária (60% Centrais | P20 a P80)
                        </span>
                        <span className="flex items-center gap-1.5">
                            <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
                            <b>Periferia:</b> Periferia Global (Bottom 20% | &lt; P20)
                        </span>
                    </div>
                </div>
            </Card>
        </div>
    );
};

export default TopologyFieldPanel;

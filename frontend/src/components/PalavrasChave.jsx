import React, { useState, useEffect, useMemo } from 'react';
import Card from './Card';
import Spinner from './Spinner';
import { getKeywordsStats, getKeywordsByPPG, getKeywordsByYear, getKeywordsByGrade, getKeywordsByRegion, getKeywordEvolution, getPublicationsByYear } from '../services/api';
import html2canvas from 'html2canvas';
import { ComposedChart, Area, BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LabelList, Cell } from 'recharts';
import { Table as TableIcon, BarChart3 as ChartIcon, Type as LabelsIcon, Search as SearchIcon, Fingerprint as UniqueIcon, HelpCircle as HelpIcon } from 'lucide-react';
import Checkbox from './Checkbox';
import Pagination from './Pagination';
import KeywordCombobox from './KeywordCombobox';
import { foldText } from '../utils/text';

const exportToCSV = (dataContent, filename) => {
    const csvContent = dataContent.map(e => e.join(";")).join("\n");
    const blob = new Blob([new Uint8Array([0xEF, 0xBB, 0xBF]), csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.setAttribute("href", url);
    link.setAttribute("download", `${filename}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
};

const exportToImage = async (elementId, filename) => {
    const element = document.getElementById(elementId);
    if (!element) return;

    try {
        // Obter as dimensões atuais para garantir que o canvas capture exatamente o que é visto
        const rect = element.getBoundingClientRect();

        const canvas = await html2canvas(element, {
            scale: 2, // Aumenta a resolução sem distorcer o layout
            backgroundColor: '#ffffff',
            useCORS: true,
            logging: false,
            width: rect.width,
            height: rect.height,
            onclone: (clonedDoc) => {
                // Se houver necessidade de ajustes finos no clone antes da captura, fazemos aqui
                const clonedElement = clonedDoc.getElementById(elementId);
                if (clonedElement) {
                    clonedElement.style.width = `${rect.width}px`;
                    clonedElement.style.height = `${rect.height}px`;

                    // FIX: Garantir alinhamento da legenda (Textos vs Icones) no momento da renderização do HTML2Canvas
                    const legendItems = clonedElement.querySelectorAll('.recharts-legend-item');
                    legendItems.forEach(item => {
                        item.style.display = 'inline-flex';
                        item.style.alignItems = 'center';
                        const svg = item.querySelector('svg');
                        if (svg) {
                            svg.style.display = 'inline-block';
                            svg.style.verticalAlign = 'baseline';
                        }
                    });
                }
            }
        });

        const dataUrl = canvas.toDataURL('image/png');
        const link = document.createElement('a');
        link.download = `${filename}.png`;
        link.href = dataUrl;
        link.click();
    } catch (error) {
        console.error('Failed to export image:', error);
        alert('Não foi possível exportar a imagem.');
    }
};

const ActionButtons = ({ onCsv, onImage }) => (
    <div className="flex space-x-2">
        <button
            onClick={onCsv}
            className="px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-md text-sm font-medium transition-colors border border-blue-200"
        >
            Baixar CSV
        </button>
        <button
            onClick={onImage}
            className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-md text-sm font-medium transition-colors"
        >
            Baixar Gráfico
        </button>
    </div>
);

const normalizeKw = (kw) => kw;
const denormalizeKw = (kw) => kw;


const normalizeEvoData = (data) => {
    return data.map(item => {
        const newKeywords = {};
        if (item.keywords) {
            Object.keys(item.keywords).forEach(key => {
                newKeywords[normalizeKw(key)] = item.keywords[key];
            });
        }
        return { ...item, keywords: newKeywords };
    });
};

// Chave interna da série "soma das palavras selecionadas" (evita colisão com uma palavra-chave "Total")
const EVO_TOTAL_KEY = '__total__';
// Chave interna da série "trabalhos com qualquer das palavras" (gráfico %)
const EVO_ANY_KEY = '__any__';

// Tipos de gráfico da evolução temporal (para adicionar um novo: incluir aqui e tratar o novo valor no render do gráfico)
const EVO_CHART_TYPES = [
    { value: 'comparison', label: 'Comparação Temporal' },
    { value: 'percent', label: 'Comparação Temporal (%)' },
    { value: 'total', label: 'Frequência Total' },
    { value: 'grade', label: 'Por Nota CAPES' },
    { value: 'region', label: 'Por Região' },
];

// Marcas do eixo X por ano: de 5 em 5; se o intervalo for menor que isso, todos os anos
const buildYearTicks = (min, max) => {
    const ticks = [];
    if (min > 0) {
        for (let y = Math.ceil(min / 5) * 5; y <= max; y += 5) ticks.push(y);
        if (ticks.length === 0) {
            for (let y = min; y <= max; y++) ticks.push(y);
        }
    }
    return ticks;
};

const formatPercent = (value) => `${value}%`;

const sumCounts = (target, source) => {
    Object.entries(source || {}).forEach(([key, n]) => {
        target[key] = (target[key] || 0) + (n || 0);
    });
};

// Soma os anos de cada década (totais, notas, regiões e trabalhos por ano são aditivos).
// Década é "parcial" quando os dados não cobrem os 10 anos (tipicamente a primeira e a última).
const groupEvolutionByDecade = (items, minYear, maxYear) => {
    const buckets = new Map();
    items.forEach(item => {
        const start = Math.floor(Number(item.year) / 10) * 10;
        if (!buckets.has(start)) buckets.set(start, { keywords: {}, publications: 0, any: 0 });
        const bucket = buckets.get(start);
        bucket.publications += item.publications || 0;
        bucket.any += item.any || 0;
        const bucketKeywords = bucket.keywords;
        Object.entries(item.keywords || {}).forEach(([kw, value]) => {
            if (!bucketKeywords[kw]) bucketKeywords[kw] = { total: 0, grades: {}, regions: {} };
            bucketKeywords[kw].total += value.total || 0;
            sumCounts(bucketKeywords[kw].grades, value.grades);
            sumCounts(bucketKeywords[kw].regions, value.regions);
        });
    });
    return [...buckets.entries()]
        .sort(([a], [b]) => a - b)
        .map(([start, { keywords, publications, any }]) => {
            const end = start + 9;
            const partial = minYear > start || maxYear < end;
            const from = Math.max(start, minYear);
            const to = Math.min(end, maxYear);
            const range = `${start}-${end}`;
            return {
                year: partial ? `${range}*` : range,
                range,
                partial,
                coverage: from === to ? `dados de ${from}` : `dados de ${from} a ${to}`,
                keywords,
                publications,
                any,
            };
        });
};

// `keywords` = ranking completo [{ palavra, frequencia }] (maior frequência primeiro), carregado pelo pai
const KeywordEvolutionSection = ({ keywords }) => {
    const [kws, setKws] = useState([]);
    const [evoData, setEvoData] = useState([]);
    const [pubsByYear, setPubsByYear] = useState({}); // { ano: trabalhos com palavras-chave } (denominador do %)
    const [loadingEvo, setLoadingEvo] = useState(true);
    const [viewMode, setViewMode] = useState('comparison');
    const [showLabels, setShowLabels] = useState(false);
    const [showTotal, setShowTotal] = useState(false);
    const [showAny, setShowAny] = useState(false);
    const [groupBy, setGroupBy] = useState('year');
    const [targetKw, setTargetKw] = useState('');

    // Sugestões do seletor: ranking sem repetidos, mantendo a ordem por frequência
    const suggestions = useMemo(() => {
        const seen = new Set();
        return keywords.reduce((acc, k) => {
            const palavra = normalizeKw(k.palavra);
            if (!seen.has(palavra)) {
                seen.add(palavra);
                acc.push({ palavra, frequencia: k.frequencia });
            }
            return acc;
        }, []);
    }, [keywords]);

    useEffect(() => {
        // Seleção inicial = top 5 do ranking (o pai só monta esta seção com o ranking já carregado)
        const initLoad = async () => {
            try {
                setLoadingEvo(true);
                const top5 = suggestions.slice(0, 5).map(s => s.palavra);
                setKws(top5);
                if (top5.length > 0) {
                    setTargetKw(top5[0]);
                    const [data, pubs] = await Promise.all([
                        getKeywordEvolution(top5.map(denormalizeKw)),
                        getPublicationsByYear().catch(() => []),
                    ]);
                    setEvoData(normalizeEvoData(data));
                    setPubsByYear(Object.fromEntries(pubs.map(p => [Number(p.year), p.total])));
                }
            } catch (e) {
                console.error("Failed to load keyword evolution", e);
            } finally {
                setLoadingEvo(false);
            }
        };
        initLoad();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    const addKw = async (newKw) => {
        if (kws.includes(newKw)) return;
        const newKws = [...kws, newKw];
        setKws(newKws);
        setLoadingEvo(true);
        try {
            const data = await getKeywordEvolution(newKws.map(denormalizeKw));
            setEvoData(normalizeEvoData(data));
            if (!targetKw || targetKw === '') setTargetKw(newKw);
        } catch (err) { }
        finally { setLoadingEvo(false); }
    };

    // Texto digitado + Enter: tenta casar com a versão formatada das sugestões
    const handleSubmitText = (rawVal) => {
        const folded = rawVal.toLowerCase();
        const match = suggestions.find(s => s.palavra.toLowerCase() === folded);
        addKw(match ? match.palavra : rawVal);
    };

    const handleRemoveKw = async (kwToRemove) => {
        const newKws = kws.filter(k => k !== kwToRemove);
        setKws(newKws);
        if (targetKw === kwToRemove) setTargetKw(newKws[0] || '');
        if (newKws.length === 0) {
            setEvoData([]);
            return;
        }
        setLoadingEvo(true);
        try {
            const data = await getKeywordEvolution(newKws.map(denormalizeKw));
            setEvoData(normalizeEvoData(data));
        } catch (err) { }
        finally { setLoadingEvo(false); }
    };

    const colors = ['#3b82f6', '#ec4899', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444', '#06b6d4', '#84cc16', '#6366f1', '#f97316', '#14b8a6'];

    // Identificar anos da amostra de dados reais e determinar mín. e máx.
    const rawYears = evoData.length > 0 ? evoData.map(d => Number(d.year)).filter(y => !isNaN(y)) : [];
    const minYear = rawYears.length > 0 ? Math.min(...rawYears) : 0;
    const maxYear = rawYears.length > 0 ? Math.max(...rawYears) : 0;

    // Construir um array contínuo de anos preenchendo os gaps (anos sem dados)
    const continuousData = [];
    if (minYear > 0 && maxYear > 0) {
        for (let y = minYear; y <= maxYear; y++) {
            const existing = evoData.find(d => Number(d.year) === y);
            continuousData.push(existing || { year: y, keywords: {} });
        }
    }

    const isDecade = groupBy === 'decade';
    const periodItems = isDecade ? groupEvolutionByDecade(continuousData, minYear, maxYear) : continuousData;
    const partialPeriods = periodItems.filter(item => item.partial);

    // Total = soma das frequências das palavras selecionadas no período (uma publicação com 2 delas conta 2x)
    const comparisonChartData = useMemo(() => periodItems.map(item => {
        const obj = { year: item.year, periodNote: item.partial ? `Período parcial: ${item.coverage}` : null };
        let sum = 0;
        kws.forEach(k => {
            obj[k] = item.keywords && item.keywords[k] ? item.keywords[k].total : 0;
            sum += obj[k];
        });
        if (showTotal) obj[EVO_TOTAL_KEY] = sum;
        return obj;
    }), [evoData, kws, showTotal, groupBy]);

    const gradeChartData = periodItems.map(item => {
        const obj = { year: item.year, periodNote: item.partial ? `Período parcial: ${item.coverage}` : null };
        if (targetKw && item.keywords && item.keywords[targetKw]) {
            const grades = item.keywords[targetKw].grades;
            obj['Nota 3'] = grades['3'] || 0;
            obj['Nota 4'] = grades['4'] || 0;
            obj['Nota 5'] = grades['5'] || 0;
            obj['Nota 6'] = grades['6'] || 0;
            obj['Nota 7'] = grades['7'] || 0;
        } else {
            obj['Nota 3'] = 0; obj['Nota 4'] = 0; obj['Nota 5'] = 0; obj['Nota 6'] = 0; obj['Nota 7'] = 0;
        }
        return obj;
    });

    const regionChartData = periodItems.map(item => {
        const obj = { year: item.year, periodNote: item.partial ? `Período parcial: ${item.coverage}` : null };
        if (targetKw && item.keywords && item.keywords[targetKw]) {
            const regions = item.keywords[targetKw].regions || {};
            obj['SUL'] = regions['SUL'] || 0;
            obj['SUDESTE'] = regions['SUDESTE'] || 0;
            obj['NORTE'] = regions['NORTE'] || 0;
            obj['NORDESTE'] = regions['NORDESTE'] || 0;
            obj['CENTRO-OESTE'] = regions['CENTRO-OESTE'] || 0;
        } else {
            obj['SUL'] = 0; obj['SUDESTE'] = 0; obj['NORTE'] = 0; obj['NORDESTE'] = 0; obj['CENTRO-OESTE'] = 0;
        }
        return obj;
    });

    const evenYearTicks = buildYearTicks(minYear, maxYear);

    // % = trabalhos com o termo / trabalhos com palavras-chave no período (década: soma antes de dividir).
    // A faixa de anos vem do denominador (não só dos anos em que o termo aparece), para a % da primeira década não ser inflada.
    const pubYears = Object.keys(pubsByYear).map(Number);
    const hasPercentBase = pubYears.length > 0;
    const percentMinYear = hasPercentBase ? Math.min(...pubYears) : 0;
    const percentMaxYear = hasPercentBase ? Math.max(...pubYears) : 0;
    const buildPercentPeriods = () => {
        if (!hasPercentBase) return [];
        const evoByYear = new Map(evoData.map(d => [Number(d.year), d]));
        const items = [];
        for (let y = percentMinYear; y <= percentMaxYear; y++) {
            const evoItem = evoByYear.get(y);
            items.push({ year: y, publications: pubsByYear[y] || 0, any: evoItem?.any || 0, keywords: evoItem?.keywords || {} });
        }
        return isDecade ? groupEvolutionByDecade(items, percentMinYear, percentMaxYear) : items;
    };
    const percentPeriods = buildPercentPeriods();
    const percentChartData = percentPeriods.map(item => {
        const notes = [item.partial ? `Período parcial: ${item.coverage}` : null, `${item.publications} trabalhos com palavras-chave`];
        const obj = { year: item.year, periodNote: notes.filter(Boolean).join(' · ') };
        kws.forEach(k => {
            const n = item.keywords[k]?.total || 0;
            obj[k] = item.publications > 0 ? Math.round((n / item.publications) * 10000) / 100 : 0;
        });
        if (showAny) obj[EVO_ANY_KEY] = item.publications > 0 ? Math.round((item.any / item.publications) * 10000) / 100 : 0;
        return obj;
    });
    const percentSeries = [
        ...kws.map((kw, i) => ({ key: kw, name: kw, color: colors[i % colors.length] })),
        ...(showAny ? [{ key: EVO_ANY_KEY, name: 'Qualquer das palavras', color: '#000000', isTotal: true }] : []),
    ];
    const activePartialPeriods = viewMode === 'percent' ? percentPeriods.filter(item => item.partial) : partialPeriods;

    const totalKeywordsFrequency = kws.map(kw => {
        const total = evoData.reduce((acc, curr) => acc + (curr.keywords[kw]?.total || 0), 0);
        return { name: kw, total };
    }).sort((a, b) => b.total - a.total);

    const comparisonSeries = [
        ...kws.map((kw, i) => ({ key: kw, name: kw, color: colors[i % colors.length] })),
        ...(showTotal ? [{ key: EVO_TOTAL_KEY, name: 'Total', color: '#000000', isTotal: true }] : []),
    ];
    const gradeSeries = [
        ['Nota 3', '#ef4444'], ['Nota 4', '#f97316'], ['Nota 5', '#eab308'], ['Nota 6', '#22c55e'], ['Nota 7', '#3b82f6'],
    ].map(([key, color]) => ({ key, name: key, color }));
    const regionSeries = [
        ['NORTE', 'Norte', '#10b981'], ['NORDESTE', 'Nordeste', '#f59e0b'], ['CENTRO-OESTE', 'Centro-Oeste', '#f43f5e'],
        ['SUDESTE', 'Sudeste', '#a16207'], ['SUL', 'Sul', '#3b82f6'],
    ].map(([key, name, color]) => ({ key, name, color }));

    // Rótulo do tooltip: período + aviso quando a década é parcial
    const evoTooltipLabel = (label, payload) => {
        const note = payload?.[0]?.payload?.periodNote;
        if (!note) return label;
        return (
            <>
                <div>{label}</div>
                <div className="text-xs font-normal italic text-amber-600">{note}</div>
            </>
        );
    };

    // Anos: linhas (tendência). Décadas: barras agrupadas (poucos pontos).
    const renderTimeChart = (data, series, { yLabel = 'Frequência', ticks = evenYearTicks, valueFormatter } = {}) => {
        const yAxis = (
            <YAxis
                tick={{ fontSize: 12, fill: '#666' }}
                tickFormatter={valueFormatter}
                label={{ value: yLabel, angle: -90, position: 'left', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500, textAnchor: 'middle' }}
            />
        );
        const tooltipStyle = { borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' };
        return (
            <div style={{ height: '400px' }} className="w-full">
                <ResponsiveContainer width="100%" height="100%">
                    {isDecade ? (
                        <BarChart data={data} margin={{ top: 20, right: 30, left: 60, bottom: 35 }}>
                            <CartesianGrid strokeDasharray="3 3" vertical={false} />
                            <XAxis
                                dataKey="year"
                                tick={{ fontSize: 12, fill: '#666' }}
                                tickMargin={10}
                                interval={0}
                                label={{ value: 'Décadas', position: 'insideBottom', offset: -20, fontSize: 13, fill: '#4b5563', fontWeight: 500 }}
                            />
                            {yAxis}
                            <Tooltip contentStyle={tooltipStyle} labelFormatter={evoTooltipLabel} formatter={valueFormatter} cursor={{ fill: '#f8fafc' }} />
                            <Legend wrapperStyle={{ paddingTop: '20px' }} />
                            {series.map(s => (
                                <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[3, 3, 0, 0]}>
                                    {showLabels && <LabelList dataKey={s.key} position="top" fontSize={10} fontWeight={s.isTotal ? 'bold' : undefined} fill={s.color} formatter={valueFormatter} />}
                                </Bar>
                            ))}
                        </BarChart>
                    ) : (
                        <LineChart data={data} margin={{ top: 20, right: 30, left: 60, bottom: 35 }}>
                            <CartesianGrid strokeDasharray="3 3" vertical={false} />
                            <XAxis
                                dataKey="year"
                                type="number"
                                tick={{ fontSize: 12, fill: '#666' }}
                                tickMargin={10}
                                domain={['dataMin', 'dataMax']}
                                padding={{ left: 0, right: 0 }}
                                ticks={ticks}
                                tickFormatter={(val) => val.toString()}
                                interval={0}
                                label={{ value: 'Anos', position: 'insideBottom', offset: -20, fontSize: 13, fill: '#4b5563', fontWeight: 500 }}
                            />
                            {yAxis}
                            <Tooltip contentStyle={tooltipStyle} labelFormatter={evoTooltipLabel} formatter={valueFormatter} />
                            <Legend wrapperStyle={{ paddingTop: '20px' }} />
                            {series.map(s => (
                                <Line
                                    key={s.key}
                                    type="monotone"
                                    dataKey={s.key}
                                    name={s.name}
                                    stroke={s.color}
                                    strokeWidth={s.isTotal ? 2 : 1.5}
                                    dot={s.isTotal ? { r: 3, strokeWidth: 1, fill: s.color } : { r: 2.5, strokeWidth: 1 }}
                                    activeDot={{ r: s.isTotal ? 5 : 4 }}
                                >
                                    {showLabels && <LabelList dataKey={s.key} position="top" fontSize={10} fontWeight={s.isTotal ? 'bold' : undefined} offset={10} fill={s.color} formatter={valueFormatter} />}
                                </Line>
                            ))}
                        </LineChart>
                    )}
                </ResponsiveContainer>
            </div>
        );
    };

    return (
        <div className="bg-white rounded-lg shadow mb-8">
            <div className="p-6 border-b border-gray-200">
                {/* Linha Superior: Título */}
                <div className="mb-4">
                    <h3 className="text-xl font-bold text-gray-900">Evolução Temporal de Palavras-Chave</h3>
                </div>

                {/* Linha Inferior: Controles */}
                <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 mb-6">
                    <div className="flex items-center gap-2">
                        <label htmlFor="evolution-chart-type" className="text-sm text-gray-700 font-medium whitespace-nowrap">Tipo de gráfico:</label>
                        <select
                            id="evolution-chart-type"
                            data-testid="evolution-chart-type"
                            value={viewMode}
                            onChange={(e) => setViewMode(e.target.value)}
                            className="block pl-2 pr-7 py-1 text-sm border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 rounded-md shadow-sm border bg-white"
                        >
                            {EVO_CHART_TYPES.map(({ value, label }) => (
                                <option key={value} value={value}>{label}</option>
                            ))}
                        </select>
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-x-4 gap-y-3">
                        {viewMode !== 'total' && (
                            <div data-testid="evolution-group-by" role="group" aria-label="Agrupar por">
                                <div className="flex bg-gray-100 rounded-lg p-0.5 border border-gray-200">
                                    {[['year', 'Por ano'], ['decade', 'Por década']].map(([value, label]) => (
                                        <button
                                            key={value}
                                            type="button"
                                            data-testid={`evolution-group-${value}`}
                                            aria-pressed={groupBy === value}
                                            onClick={() => setGroupBy(value)}
                                            className={`px-3 py-1 text-xs font-bold rounded-md transition-all ${groupBy === value ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                        >
                                            {label}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        )}
                        <div>
                            <Checkbox
                                id="show-labels-toggle"
                                label="Exibir valores nos pontos"
                                checked={showLabels}
                                onChange={(e) => setShowLabels(e.target.checked)}
                            />
                        </div>
                        {viewMode === 'percent' && (
                            <div data-testid="evolution-show-any">
                                <Checkbox
                                    id="show-any-toggle"
                                    label="Exibir qualquer das palavras"
                                    checked={showAny}
                                    onChange={(e) => setShowAny(e.target.checked)}
                                />
                            </div>
                        )}
                        {viewMode === 'comparison' && (
                            <div data-testid="evolution-show-total">
                                <Checkbox
                                    id="show-total-toggle"
                                    label="Exibir total"
                                    checked={showTotal}
                                    onChange={(e) => setShowTotal(e.target.checked)}
                                />
                            </div>
                        )}
                    </div>
                </div>

                <div className="flex flex-col gap-4 mb-4">
                    <div className="flex flex-col">
                        <label className="text-sm font-medium text-gray-700 mb-1">Palavras-chave selecionadas</label>
                        <KeywordCombobox
                            suggestions={suggestions}
                            selected={kws}
                            onSelect={addKw}
                            onSubmitText={handleSubmitText}
                            testIdPrefix="evolution-keyword"
                            placeholder="Buscar ou adicionar palavra-chave"
                        >
                            {kws.map((kw, i) => (
                                <span key={kw} data-testid="evolution-keyword-chip" className="flex items-center gap-1 bg-white border border-gray-200 shadow-sm px-2 py-1 rounded-md text-sm text-gray-700">
                                    <div className="w-3 h-3 rounded-full" style={{ backgroundColor: colors[i % colors.length] }}></div>
                                    {kw}
                                    <button onClick={() => handleRemoveKw(kw)} aria-label={`Remover ${kw}`} className="text-gray-400 hover:text-red-500 ml-1">&times;</button>
                                </span>
                            ))}
                        </KeywordCombobox>
                    </div>

                    {(viewMode === 'grade' || viewMode === 'region') && (
                        <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                            <label className="text-sm font-medium text-gray-700 whitespace-nowrap">Detalhar palavra:</label>
                            <select
                                value={targetKw}
                                onChange={(e) => setTargetKw(e.target.value)}
                                className="block w-full sm:w-64 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                            >
                                {kws.map(kw => <option key={kw} value={kw}>{kw}</option>)}
                            </select>
                        </div>
                    )}
                </div>
            </div>
            <div className="p-6" id="chart-keyword-evolution" data-testid="keyword-evolution-chart">
                {loadingEvo ? (
                    <div className="flex justify-center items-center h-[400px]">
                        <Spinner />
                    </div>
                ) : kws.length === 0 ? (
                    <div className="flex justify-center items-center h-[400px] text-gray-400 italic">
                        Adicione palavras-chave para ver a evolução.
                    </div>
                ) : viewMode === 'comparison' ? (
                    renderTimeChart(comparisonChartData, comparisonSeries)
                ) : viewMode === 'percent' ? (
                    hasPercentBase ? (
                        renderTimeChart(percentChartData, percentSeries, {
                            yLabel: 'Trabalhos com o termo (%)',
                            ticks: buildYearTicks(percentMinYear, percentMaxYear),
                            valueFormatter: formatPercent,
                        })
                    ) : (
                        <div data-testid="evolution-percent-unavailable" className="flex justify-center items-center h-[400px] text-gray-400 italic">
                            Não foi possível carregar o total de trabalhos por ano.
                        </div>
                    )
                ) : viewMode === 'total' ? (
                    <div style={{ height: '400px' }} className="w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={totalKeywordsFrequency} margin={{ top: 20, right: 30, left: 60, bottom: 45 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    tick={{ fontSize: 10, fill: '#4b5563', fontWeight: 500 }}
                                    interval={0}
                                    height={40}
                                    label={{ value: 'Palavras-chave', position: 'insideBottom', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500 }}
                                />
                                <YAxis
                                    tick={{ fontSize: 12, fill: '#666' }}
                                    label={{ value: 'Frequência', angle: -90, position: 'left', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500, textAnchor: 'middle' }}
                                />
                                <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0' }} cursor={{ fill: '#f8fafc' }} />
                                <Bar dataKey="total" name="Frequência Total" radius={[4, 4, 0, 0]}>
                                    {totalKeywordsFrequency.map((entry, index) => (
                                        <React.Fragment key={`cell-${index}`}>
                                            <Cell fill={colors[kws.indexOf(entry.name) % colors.length]} />
                                        </React.Fragment>
                                    ))}
                                    {showLabels && <LabelList dataKey="total" position="top" fontSize={12} fontWeight="bold" fill="#1e293b" />}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                ) : viewMode === 'grade' ? (
                    renderTimeChart(gradeChartData, gradeSeries)
                ) : viewMode === 'region' ? (
                    renderTimeChart(regionChartData, regionSeries)
                ) : (
                    <div style={{ height: '400px' }} className="w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={totalKeywordsFrequency} margin={{ top: 20, right: 30, left: 60, bottom: 45 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    tick={{ fontSize: 10, fill: '#4b5563', fontWeight: 500 }}
                                    interval={0}
                                    height={40}
                                    label={{ value: 'Palavras-chave', position: 'insideBottom', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500 }}
                                />
                                <YAxis
                                    tick={{ fontSize: 12, fill: '#666' }}
                                    label={{ value: 'Frequência', angle: -90, position: 'left', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500, textAnchor: 'middle' }}
                                />
                                <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0' }} cursor={{ fill: '#f8fafc' }} />
                                <Bar dataKey="total" name="Frequência Total" radius={[4, 4, 0, 0]}>
                                    {totalKeywordsFrequency.map((entry, index) => (
                                        <React.Fragment key={`cell-${index}`}>
                                            <Cell fill={colors[kws.indexOf(entry.name) % colors.length]} />
                                        </React.Fragment>
                                    ))}
                                    {showLabels && <LabelList dataKey="total" position="top" fontSize={12} fontWeight="bold" fill="#1e293b" />}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                )}
                {!loadingEvo && kws.length > 0 && viewMode === 'percent' && hasPercentBase && (
                    <p data-testid="evolution-percent-note" className="mt-2 text-xs italic text-gray-500">
                        Percentual sobre os trabalhos com palavras-chave preenchidas em cada período. Períodos com poucos trabalhos oscilam mais.{showAny && ' "Qualquer das palavras" conta cada trabalho uma vez, mesmo que tenha mais de uma delas.'}
                    </p>
                )}
                {!loadingEvo && kws.length > 0 && viewMode !== 'total' && activePartialPeriods.length > 0 && (
                    <p data-testid="evolution-partial-note" className="mt-2 text-xs italic text-gray-500">
                        * Período parcial: {activePartialPeriods.map(p => `${p.range} (${p.coverage})`).join('; ')}.
                    </p>
                )}
            </div>

            <div className="flex justify-end p-6 border-t border-gray-100 bg-gray-50/30">
                <ActionButtons
                    onCsv={() => {
                        if (viewMode === 'comparison') {
                            exportToCSV([
                                [isDecade ? 'Década' : 'Ano', ...kws, ...(showTotal ? ['Total'] : [])],
                                ...comparisonChartData.map(d => [d.year, ...kws.map(kw => d[kw] || 0), ...(showTotal ? [d[EVO_TOTAL_KEY]] : [])])
                            ], 'evolucao_temporal_comparacao');
                        } else if (viewMode === 'percent') {
                            exportToCSV([
                                [isDecade ? 'Década' : 'Ano', ...kws.map(kw => `${kw} (%)`), ...(showAny ? ['Qualquer das palavras (%)'] : [])],
                                ...percentChartData.map(d => [d.year, ...kws.map(kw => d[kw] || 0), ...(showAny ? [d[EVO_ANY_KEY]] : [])])
                            ], 'evolucao_temporal_percentual');
                        } else if (viewMode === 'total') {
                            exportToCSV([
                                ['Palavra-chave', 'Frequência Total'],
                                ...totalKeywordsFrequency.map(d => [d.name, d.total])
                            ], 'frequencia_total_selecionadas');
                        } else if (viewMode === 'grade') {
                            exportToCSV([
                                [isDecade ? 'Década' : 'Ano', 'Nota 3', 'Nota 4', 'Nota 5', 'Nota 6', 'Nota 7'],
                                ...gradeChartData.map(d => [d.year, d['Nota 3'], d['Nota 4'], d['Nota 5'], d['Nota 6'], d['Nota 7']])
                            ], `evolucao_temporal_nota_${targetKw}`);
                        } else if (viewMode === 'region') {
                            exportToCSV([
                                [isDecade ? 'Década' : 'Ano', 'Sul', 'Sudeste', 'Norte', 'Nordeste', 'Centro-Oeste'],
                                ...regionChartData.map(d => [d.year, d['SUL'], d['SUDESTE'], d['NORTE'], d['NORDESTE'], d['CENTRO-OESTE']])
                            ], `evolucao_temporal_regiao_${targetKw}`);
                        }
                    }}
                    onImage={() => exportToImage('chart-keyword-evolution', 'evolucao_temporal_palavras_chave')}
                />
            </div>
        </div>
    );
};


// Pareto usa só o topo do ranking geral carregado pelo pai
const PARETO_MAX_KEYWORDS = 100;

const KeywordParetoSection = ({ keywords, totalOccurrences, totalPublications }) => {
    const [limit, setLimit] = useState(20);
    const [viewMode, setViewMode] = useState('chart');
    const [metricMode, setMetricMode] = useState('frequency'); // 'frequency' or 'presence'
    const [showLabels, setShowLabels] = useState(false);

    const paretoData = useMemo(() => {
        const mergedKwsMap = new Map();
        keywords.slice(0, PARETO_MAX_KEYWORDS).forEach(k => {
            const norm = normalizeKw(k.palavra);
            if (mergedKwsMap.has(norm)) {
                const existing = mergedKwsMap.get(norm);
                existing.frequencia += k.frequencia;
            } else {
                mergedKwsMap.set(norm, { ...k, palavra: norm });
            }
        });
        const allKws = Array.from(mergedKwsMap.values()).sort((a, b) => b.frequencia - a.frequencia);

        const totalSum = totalOccurrences || allKws.reduce((acc, curr) => acc + curr.frequencia, 0);
        const totalPubs = totalPublications || 1;

        let runningSum = 0;
        return allKws.map(item => {
            const individualPercentage = (item.frequencia / totalSum) * 100;
            const presencaPercentage = (item.frequencia / totalPubs) * 100;
            runningSum += item.frequencia;
            const cumulativePercentage = (runningSum / totalSum) * 100;
            return {
                ...item,
                individualPercentage: Number(individualPercentage.toFixed(2)),
                presencaPercentage: Number(presencaPercentage.toFixed(2)),
                cumulativePercentage: Number(cumulativePercentage.toFixed(2))
            };
        });
    }, [keywords, totalOccurrences, totalPublications]);

    const chartData = paretoData.slice(0, limit);
    const vitalFewIndex = chartData.findIndex(d => d.cumulativePercentage >= 80);

    const ParetoXAxisTick = ({ x, y, payload }) => {
        const text = payload.value;
        const maxLineChars = 10;

        const words = text.split(/\s+/);
        const lines = [];
        let currentLine = "";

        words.forEach(word => {
            if (currentLine.length + word.length <= maxLineChars) {
                currentLine += (currentLine ? " " : "") + word;
            } else {
                if (currentLine) lines.push(currentLine);
                currentLine = word;
            }
        });
        if (currentLine) lines.push(currentLine);

        const isRotated = limit >= 20;
        const isCompact = limit === 30 || limit === 50;
        const tickFontSize = isCompact ? 7.5 : 9;

        return (
            <g transform={`translate(${x},${y})`}>
                {isRotated ? (
                    <text
                        x={0} y={0} dy={10}
                        textAnchor="end" fill="#4b5563" fontSize={tickFontSize}
                        transform="rotate(-65)"
                    >
                        {text}
                    </text>
                ) : (
                    lines.map((line, i) => (
                        <text
                            key={i}
                            x={0}
                            y={12 + i * 11}
                            textAnchor="middle"
                            fill="#4b5563"
                            fontSize={tickFontSize}
                        >
                            {line}
                        </text>
                    ))
                )}
            </g>
        );
    };

    return (
        <div className="bg-white rounded-lg shadow mb-8 text-slate-800">
            <div className="p-6 border-b border-gray-200">
                {/* Linha Superior: Título e Subtítulo */}
                <div className="mb-6">
                    <h3 className="text-xl font-bold text-gray-900">Análise de Concentração: Diagrama de Pareto e Presença nos Trabalhos</h3>
                    <p className="text-sm text-gray-500 mt-1">
                        Análise da concentração das palavras-chave por meio do Diagrama de Pareto e demonstrativo da presença delas nas publicações do acervo.
                    </p>
                </div>

                {/* Linha Inferior: Controles */}
                <div className="flex flex-wrap items-center justify-between gap-6">
                    <div className="flex flex-wrap items-center gap-4">
                        {/* Seletor de Métrica */}
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                            <button
                                onClick={() => setMetricMode('frequency')}
                                className={`px-4 py-1.5 text-xs font-bold rounded-md transition-all ${metricMode === 'frequency' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500'}`}
                            >
                                Pareto
                            </button>
                            <button
                                onClick={() => setMetricMode('presence')}
                                className={`px-4 py-1.5 text-xs font-bold rounded-md transition-all ${metricMode === 'presence' ? 'bg-white shadow-sm text-emerald-600' : 'text-gray-500'}`}
                            >
                                Presença (Trab.)
                            </button>
                        </div>

                        {/* Seletor de Labels e Visualização */}
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                            <button
                                onClick={() => setShowLabels(!showLabels)}
                                title={showLabels ? "Ocultar Valores" : "Mostrar Valores"}
                                className={`flex items-center justify-center p-2 rounded-md transition-all ${showLabels ? 'bg-white shadow-sm text-amber-600' : 'text-gray-400 hover:text-gray-600'}`}
                            >
                                <LabelsIcon size={18} />
                            </button>
                            <div className="w-[1px] h-4 bg-gray-300 mx-1 self-center" />
                            <button
                                onClick={() => setViewMode('chart')}
                                title="Visualizar Gráfico"
                                className={`flex items-center justify-center p-2 rounded-md transition-all ${viewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                            >
                                <ChartIcon size={18} />
                            </button>
                            <button
                                onClick={() => setViewMode('table')}
                                title="Visualizar Tabela"
                                className={`flex items-center justify-center p-2 rounded-md transition-all ${viewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                            >
                                <TableIcon size={18} />
                            </button>
                        </div>

                        {/* Seletor de Limite */}
                        <div className="flex items-center gap-2 bg-gray-50 px-3 py-1.5 rounded-lg border border-gray-200">
                            <label htmlFor="pareto-limit" className="text-xs text-gray-600 font-bold uppercase tracking-wider">Top:</label>
                            <select
                                id="pareto-limit"
                                value={limit}
                                onChange={(e) => setLimit(Number(e.target.value))}
                                className="bg-transparent text-sm font-bold text-gray-700 focus:outline-none cursor-pointer"
                            >
                                <option value={5}>5</option>
                                <option value={10}>10</option>
                                <option value={20}>20</option>
                                <option value={30}>30</option>
                                <option value={50}>50</option>
                            </select>
                        </div>
                    </div>

                    {/* Botões de Ação */}
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Posição', 'Palavra-chave', 'Frequência', '% Individual (Frequência)', '% Acumulado (Pareto)', '% Presença (Publicações)'],
                            ...paretoData.map((d, i) => [i + 1, d.palavra, d.frequencia, d.individualPercentage, d.cumulativePercentage, d.presencaPercentage])
                        ], 'analise_concentracao_palavras_chave')}
                        onImage={() => viewMode === 'chart' ? exportToImage('pareto-chart-container', 'pareto_palavras_chave') : alert('Exportação de imagem disponível apenas no modo gráfico.')}
                    />
                </div>

                <div className="mt-6 space-y-4">
                    {metricMode === 'frequency' && vitalFewIndex !== -1 && (
                        <div className="bg-blue-50 border border-blue-100 rounded-lg p-3 flex items-start gap-3">
                            <div className="bg-blue-600 text-white rounded-full p-1 text-[10px] font-bold px-2 mt-0.5">80/20</div>
                            <p className="text-sm text-blue-800">
                                Regra de Pareto: <span className="font-bold">{vitalFewIndex + 1} palavras-chave</span> representam aproximadamente <span className="font-bold">{chartData[vitalFewIndex].cumulativePercentage}%</span> da frequência total acumulada.
                            </p>
                        </div>
                    )}

                    {metricMode === 'presence' && (
                        <div className="bg-emerald-50 border border-emerald-100 rounded-lg p-3 flex items-start gap-3">
                            <div className="bg-emerald-600 text-white rounded-full p-1 text-[10px] font-bold px-2 mt-0.5">PUB</div>
                            <p className="text-sm text-emerald-800">
                                A palavra principal "<span className="font-bold">{chartData[0]?.palavra}</span>" está presente em <span className="font-bold">{chartData[0]?.presencaPercentage}%</span> de todos os trabalhos analisados.
                            </p>
                        </div>
                    )}
                </div>
            </div>

            <div className="px-1 py-6">
                {viewMode === 'chart' ? (
                    <div id="pareto-chart-container" style={{ height: '600px' }} className="w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <ComposedChart data={chartData} margin={{ top: 20, right: 60, left: 60, bottom: (limit >= 20 ? 80 : 40) }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="palavra"
                                    interval={0}
                                    height={limit >= 20 ? 150 : 120}
                                    tick={<ParetoXAxisTick />}
                                    label={{ value: 'Palavras-chave', position: 'insideBottom', offset: (limit >= 20 ? -20 : -10), fontSize: 13, fill: '#4b5563', fontWeight: 500 }}
                                />
                                <YAxis
                                    yAxisId="freq"
                                    tick={{ fontSize: 12, fill: '#666' }}
                                    label={{ value: 'Frequência', angle: -90, position: 'left', offset: -10, fontSize: 13, fill: '#4b5563', fontWeight: 500, textAnchor: 'middle' }}
                                />
                                <YAxis
                                    yAxisId="percent"
                                    orientation="right"
                                    domain={[0, 100]}
                                    tick={{ fontSize: 12, fill: '#666' }}
                                    tickFormatter={(val) => `${val}%`}
                                    label={{ value: metricMode === 'frequency' ? '% Acumulada' : '% Presença (Trab.)', angle: 90, position: 'right', offset: 5, fontSize: 13, fill: '#4b5563', fontWeight: 500, textAnchor: 'middle' }}
                                />
                                <Tooltip
                                    contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' }}
                                    formatter={(value, name) => [value, name]}
                                />
                                <Legend verticalAlign="bottom" height={36} wrapperStyle={{ paddingTop: '40px' }} />
                                <Bar
                                    yAxisId="freq"
                                    dataKey="frequencia"
                                    name="Frequência"
                                    fill="#2563eb"
                                    radius={[4, 4, 0, 0]}
                                    barSize={30}
                                    fillOpacity={0.8}
                                >
                                    {chartData.map((entry, index) => (
                                        <Cell
                                            key={`cell-${index}`}
                                            fill={index <= vitalFewIndex ? '#1e40af' : '#60a5fa'}
                                        />
                                    ))}
                                    {showLabels && (
                                        <LabelList
                                            dataKey="frequencia"
                                            content={(props) => {
                                                const { x, y, width, height, value, index } = props;
                                                const isCompact = limit === 30 || limit === 50;

                                                let labelY;
                                                let labelColor;
                                                let fontSize;

                                                if (isCompact) {
                                                    labelColor = '#1e3a8a'; // Mesma cor azul para todos
                                                    
                                                    // A partir de "Agricultura Familiar" (índice 5), alinhar com o começo/base da barra
                                                    if (index >= 5) {
                                                        labelY = y + height - 8;
                                                        fontSize = '7px'; // Fonte menor para caber nas barras finas
                                                    } else {
                                                        labelY = y - 8;
                                                        fontSize = '8px';
                                                    }
                                                } else {
                                                    const isHigh = metricMode === 'presence' ? true : (value > 155);
                                                    labelY = isHigh ? y - 8 : y + height - 10;
                                                    labelColor = isHigh ? '#1e3a8a' : '#ffffff';
                                                    fontSize = '10px';
                                                }

                                                return (
                                                    <text
                                                        x={x + width / 2}
                                                        y={labelY}
                                                        fill={labelColor}
                                                        textAnchor="middle"
                                                        fontSize={fontSize}
                                                        fontWeight="bold"
                                                    >
                                                        {value}
                                                    </text>
                                                );
                                            }}
                                        />
                                    )}
                                </Bar>
                                <Line
                                    yAxisId="percent"
                                    type="monotone"
                                    dataKey={metricMode === 'frequency' ? "cumulativePercentage" : "presencaPercentage"}
                                    name={metricMode === 'frequency' ? "% Percentual Acumulado" : "% Presença nos Trabalhos"}
                                    stroke="#ef4444"
                                    strokeWidth={4}
                                    dot={{ r: 6, fill: '#ef4444', strokeWidth: 2, stroke: '#fff' }}
                                    activeDot={{ r: 8, stroke: '#fff', strokeWidth: 2 }}
                                >
                                    {showLabels && (
                                        <LabelList
                                            dataKey={metricMode === 'frequency' ? "cumulativePercentage" : "presencaPercentage"}
                                            content={(props) => {
                                                const { x, y, value } = props;
                                                if (value === undefined || value === null) return null;

                                                const isCompact = limit === 30 || limit === 50;

                                                if (isCompact) {
                                                    // Em modo compacto (30 ou 50), aparece na vertical (rotacionado) e apenas acima da bolinha
                                                    return (
                                                        <g transform={`translate(${x},${y - 12})`}>
                                                            <text
                                                                transform="rotate(-90)"
                                                                textAnchor="start"
                                                                fill="#cc1d1d"
                                                                fontSize="8px"
                                                                fontWeight="bold"
                                                                dy={3}
                                                            >
                                                                {value}%
                                                            </text>
                                                        </g>
                                                    );
                                                } else {
                                                    // Em modo padrão, exibe na horizontal acima da bolinha
                                                    return (
                                                        <text
                                                            x={x}
                                                            y={y - 10}
                                                            fill="#cc1d1d"
                                                            textAnchor="middle"
                                                            fontSize="9px"
                                                            fontWeight="bold"
                                                        >
                                                            {value}%
                                                        </text>
                                                    );
                                                }
                                            }}
                                        />
                                    )}
                                </Line>
                            </ComposedChart>
                        </ResponsiveContainer>
                    </div>
                ) : (
                    <div className="overflow-x-auto px-6">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">#</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Palavra-chave</th>
                                    <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Frequência</th>
                                    <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">% Trab. (Incidência)</th>
                                    <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">% Indiv. (Frequência)</th>
                                    <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">% Acum. (Pareto)</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {chartData.map((d, i) => (
                                    <tr key={i} className={i <= vitalFewIndex ? 'bg-blue-50/30' : ''}>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{i + 1}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{d.palavra}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-right text-gray-600 font-semibold">{d.frequencia}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-right text-emerald-600 font-bold">{d.presencaPercentage}%</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-right text-gray-600">{d.individualPercentage}%</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-right">
                                            <span className={`px-2 py-1 rounded-full text-[10px] font-bold ${i <= vitalFewIndex ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-600'}`}>
                                                {d.cumulativePercentage}%
                                            </span>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
};



// 0 = ranking completo (mesma chamada, em cache no servidor, da seção de evolução temporal)
const KEYWORDS_ALL = 0;
const KEYWORDS_PAGE_SIZE = 15;
const GROUP_TABLE_PAGE_SIZE = 10;

// Exclusividade é calculada no backend sobre o vocabulário completo (Geral), independente do período da tabela
const PPG_UNIQUENESS_COLUMNS = [
    { key: 'distinct_keywords', label: 'Distintas', help: 'Palavras-chave normalizadas diferentes que o PPG usa.' },
    { key: 'unique_keywords', label: 'Exclusivas', help: 'Palavras-chave distintas que aparecem em publicações de nenhum outro PPG.' },
    { key: 'unique_pct', label: '% Exclusivas', help: 'Exclusivas ÷ distintas do PPG.' },
    { key: 'system_unique_pct', label: '% do Sistema', help: 'Exclusivas ÷ total de palavras-chave distintas do sistema inteiro.' },
];

const PalavrasChave = ({ filters, refreshKey }) => {

    const [loading, setLoading] = useState(true);
    const [allKeywords, setAllKeywords] = useState([]);
    const [totalKeywords, setTotalKeywords] = useState(0);
    const [keywordsTotals, setKeywordsTotals] = useState({ occurrences: 0, publications: 0 });
    const [limit, setLimit] = useState(50);
    // Top N (gráfico), busca e paginação (tabela) só recortam o ranking já carregado (não refazem request)
    const keywordsData = useMemo(() => allKeywords.slice(0, limit), [allKeywords, limit]);
    const [searchInput, setSearchInput] = useState('');
    const [appliedSearch, setAppliedSearch] = useState('');
    const [page, setPage] = useState(1);
    const indexedKeywords = useMemo(
        () => allKeywords.map(row => ({ row, folded: foldText(row.palavra) })),
        [allKeywords]
    );
    const filteredKeywords = useMemo(() => {
        const term = foldText(appliedSearch.trim());
        if (!term) return allKeywords;
        return indexedKeywords.filter(k => k.folded.includes(term)).map(k => k.row);
    }, [allKeywords, indexedKeywords, appliedSearch]);
    const filteredFrequencySum = useMemo(
        () => filteredKeywords.reduce((sum, row) => sum + row.frequencia, 0),
        [filteredKeywords]
    );
    const totalPages = Math.max(1, Math.ceil(filteredKeywords.length / KEYWORDS_PAGE_SIZE));
    const currentPage = Math.min(page, totalPages);
    const pageKeywords = useMemo(
        () => filteredKeywords.slice((currentPage - 1) * KEYWORDS_PAGE_SIZE, currentPage * KEYWORDS_PAGE_SIZE),
        [filteredKeywords, currentPage]
    );
    const handleKeywordSearch = (e) => {
        e.preventDefault();
        setAppliedSearch(searchInput);
        setPage(1);
    };
    const [viewMode, setViewMode] = useState('table');
    const [rawKeywordsByPpg, setRawKeywordsByPpg] = useState([]);
    const [selectedPpgLabel, setSelectedPpgLabel] = useState("");
    const [selectedYearForPpg, setSelectedYearForPpg] = useState("Geral");
    const [ppgViewMode, setPpgViewMode] = useState('table');
    const [ppgSort, setPpgSort] = useState({ key: 'total_keywords', dir: 'desc' });
    const [uniqueMetric, setUniqueMetric] = useState('unique_pct'); // métrica do ranking de exclusividade
    const [uniqueLimit, setUniqueLimit] = useState(10);
    const [keywordsByYear, setKeywordsByYear] = useState([]);
    const [selectedYear, setSelectedYear] = useState("");
    const [yearViewMode, setYearViewMode] = useState('table');
    const [yearLimit, setYearLimit] = useState(10);
    const [gradeLimit, setGradeLimit] = useState(10);
    const [ppgLimit, setPpgLimit] = useState(10);
    const [keywordsByGrade, setKeywordsByGrade] = useState([]);
    const [gradeViewMode, setGradeViewMode] = useState('mosaic');
    const [selectedGrade, setSelectedGrade] = useState("3");
    const [selectedGradeYear, setSelectedGradeYear] = useState("Geral");
    const [loadingGrade, setLoadingGrade] = useState(false);
    const [regionViewMode, setRegionViewMode] = useState('mosaic');
    const [selectedRegionYear, setSelectedRegionYear] = useState('Geral');
    const [keywordsByRegion, setKeywordsByRegion] = useState([]);
    const [loadingRegion, setLoadingRegion] = useState(true);
    const [regionLimit, setRegionLimit] = useState(10);
    const [selectedRegion, setSelectedRegion] = useState('SUDESTE');

    // Lógica de filtragem via useMemo com segurança
    const keywordsByPpg = useMemo(() => {
        if (!Array.isArray(rawKeywordsByPpg)) return [];
        return rawKeywordsByPpg.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawKeywordsByPpg, filters]);

    const [ppgPage, setPpgPage] = useState(1);
    const [yearPage, setYearPage] = useState(1);
    const ppgCurrentPage = Math.min(ppgPage, Math.max(1, Math.ceil(keywordsByPpg.length / GROUP_TABLE_PAGE_SIZE)));
    const yearCurrentPage = Math.min(yearPage, Math.max(1, Math.ceil(keywordsByYear.length / GROUP_TABLE_PAGE_SIZE)));
    // Ordenação aplicada antes da paginação; sem coluna escolhida mantém a ordem do backend
    const sortedKeywordsByPpg = useMemo(() => {
        const factor = ppgSort.dir === 'asc' ? 1 : -1;
        // Total de palavras-chave segue o período exibido na tabela; as demais métricas são "Geral"
        const sortValue = (row) => (ppgSort.key === 'total_keywords'
            ? row.years_data?.[selectedYearForPpg]?.total_keywords
            : row[ppgSort.key]) ?? 0;
        return [...keywordsByPpg].sort((a, b) => factor * (sortValue(a) - sortValue(b)));
    }, [keywordsByPpg, ppgSort, selectedYearForPpg]);
    const ppgPageRows = useMemo(
        () => sortedKeywordsByPpg.slice((ppgCurrentPage - 1) * GROUP_TABLE_PAGE_SIZE, ppgCurrentPage * GROUP_TABLE_PAGE_SIZE),
        [sortedKeywordsByPpg, ppgCurrentPage]
    );
    const togglePpgSort = (key) => {
        setPpgSort(prev => ({ key, dir: prev.key === key && prev.dir === 'desc' ? 'asc' : 'desc' }));
        setPpgPage(1);
    };
    const yearPageRows = useMemo(
        () => keywordsByYear.slice((yearCurrentPage - 1) * GROUP_TABLE_PAGE_SIZE, yearCurrentPage * GROUP_TABLE_PAGE_SIZE),
        [keywordsByYear, yearCurrentPage]
    );


    // Atualizar seleção quando os dados filtrados mudarem
    useEffect(() => {
        if (keywordsByPpg.length > 0) {
            // Se o atual não está na lista filtrada, reseta para o primeiro disponível
            const stillExists = keywordsByPpg.some(k => k.label === selectedPpgLabel);
            if (!stillExists) {
                setSelectedPpgLabel(keywordsByPpg[0].label);
            }
        }
    }, [keywordsByPpg, selectedPpgLabel]);

    useEffect(() => {
        // `loading` só vale para a carga inicial; refresh mantém a tela atual em vez de piscar
        const loadData = async () => {
            try {
                const [general, byPpg, byYear] = await Promise.all([
                    getKeywordsStats(KEYWORDS_ALL),
                    getKeywordsByPPG(),
                    getKeywordsByYear()
                ]);
                setAllKeywords(general.keywords);
                setTotalKeywords(general.total);
                setKeywordsTotals({ occurrences: general.total_occurrences, publications: general.total_publications });
                setRawKeywordsByPpg(byPpg);
                setKeywordsByYear(byYear);

                // Configuração inicial das seleções
                if (byPpg.length > 0 && !selectedPpgLabel) {
                    setSelectedPpgLabel(byPpg[0].label);
                }
                if (byYear.length > 0 && !selectedYear) {
                    setSelectedYear(byYear[0].year.toString());
                }
            } catch (error) {
                console.error("Failed to load keywords stats", error);
            } finally {
                setLoading(false);
            }
        };
        loadData();
    }, [refreshKey]);

    // Efeito específico para carregar notas (independente)
    useEffect(() => {
        const loadGradeData = async () => {
            setLoadingGrade(true);
            try {
                const data = await getKeywordsByGrade(selectedGradeYear);
                setKeywordsByGrade(data);
                if (data.length > 0 && !data.find(d => d.nota === selectedGrade)) {
                    setSelectedGrade(data[0].nota);
                }
            } catch (err) {
                console.error("Failed to load grade keywords", err);
            } finally {
                setLoadingGrade(false);
            }
        };
        loadGradeData();
    }, [selectedGradeYear, refreshKey]);

    useEffect(() => {
        const loadRegionData = async () => {
            setLoadingRegion(true);
            try {
                const data = await getKeywordsByRegion(selectedRegionYear);
                setKeywordsByRegion(data);
            } catch (e) {
                console.error("Failed to load keywords by region", e);
            } finally {
                setLoadingRegion(false);
            }
        };
        loadRegionData();
    }, [selectedRegionYear]);




    if (loading) {
        return (
            <Card title="Palavras-chave Mais Frequentes (Geral)">
                <div className="flex justify-center items-center h-64">
                    <Spinner />
                </div>
            </Card>
        );
    }

    const KeywordsChart = () => {
        const chartData = keywordsData;

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-general" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                </div>
            );
        }

        const CustomYAxisTick = (props) => {
            const { x, y, payload } = props;
            const text = payload.value;

            const chunks = [];
            let currentStr = text;
            while (currentStr.length > 30) {
                let breakIdx = currentStr.lastIndexOf(' ', 30);
                if (breakIdx === -1) breakIdx = 30; // no spaces to break cleanly
                chunks.push(currentStr.slice(0, breakIdx));
                currentStr = currentStr.slice(breakIdx).trim();
            }
            if (currentStr) chunks.push(currentStr);

            return (
                <g transform={`translate(${x},${y})`}>
                    {chunks.map((chunk, index) => (
                        <text
                            key={index}
                            x={0}
                            y={(index - (chunks.length - 1) / 2) * 12}
                            dy={4}
                            textAnchor="end"
                            fill="#666"
                            fontSize={11}
                        >
                            {chunk}
                        </text>
                    ))}
                </g>
            );
        };

        return (
            <div id="chart-keywords-general" className="p-6 w-full bg-white" style={{ height: `${(keywordsData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="95%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 120, left: 120, bottom: 50 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            label={{ value: 'FREQUÊNCIA', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis
                            type="category"
                            dataKey="palavra"
                            width={160}
                            tick={<CustomYAxisTick />}
                            label={{ value: 'PALAVRAS-CHAVE', position: 'insideTopLeft', offset: 0, dy: -30, dx: 160, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Bar dataKey="frequencia" name="Frequência" fill="#3b82f6" radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey="frequencia" position="right" fill="#1e40af" fontSize={12} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const KeywordsUniquenessChart = () => {
        const byPct = uniqueMetric === 'unique_pct';
        const chartData = keywordsByPpg
            .filter(r => (r.distinct_keywords ?? 0) > 0)
            .sort((a, b) => (b[uniqueMetric] ?? 0) - (a[uniqueMetric] ?? 0))
            .slice(0, uniqueLimit);

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-ppg-uniqueness" data-testid="keywords-uniqueness-empty" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                    <div className="text-sm">Não foram encontrados PPGs com palavras-chave para este filtro.</div>
                </div>
            );
        }

        return (
            <div id="chart-keywords-ppg-uniqueness" data-testid="keywords-uniqueness-chart" className="p-6 w-full bg-white" style={{ height: `${(chartData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart layout="vertical" data={chartData} margin={{ top: 30, right: 80, left: 100, bottom: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            unit={byPct ? '%' : ''}
                            label={{ value: byPct ? '% DE PALAVRAS-CHAVE EXCLUSIVAS DO PPG' : 'PALAVRAS-CHAVE EXCLUSIVAS', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis type="category" dataKey="label" width={140} tick={{ fontSize: 11, fill: '#666' }} />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                            formatter={(value, name) => [byPct ? `${value}%` : value, name]}
                            labelFormatter={(label, payload) => {
                                const r = payload?.[0]?.payload;
                                return r ? `${label} — ${r.unique_keywords} exclusivas de ${r.distinct_keywords} distintas (${r.system_unique_pct}% do vocabulário do sistema)` : label;
                            }}
                        />
                        <Bar dataKey={uniqueMetric} name={byPct ? '% exclusivas' : 'Exclusivas'} fill="#10b981" radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey={uniqueMetric} position="right" fill="#047857" fontSize={12} fontWeight="bold" formatter={(v) => (byPct ? `${v}%` : v)} />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const KeywordsByPpgChart = () => {
        const selectedData = keywordsByPpg.find(p => p.label === selectedPpgLabel);
        if (!selectedData) return null;

        const periodData = selectedData.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0 };
        const chartData = periodData.top_keywords.slice(0, ppgLimit);

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-ppg" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                    <div className="text-sm">Não foram encontradas publicações com palavras-chave para este filtro.</div>
                </div>
            );
        }

        const CustomYAxisTick = (props) => {
            const { x, y, payload } = props;
            const text = payload.value;
            const chunks = [];
            let currentStr = text;
            while (currentStr.length > 30) {
                let breakIdx = currentStr.lastIndexOf(' ', 30);
                if (breakIdx === -1) breakIdx = 30;
                chunks.push(currentStr.slice(0, breakIdx));
                currentStr = currentStr.slice(breakIdx).trim();
            }
            if (currentStr) chunks.push(currentStr);

            return (
                <g transform={`translate(${x},${y})`}>
                    {chunks.map((chunk, index) => (
                        <text
                            key={index}
                            x={0}
                            y={(index - (chunks.length - 1) / 2) * 12}
                            dy={4}
                            textAnchor="end"
                            fill="#666"
                            fontSize={11}
                        >
                            {chunk}
                        </text>
                    ))}
                </g>
            );
        };

        return (
            <div id="chart-keywords-ppg" className="p-6 w-full bg-white" style={{ height: `${(chartData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 80, left: 100, bottom: 20 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            label={{ value: 'FREQUÊNCIA', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis
                            type="category"
                            dataKey="palavra"
                            width={140}
                            tick={<CustomYAxisTick />}
                            label={{ value: 'PALAVRAS-CHAVE', position: 'insideTopLeft', offset: 0, dy: -30, dx: 135, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Bar dataKey="frequencia" name="Frequência" fill="#8b5cf6" radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey="frequencia" position="right" fill="#5b21b6" fontSize={12} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const KeywordsByYearChart = () => {
        const selectedData = keywordsByYear.find(y => y.year.toString() === selectedYear);
        if (!selectedData) return null;

        const chartData = selectedData.top_keywords.slice(0, yearLimit);

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-year" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                    <div className="text-sm">Não foram encontradas publicações com palavras-chave para este ano.</div>
                </div>
            );
        }

        const CustomYAxisTick = (props) => {
            const { x, y, payload } = props;
            const text = payload.value;
            const chunks = [];
            let currentStr = text;
            while (currentStr.length > 30) {
                let breakIdx = currentStr.lastIndexOf(' ', 30);
                if (breakIdx === -1) breakIdx = 30;
                chunks.push(currentStr.slice(0, breakIdx));
                currentStr = currentStr.slice(breakIdx).trim();
            }
            if (currentStr) chunks.push(currentStr);

            return (
                <g transform={`translate(${x},${y})`}>
                    {chunks.map((chunk, index) => (
                        <text
                            key={index}
                            x={0}
                            y={(index - (chunks.length - 1) / 2) * 12}
                            dy={4}
                            textAnchor="end"
                            fill="#666"
                            fontSize={11}
                        >
                            {chunk}
                        </text>
                    ))}
                </g>
            );
        };

        return (
            <div id="chart-keywords-year" className="p-6 w-full bg-white" style={{ height: `${(chartData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 80, left: 100, bottom: 20 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            label={{ value: 'FREQUÊNCIA', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis
                            type="category"
                            dataKey="palavra"
                            width={140}
                            tick={<CustomYAxisTick />}
                            label={{ value: 'PALAVRAS-CHAVE', position: 'insideTopLeft', offset: 0, dy: -30, dx: 135, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Bar dataKey="frequencia" name="Frequência" fill="#ec4899" radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey="frequencia" position="right" fill="#be185d" fontSize={12} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const renderBarLabel = (props) => {
        const { x, y, width, value } = props;
        if (value === 0) return null;
        return (
            <text
                x={x + width + 10}
                y={y + 12}
                fill="#374151"
                fontSize={10}
                fontWeight="700"
                textAnchor="start"
                dominantBaseline="middle"
            >
                {value}
            </text>
        );
    };

    const KeywordsMosaicView = () => {
        const gradeColors = {
            '3': '#cbd5e1', // Slate 300
            '4': '#94a3b8', // Slate 400
            '5': '#60a5fa', // Blue 400
            '6': '#3b82f6', // Blue 500
            '7': '#1d4ed8'  // Blue 700
        };

        if (loadingGrade) {
            return (
                <div className="flex justify-center items-center h-64 w-full">
                    <Spinner />
                </div>
            );
        }

        return (
            <div id="mosaic-keywords-grade" className="p-6 bg-gray-50 border border-gray-100 rounded-lg">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {['7', '6', '5', '4', '3'].map(grade => {
                        const gradeData = keywordsByGrade.find(g => g.nota.toString() === grade);
                        const chartData = gradeData ? gradeData.top_keywords.slice(0, 5) : [];

                        return (
                            <div key={grade} className="bg-white p-4 rounded-lg shadow-sm border border-gray-100 flex flex-col h-[300px]">
                                <div className="flex justify-between items-center mb-4 pb-2 border-b border-gray-50">
                                    <h4 className="font-bold text-gray-800 text-sm">Nota {grade}</h4>
                                    <span className="text-[10px] text-gray-400 font-medium uppercase tracking-wider">Top 5 Palavras-chave</span>
                                </div>
                                <div className="flex-1 min-h-0">
                                    {chartData.length > 0 ? (
                                        <ResponsiveContainer width="100%" height="100%">
                                            <BarChart layout="vertical" data={chartData} margin={{ left: 20, right: 60, top: 0, bottom: 0 }}>
                                                <XAxis
                                                    type="number"
                                                    height={0}
                                                    axisLine={false}
                                                    tickLine={false}
                                                    tick={false}
                                                    domain={[0, dataMax => Math.ceil(dataMax * 1.25)]}
                                                />
                                                <YAxis
                                                    type="category"
                                                    dataKey="palavra"
                                                    width={140}
                                                    fontSize={10}
                                                    tick={{ fill: '#4b5563', fontWeight: '500' }}
                                                    axisLine={false}
                                                    tickLine={false}
                                                />
                                                <Tooltip
                                                    contentStyle={{ fontSize: '10px', borderRadius: '4px', border: '1px solid #e5e7eb' }}
                                                    cursor={{ fill: '#f9fafb' }}
                                                />
                                                <Bar
                                                    dataKey="frequencia"
                                                    fill={gradeColors[grade]}
                                                    radius={[0, 4, 4, 0]}
                                                    barSize={20}
                                                >
                                                    <LabelList
                                                        dataKey="frequencia"
                                                        content={renderBarLabel}
                                                    />
                                                </Bar>
                                            </BarChart>
                                        </ResponsiveContainer>
                                    ) : (
                                        <div className="flex items-center justify-center h-full text-xs text-gray-400 italic">
                                            Sem registros para {selectedGradeYear === 'Geral' ? 'este período' : selectedGradeYear}
                                        </div>
                                    )}
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        );
    };

    const KeywordsByGradeChart = () => {
        const selectedData = keywordsByGrade.find(g => g.nota.toString() === selectedGrade);
        if (!selectedData) return null;

        const chartData = selectedData.top_keywords.slice(0, gradeLimit);

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-grade" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                    <div className="text-sm">Não foram encontradas publicações com palavras-chave para esta nota.</div>
                </div>
            );
        }

        const CustomYAxisTick = (props) => {
            const { x, y, payload } = props;
            const currentStr = payload.value;
            const chunks = [];
            let tempStr = currentStr;
            while (tempStr.length > 25) {
                let breakIdx = tempStr.lastIndexOf(' ', 25);
                if (breakIdx === -1) breakIdx = 25;
                chunks.push(tempStr.slice(0, breakIdx));
                tempStr = tempStr.slice(breakIdx).trim();
            }
            if (tempStr) chunks.push(tempStr);

            return (
                <g transform={`translate(${x},${y})`}>
                    {chunks.map((chunk, index) => (
                        <text
                            key={index}
                            x={0}
                            y={(index - (chunks.length - 1) / 2) * 12}
                            dy={4}
                            textAnchor="end"
                            fill="#666"
                            fontSize={11}
                        >
                            {chunk}
                        </text>
                    ))}
                </g>
            );
        };

        return (
            <div id="chart-keywords-grade" className="p-6 w-full bg-white" style={{ height: `${(chartData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 80, left: 100, bottom: 20 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            label={{ value: 'FREQUÊNCIA', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis
                            type="category"
                            dataKey="palavra"
                            width={140}
                            tick={<CustomYAxisTick />}
                            label={{ value: 'PALAVRAS-CHAVE', position: 'insideTopLeft', offset: 0, dy: -30, dx: 135, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Bar dataKey="frequencia" name="Frequência" fill="#f59e0b" radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey="frequencia" position="right" fill="#92400e" fontSize={12} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

        const regionColors = {
            'NORTE': '#10b981',
            'NORDESTE': '#f59e0b',
            'CENTRO-OESTE': '#f43f5e',
            'SUDESTE': '#a16207',
            'SUL': '#3b82f6'
        };

        const KeywordsByRegionChart = () => {
            const selectedData = keywordsByRegion.find(r => r.region === selectedRegion);
            if (!selectedData) return null;

            const chartData = selectedData.top_keywords.slice(0, regionLimit);
            const currentColor = regionColors[selectedRegion] || '#f59e0b';

        if (chartData.length === 0) {
            return (
                <div id="chart-keywords-region" className="p-12 w-full bg-white flex flex-col items-center justify-center text-gray-400 italic border-2 border-dashed border-gray-100 rounded-lg">
                    <div className="text-lg">Sem dados de Palavras-chave</div>
                    <div className="text-sm">Não foram encontradas publicações com palavras-chave para esta região.</div>
                </div>
            );
        }

        const CustomYAxisTick = (props) => {
            const { x, y, payload } = props;
            const currentStr = payload.value;
            const chunks = [];
            let tempStr = currentStr;
            while (tempStr.length > 25) {
                let breakIdx = tempStr.lastIndexOf(' ', 25);
                if (breakIdx === -1) breakIdx = 25;
                chunks.push(tempStr.slice(0, breakIdx));
                tempStr = tempStr.slice(breakIdx).trim();
            }
            if (tempStr) chunks.push(tempStr);

            return (
                <g transform={`translate(${x},${y})`}>
                    {chunks.map((chunk, index) => (
                        <text
                            key={index}
                            x={0}
                            y={(index - (chunks.length - 1) / 2) * 12}
                            dy={4}
                            textAnchor="end"
                            fill="#666"
                            fontSize={11}
                        >
                            {chunk}
                        </text>
                    ))}
                </g>
            );
        };

        return (
            <div id="chart-keywords-region" className="p-6 w-full bg-white" style={{ height: `${(chartData.length * 45) + 120}px` }}>
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 80, left: 100, bottom: 20 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis
                            type="number"
                            label={{ value: 'FREQUÊNCIA', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis
                            type="category"
                            dataKey="palavra"
                            width={140}
                            tick={<CustomYAxisTick />}
                            label={{ value: 'PALAVRAS-CHAVE', position: 'insideTopLeft', offset: 0, dy: -30, dx: 135, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Bar dataKey="frequencia" name="Frequência" fill={currentColor} radius={[0, 4, 4, 0]} barSize={25}>
                            <LabelList dataKey="frequencia" position="right" fill={currentColor} fontSize={12} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const KeywordsRegionMosaicView = () => {
        const regionColors = {
            'NORTE': '#10b981',
            'NORDESTE': '#f59e0b',
            'CENTRO-OESTE': '#f43f5e',
            'SUDESTE': '#a16207',
            'SUL': '#3b82f6'
        };

        if (loadingRegion) {
            return (
                <div className="flex justify-center items-center h-64 w-full">
                    <Spinner />
                </div>
            );
        }

        return (
            <div id="mosaic-keywords-region" className="p-6 bg-gray-50 border border-gray-100 rounded-lg">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {["NORTE", "NORDESTE", "CENTRO-OESTE", "SUDESTE", "SUL"].map(region => {
                        const regionData = keywordsByRegion.find(r => r.region === region);
                        const chartData = regionData ? regionData.top_keywords.slice(0, 5) : [];

                        return (
                            <div key={region} className="bg-white p-4 rounded-lg shadow-sm border border-gray-100 flex flex-col h-[300px]">
                                <div className="flex justify-between items-center mb-4 pb-2 border-b border-gray-50">
                                    <h4 className="font-bold text-gray-800 text-sm">{region}</h4>
                                    <span className="text-[10px] text-gray-400 font-medium uppercase tracking-wider">Top 5 Palavras-chave</span>
                                </div>
                                <div className="flex-1 min-h-0">
                                    {chartData.length > 0 ? (
                                        <ResponsiveContainer width="100%" height="100%">
                                            <BarChart layout="vertical" data={chartData} margin={{ left: 20, right: 60, top: 0, bottom: 0 }}>
                                                <XAxis
                                                    type="number"
                                                    height={0}
                                                    axisLine={false}
                                                    tickLine={false}
                                                    tick={false}
                                                    domain={[0, dataMax => Math.ceil(dataMax * 1.25)]}
                                                />
                                                <YAxis
                                                    type="category"
                                                    dataKey="palavra"
                                                    width={120}
                                                    fontSize={10}
                                                    tick={{ fill: '#4b5563', fontWeight: '500' }}
                                                    axisLine={false}
                                                    tickLine={false}
                                                />
                                                <Tooltip
                                                    contentStyle={{ fontSize: '10px', borderRadius: '4px', border: '1px solid #e5e7eb' }}
                                                    cursor={{ fill: '#f9fafb' }}
                                                />
                                                <Bar
                                                    dataKey="frequencia"
                                                    fill={regionColors[region]}
                                                    radius={[0, 4, 4, 0]}
                                                    barSize={20}
                                                >
                                                    <LabelList
                                                        dataKey="frequencia"
                                                        content={renderBarLabel}
                                                    />
                                                </Bar>
                                            </BarChart>
                                        </ResponsiveContainer>
                                    ) : (
                                        <div className="flex items-center justify-center h-full text-xs text-gray-400 italic">
                                            Sem registros para {selectedRegionYear === 'Geral' ? 'este período' : selectedRegionYear}
                                        </div>
                                    )}
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        );
    };

    return (
        <div className="space-y-6">
            <KeywordEvolutionSection keywords={allKeywords} />
            <KeywordParetoSection
                keywords={allKeywords}
                totalOccurrences={keywordsTotals.occurrences}
                totalPublications={keywordsTotals.publications}
            />
            <div className="bg-white rounded-lg shadow mb-8">
                <div className="p-6 border-b border-gray-200 flex justify-between items-center sm:flex-row flex-col gap-4">
                    <div className="flex items-center gap-4">
                        <h3 className="text-lg font-bold text-gray-900">Frequência de Palavras-Chave (Geral)</h3>
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200 mr-2">
                            <button
                                onClick={() => setViewMode('table')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Tabela"
                            >
                                <TableIcon size={18} />
                            </button>
                            <button
                                onClick={() => setViewMode('chart')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Gráfico"
                            >
                                <ChartIcon size={18} />
                            </button>
                        </div>
                        {viewMode === 'chart' && (
                            <div className="flex items-center gap-2">
                                <label htmlFor="limit-select" className="text-sm text-gray-600 font-medium">Exibir Top:</label>
                                <select
                                    id="limit-select"
                                    data-testid="keywords-general-limit"
                                    value={limit}
                                    onChange={(e) => setLimit(Number(e.target.value))}
                                    className="block w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                >
                                    <option value={10}>10</option>
                                    <option value={20}>20</option>
                                    <option value={50}>50</option>
                                    <option value={100}>100</option>
                                    <option value={200}>200</option>
                                    <option value={500}>500</option>
                                </select>
                            </div>
                        )}
                    </div>
                    <ActionButtons
                        onCsv={() => viewMode === 'table'
                            ? exportToCSV([
                                ['Palavra', 'Frequência'],
                                ...filteredKeywords.map(row => [row.palavra, row.frequencia])
                            ], appliedSearch.trim() ? 'palavras_chave_busca' : 'palavras_chave')
                            : exportToCSV([
                                ['Palavra', 'Frequência'],
                                ...keywordsData.map(row => [row.palavra, row.frequencia])
                            ], `palavras_chave_top_${limit}`)}
                        onImage={() => exportToImage(viewMode === 'table' ? 'table-keywords-general' : 'chart-keywords-general', viewMode === 'table' ? 'palavras_chave_pagina' : `palavras_chave_top_${limit}`)}
                    />
                </div>
                {viewMode === 'table' ? (
                    <div data-testid="keywords-general-table-view">
                        <div className="px-6 pt-6 flex items-center justify-between gap-4 flex-wrap">
                            <form
                                onSubmit={handleKeywordSearch}
                                role="search"
                                className="relative w-full max-w-md"
                            >
                                <input
                                    type="text"
                                    data-testid="keywords-general-search"
                                    aria-label="Buscar palavra-chave"
                                    value={searchInput}
                                    onChange={(e) => setSearchInput(e.target.value)}
                                    placeholder="Buscar palavra-chave (Enter para filtrar)"
                                    className="block w-full pl-3 pr-10 py-1.5 text-sm border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
                                />
                                <button
                                    type="submit"
                                    data-testid="keywords-general-search-btn"
                                    title="Buscar"
                                    aria-label="Buscar"
                                    className="absolute inset-y-0 right-0 px-3 flex items-center text-gray-500 hover:text-blue-600"
                                >
                                    <SearchIcon size={16} />
                                </button>
                            </form>
                            <div className="text-sm text-gray-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-100 font-medium">
                                Total de Palavras-Chave únicas encontradas: <span className="text-blue-700 font-bold">{totalKeywords.toLocaleString('pt-BR')}</span>
                            </div>
                        </div>
                        <div id="table-keywords-general" className="overflow-x-auto px-6 pt-4 pb-6 bg-white">
                            <table data-testid="keywords-general-table" className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavra-chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Frequência (aparições)</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    <tr data-testid="keywords-general-total-row" className="bg-blue-100">
                                        <td className="px-6 py-3 whitespace-nowrap text-sm font-bold text-blue-900 border border-gray-200">Total</td>
                                        <td data-testid="keywords-general-total-value" className="px-6 py-3 whitespace-nowrap text-sm text-center font-bold text-blue-900 border border-gray-200">{filteredFrequencySum.toLocaleString('pt-BR')}</td>
                                    </tr>
                                    {pageKeywords.map((row) => (
                                        <tr key={row.palavra} data-testid="keywords-general-row" className="hover:bg-gray-50">
                                            <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 border border-gray-200">{row.palavra}</td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">{row.frequencia}</td>
                                        </tr>
                                    ))}
                                    {filteredKeywords.length === 0 && (
                                        <tr>
                                            <td colSpan="2" className="px-6 py-8 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">Nenhuma palavra-chave encontrada.</td>
                                        </tr>
                                    )}
                                </tbody>
                            </table>
                        </div>
                        <div className="px-6 pb-6">
                            <Pagination
                                currentPage={currentPage}
                                totalCount={filteredKeywords.length}
                                pageSize={KEYWORDS_PAGE_SIZE}
                                onPageChange={setPage}
                            />
                        </div>
                    </div>
                ) : (
                    <KeywordsChart />
                )}
            </div>

            {/* Nova seção: Palavras-chave por Universidade/PPG */}
            <div className="bg-white rounded-lg shadow">
                <div className="p-6 border-b border-gray-200 flex justify-between items-start sm:flex-row flex-col gap-6">
                    <div className="flex sm:flex-row flex-col sm:items-start items-start gap-6 w-full">
                        <div className="flex items-center gap-4 shrink-0">
                            <h3 className="text-lg font-bold text-gray-900">Palavras-Chave por PPG</h3>
                            <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                                <button
                                    onClick={() => setPpgViewMode('table')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${ppgViewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Tabela"
                                >
                                    <TableIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setPpgViewMode('chart')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${ppgViewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Gráfico"
                                >
                                    <ChartIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setPpgViewMode('uniqueness')}
                                    data-testid="ppg-view-uniqueness"
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${ppgViewMode === 'uniqueness' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Exclusividade (palavras-chave únicas por PPG)"
                                >
                                    <UniqueIcon size={18} />
                                </button>
                            </div>
                        </div>

                        {ppgViewMode === 'uniqueness' && (
                            <div className="flex flex-col gap-3">
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="ppg-unique-metric-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Ordenar por:</label>
                                    <select
                                        id="ppg-unique-metric-select"
                                        value={uniqueMetric}
                                        onChange={(e) => setUniqueMetric(e.target.value)}
                                        className="block w-full sm:w-64 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value="unique_pct">% de exclusivas do PPG</option>
                                        <option value="unique_keywords">Nº de exclusivas</option>
                                    </select>
                                </div>
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="ppg-unique-limit-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Exibir Top:</label>
                                    <select
                                        id="ppg-unique-limit-select"
                                        value={uniqueLimit}
                                        onChange={(e) => setUniqueLimit(Number(e.target.value))}
                                        className="block w-full sm:w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value={10}>10</option>
                                        <option value={20}>20</option>
                                        <option value={30}>30</option>
                                        <option value={50}>50</option>
                                    </select>
                                </div>
                            </div>
                        )}

                        {ppgViewMode === 'chart' && (
                            <div className="flex flex-col gap-3">
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="ppg-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Selecionar PPG:</label>
                                    <select
                                        id="ppg-select"
                                        value={selectedPpgLabel}
                                        onChange={(e) => setSelectedPpgLabel(e.target.value)}
                                        className="block w-full sm:w-64 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        {keywordsByPpg.map((row, idx) => (
                                            <option key={idx} value={row.label}>{row.label}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="ppg-year-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Período:</label>
                                    <select
                                        id="ppg-year-select"
                                        value={selectedYearForPpg}
                                        onChange={(e) => setSelectedYearForPpg(e.target.value)}
                                        className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value="Geral">Geral</option>
                                        {keywordsByPpg.find(p => p.label === selectedPpgLabel) &&
                                            Object.keys(keywordsByPpg.find(p => p.label === selectedPpgLabel).years_data)
                                                .filter(y => y !== 'Geral')
                                                .sort((a, b) => b - a)
                                                .map(year => (
                                                    <option key={year} value={year}>{year}</option>
                                                ))
                                        }
                                    </select>
                                </div>
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="ppg-limit-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Exibir Top:</label>
                                    <select
                                        id="ppg-limit-select"
                                        value={ppgLimit}
                                        onChange={(e) => setPpgLimit(Number(e.target.value))}
                                        className="block w-full sm:w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value={5}>5</option>
                                        <option value={10}>10</option>
                                        <option value={20}>20</option>
                                        <option value={30}>30</option>
                                    </select>
                                </div>
                            </div>
                        )}
                    </div>
                    <ActionButtons
                        onCsv={() => {
                            exportToCSV([
                                ['Universidade', 'PPG', 'Sigla', 'Período', 'Principais Palavras-chave', 'Total de Palavras-Chave', 'Palavras-Chave Distintas (Geral)', 'Palavras-Chave Exclusivas (Geral)', '% Exclusivas do PPG (Geral)', '% do Vocabulário do Sistema (Geral)', 'Total de Trabalhos'],
                                ...sortedKeywordsByPpg.map(row => {
                                    const rowPeriodData = row.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0, total_keywords: 0 };
                                    return [row.universidade, row.ppg, row.sigla || 'N/A', selectedYearForPpg, rowPeriodData.top_keywords.slice(0, ppgLimit).map(k => k.palavra).join("; "), rowPeriodData.total_keywords || 0, row.distinct_keywords ?? 0, row.unique_keywords ?? 0, row.unique_pct ?? 0, row.system_unique_pct ?? 0, rowPeriodData.total_publications];
                                })
                            ], 'palavras_chave_por_ppg');
                        }}
                        onImage={() => exportToImage(ppgViewMode === 'table' ? 'table-keywords-ppg-container' : ppgViewMode === 'uniqueness' ? 'chart-keywords-ppg-uniqueness' : 'chart-keywords-ppg', 'palavras_chave_por_ppg')}
                    />
                </div>

                {ppgViewMode === 'table' ? (
                    <>
                    <div id="table-keywords-ppg-container" className="p-6 pb-0 bg-white">
                        <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4 items-center border-b border-gray-100 pb-4">
                            <div className="flex items-center gap-3">
                                <label htmlFor="ppg-table-year-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Período:</label>
                                <select
                                    id="ppg-table-year-select"
                                    value={selectedYearForPpg}
                                    onChange={(e) => setSelectedYearForPpg(e.target.value)}
                                    className="block w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                >
                                    <option value="Geral">Geral (Todos)</option>
                                    {([...new Set(keywordsByPpg.flatMap(p => Object.keys(p.years_data)))])
                                        .filter(y => y !== 'Geral')
                                        .sort((a, b) => b - a)
                                        .map(year => (
                                            <option key={year} value={year}>{year}</option>
                                        ))
                                    }
                                </select>
                            </div>
                            <div className="flex items-center gap-3">
                                <label htmlFor="ppg-table-limit-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Quantidade de palavras chave:</label>
                                <select
                                    id="ppg-table-limit-select"
                                    value={ppgLimit}
                                    onChange={(e) => setPpgLimit(Number(e.target.value))}
                                    className="block w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                >
                                    <option value={5}>5</option>
                                    <option value={10}>10</option>
                                    <option value={20}>20</option>
                                    <option value={30}>30</option>
                                </select>
                            </div>
                        </div>
                        <div id="table-keywords-ppg" data-testid="keywords-ppg-table" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Universidade / PPG</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave ({selectedYearForPpg})</th>
                                        <th
                                            aria-sort={ppgSort.key === 'total_keywords' ? (ppgSort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                                            className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200"
                                        >
                                            <button
                                                type="button"
                                                onClick={() => togglePpgSort('total_keywords')}
                                                data-testid="ppg-sort-total_keywords"
                                                className="inline-flex items-center gap-1 uppercase hover:text-gray-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded"
                                            >
                                                Total Palavras-Chave
                                                {ppgSort.key === 'total_keywords' && (
                                                    <span aria-hidden="true">{ppgSort.dir === 'asc' ? '▲' : '▼'}</span>
                                                )}
                                            </button>
                                        </th>
                                        {PPG_UNIQUENESS_COLUMNS.map((col, colIdx) => (
                                            <th
                                                key={col.key}
                                                aria-sort={ppgSort.key === col.key ? (ppgSort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                                                className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200"
                                            >
                                                <span className="relative inline-flex group">
                                                    <button
                                                        type="button"
                                                        onClick={() => togglePpgSort(col.key)}
                                                        data-testid={`ppg-sort-${col.key}`}
                                                        aria-describedby={`ppg-help-${col.key}`}
                                                        className="inline-flex items-center gap-1 uppercase hover:text-gray-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded"
                                                    >
                                                        {col.label}
                                                        <HelpIcon size={13} aria-hidden="true" data-testid={`ppg-help-icon-${col.key}`} className="shrink-0 text-gray-400 group-hover:text-blue-500 group-focus-within:text-blue-500" />
                                                        {ppgSort.key === col.key && (
                                                            <span aria-hidden="true">{ppgSort.dir === 'asc' ? '▲' : '▼'}</span>
                                                        )}
                                                    </button>
                                                    <span
                                                        id={`ppg-help-${col.key}`}
                                                        role="tooltip"
                                                        data-testid={`ppg-help-${col.key}`}
                                                        className={`pointer-events-none absolute top-full z-20 mt-2 w-56 rounded-md bg-gray-900 px-3 py-2 text-xs font-normal normal-case leading-snug tracking-normal text-white shadow-lg opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100 ${colIdx === PPG_UNIQUENESS_COLUMNS.length - 1 ? 'right-0' : 'left-1/2 -translate-x-1/2'}`}
                                                    >
                                                        {col.help}
                                                    </span>
                                                </span>
                                            </th>
                                        ))}
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {ppgPageRows.map((row) => {
                                        const periodData = row.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0 };
                                        return (
                                            <tr key={row.label} data-testid="keywords-ppg-row" className="hover:bg-gray-50">
                                                <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-gray-900 border border-gray-200">
                                                    {row.label}
                                                </td>
                                                <td className="px-6 py-4 text-sm text-gray-600 border border-gray-200">
                                                    {periodData.top_keywords.slice(0, ppgLimit).map(k => k.palavra).join("; ") || <span className="text-gray-400 italic">Sem dados para este período</span>}
                                                </td>
                                                <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {periodData.total_keywords || 0}
                                                </td>
                                                <td data-testid="ppg-distinct" className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {row.distinct_keywords ?? '—'}
                                                </td>
                                                <td data-testid="ppg-unique" className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {row.unique_keywords ?? '—'}
                                                </td>
                                                <td data-testid="ppg-unique-pct" className="px-6 py-4 whitespace-nowrap text-sm text-center font-semibold text-emerald-700 border border-gray-200">
                                                    {row.unique_pct != null ? `${row.unique_pct}%` : '—'}
                                                </td>
                                                <td data-testid="ppg-system-unique-pct" className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {row.system_unique_pct != null ? `${row.system_unique_pct}%` : '—'}
                                                </td>
                                                <td data-testid="ppg-total-publications" className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {periodData.total_publications}
                                                </td>
                                            </tr>
                                        );
                                    })}
                                </tbody>
                            </table>
                        </div>
                    </div>
                    <div className="px-6 pb-6" data-testid="keywords-ppg-pagination">
                        <Pagination
                            currentPage={ppgCurrentPage}
                            totalCount={sortedKeywordsByPpg.length}
                            pageSize={GROUP_TABLE_PAGE_SIZE}
                            onPageChange={setPpgPage}
                        />
                    </div>
                    </>
                ) : ppgViewMode === 'uniqueness' ? (
                    <KeywordsUniquenessChart />
                ) : (
                    <KeywordsByPpgChart />
                )}
            </div>

            {/* Nova seção: Palavras-chave por Ano */}
            <div className="bg-white rounded-lg shadow">
                <div className="p-6 border-b border-gray-200 flex justify-between items-start sm:flex-row flex-col gap-6">
                    <div className="flex sm:flex-row flex-col sm:items-start items-start gap-6 w-full">
                        <div className="flex items-center gap-4 shrink-0">
                            <h3 className="text-lg font-bold text-gray-900">Palavras-Chave por Ano</h3>
                            <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                                <button
                                    onClick={() => setYearViewMode('table')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${yearViewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Tabela"
                                >
                                    <TableIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setYearViewMode('chart')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${yearViewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Gráfico"
                                >
                                    <ChartIcon size={18} />
                                </button>
                            </div>
                        </div>
                        {yearViewMode === 'chart' && (
                            <div className="flex flex-col gap-3">
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="year-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Selecionar Ano:</label>
                                    <select
                                        id="year-select"
                                        value={selectedYear}
                                        onChange={(e) => setSelectedYear(e.target.value)}
                                        className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        {keywordsByYear.map((row, idx) => (
                                            <option key={idx} value={row.year}>{row.year}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="year-limit-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Exibir Top:</label>
                                    <select
                                        id="year-limit-select"
                                        value={yearLimit}
                                        onChange={(e) => setYearLimit(Number(e.target.value))}
                                        className="block w-full sm:w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value={5}>5</option>
                                        <option value={10}>10</option>
                                        <option value={20}>20</option>
                                        <option value={30}>30</option>
                                    </select>
                                </div>
                            </div>
                        )}
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Ano', 'Principais Palavras-chave', 'Total de Palavras-Chave', 'Total de Trabalhos'],
                            ...keywordsByYear.map(row => [row.year, row.top_keywords.slice(0, yearLimit).map(k => k.palavra).join("; "), row.total_keywords || 0, row.total_publications])
                        ], 'palavras_chave_por_ano')}
                        onImage={() => exportToImage(yearViewMode === 'table' ? 'table-keywords-year-container' : 'chart-keywords-year', 'palavras_chave_por_ano')}
                    />
                </div>

                {yearViewMode === 'table' ? (
                    <>
                    <div id="table-keywords-year-container" className="p-6 pb-0 bg-white">
                        <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4 items-center border-b border-gray-100 pb-4">
                            <div className="flex items-center gap-3">
                                <label htmlFor="year-table-limit-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Quantidade de palavras chave:</label>
                                <select
                                    id="year-table-limit-select"
                                    value={yearLimit}
                                    onChange={(e) => setYearLimit(Number(e.target.value))}
                                    className="block w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                >
                                    <option value={5}>5</option>
                                    <option value={10}>10</option>
                                    <option value={20}>20</option>
                                    <option value={30}>30</option>
                                </select>
                            </div>
                        </div>
                        <div id="table-keywords-year" data-testid="keywords-year-table" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Ano</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave Mais Frequentes</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Palavras-Chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {yearPageRows.map((row) => (
                                        <tr key={row.year} data-testid="keywords-year-row" className="hover:bg-gray-50">
                                            <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-gray-900 border border-gray-200">
                                                {row.year}
                                            </td>
                                            <td className="px-6 py-4 text-sm text-gray-600 border border-gray-200">
                                                {row.top_keywords.slice(0, yearLimit).map(k => k.palavra).join("; ") || <span className="text-gray-400 italic">Sem dados</span>}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_keywords || 0}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_publications}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                    <div className="px-6 pb-6" data-testid="keywords-year-pagination">
                        <Pagination
                            currentPage={yearCurrentPage}
                            totalCount={keywordsByYear.length}
                            pageSize={GROUP_TABLE_PAGE_SIZE}
                            onPageChange={setYearPage}
                        />
                    </div>
                    </>
                ) : (
                    <KeywordsByYearChart />
                )}
            </div>

            {/* Nova seção: Palavras-chave por Região */}
            <div className="bg-white rounded-lg shadow">
                <div className="p-6 border-b border-gray-200 flex justify-between items-start sm:flex-row flex-col gap-6">
                    <div className="flex sm:flex-row flex-col sm:items-start items-start gap-6 w-full">
                        <div className="flex items-center gap-4 shrink-0">
                            <h3 className="text-lg font-bold text-gray-900">Palavras-Chave por Região</h3>
                            <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                                <button
                                    onClick={() => setRegionViewMode('table')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${regionViewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Tabela"
                                >
                                    <TableIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setRegionViewMode('chart')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${regionViewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Gráfico Detalhado"
                                >
                                    <ChartIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setRegionViewMode('mosaic')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${regionViewMode === 'mosaic' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Mosaico (Top 5 por Região)"
                                >
                                    <div className="grid grid-cols-2 gap-0.5 transform scale-75">
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                    </div>
                                </button>
                            </div>
                        </div>
                        <div className="flex flex-col gap-3">
                            {/* Filtro de Ano para Mosaico e Tabela */}
                            {regionViewMode !== 'chart' && (
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="region-year-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Período:</label>
                                    <select
                                        id="region-year-select"
                                        value={selectedRegionYear}
                                        onChange={(e) => setSelectedRegionYear(e.target.value)}
                                        className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value="Geral">Geral (Todos)</option>
                                        {keywordsByYear.map(y => (
                                            <option key={y.year} value={y.year}>{y.year}</option>
                                        ))}
                                    </select>
                                </div>
                            )}

                            {regionViewMode === 'chart' && (
                                <>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="region-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Selecionar Região:</label>
                                        <select
                                            id="region-select"
                                            value={selectedRegion}
                                            onChange={(e) => setSelectedRegion(e.target.value)}
                                            className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            {["NORTE", "NORDESTE", "CENTRO-OESTE", "SUDESTE", "SUL"].map(region => (
                                                <option key={region} value={region}>{region}</option>
                                            ))}
                                        </select>
                                    </div>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="region-year-select-det" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Período:</label>
                                        <select
                                            id="region-year-select-det"
                                            value={selectedRegionYear}
                                            onChange={(e) => setSelectedRegionYear(e.target.value)}
                                            className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            <option value="Geral">Geral (Todos)</option>
                                            {keywordsByYear.map(y => (
                                                <option key={y.year} value={y.year}>{y.year}</option>
                                            ))}
                                        </select>
                                    </div>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="region-limit-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Exibir Top:</label>
                                        <select
                                            id="region-limit-select"
                                            value={regionLimit}
                                            onChange={(e) => setRegionLimit(Number(e.target.value))}
                                            className="block w-full sm:w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            <option value={5}>5</option>
                                            <option value={10}>10</option>
                                            <option value={20}>20</option>
                                            <option value={30}>30</option>
                                        </select>
                                    </div>
                                </>
                            )}
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Região', 'Principais Palavras-chave', 'Total Palavras-Chave', 'Total de Trabalhos'],
                            ...keywordsByRegion.map(row => [row.region, row.top_keywords.slice(0, regionLimit).map(k => k.palavra).join("; "), row.total_keywords || 0, row.total_publications])
                        ], 'palavras_chave_por_regiao')}
                        onImage={() => {
                            let elementId = 'chart-keywords-region';
                            if (regionViewMode === 'table') elementId = 'table-keywords-region-container';
                            if (regionViewMode === 'mosaic') elementId = 'mosaic-keywords-region';
                            exportToImage(elementId, 'palavras_chave_por_regiao');
                        }}
                    />
                </div>

                {regionViewMode === 'table' ? (
                    <div id="table-keywords-region-container" className="p-6 bg-white">
                        <div id="table-keywords-region" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Região</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave ({selectedRegionYear})</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Palavras-Chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {keywordsByRegion.map((row, idx) => (
                                        <tr key={idx} className="hover:bg-gray-50">
                                            <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-gray-900 border border-gray-200">
                                                {row.region}
                                            </td>
                                            <td className="px-6 py-4 text-sm text-gray-600 border border-gray-200">
                                                {row.top_keywords.slice(0, regionLimit).map(k => k.palavra).join("; ") || <span className="text-gray-400 italic">Sem dados</span>}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_keywords || 0}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_publications}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                ) : regionViewMode === 'chart' ? (
                    <KeywordsByRegionChart />
                ) : (
                    <KeywordsRegionMosaicView />
                )}
            </div>

            {/* Nova seção: Palavras-chave por Nota */}
            <div className="bg-white rounded-lg shadow">
                <div className="p-6 border-b border-gray-200 flex justify-between items-start sm:flex-row flex-col gap-6">
                    <div className="flex sm:flex-row flex-col sm:items-start items-start gap-6 w-full">
                        <div className="flex items-center gap-4 shrink-0">
                            <h3 className="text-lg font-bold text-gray-900">Palavras-Chave por Nota (3-7)</h3>
                            <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                                <button
                                    onClick={() => setGradeViewMode('table')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${gradeViewMode === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Tabela"
                                >
                                    <TableIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setGradeViewMode('chart')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${gradeViewMode === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Gráfico Detalhado"
                                >
                                    <ChartIcon size={18} />
                                </button>
                                <button
                                    onClick={() => setGradeViewMode('mosaic')}
                                    className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${gradeViewMode === 'mosaic' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                    title="Ver Mosaico (Top 5 por Nota)"
                                >
                                    <div className="grid grid-cols-2 gap-0.5 transform scale-75">
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                        <div className="w-2 h-2 bg-current rounded-[1px]"></div>
                                    </div>
                                </button>
                            </div>
                        </div>
                        <div className="flex flex-col gap-3">
                            {/* Filtro de Ano para Mosaico e Tabela */}
                            {gradeViewMode !== 'chart' && (
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="grade-year-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Período:</label>
                                    <select
                                        id="grade-year-select"
                                        value={selectedGradeYear}
                                        onChange={(e) => setSelectedGradeYear(e.target.value)}
                                        className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        <option value="Geral">Geral (Todos)</option>
                                        {keywordsByYear.map(y => (
                                            <option key={y.year} value={y.year}>{y.year}</option>
                                        ))}
                                    </select>
                                </div>
                            )}

                            {gradeViewMode === 'chart' && (
                                <>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="grade-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Selecionar Nota:</label>
                                        <select
                                            id="grade-select"
                                            value={selectedGrade}
                                            onChange={(e) => setSelectedGrade(e.target.value)}
                                            className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            {['7', '6', '5', '4', '3'].map(grade => (
                                                <option key={grade} value={grade}>Nota {grade}</option>
                                            ))}
                                        </select>
                                    </div>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="grade-year-select-det" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Período:</label>
                                        <select
                                            id="grade-year-select-det"
                                            value={selectedGradeYear}
                                            onChange={(e) => setSelectedGradeYear(e.target.value)}
                                            className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            <option value="Geral">Geral (Todos)</option>
                                            {keywordsByYear.map(y => (
                                                <option key={y.year} value={y.year}>{y.year}</option>
                                            ))}
                                        </select>
                                    </div>
                                    <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                        <label htmlFor="grade-limit-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Exibir Top:</label>
                                        <select
                                            id="grade-limit-select"
                                            value={gradeLimit}
                                            onChange={(e) => setGradeLimit(Number(e.target.value))}
                                            className="block w-full sm:w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                        >
                                            <option value={5}>5</option>
                                            <option value={10}>10</option>
                                            <option value={20}>20</option>
                                            <option value={30}>30</option>
                                        </select>
                                    </div>
                                </>
                            )}
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Nota CAPES', 'Principais Palavras-chave', 'Total Palavras-Chave', 'Total de Trabalhos'],
                            ...[...keywordsByGrade].reverse().map(row => [row.nota, row.top_keywords.slice(0, gradeLimit).map(k => k.palavra).join("; "), row.total_keywords || 0, row.total_publications])
                        ], 'palavras_chave_por_nota')}
                        onImage={() => {
                            let elementId = 'chart-keywords-grade';
                            if (gradeViewMode === 'table') elementId = 'table-keywords-grade-container';
                            if (gradeViewMode === 'mosaic') elementId = 'mosaic-keywords-grade';
                            exportToImage(elementId, 'palavras_chave_por_nota');
                        }}
                    />
                </div>

                {gradeViewMode === 'table' ? (
                    <div id="table-keywords-grade-container" className="p-6 bg-white">
                        <div id="table-keywords-grade" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Nota</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave ({selectedGradeYear})</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Palavras-Chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {[...keywordsByGrade].reverse().map((row, idx) => (
                                        <tr key={idx} className="hover:bg-gray-50">
                                            <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-gray-900 border border-gray-200">
                                                Nota {row.nota}
                                            </td>
                                            <td className="px-6 py-4 text-sm text-gray-600 border border-gray-200">
                                                {row.top_keywords.slice(0, gradeLimit).map(k => k.palavra).join("; ") || <span className="text-gray-400 italic">Sem dados</span>}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_keywords || 0}
                                            </td>
                                            <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                {row.total_publications}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                ) : gradeViewMode === 'chart' ? (
                    <KeywordsByGradeChart />
                ) : (
                    <KeywordsMosaicView />
                )}
            </div>
        </div>
    );
};

export default PalavrasChave;

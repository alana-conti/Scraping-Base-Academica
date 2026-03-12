import React, { useState, useEffect } from 'react';
import Card from './Card';
import Spinner from './Spinner';
import { getPpgTypesStats, getPpgYearsStats, getPpgMissingStats } from '../services/api';
import html2canvas from 'html2canvas';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LabelList, LineChart, Line, ScatterChart, Scatter, ZAxis, Cell } from 'recharts';
import { Table as TableIcon, BarChart3 as ChartIcon, BarChart2 as HistogramIcon, ChevronLeft, ChevronRight } from 'lucide-react';

const colors = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#14b8a6', '#0ea5e9', '#6366f1', '#a855f7', '#ec4899', '#f43f5e', '#8b5cf6', '#d946ef', '#10b981', '#3b82f6'];

const getColorClass = (value) => {
    if (value === 0 || value === '-' || value === undefined || value === null) return 'text-gray-400 font-medium';
    if (value <= 5) return 'text-emerald-600 font-semibold';
    if (value <= 20) return 'text-blue-600 font-semibold';
    if (value <= 50) return 'text-indigo-600 font-semibold';
    return 'text-purple-600 font-bold';
};

const getMissingColorClass = (value) => {
    if (value === 0 || value === '-' || value === undefined || value === null) return 'text-gray-400 font-medium';
    return 'text-emerald-600 font-semibold';
};

const DadosPPG = () => {
    const [loading, setLoading] = useState(true);
    const [typesData, setTypesData] = useState([]);
    const [yearsData, setYearsData] = useState([]);
    const [missingData, setMissingData] = useState([]);
    const [allYears, setAllYears] = useState([]);
    const [viewModeTypes, setViewModeTypes] = useState('table');
    const [currentSlideTypes, setCurrentSlideTypes] = useState(0);
    const [viewModeYears, setViewModeYears] = useState('table');

    useEffect(() => {
        const loadData = async () => {
            try {
                const [types, years, missing] = await Promise.all([
                    getPpgTypesStats(),
                    getPpgYearsStats(),
                    getPpgMissingStats()
                ]);

                setTypesData(types);
                setMissingData(missing);

                // Extract all unique years horizontally for the years table header
                const yearsSet = new Set();
                years.forEach(item => {
                    Object.keys(item.anos).forEach(year => yearsSet.add(parseInt(year)));
                });
                const sortedYears = Array.from(yearsSet).sort((a, b) => b - a);
                setAllYears(sortedYears);
                setYearsData(years);

            } catch (error) {
                console.error("Error fetching analytics data", error);
            } finally {
                setLoading(false);
            }
        };

        loadData();
    }, []);

    const exportToCSV = (data, filename) => {
        // Build CSV string
        const csvContent = data.map(row => Object.values(row).map(val => `"${val}"`).join(',')).join('\n');

        // Add BOM for Excel UTF-8 compatibility
        const blob = new Blob(["\ufeff", csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', `${filename}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const exportYearsCSV = () => {
        const header = ['Universidade', 'Ano de Criação', 'Programa de Pós-graduação', ...allYears];
        const rows = yearsData.map(row => {
            return [
                row.universidade,
                row.ano_criacao || '-',
                row.ppg,
                ...allYears.map(year => row.anos[year] ? row.anos[year].total : 0)
            ];
        });
        exportToCSV([header, ...rows], 'trabalhos_por_ano');
    };

    const exportToImage = async (elementId, filename) => {
        const element = document.getElementById(elementId);
        if (!element) return;

        try {
            // Guarda o estilo original
            const originalScrollLeft = element.scrollLeft;
            const originalOverflow = element.style.overflow;

            // Força a exibição para capturar tudo
            element.style.overflow = 'visible';

            const canvas = await html2canvas(element, {
                scale: 2,
                backgroundColor: '#ffffff',
                windowWidth: element.scrollWidth, // Usa a largura total do conteúdo
                width: element.scrollWidth
            });

            // Restaura o estilo
            element.style.overflow = originalOverflow;
            element.scrollLeft = originalScrollLeft;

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
                Baixar Imagem
            </button>
        </div>
    );

    const TypesChart = () => (
        <div id="chart-types" className="p-4 h-[500px] w-full bg-white flex flex-col items-center">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    layout="vertical"
                    data={typesData}
                    margin={{ top: 50, right: 50, left: 50, bottom: 40 }}
                >
                    <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                    <XAxis
                        type="number"
                        label={{ value: 'TOTAL DE TRABALHOS', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                    />
                    <YAxis
                        type="category"
                        dataKey="label"
                        width={120}
                        tick={{ fontSize: 10 }}
                        label={{ value: 'UNIVERSIDADES/PPGS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 120, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                    />
                    <Tooltip
                        contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                        cursor={{ fill: 'transparent' }}
                    />
                    <Legend wrapperStyle={{ paddingTop: '20px' }} />
                    <Bar dataKey="mestrado" name="Mestrado (Dissertações)" fill="#3b82f6" radius={[0, 4, 4, 0]} maxBarSize={40}>
                        <LabelList dataKey="mestrado" position="right" fill="#1e40af" fontSize={12} fontWeight="bold" />
                    </Bar>
                    <Bar dataKey="doutorado" name="Doutorado (Teses)" fill="#1e3a8a" radius={[0, 4, 4, 0]} maxBarSize={40}>
                        <LabelList dataKey="doutorado" position="right" fill="#1e3a8a" fontSize={12} fontWeight="bold" />
                    </Bar>
                </BarChart>
            </ResponsiveContainer>
        </div>
    );

    const getUniversityStats = () => {
        const stats = {};
        typesData.forEach(item => {
            if (!stats[item.universidade]) {
                stats[item.universidade] = { mestrado: 0, doutorado: 0 };
            }
            stats[item.universidade].mestrado += item.mestrado;
            stats[item.universidade].doutorado += item.doutorado;
        });
        return stats;
    };

    const UniversityHistogram = ({ type }) => {
        const uniStats = getUniversityStats();
        const values = Object.values(uniStats).map(v => v[type]);
        if (values.length === 0) return null;

        const maxVal = Math.max(...values);

        // Dynamic bin size calculation (striving for ~8 bins with "nice" numbers)
        const targetBins = 8;
        const rawBinSize = maxVal / targetBins;
        let binSize;

        if (rawBinSize <= 2) binSize = 2;
        else if (rawBinSize <= 5) binSize = 5;
        else if (rawBinSize <= 10) binSize = 10;
        else if (rawBinSize <= 20) binSize = 20;
        else if (rawBinSize <= 25) binSize = 25;
        else if (rawBinSize <= 50) binSize = 50;
        else if (rawBinSize <= 100) binSize = 100;
        else if (rawBinSize <= 150) binSize = 150;
        else if (rawBinSize <= 200) binSize = 200;
        else if (rawBinSize <= 250) binSize = 250;
        else if (rawBinSize <= 500) binSize = 500;
        else binSize = Math.ceil(rawBinSize / 100) * 100;

        const chartData = [];
        const uniEntries = Object.entries(uniStats);

        for (let i = 0; i <= maxVal; i += binSize) {
            const start = i;
            const end = i + binSize;

            // Filter universities that fall into this bin
            const matchingUnis = uniEntries
                .filter(([_, stats]) => stats[type] >= start && stats[type] < end)
                .map(([name, _]) => name)
                .sort();

            chartData.push({
                range: `${start}-${end - 1}`,
                count: matchingUnis.length,
                label: `Intervalo ${start}-${end - 1}`,
                universities: matchingUnis
            });
        }

        const title = type === 'mestrado' ? 'Distribuição de Universidades por Nº de Dissertações' : 'Distribuição de Universidades por Nº de Teses';
        const xAxisLabel = type === 'mestrado' ? 'Nº DE DISSERTAÇÕES' : 'Nº DE TESES';
        const barColor = type === 'mestrado' ? '#3b82f6' : '#1e3a8a';
        const labelColor = type === 'mestrado' ? '#1e40af' : '#1e3a8a';

        return (
            <div id={`histogram-university-${type}`} className="p-10 h-[500px] w-full bg-white flex flex-col items-center">
                <h4 className="font-bold text-gray-700 mb-8 text-center text-lg">{title}</h4>
                <ResponsiveContainer width="100%" height="90%">
                    <BarChart data={chartData} margin={{ top: 50, right: 30, left: 40, bottom: 60 }} barCategoryGap={0} barGap={0}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis
                            dataKey="range"
                            label={{ value: xAxisLabel, position: 'insideBottom', offset: -15, style: { fontSize: '12px', fontWeight: 'bold' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <YAxis
                            label={{ value: 'Nº DE UNIVERSIDADES', position: 'insideTopLeft', offset: 0, dy: -35, dx: 70, style: { fontSize: '12px', fontWeight: 'bold', textAnchor: 'middle' } }}
                            allowDecimals={false}
                        />
                        <Tooltip
                            cursor={{ fill: '#f3f4f6' }}
                            content={({ active, payload }) => {
                                if (active && payload && payload.length) {
                                    const { label, count, universities } = payload[0].payload;
                                    return (
                                        <div className="bg-white p-4 border border-gray-200 rounded-lg shadow-xl max-w-xs ring-1 ring-black ring-opacity-5">
                                            <p className="font-bold text-gray-900 border-b border-gray-100 pb-2 mb-2">{label}</p>
                                            <div className="space-y-1 mb-3">
                                                <p className="text-sm font-semibold" style={{ color: barColor }}>
                                                    Universidades: <span className="text-gray-700">{count}</span>
                                                </p>
                                            </div>
                                            {universities.length > 0 && (
                                                <div className="border-t border-gray-50 pt-2">
                                                    <p className="text-[11px] font-bold text-gray-400 uppercase mb-1">Lista de Instituições:</p>
                                                    <div className="max-h-32 overflow-y-auto pr-2 custom-scrollbar">
                                                        <ul className="text-[12px] text-gray-600 list-disc list-inside space-y-0.5">
                                                            {universities.map((uni, idx) => (
                                                                <li key={idx} className="leading-tight">{uni}</li>
                                                            ))}
                                                        </ul>
                                                    </div>
                                                </div>
                                            )}
                                        </div>
                                    );
                                }
                                return null;
                            }}
                        />
                        <Bar dataKey="count" fill={barColor} stroke="#fff" strokeWidth={1} radius={[0, 0, 0, 0]}>
                            <LabelList dataKey="count" position="top" fill={labelColor} fontSize={13} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const UniversityAgeScatterPlot = ({ type = 'total' }) => {
        const currentYear = 2024;
        const scatterData = yearsData.map(item => {
            const age = item.ano_criacao ? currentYear - item.ano_criacao : 0;
            let val = 0;
            if (type === 'total') {
                Object.values(item.anos).forEach(yearData => {
                    val += (yearData.total || 0);
                });
            } else {
                Object.values(item.anos).forEach(yearData => {
                    val += (yearData[type] || 0);
                });
            }
            return {
                name: item.universidade,
                ppg: item.ppg,
                age: age,
                value: val,
                label: `${item.universidade} (${item.ppg})`
            };
        }).filter(d => d.age > 0 && d.value > 0);

        const titleMap = {
            total: 'Produção Total',
            mestrado: 'Produção de Dissertações',
            doutorado: 'Produção de Teses'
        };

        const labelMap = {
            total: 'Trabalhos',
            mestrado: 'Dissertações',
            doutorado: 'Teses'
        };

        const idMap = {
            total: 'chart-scatter-age-total',
            mestrado: 'chart-scatter-age-mestrado',
            doutorado: 'chart-scatter-age-doutorado'
        };

        return (
            <div id={idMap[type]} className="p-10 h-[500px] w-full bg-white flex flex-col items-center">
                <h4 className="font-bold text-gray-700 mb-8 text-center text-lg">Relação Idade da Universidade vs. {titleMap[type]}</h4>
                <ResponsiveContainer width="100%" height="90%">
                    <ScatterChart margin={{ top: 50, right: 50, bottom: 60, left: 40 }}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis
                            type="number"
                            dataKey="age"
                            name="Idade"
                            unit=" anos"
                            label={{ value: 'Idade da Universidade (Anos)', position: 'insideBottom', offset: -15, style: { fontSize: '11px', fontWeight: 'bold' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <YAxis
                            type="number"
                            dataKey="value"
                            name={labelMap[type]}
                            label={{ value: `Quantidade de ${labelMap[type]}`, position: 'insideTopLeft', offset: 0, dy: -35, dx: 70, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <ZAxis type="category" dataKey="name" name="Universidade" />
                        <Tooltip
                            cursor={{ strokeDasharray: '3 3' }}
                            content={({ active, payload }) => {
                                if (active && payload && payload.length) {
                                    const data = payload[0].payload;
                                    return (
                                        <div className="bg-white p-4 border border-gray-200 rounded-lg shadow-xl max-w-xs transition-all animate-in fade-in zoom-in duration-200">
                                            <p className="font-bold text-blue-900 border-b border-gray-100 pb-2 mb-2 line-clamp-2">{data.name}</p>
                                            <div className="space-y-1.5">
                                                <p className="text-[12px] text-gray-500 font-medium">PPG: <span className="text-gray-900">{data.ppg}</span></p>
                                                <div className="flex justify-between gap-4 pt-1">
                                                    <div>
                                                        <p className="text-[10px] text-gray-400 uppercase font-bold">Idade</p>
                                                        <p className="text-sm font-bold text-gray-700">{data.age} anos</p>
                                                    </div>
                                                    <div>
                                                        <p className="text-[10px] text-gray-400 uppercase font-bold text-right">{labelMap[type]}</p>
                                                        <p className="text-sm font-bold text-blue-600 text-right">{data.value}</p>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    );
                                }
                                return null;
                            }}
                        />
                        <Scatter name={titleMap[type]} data={scatterData} fill="#3b82f6">
                            {scatterData.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={colors[index % colors.length]} fillOpacity={0.7} strokeWidth={1} stroke={colors[index % colors.length]} />
                            ))}
                        </Scatter>
                        {/* Trend Line */}
                        {(() => {
                            if (scatterData.length < 2) return null;
                            const n = scatterData.length;
                            const sumX = scatterData.reduce((acc, d) => acc + d.age, 0);
                            const sumY = scatterData.reduce((acc, d) => acc + d.value, 0);
                            const sumXY = scatterData.reduce((acc, d) => acc + (d.age * d.value), 0);
                            const sumX2 = scatterData.reduce((acc, d) => acc + (d.age * d.age), 0);

                            const slope = (n * sumXY - sumX * sumY) / (n * sumX2 - sumX * sumX);
                            const intercept = (sumY - slope * sumX) / n;

                            const minX = Math.min(...scatterData.map(d => d.age));
                            const maxX = Math.max(...scatterData.map(d => d.age));

                            const trendData = [
                                { age: minX, value: slope * minX + intercept },
                                { age: maxX, value: slope * maxX + intercept }
                            ];

                            return (
                                <Scatter
                                    name="Linha de Tendência"
                                    data={trendData}
                                    line={{ stroke: '#ef4444', strokeWidth: 2, strokeDasharray: '5 5' }}
                                    shape={() => null}
                                    legendType="none"
                                    tooltipType="none"
                                />
                            );
                        })()}
                    </ScatterChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const YearsChart = () => {
        const [currentSlide, setCurrentSlide] = useState(0);
        const [hiddenPpgs, setHiddenPpgs] = useState(new Set());

        const handleLegendClick = (o) => {
            const { dataKey } = o;
            setHiddenPpgs(prev => {
                const next = new Set(prev);
                if (next.has(dataKey)) {
                    next.delete(dataKey);
                } else {
                    next.add(dataKey);
                }
                return next;
            });
        };

        const renderLegendText = (value, entry) => {
            const isHidden = hiddenPpgs.has(entry.dataKey);
            return (
                <span style={{
                    color: isHidden ? '#cbd5e1' : '#475569',
                    cursor: 'pointer',
                    fontWeight: isHidden ? 'normal' : '500',
                    transition: 'color 0.2s'
                }}>
                    {value}
                </span>
            );
        };

        const ppgKeys = Array.from(new Set(yearsData.map(row => row.label || `${row.universidade}/${row.ppg}`)));

        // Generate full sequence of years starting from 1995 for a better timeline perspective
        const maxYear = allYears.length > 0 ? Math.max(...allYears) : new Date().getFullYear();
        const startYear = 1995;
        const chronologicalYears = [];
        for (let y = startYear; y <= maxYear; y++) {
            chronologicalYears.push(y);
        }

        // Chart 0: Total
        const chartDataTotal = chronologicalYears.map(year => {
            let mestrado = 0;
            let doutorado = 0;
            yearsData.forEach(row => {
                if (row.anos[year]) {
                    mestrado += row.anos[year].mestrado || 0;
                    doutorado += row.anos[year].doutorado || 0;
                }
            });
            return { name: year, mestrado, doutorado };
        });

        const CustomTooltipTotal = ({ active, payload, label }) => {
            if (active && payload && payload.length) {
                const mestrado = payload.find(p => p.dataKey === 'mestrado')?.value || 0;
                const doutorado = payload.find(p => p.dataKey === 'doutorado')?.value || 0;
                return (
                    <div className="bg-white p-3 border border-gray-200 rounded shadow-sm z-50">
                        <p className="font-bold text-gray-800 mb-2">Ano: {label}</p>
                        <p className="text-sm text-blue-500">Mestrado (Dissertações): {mestrado}</p>
                        <p className="text-sm text-blue-900">Doutorado (Teses): {doutorado}</p>
                        <p className="text-sm font-bold text-gray-700 mt-1 pb-1 border-t border-gray-100">Total: {mestrado + doutorado}</p>
                    </div>
                );
            }
            return null;
        };

        // Chart 1: Teses (Doutorado)
        const chartDataTeses = chronologicalYears.map(year => {
            const dataPoint = { name: year };
            yearsData.forEach(row => {
                const key = row.label || `${row.universidade}/${row.ppg}`;
                dataPoint[key] = row.anos[year]?.doutorado || 0;
            });
            return dataPoint;
        });

        // Chart 2: Dissertações (Mestrado)
        const chartDataDissertacoes = chronologicalYears.map(year => {
            const dataPoint = { name: year };
            yearsData.forEach(row => {
                const key = row.label || `${row.universidade}/${row.ppg}`;
                dataPoint[key] = row.anos[year]?.mestrado || 0;
            });
            return dataPoint;
        });

        const activePpgKeysTeses = ppgKeys.filter(key =>
            chartDataTeses.some(point => point[key] > 0)
        );

        const activePpgKeysDissertacoes = ppgKeys.filter(key =>
            chartDataDissertacoes.some(point => point[key] > 0)
        );

        const nextSlide = () => setCurrentSlide((prev) => (prev + 1) % 3);
        const prevSlide = () => setCurrentSlide((prev) => (prev - 1 + 3) % 3);

        const renderChart = () => {
            if (currentSlide === 0) {
                return (
                    <div className="h-full w-full flex flex-col items-center pb-6">
                        <h4 className="font-semibold text-gray-700 mb-4 text-center">Evolução da Produção de Teses e Dissertações de Todos os PPGs</h4>
                        <ResponsiveContainer width="100%" height="85%">
                            <LineChart data={chartDataTotal} margin={{ top: 50, right: 30, left: 40, bottom: 50 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    interval={0}
                                    tick={{ fontSize: 9 }}
                                    label={{ value: 'ANOS', position: 'insideBottom', offset: -10, style: { fontSize: '11px', fontWeight: 'bold' } }}
                                />
                                <YAxis
                                    label={{ value: 'TOTAL DE TRABALHOS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 60, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                                />
                                <Tooltip content={<CustomTooltipTotal />} cursor={{ fill: 'transparent' }} />
                                <Legend wrapperStyle={{ paddingTop: '20px' }} />
                                <Line type="monotone" dataKey="mestrado" name="Mestrado (Dissertações)" stroke="#3b82f6" strokeWidth={3} activeDot={{ r: 8 }} />
                                <Line type="monotone" dataKey="doutorado" name="Doutorado (Teses)" stroke="#1e3a8a" strokeWidth={3} activeDot={{ r: 8 }} />
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                );
            } else if (currentSlide === 1) {
                return (
                    <div className="h-full w-full flex flex-col items-center pb-6">
                        <h4 className="font-semibold text-gray-700 mb-4 text-center">Evolução da Produção de Teses por PPG</h4>
                        <ResponsiveContainer width="100%" height="85%">
                            <LineChart data={chartDataTeses} margin={{ top: 50, right: 30, left: 40, bottom: 50 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    interval={0}
                                    tick={{ fontSize: 9 }}
                                    label={{ value: 'ANOS', position: 'insideBottom', offset: -10, style: { fontSize: '11px', fontWeight: 'bold' } }}
                                />
                                <YAxis
                                    label={{ value: 'TOTAL DE TESES', position: 'insideTopLeft', offset: 0, dy: -35, dx: 60, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                                />
                                <Tooltip contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', zIndex: 1000 }} />
                                <Legend
                                    wrapperStyle={{ fontSize: '11px', paddingTop: '20px' }}
                                    onClick={handleLegendClick}
                                    formatter={renderLegendText}
                                />
                                {activePpgKeysTeses.map((key, idx) => (
                                    <Line
                                        key={key}
                                        type="monotone"
                                        dataKey={key}
                                        name={key}
                                        stroke={colors[idx % colors.length]}
                                        strokeWidth={2}
                                        activeDot={{ r: 6 }}
                                        hide={hiddenPpgs.has(key)}
                                    />
                                ))}
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                );
            } else {
                return (
                    <div className="h-full w-full flex flex-col items-center pb-6">
                        <h4 className="font-semibold text-gray-700 mb-4 text-center">Evolução da Produção de Dissertações por PPG</h4>
                        <ResponsiveContainer width="100%" height="85%">
                            <LineChart data={chartDataDissertacoes} margin={{ top: 50, right: 30, left: 40, bottom: 50 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    interval={0}
                                    tick={{ fontSize: 9 }}
                                    label={{ value: 'ANOS', position: 'insideBottom', offset: -10, style: { fontSize: '11px', fontWeight: 'bold' } }}
                                />
                                <YAxis
                                    label={{ value: 'TOTAL DE DISSERTAÇÕES', position: 'insideTopLeft', offset: 0, dy: -35, dx: 60, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                                />
                                <Tooltip contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', zIndex: 1000 }} />
                                <Legend
                                    wrapperStyle={{ fontSize: '11px', paddingTop: '20px' }}
                                    onClick={handleLegendClick}
                                    formatter={renderLegendText}
                                />
                                {activePpgKeysDissertacoes.map((key, idx) => (
                                    <Line
                                        key={key}
                                        type="monotone"
                                        dataKey={key}
                                        name={key}
                                        stroke={colors[idx % colors.length]}
                                        strokeWidth={2}
                                        activeDot={{ r: 6 }}
                                        hide={hiddenPpgs.has(key)}
                                    />
                                ))}
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                );
            }
        };

        return (
            <div id="chart-years" className="p-4 h-[650px] w-full bg-white relative group">
                <button
                    onClick={prevSlide}
                    className="absolute left-4 top-1/2 -translate-y-1/2 z-10 p-2 bg-gray-100/80 hover:bg-gray-200 text-gray-700 rounded-full shadow-md transition-opacity"
                    title="Gráfico Anterior"
                    data-html2canvas-ignore
                >
                    <ChevronLeft size={24} />
                </button>

                <div className="h-full w-full px-12">
                    {renderChart()}
                </div>

                <button
                    onClick={nextSlide}
                    className="absolute right-4 top-1/2 -translate-y-1/2 z-10 p-2 bg-gray-100/80 hover:bg-gray-200 text-gray-700 rounded-full shadow-md transition-opacity"
                    title="Próximo Gráfico"
                    data-html2canvas-ignore
                >
                    <ChevronRight size={24} />
                </button>

                <div className="absolute bottom-4 left-1/2 -translate-x-1/2 flex space-x-2" data-html2canvas-ignore>
                    {[0, 1, 2].map((idx) => (
                        <div key={idx} className={`h-2 w-2 rounded-full ${currentSlide === idx ? 'bg-blue-600' : 'bg-gray-300'}`}></div>
                    ))}
                </div>
            </div>
        );
    };

    if (loading) {
        return (
            <Card title="Dados dos Programas de Pós-Graduação (PPGs)">
                <div className="flex justify-center items-center h-64">
                    <Spinner />
                </div>
            </Card>
        );
    }

    return (
        <div className="space-y-6">
            <div className="bg-white rounded-lg shadow mb-8">
                <div className="p-6 border-b border-gray-200 flex justify-between items-center">
                    <div className="flex items-center gap-4">
                        <h3 className="text-lg font-bold text-gray-900">Trabalhos por PPG</h3>
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                            <button
                                onClick={() => setViewModeTypes('table')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeTypes === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Tabela"
                            >
                                <TableIcon size={18} />
                            </button>
                            <button
                                onClick={() => setViewModeTypes('chart')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeTypes === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Gráficos"
                            >
                                <ChartIcon size={18} />
                            </button>
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={() => {
                            if (viewModeTypes === 'table' || (viewModeTypes === 'chart' && currentSlideTypes === 0)) {
                                exportToCSV([
                                    ['Universidade', 'Programa de Pós-graduação', 'Mestrado (Dissertações)', 'Doutorado (Teses)', 'Total'],
                                    ...typesData.map(row => [row.universidade, row.ppg, row.mestrado, row.doutorado, row.total])
                                ], 'tipos_trabalhos_ppg');
                            } else if (viewModeTypes === 'chart' && currentSlideTypes >= 3) {
                                const currentYear = 2024;
                                const type = currentSlideTypes === 3 ? 'total' : (currentSlideTypes === 4 ? 'mestrado' : 'doutorado');
                                const label = currentSlideTypes === 3 ? 'Total de Trabalhos' : (currentSlideTypes === 4 ? 'Dissertações' : 'Teses');
                                const csvData = [['Universidade', 'PPG', 'Ano Criação', 'Idade (Anos)', label]];
                                yearsData.forEach(item => {
                                    let val = 0;
                                    if (type === 'total') {
                                        Object.values(item.anos).forEach(y => val += (y.total || 0));
                                    } else {
                                        Object.values(item.anos).forEach(y => val += (y[type] || 0));
                                    }
                                    csvData.push([
                                        item.universidade,
                                        item.ppg,
                                        item.ano_criacao || '-',
                                        item.ano_criacao ? currentYear - item.ano_criacao : '-',
                                        val
                                    ]);
                                });
                                exportToCSV(csvData, `idade_vs_producao_${type}`);
                            } else {
                                const type = currentSlideTypes === 1 ? 'mestrado' : 'doutorado';
                                const uniStats = getUniversityStats();
                                const csvData = [['Universidade', type === 'mestrado' ? 'Dissertações' : 'Teses']];
                                Object.entries(uniStats).forEach(([uni, stats]) => {
                                    csvData.push([uni, stats[type]]);
                                });
                                exportToCSV(csvData, `distribuicao_universidades_${type}`);
                            }
                        }}
                        onImage={() => {
                            let elementId = 'table-types';
                            if (viewModeTypes === 'chart') {
                                if (currentSlideTypes === 0) elementId = 'chart-types';
                                else if (currentSlideTypes === 1) elementId = 'histogram-university-mestrado';
                                else if (currentSlideTypes === 2) elementId = 'histogram-university-doutorado';
                                else if (currentSlideTypes === 3) elementId = 'chart-scatter-age-total';
                                else if (currentSlideTypes === 4) elementId = 'chart-scatter-age-mestrado';
                                else if (currentSlideTypes === 5) elementId = 'chart-scatter-age-doutorado';
                            }
                            exportToImage(elementId, `tipos_trabalhos_${viewModeTypes}_slide_${currentSlideTypes}`);
                        }}
                    />
                </div>
                {viewModeTypes === 'table' && (
                    <div id="table-types" className="overflow-x-auto p-6 bg-white">
                        <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Universidade</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Programa de Pós-graduação</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Mestrado (Dissertações)</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Doutorado (Teses)</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {typesData.map((row, idx) => (
                                    <tr key={idx} className="hover:bg-gray-50">
                                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 border border-gray-200">{row.universidade}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 border border-gray-200">{row.ppg}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">{row.mestrado}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">{row.doutorado}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">{row.total}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
                {viewModeTypes === 'chart' && (
                    <div className="relative group">
                        <button
                            onClick={() => setCurrentSlideTypes(prev => (prev - 1 + 6) % 6)}
                            className="absolute left-2 top-1/2 -translate-y-1/2 z-10 p-2 bg-white/80 hover:bg-white rounded-full shadow-md text-gray-700 transition-all opacity-0 group-hover:opacity-100"
                            title="Anterior"
                            data-html2canvas-ignore
                        >
                            <ChevronLeft size={24} />
                        </button>

                        <div className="w-full">
                            {currentSlideTypes === 0 && <TypesChart />}
                            {currentSlideTypes === 1 && <UniversityHistogram type="mestrado" />}
                            {currentSlideTypes === 2 && <UniversityHistogram type="doutorado" />}
                            {currentSlideTypes === 3 && <UniversityAgeScatterPlot type="total" />}
                            {currentSlideTypes === 4 && <UniversityAgeScatterPlot type="mestrado" />}
                            {currentSlideTypes === 5 && <UniversityAgeScatterPlot type="doutorado" />}
                        </div>

                        <button
                            onClick={() => setCurrentSlideTypes(prev => (prev + 1) % 6)}
                            className="absolute right-2 top-1/2 -translate-y-1/2 z-10 p-2 bg-white/80 hover:bg-white rounded-full shadow-md text-gray-700 transition-all opacity-0 group-hover:opacity-100"
                            title="Próximo"
                            data-html2canvas-ignore
                        >
                            <ChevronRight size={24} />
                        </button>

                        {/* Slide Indicators */}
                        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 flex gap-2" data-html2canvas-ignore>
                            {[0, 1, 2, 3, 4, 5].map((idx) => (
                                <button
                                    key={idx}
                                    onClick={() => setCurrentSlideTypes(idx)}
                                    className={`w-2 h-2 rounded-full transition-all ${currentSlideTypes === idx ? 'bg-blue-600 w-4' : 'bg-gray-300 hover:bg-gray-400'}`}
                                />
                            ))}
                        </div>
                    </div>
                )}
            </div>

            <div className="bg-white rounded-lg shadow mb-8">
                <div className="p-6 border-b border-gray-200 flex justify-between items-center">
                    <div className="flex items-center gap-4">
                        <h3 className="text-lg font-bold text-gray-900">Trabalhos por Ano</h3>
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                            <button
                                onClick={() => setViewModeYears('table')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeYears === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Tabela"
                            >
                                <TableIcon size={18} />
                            </button>
                            <button
                                onClick={() => setViewModeYears('chart')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeYears === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Gráfico"
                            >
                                <ChartIcon size={18} />
                            </button>
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={exportYearsCSV}
                        onImage={() => exportToImage(viewModeYears === 'table' ? 'table-years' : 'chart-years', 'trabalhos_por_ano')}
                    />
                </div>
                {viewModeYears === 'table' ? (
                    <div id="table-years" className="overflow-x-auto p-6 bg-white">
                        <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">Universidade</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">Ano de Criação</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">Programa de Pós-graduação</th>
                                    {allYears.map(year => (
                                        <th key={year} className="px-4 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider">
                                            {year}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {yearsData.map((row, idx) => (
                                    <tr key={idx} className="hover:bg-gray-50">
                                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 border-r border-gray-200">{row.universidade}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border-r border-gray-200">{row.ano_criacao || '-'}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 border-r border-gray-200">{row.ppg}</td>
                                        {allYears.map(year => (
                                            <td key={year} className="px-4 py-4 whitespace-nowrap text-sm text-center text-gray-500">
                                                {row.anos[year] ? row.anos[year].total : '-'}
                                            </td>
                                        ))}
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                ) : (
                    <YearsChart />
                )}
            </div>

            <div className="bg-white rounded-lg shadow mb-8">
                <div className="p-6 border-b border-gray-200 flex justify-between items-center">
                    <h3 className="text-lg font-bold text-gray-900">Dados Faltantes por PPG (N/A)</h3>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Universidade', 'Programa de Pós-graduação', 'Sem Resumo', 'Sem Palavras-chave', 'Sem Tipo Doc', 'Sem Autor', 'Sem Título', 'Sem Orientador', 'Sem Coorientador', 'Sem Referência', 'Sem Assuntos', 'Sem PDF', 'Sem Ano'],
                            ...missingData.map(row => [row.universidade, row.ppg, row.falta_resumo, row.falta_palavras_chave, row.falta_tipo_documento, row.falta_autor, row.falta_titulo, row.falta_orientador, row.falta_coorientador, row.falta_referencia, row.falta_assuntos, row.falta_link_pdf, row.falta_ano])
                        ], 'dados_faltantes_ppg')}
                        onImage={() => exportToImage('table-missing', 'dados_faltantes_ppg')}
                    />
                </div>
                <div id="table-missing" className="overflow-x-auto p-6">
                    <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                        <thead className="bg-gray-50">
                            <tr>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Universidade</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Programa de Pós-graduação</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Resumo</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Palavras-chave</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Tipo Doc</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Autor</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Título</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Orientador</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Coorientador</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Referência</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Assuntos</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem PDF</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sem Ano</th>
                            </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                            {missingData.map((row, idx) => (
                                <tr key={idx} className="hover:bg-gray-50">
                                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{row.universidade}</td>
                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{row.ppg}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_resumo)}`}>{row.falta_resumo}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_palavras_chave)}`}>{row.falta_palavras_chave}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_tipo_documento)}`}>{row.falta_tipo_documento}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_autor)}`}>{row.falta_autor}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_titulo)}`}>{row.falta_titulo}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_orientador)}`}>{row.falta_orientador}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_coorientador)}`}>{row.falta_coorientador}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_referencia)}`}>{row.falta_referencia}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_assuntos)}`}>{row.falta_assuntos}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_link_pdf)}`}>{row.falta_link_pdf}</td>
                                    <td className={`px-6 py-4 whitespace-nowrap text-sm text-center ${getMissingColorClass(row.falta_ano)}`}>{row.falta_ano}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
};

export default DadosPPG;

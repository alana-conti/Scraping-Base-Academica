import React, { useState, useEffect, useMemo } from 'react';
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

const DadosPPG = ({ filters, refreshKey }) => {

    const [loading, setLoading] = useState(true);
    const [rawTypesData, setRawTypesData] = useState([]);
    const [rawYearsData, setRawYearsData] = useState([]);
    const [rawMissingData, setRawMissingData] = useState([]);

    // Filtros aplicados via useMemo para performance com segurança
    const typesData = useMemo(() => {
        if (!Array.isArray(rawTypesData)) return [];
        return rawTypesData.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawTypesData, filters]);

    const yearsData = useMemo(() => {
        if (!Array.isArray(rawYearsData)) return [];
        return rawYearsData.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawYearsData, filters]);

    const missingData = useMemo(() => {
        if (!Array.isArray(rawMissingData)) return [];
        return rawMissingData.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawMissingData, filters]);


    const [allYears, setAllYears] = useState([]);
    const [viewModeTypes, setViewModeTypes] = useState('table');
    const [currentSlideTypes, setCurrentSlideTypes] = useState(0);
    const [viewModeYears, setViewModeYears] = useState('table');
    const [viewModeMissing, setViewModeMissing] = useState('table');

    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                // Carrega dados de forma independente para evitar que uma falha bloqueie tudo
                getPpgTypesStats().then(setRawTypesData).catch(e => console.error("Erro ao carregar tipos:", e));
                
                getPpgYearsStats().then(years => {
                    setRawYearsData(years);
                    const yearsSet = new Set();
                    years.forEach(item => {
                        Object.keys(item.anos).forEach(year => yearsSet.add(parseInt(year)));
                    });
                    const sortedYears = Array.from(yearsSet).sort((a, b) => b - a);
                    setAllYears(sortedYears);
                }).catch(e => console.error("Erro ao carregar anos:", e));

                getPpgMissingStats().then(setRawMissingData).catch(e => console.error("Erro ao carregar dados faltantes:", e));

            } catch (error) {
                console.error("Error in dashboard initialization", error);
            } finally {
                // Pequeno delay para garantir que o loading não pisque se os dados vierem muito rápido ou houver eco
                setTimeout(() => setLoading(false), 500);
            }
        };

        fetchData();
    }, [refreshKey]);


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
        const header = ['Universidade', 'PPG', 'Ano de Criação', ...allYears];
        const rows = yearsData.map(row => {
            return [
                row.universidade,
                row.sigla || row.ppg,
                row.ano_criacao || '-',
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
                scale: 3,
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
                Baixar Gráfico
            </button>
        </div>
    );

    const TypesChart = () => (
        <div id="chart-types" className="p-4 h-[1000px] w-full bg-white flex flex-col items-center">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    layout="vertical"
                    data={typesData}
                    margin={{ top: 50, right: 100, left: -40, bottom: 40 }}
                >
                    <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                    <XAxis
                        type="number"
                        label={{ value: 'TOTAL DE TRABALHOS', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                    />
                    <YAxis
                        type="category"
                        dataKey="label"
                        width={250}
                        tick={{ fontSize: 10 }}
                        label={{ value: 'UNIVERSIDADES/PPGS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 250, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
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

    const MissingDataChart = () => {
        const chartData = missingData.map(row => ({
            name: row.sigla || row.ppg,
            label: `${row.universidade}/${row.sigla || row.ppg}`,
            completas: row.completas,
            incompletas: row.total - row.completas,
            total: row.total
        }));
        
        return (
            <div id="chart-missing" className="p-4 h-[1200px] w-full bg-white flex flex-col items-center">
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        layout="vertical"
                        data={chartData}
                        margin={{ top: 50, right: 100, left: -40, bottom: 40 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                        <XAxis 
                            type="number" 
                            label={{ value: 'QUANTIDADE DE TRABALHOS', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                        />
                        <YAxis 
                            type="category" 
                            dataKey="label" 
                            width={250} 
                            tick={{ fontSize: 10 }}
                            label={{ value: 'PPGS POR UNIVERSIDADE', position: 'insideTopLeft', offset: 0, dy: -35, dx: 250, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                        />
                        <Tooltip 
                            contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #e2e8f0' }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Legend wrapperStyle={{ paddingTop: '20px' }} />
                        <Bar dataKey="completas" name="Dados Completos" fill="#10b981" radius={[0, 4, 4, 0]} maxBarSize={30}>
                            <LabelList dataKey="completas" position="right" fill="#065f46" fontSize={11} fontWeight="bold" />
                        </Bar>
                        <Bar dataKey="incompletas" name="Dados Incompletos" fill="#f59e0b" radius={[0, 4, 4, 0]} maxBarSize={30}>
                            <LabelList dataKey="incompletas" position="right" fill="#92400e" fontSize={11} fontWeight="bold" />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const calculateStats = (values) => {
        if (!values || values.length === 0) return { mean: 0, median: 0, mode: 0 };
        const sum = values.reduce((a, b) => a + b, 0);
        const mean = (sum / values.length).toFixed(2);
        const sorted = [...values].sort((a, b) => a - b);
        const mid = Math.floor(sorted.length / 2);
        const median = sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;

        // Simple discrete mode as fallback
        const freq = {};
        let maxFreq = 0;
        values.forEach(v => {
            freq[v] = (freq[v] || 0) + 1;
            if (freq[v] > maxFreq) maxFreq = freq[v];
        });
        const modes = Object.keys(freq).filter(k => freq[k] === maxFreq).map(Number);
        const mode = modes.length === values.length ? 'N/A' : (modes.length > 3 ? modes.slice(0, 3).join(', ') + '...' : modes.join(', '));

        return { mean, median, mode };
    };

    const calculateGroupedModeCzuber = (chartData, binSize) => {
        if (!chartData || chartData.length === 0) return '0';

        // Find modal class (highest count)
        let modalIndex = 0;
        let fm = -1;

        chartData.forEach((bin, idx) => {
            if (bin.count > fm) {
                fm = bin.count;
                modalIndex = idx;
            }
        });

        if (fm === 0) return '0';

        const Li = parseInt(chartData[modalIndex].range.split('-')[0]);
        const fm_prev = modalIndex > 0 ? chartData[modalIndex - 1].count : 0;
        const fm_next = modalIndex < chartData.length - 1 ? chartData[modalIndex + 1].count : 0;

        const delta1 = fm - fm_prev;
        const delta2 = fm - fm_next;

        if (delta1 + delta2 === 0) return Li.toString();

        const modeValue = Li + (delta1 / (delta1 + delta2)) * binSize;
        return modeValue.toFixed(1);
    };

    const getUniversityStats = () => {
        const stats = {};
        typesData.forEach(item => {
            if (!stats[item.universidade]) {
                stats[item.universidade] = { mestrado: 0, doutorado: 0, oferta_doutorado: false };
            }
            stats[item.universidade].mestrado += item.mestrado;
            stats[item.universidade].doutorado += item.doutorado;
            if (item.oferta && item.oferta.toLowerCase().includes('doutorado')) {
                stats[item.universidade].oferta_doutorado = true;
            }
        });
        return stats;
    };

    const UniversityHistogram = ({ type }) => {
        const uniStats = getUniversityStats();
        // Filter: only universities offering the given program type (or with active publications)
        const filteredStats = Object.values(uniStats).filter(v => type === 'mestrado' ? v.mestrado > 0 : (v.oferta_doutorado || v.doutorado > 0));
        const values = filteredStats.map(v => v[type]);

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

            // Filter universities that fall into this bin AND offer this type of program
            const matchingUnis = Object.entries(uniStats)
                .filter(([_, stats]) => (type === 'mestrado' ? stats.mestrado > 0 : (stats.oferta_doutorado || stats.doutorado > 0)) && stats[type] >= start && stats[type] < end)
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
        const stats = calculateStats(values);
        const czuberMode = calculateGroupedModeCzuber(chartData, binSize);

        return (
            <div id={`histogram-university-${type}`} className="p-10 h-[500px] w-full bg-white flex flex-col items-center">
                <h4 className="font-bold text-gray-700 mb-2 text-center text-lg">{title}</h4>
                <div className="flex gap-4 mb-6 text-sm">
                    <div className="bg-blue-50 px-3 py-1.5 rounded-md border border-blue-100 flex items-center gap-2">
                        <span className="text-gray-500 font-medium">Média:</span>
                        <span className="font-bold text-blue-700">{stats.mean}</span>
                    </div>
                    <div className="bg-emerald-50 px-3 py-1.5 rounded-md border border-emerald-100 flex items-center gap-2">
                        <span className="text-gray-500 font-medium">Mediana:</span>
                        <span className="font-bold text-emerald-700">{stats.median}</span>
                    </div>
                    <div className="bg-purple-50 px-3 py-1.5 rounded-md border border-purple-100 flex items-center gap-2" title="Calculada pela Fórmula de Czuber">
                        <span className="text-gray-500 font-medium">Moda:</span>
                        <span className="font-bold text-purple-700">{czuberMode}</span>
                    </div>
                </div>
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

    const PpgHistogram = ({ type }) => {
        // Filter: only PPGs offering the given program type (or with active publications)
        const filteredPpgs = typesData.filter(item => type === 'mestrado' ? item.mestrado > 0 : (item.oferta?.toLowerCase().includes('doutorado') || item.doutorado > 0));
        const values = filteredPpgs.map(item => item[type]);

        if (values.length === 0) return null;

        const maxVal = Math.max(...values);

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

        for (let i = 0; i <= maxVal; i += binSize) {
            const start = i;
            const end = i + binSize;

            const matchingPpgs = filteredPpgs
                .filter(item => item[type] >= start && item[type] < end)
                .map(item => item.label)
                .sort();

            chartData.push({
                range: `${start}-${end - 1}`,
                count: matchingPpgs.length,
                label: `Intervalo ${start}-${end - 1}`,
                ppgs: matchingPpgs
            });
        }

        const title = type === 'mestrado' ? 'Distribuição de Programas (PPGs) por Nº de Dissertações' : 'Distribuição de Programas (PPGs) por Nº de Teses';
        const xAxisLabel = type === 'mestrado' ? 'Nº DE DISSERTAÇÕES' : 'Nº DE TESES';
        const barColor = type === 'mestrado' ? '#10b981' : '#059669'; // Emerald colors for PPGs
        const labelColor = type === 'mestrado' ? '#047857' : '#064e3b';
        const stats = calculateStats(values);
        const czuberMode = calculateGroupedModeCzuber(chartData, binSize);

        return (
            <div id={`histogram-ppg-${type}`} className="p-10 h-[500px] w-full bg-white flex flex-col items-center">
                <h4 className="font-bold text-gray-700 mb-2 text-center text-lg">{title}</h4>
                <div className="flex gap-4 mb-6 text-sm">
                    <div className="bg-blue-50 px-3 py-1.5 rounded-md border border-blue-100 flex items-center gap-2">
                        <span className="text-gray-500 font-medium">Média:</span>
                        <span className="font-bold text-blue-700">{stats.mean}</span>
                    </div>
                    <div className="bg-emerald-50 px-3 py-1.5 rounded-md border border-emerald-100 flex items-center gap-2">
                        <span className="text-gray-500 font-medium">Mediana:</span>
                        <span className="font-bold text-emerald-700">{stats.median}</span>
                    </div>
                    <div className="bg-purple-50 px-3 py-1.5 rounded-md border border-purple-100 flex items-center gap-2" title="Calculada pela Fórmula de Czuber">
                        <span className="text-gray-500 font-medium">Moda:</span>
                        <span className="font-bold text-purple-700">{czuberMode}</span>
                    </div>
                </div>
                <ResponsiveContainer width="100%" height="90%">
                    <BarChart data={chartData} margin={{ top: 50, right: 30, left: 40, bottom: 60 }} barCategoryGap={0} barGap={0}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis
                            dataKey="range"
                            label={{ value: xAxisLabel, position: 'insideBottom', offset: -15, style: { fontSize: '12px', fontWeight: 'bold' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <YAxis
                            label={{ value: 'Nº DE PROGRAMAS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 70, style: { fontSize: '12px', fontWeight: 'bold', textAnchor: 'middle' } }}
                            allowDecimals={false}
                        />
                        <Tooltip
                            cursor={{ fill: '#f3f4f6' }}
                            content={({ active, payload }) => {
                                if (active && payload && payload.length) {
                                    const { label, count, ppgs } = payload[0].payload;
                                    return (
                                        <div className="bg-white p-4 border border-gray-200 rounded-lg shadow-xl max-w-xs ring-1 ring-black ring-opacity-5">
                                            <p className="font-bold text-gray-900 border-b border-gray-100 pb-2 mb-2">{label}</p>
                                            <div className="space-y-1 mb-3">
                                                <p className="text-sm font-semibold" style={{ color: barColor }}>
                                                    Programas: <span className="text-gray-700">{count}</span>
                                                </p>
                                            </div>
                                            {ppgs.length > 0 && (
                                                <div className="border-t border-gray-50 pt-2">
                                                    <p className="text-[11px] font-bold text-gray-400 uppercase mb-1">Lista de Programas:</p>
                                                    <div className="max-h-32 overflow-y-auto pr-2 custom-scrollbar">
                                                        <ul className="text-[12px] text-gray-600 list-disc list-inside space-y-0.5">
                                                            {ppgs.map((ppg, idx) => (
                                                                <li key={idx} className="leading-tight">{ppg}</li>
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
        const [hiddenTypes, setHiddenTypes] = useState(new Set());

        const handleLegendClick = (o) => {
            const { value } = o;
            setHiddenTypes(prev => {
                const next = new Set(prev);
                if (next.has(value)) next.delete(value);
                else next.add(value);
                return next;
            });
        };

        const renderLegendText = (value) => {
            const isHidden = hiddenTypes.has(value);
            return <span className="transition-all duration-300 pointer-events-none" style={{ color: isHidden ? '#cbd5e1' : '#475569', cursor: 'pointer', fontWeight: isHidden ? '400' : '600', marginLeft: '4px' }}>{value}</span>;
        };

        const baseData = yearsData.map(item => {
            const age = item.ano_criacao ? currentYear - item.ano_criacao : 0;
            let valMestrado = 0, valDoutorado = 0, valTotal = 0;
            Object.values(item.anos).forEach(y => {
                valMestrado += (y.mestrado || 0);
                valDoutorado += (y.doutorado || 0);
                valTotal += (y.total || 0);
            });
            return {
                name: item.universidade,
                ppg: item.ppg,
                label: item.label,
                age,
                value: type === 'total' ? valTotal : (type === 'mestrado' ? valMestrado : (type === 'doutorado' ? valDoutorado : 0)),
                mestrado: valMestrado,
                doutorado: valDoutorado,
            };
        }).filter(d => d.age > 0 && ((type === 'ambos' && (d.mestrado > 0 || d.doutorado > 0)) || (type !== 'ambos' && d.value > 0)));

        let title, yLabel, scatterElements;

        const calculateTrendAndSD = (data) => {
            if (data.length < 2) return null;
            const n = data.length;
            const sumX = data.reduce((acc, d) => acc + d.age, 0);
            const sumY = data.reduce((acc, d) => acc + d.value, 0);
            const sumXY = data.reduce((acc, d) => acc + (d.age * d.value), 0);
            const sumX2 = data.reduce((acc, d) => acc + (d.age * d.age), 0);

            const denominator = (n * sumX2 - sumX * sumX);
            if (denominator === 0) return null;

            const slope = (n * sumXY - sumX * sumY) / denominator;
            const intercept = (sumY - slope * sumX) / n;

            const mse = data.reduce((acc, d) => {
                const expectedY = slope * d.age + intercept;
                return acc + Math.pow(d.value - expectedY, 2);
            }, 0) / (n - 2 > 0 ? n - 2 : 1); // Sample variance of residuals

            const sd = Math.sqrt(mse);

            const minX = Math.min(...data.map(d => d.age));
            const maxX = Math.max(...data.map(d => d.age));

            return {
                trend: [
                    { age: minX, value: slope * minX + intercept },
                    { age: maxX, value: slope * maxX + intercept }
                ],
                upperSd: [
                    { age: minX, value: slope * minX + intercept + sd },
                    { age: maxX, value: slope * maxX + intercept + sd }
                ],
                lowerSd: [
                    { age: minX, value: Math.max(0, slope * minX + intercept - sd) }, // Prevent negative bounds if possible
                    { age: maxX, value: Math.max(0, slope * maxX + intercept - sd) }
                ]
            };
        };

        if (type === 'ambos') {
            title = 'Produção de Teses e Dissertações';
            yLabel = 'Trabalhos';
            const dataMestrado = baseData.map(d => ({ ...d, value: d.mestrado, tipo_trabalho: 'mestrado' })).filter(d => d.value > 0);
            const dataDoutorado = baseData.map(d => ({ ...d, value: d.doutorado, tipo_trabalho: 'doutorado' })).filter(d => d.value > 0);

            const statsMestrado = calculateTrendAndSD(dataMestrado);
            const statsDoutorado = calculateTrendAndSD(dataDoutorado);

            scatterElements = (
                <>
                    <Tooltip
                        cursor={{ strokeDasharray: '3 3' }}
                        content={({ active, payload }) => {
                            if (active && payload && payload.length) {
                                if (payload[0].name.includes('Tendência') || payload[0].name.includes('Desvio')) return null;
                                const data = payload[0].payload;
                                const isMestrado = data.tipo_trabalho === 'mestrado';
                                return (
                                    <div className="bg-white p-4 border border-gray-200 rounded-lg shadow-xl max-w-xs transition-all animate-in fade-in zoom-in duration-200">
                                        <p className="font-bold text-blue-900 border-b border-gray-100 pb-2 mb-2 line-clamp-2">{data.name}</p>
                                        <div className="space-y-1.5">
                                            <p className="text-[12px] text-gray-500 font-medium">PPG: <span className="text-gray-900">{data.label}</span></p>
                                            <div className="flex justify-between gap-4 pt-1">
                                                <div>
                                                    <p className="text-[10px] text-gray-400 uppercase font-bold">Idade</p>
                                                    <p className="text-sm font-bold text-gray-700">{data.age} anos</p>
                                                </div>
                                                <div>
                                                    <p className="text-[10px] text-gray-400 uppercase font-bold text-right">{isMestrado ? 'Dissertações' : 'Teses'}</p>
                                                    <p className={`text-sm font-bold text-right ${isMestrado ? 'text-blue-600' : 'text-red-600'}`}>{data.value}</p>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                );
                            }
                            return null;
                        }}
                    />
                    <Legend
                        verticalAlign="bottom"
                        wrapperStyle={{ fontSize: '11px', paddingTop: '25px' }}
                        onClick={handleLegendClick}
                        formatter={renderLegendText}
                        payload={[
                            { value: 'Dissertações', type: 'circle', id: 'Dissertações', color: hiddenTypes.has('Dissertações') ? '#cbd5e1' : '#3b82f6' },
                            { value: 'Teses', type: 'circle', id: 'Teses', color: hiddenTypes.has('Teses') ? '#cbd5e1' : '#ef4444' }
                        ]}
                    />
                    <Scatter name="Dissertações" data={dataMestrado} fill="#3b82f6" hide={hiddenTypes.has('Dissertações')} />
                    {statsMestrado && <Scatter name="Tendência Dissertações" data={statsMestrado.trend} line={{ stroke: '#3b82f6', strokeWidth: 1.5, strokeDasharray: '5 5' }} shape={() => null} legendType="none" tooltipType="none" hide={hiddenTypes.has('Dissertações')} />}

                    <Scatter name="Teses" data={dataDoutorado} fill="#ef4444" hide={hiddenTypes.has('Teses')} />
                    {statsDoutorado && <Scatter name="Tendência Teses" data={statsDoutorado.trend} line={{ stroke: '#ef4444', strokeWidth: 1.5, strokeDasharray: '5 5' }} shape={() => null} legendType="none" tooltipType="none" hide={hiddenTypes.has('Teses')} />}
                </>
            );
        } else {
            const mapType = { total: 'Produção Total', mestrado: 'Produção de Dissertações', doutorado: 'Produção de Teses' };
            const labelMap = { total: 'Trabalhos', mestrado: 'Dissertações', doutorado: 'Teses' };
            title = mapType[type];
            yLabel = labelMap[type];

            const scatterData = baseData.map(d => ({ ...d, value: d[type] })).filter(d => d.value > 0);
            const stats = calculateTrendAndSD(scatterData);

            scatterElements = (
                <>
                    <Tooltip
                        cursor={{ strokeDasharray: '3 3' }}
                        content={({ active, payload }) => {
                            if (active && payload && payload.length) {
                                if (payload[0].name.includes('Tendência') || payload[0].name.includes('Desvio')) return null;
                                const data = payload[0].payload;
                                return (
                                    <div className="bg-white p-4 border border-gray-200 rounded-lg shadow-xl max-w-xs transition-all animate-in fade-in zoom-in duration-200">
                                        <p className="font-bold text-blue-900 border-b border-gray-100 pb-2 mb-2 line-clamp-2">{data.name}</p>
                                        <div className="space-y-1.5">
                                            <p className="text-[12px] text-gray-500 font-medium">PPG: <span className="text-gray-900">{data.label}</span></p>
                                            <div className="flex justify-between gap-4 pt-1">
                                                <div>
                                                    <p className="text-[10px] text-gray-400 uppercase font-bold">Idade</p>
                                                    <p className="text-sm font-bold text-gray-700">{data.age} anos</p>
                                                </div>
                                                <div>
                                                    <p className="text-[10px] text-gray-400 uppercase font-bold text-right">{yLabel}</p>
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
                    <Scatter name={title} data={scatterData} fill="#3b82f6">
                        {scatterData.map((entry, index) => (
                            <Cell key={`cell-${index}`} fill={colors[index % colors.length]} fillOpacity={0.7} strokeWidth={1} stroke={colors[index % colors.length]} />
                        ))}
                    </Scatter>
                    {stats && <Scatter name="Linha de Tendência" data={stats.trend} line={{ stroke: '#ef4444', strokeWidth: 2, strokeDasharray: '5 5' }} shape={() => null} legendType="none" tooltipType="none" />}
                </>
            );
        }

        return (
            <div id={`chart-scatter-age-${type}`} className="p-10 h-[500px] w-full bg-white flex flex-col items-center">
                <h4 className="font-bold text-gray-700 mb-8 text-center text-lg">Relação Idade do Programa vs. {title}</h4>
                <ResponsiveContainer width="100%" height="90%">
                    <ScatterChart margin={{ top: 50, right: 50, bottom: 80, left: 40 }}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis
                            type="number"
                            dataKey="age"
                            name="Idade"
                            unit=" anos"
                            label={{ value: 'Idade do Programa (Anos)', position: 'insideBottom', offset: -15, style: { fontSize: '11px', fontWeight: 'bold' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <YAxis
                            type="number"
                            dataKey="value"
                            name={yLabel}
                            padding={{ top: 30, bottom: 10 }}
                            tickCount={10}
                            label={{ value: `Quantidade de ${yLabel}`, position: 'insideTopLeft', offset: 0, dy: -35, dx: 70, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                            tick={{ fontSize: 11 }}
                        />
                        <ZAxis type="category" dataKey="name" name="Universidade" />
                        {scatterElements}
                    </ScatterChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const YearsChart = () => {
        const [currentSlide, setCurrentSlide] = useState(0);
        const [hiddenPpgs, setHiddenPpgs] = useState(new Set());

        const calculateGrowthRates = (data) => {
            const activeData = data.filter(d => (d.mestrado + d.doutorado) > 0);
            if (activeData.length < 2) return { general: 'N/A', last10: 'N/A', last5: 'N/A' };

            const getCagr = (startItem, endItem) => {
                const startVal = startItem.mestrado + startItem.doutorado;
                const endVal = endItem.mestrado + endItem.doutorado;
                const n = endItem.name - startItem.name;
                if (startVal <= 0 || endVal <= 0 || n <= 0) return 'N/A';
                const cagr = (Math.pow(endVal / startVal, 1 / n) - 1) * 100;
                return (cagr >= 0 ? '+' : '') + cagr.toFixed(1) + '%';
            };

            const totalYears = activeData.length;
            const endItem = activeData[totalYears - 1];

            const general = getCagr(activeData[0], endItem);

            const target10Year = endItem.name - 10;
            const item10 = activeData.find(d => d.name === target10Year) || activeData.find(d => d.name > target10Year);
            const last10 = (item10 && item10.name < endItem.name) ? getCagr(item10, endItem) : 'N/A';

            const target5Year = endItem.name - 5;
            const item5 = activeData.find(d => d.name === target5Year) || activeData.find(d => d.name > target5Year);
            const last5 = (item5 && item5.name < endItem.name) ? getCagr(item5, endItem) : 'N/A';

            return { general, last10, last5 };
        };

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

        // Generate full sequence of years starting from 1970 for a better timeline perspective
        // Gerar sequência dinâmica de anos iniciando um ano antes do primeiro registro para começar na origem
        const minYearFromData = allYears.length > 0 ? Math.min(...allYears) : 1970;
        const startYear = minYearFromData - 1;
        const maxYear = allYears.length > 0 ? Math.max(...allYears) : new Date().getFullYear();
        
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
                const total = mestrado + doutorado;
                
                const percentTeses = total > 0 ? ((doutorado / total) * 100).toFixed(1) : '0.0';
                const percentMestrado = total > 0 ? ((mestrado / total) * 100).toFixed(1) : '0.0';
                
                // Calculate YoY Growth for the total
                const currentYear = parseInt(label);
                const prevYearData = chartDataTotal.find(d => d.name === currentYear - 1);
                const prevTotal = prevYearData ? (prevYearData.mestrado + prevYearData.doutorado) : 0;
                
                let growthText = 'N/A';
                if (prevTotal > 0) {
                    const growth = ((total - prevTotal) / prevTotal) * 100;
                    growthText = (growth >= 0 ? '+' : '') + growth.toFixed(1) + '%';
                }
                
                return (
                    <div className="bg-white p-3.5 border border-gray-200 rounded-lg shadow-lg z-50 min-w-[200px]">
                        <p className="font-bold text-gray-800 border-b border-gray-100 pb-1.5 mb-2 text-sm">Ano: {label}</p>
                        <p className="text-xs text-blue-600 font-medium mb-1">
                            Mestrado (Dissertações): <span className="font-bold text-blue-900">{mestrado}</span> <span className="text-[10px] text-gray-400">({percentMestrado}%)</span>
                        </p>
                        <p className="text-xs text-indigo-600 font-medium mb-2">
                            Doutorado (Teses): <span className="font-bold text-indigo-900">{doutorado}</span> <span className="text-[10px] text-gray-400">({percentTeses}%)</span>
                        </p>
                        <div className="text-xs font-bold text-gray-700 pt-1.5 border-t border-gray-100 flex justify-between items-center">
                            <span>Total: {total}</span>
                            <span className="text-[10px] font-normal text-gray-400">
                                Crescimento: <span className={`font-semibold ${growthText.startsWith('+') ? 'text-emerald-600' : (growthText.startsWith('-') ? 'text-red-600' : 'text-gray-400')}`}>{growthText}</span>
                            </span>
                        </div>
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
                const growthRates = calculateGrowthRates(chartDataTotal);
                return (
                    <div className="h-full w-full flex flex-col items-center pb-6">
                        <h4 className="font-semibold text-gray-700 mb-2 text-center">Evolução da Produção de Teses e Dissertações de Todos os PPGs</h4>
                        
                        {/* Indicadores de Crescimento Médio por Período */}
                        <div className="flex justify-center gap-6 mb-4 mt-2">
                            <div className="bg-slate-50/80 backdrop-blur-sm px-4 py-2 rounded-xl border border-slate-100 flex flex-col items-center min-w-[130px] shadow-sm hover:shadow hover:bg-slate-50 transition-all duration-300">
                                <span className="text-gray-400 font-semibold uppercase tracking-wider text-[8px] mb-0.5">Crescimento Histórico</span>
                                <span className="font-bold text-slate-800 text-sm">{growthRates.general}</span>
                                <span className="text-[9px] text-gray-400">ao ano (CAGR)</span>
                            </div>
                            <div className="bg-slate-50/80 backdrop-blur-sm px-4 py-2 rounded-xl border border-slate-100 flex flex-col items-center min-w-[130px] shadow-sm hover:shadow hover:bg-slate-50 transition-all duration-300">
                                <span className="text-gray-400 font-semibold uppercase tracking-wider text-[8px] mb-0.5">Últimos 10 Anos</span>
                                <span className="font-bold text-slate-800 text-sm">{growthRates.last10}</span>
                                <span className="text-[9px] text-gray-400">ao ano (CAGR)</span>
                            </div>
                            <div className="bg-slate-50/80 backdrop-blur-sm px-4 py-2 rounded-xl border border-slate-100 flex flex-col items-center min-w-[130px] shadow-sm hover:shadow hover:bg-slate-50 transition-all duration-300">
                                <span className="text-gray-400 font-semibold uppercase tracking-wider text-[8px] mb-0.5">Últimos 5 Anos</span>
                                <span className="font-bold text-slate-800 text-sm">{growthRates.last5}</span>
                                <span className="text-[9px] text-gray-400">ao ano (CAGR)</span>
                            </div>
                        </div>

                        <ResponsiveContainer width="100%" height="75%">
                            <LineChart data={chartDataTotal} margin={{ top: 15, right: 30, left: 40, bottom: 50 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    interval={5}
                                    tick={{ fontSize: 10 }}
                                    label={{ value: 'ANOS', position: 'insideBottom', offset: -10, style: { fontSize: '11px', fontWeight: 'bold' } }}
                                />
                                <YAxis
                                    label={{ value: 'TOTAL DE TRABALHOS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 60, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
                                />
                                <Tooltip content={<CustomTooltipTotal />} cursor={{ fill: 'transparent' }} />
                                <Legend wrapperStyle={{ paddingTop: '20px' }} />
                                <Line type="monotone" dataKey="mestrado" name="Mestrado (Dissertações)" stroke="#3b82f6" strokeWidth={1.5} activeDot={{ r: 8 }} />
                                <Line type="monotone" dataKey="doutorado" name="Doutorado (Teses)" stroke="#1e3a8a" strokeWidth={1.5} activeDot={{ r: 8 }} />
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
                                    interval={5}
                                    tick={{ fontSize: 10 }}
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
                                        strokeWidth={1}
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
                                    interval={5}
                                    tick={{ fontSize: 10 }}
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
                                        strokeWidth={1}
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
                                    ['Universidade', 'PPG', 'Mestrado (Dissertações)', 'Doutorado (Teses)', 'Total'],
                                    ...typesData.map(row => [row.universidade, row.sigla || row.ppg, row.mestrado, row.doutorado, row.total])
                                ], 'tipos_trabalhos_ppg');
                            } else if (viewModeTypes === 'chart' && currentSlideTypes >= 5) {
                                const currentYear = 2024;
                                const typeMap = { 5: 'mestrado', 6: 'doutorado', 7: 'ambos' };
                                const labelMap = { 5: 'Dissertações', 6: 'Teses', 7: 'Teses e Dissertações' };
                                const type = typeMap[currentSlideTypes];
                                const label = labelMap[currentSlideTypes];
                                const csvData = [['Universidade', 'PPG', 'Ano Criação', 'Idade (Anos)', label]];
                                yearsData.forEach(item => {
                                    let val = 0;
                                    if (type === 'ambos' || type === 'total') {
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
                                const isMestrado = currentSlideTypes === 1 || currentSlideTypes === 3;
                                const type = isMestrado ? 'mestrado' : 'doutorado';
                                const isPpg = currentSlideTypes === 3 || currentSlideTypes === 4;

                                if (isPpg) {
                                    const csvData = [['Universidade', 'PPG', isMestrado ? 'Dissertações' : 'Teses']];
                                    typesData.forEach(item => {
                                        csvData.push([item.universidade, item.ppg, item[type]]);
                                    });
                                    exportToCSV(csvData, `distribuicao_ppgs_${type}`);
                                } else {
                                    const uniStats = getUniversityStats();
                                    const csvData = [['Universidade', isMestrado ? 'Dissertações' : 'Teses']];
                                    Object.entries(uniStats).forEach(([uni, stats]) => {
                                        csvData.push([uni, stats[type]]);
                                    });
                                    exportToCSV(csvData, `distribuicao_universidades_${type}`);
                                }
                            }
                        }}
                        onImage={() => {
                            let elementId = 'table-types';
                            if (viewModeTypes === 'chart') {
                                if (currentSlideTypes === 0) elementId = 'chart-types';
                                else if (currentSlideTypes === 1) elementId = 'histogram-university-mestrado';
                                else if (currentSlideTypes === 2) elementId = 'histogram-university-doutorado';
                                else if (currentSlideTypes === 3) elementId = 'histogram-ppg-mestrado';
                                else if (currentSlideTypes === 4) elementId = 'histogram-ppg-doutorado';
                                else if (currentSlideTypes === 5) elementId = 'chart-scatter-age-mestrado';
                                else if (currentSlideTypes === 6) elementId = 'chart-scatter-age-doutorado';
                                else if (currentSlideTypes === 7) elementId = 'chart-scatter-age-ambos';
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
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Universidade</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">PPG</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Mestrado (Dissertações)</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Doutorado (Teses)</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {typesData.map((row, idx) => (
                                    <tr key={idx} className="hover:bg-gray-50">
                                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 border border-gray-200">{row.universidade}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 border border-gray-200">{row.sigla || row.ppg}</td>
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
                            onClick={() => setCurrentSlideTypes(prev => (prev - 1 + 8) % 8)}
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
                            {currentSlideTypes === 3 && <PpgHistogram type="mestrado" />}
                            {currentSlideTypes === 4 && <PpgHistogram type="doutorado" />}
                            {currentSlideTypes === 5 && <UniversityAgeScatterPlot type="mestrado" />}
                            {currentSlideTypes === 6 && <UniversityAgeScatterPlot type="doutorado" />}
                            {currentSlideTypes === 7 && <UniversityAgeScatterPlot type="ambos" />}
                        </div>

                        <button
                            onClick={() => setCurrentSlideTypes(prev => (prev + 1) % 8)}
                            className="absolute right-2 top-1/2 -translate-y-1/2 z-10 p-2 bg-white/80 hover:bg-white rounded-full shadow-md text-gray-700 transition-all opacity-0 group-hover:opacity-100"
                            title="Próximo"
                            data-html2canvas-ignore
                        >
                            <ChevronRight size={24} />
                        </button>

                        {/* Slide Indicators */}
                        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 flex gap-2 w-max" data-html2canvas-ignore>
                            {[0, 1, 2, 3, 4, 5, 6, 7].map((idx) => (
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
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">Universidade</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">PPG</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border-r border-gray-200">Ano de Criação</th>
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
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 border-r border-gray-200">{row.sigla || row.ppg}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border-r border-gray-200">{row.ano_criacao || '-'}</td>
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
                    <div className="flex items-center gap-4">
                        <h3 className="text-lg font-bold text-gray-900">Dados Faltantes por PPG</h3>
                        <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                            <button
                                onClick={() => setViewModeMissing('table')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeMissing === 'table' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Tabela"
                            >
                                <TableIcon size={18} />
                            </button>
                            <button
                                onClick={() => setViewModeMissing('chart')}
                                className={`p-1.5 rounded-md transition-colors flex items-center justify-center ${viewModeMissing === 'chart' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
                                title="Ver Gráfico"
                            >
                                <ChartIcon size={18} />
                            </button>
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Universidade', 'PPG', 'Total Trabalhos', 'Informações Completas*', 'Sem Resumo', 'Sem Palavras-chave', 'Sem Tipo Doc', 'Sem Autor', 'Sem Título', 'Sem Orientador', 'Sem Coorientador', 'Sem Referência', 'Sem Assuntos', 'Sem PDF', 'Sem Ano'],
                            ...missingData.map(row => [row.universidade, row.sigla || row.ppg, row.total, row.completas, row.falta_resumo, row.falta_palavras_chave, row.falta_tipo_documento, row.falta_autor, row.falta_titulo, row.falta_orientador, row.falta_coorientador, row.falta_referencia, row.falta_assuntos, row.falta_link_pdf, row.falta_ano])
                        ], 'dados_faltantes_ppg')}
                        onImage={() => exportToImage(viewModeMissing === 'table' ? 'table-missing' : 'chart-missing', 'dados_faltantes_ppg')}
                    />
                </div>
                {viewModeMissing === 'table' ? (
                    <div id="table-missing" className="overflow-x-auto p-6 bg-white">
                        <table className="min-w-full divide-y divide-gray-300 border border-gray-300 rounded-lg overflow-hidden shadow-sm">
                            <thead className="bg-gray-100/50">
                                <tr>
                                    <th className="px-2 py-2 text-center text-[10px] font-bold text-gray-500 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Universidade</th>
                                    <th className="px-2 py-2 text-center text-[10px] font-bold text-indigo-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">PPG</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-500 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Total Trabalhos</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-emerald-600 uppercase tracking-widest bg-emerald-50/30 border-b border-gray-300 border-r border-gray-300">Informações Completas*</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Resumo</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Palavras-chave</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Tipo</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Ano</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Autor</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Título</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem Orient.</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300 border-r border-gray-300">Sem PDF</th>
                                    <th className="px-1 py-2 text-center text-[10px] font-bold text-gray-400 uppercase tracking-tighter border-b border-gray-300">Sem Ref.</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-300">
                                {missingData.map((row, idx) => {
                                    const formatVal = (val) => {
                                        if (val === 0) return <span className="text-gray-400 font-normal">0 (0%)</span>;
                                        const perc = ((val / row.total) * 100).toFixed(1);
                                        return (
                                            <div className="flex flex-col">
                                                <span className="font-bold">{val}</span>
                                                <span className="text-[9px] opacity-60 font-medium">({perc}%)</span>
                                            </div>
                                        );
                                    };

                                    return (
                                        <tr key={idx} className="hover:bg-indigo-50/10 transition-colors">
                                            <td className="px-2 py-1.5 whitespace-nowrap text-[11px] font-semibold text-blue-900 border-r border-gray-300">{row.universidade}</td>
                                            <td className="px-2 py-1.5 whitespace-nowrap text-[11px] font-semibold text-indigo-500 border-r border-gray-300">{row.sigla || '-'}</td>
                                            <td className="px-1.5 py-1.5 whitespace-nowrap text-xs text-center font-bold text-gray-600 bg-gray-50/50 border-r border-gray-300">{row.total}</td>
                                            <td className="px-1.5 py-1.5 whitespace-nowrap text-xs text-center text-emerald-700 bg-emerald-50/20 border-r border-gray-300">
                                                {formatVal(row.completas)}
                                            </td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_resumo > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_resumo)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_palavras_chave > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_palavras_chave)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_tipo_documento > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_tipo_documento)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_ano > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_ano)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_autor > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_autor)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_titulo > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_titulo)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_orientador > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_orientador)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center border-r border-gray-300 ${row.falta_link_pdf > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_link_pdf)}</td>
                                            <td className={`px-1 py-1.5 whitespace-nowrap text-[11px] text-center ${row.falta_referencia > 0 ? 'text-amber-700' : 'text-gray-400'}`}>{formatVal(row.falta_referencia)}</td>
                                        </tr>
                                    );
                                })}
                                
                                {missingData.length > 0 && (
                                    <tr className="bg-gray-800 text-white font-bold text-[10px] uppercase tracking-widest">
                                        <td className="px-2 py-3 border-r border-gray-700" colSpan={2}>TOTAL GERAL DA AMOSTRA</td>
                                        <td className="px-1.5 py-3 text-center border-r border-gray-700">{missingData.reduce((sum, r) => sum + r.total, 0)}</td>
                                        <td className="px-1.5 py-3 text-center bg-gray-700/50 border-r border-gray-700">{missingData.reduce((sum, r) => sum + r.completas, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-700">{missingData.reduce((sum, r) => sum + r.falta_resumo, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_palavras_chave, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_tipo_documento, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_ano, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_autor, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_titulo, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_orientador, 0)}</td>
                                        <td className="px-1 py-3 text-center border-r border-gray-300">{missingData.reduce((sum, r) => sum + r.falta_link_pdf, 0)}</td>
                                        <td className="px-1 py-3 text-center">{missingData.reduce((sum, r) => sum + r.falta_referencia, 0)}</td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                        <p className="mt-4 text-[9px] text-gray-400 font-medium italic">
                            * Informações Completas: Registros que possuem simultaneamente Resumo, Palavras-chave e PDF disponível.
                        </p>
                    </div>
                ) : (
                    <MissingDataChart />
                )}
            </div>
        </div>
    );
};

export default DadosPPG;

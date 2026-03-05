import React, { useState, useEffect } from 'react';
import Card from './Card';
import Spinner from './Spinner';
import { getPpgTypesStats, getPpgYearsStats, getPpgMissingStats } from '../services/api';
import html2canvas from 'html2canvas';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LabelList, LineChart, Line } from 'recharts';
import { Table as TableIcon, BarChart3 as ChartIcon, ChevronLeft, ChevronRight } from 'lucide-react';

const DadosPPG = () => {
    const [loading, setLoading] = useState(true);
    const [typesData, setTypesData] = useState([]);
    const [yearsData, setYearsData] = useState([]);
    const [missingData, setMissingData] = useState([]);
    const [allYears, setAllYears] = useState([]);
    const [viewModeTypes, setViewModeTypes] = useState('table');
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
        <div id="chart-types" className="p-6 h-[500px] w-full bg-white">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    layout="vertical"
                    data={typesData}
                    margin={{ top: 50, right: 60, left: 100, bottom: 40 }}
                >
                    <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={true} />
                    <XAxis
                        type="number"
                        label={{ value: 'TOTAL DE TRABALHOS', position: 'insideBottom', offset: -5, style: { fontSize: '11px', fontWeight: 'bold' } }}
                    />
                    <YAxis
                        type="category"
                        dataKey="label"
                        width={150}
                        tick={{ fontSize: 11 }}
                        label={{ value: 'UNIVERSIDADES/PPGS', position: 'insideTopLeft', offset: 0, dy: -35, dx: 150, style: { fontSize: '11px', fontWeight: 'bold', textAnchor: 'middle' } }}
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

        const colors = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#14b8a6', '#0ea5e9', '#6366f1', '#a855f7', '#ec4899', '#f43f5e', '#8b5cf6', '#d946ef', '#10b981', '#3b82f6'];
        const ppgKeys = Array.from(new Set(yearsData.map(row => row.label || `${row.universidade}/${row.ppg}`)));

        // Chart 0: Total
        const chartDataTotal = allYears.map(year => {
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
        const chartDataTeses = allYears.map(year => {
            const dataPoint = { name: year };
            yearsData.forEach(row => {
                const key = row.label || `${row.universidade}/${row.ppg}`;
                dataPoint[key] = row.anos[year]?.doutorado || 0;
            });
            return dataPoint;
        });

        // Chart 2: Dissertações (Mestrado)
        const chartDataDissertacoes = allYears.map(year => {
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
                        <h3 className="text-lg font-bold text-gray-900">Tipos de Trabalhos por PPG</h3>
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
                                title="Ver Gráfico"
                            >
                                <ChartIcon size={18} />
                            </button>
                        </div>
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Universidade', 'Programa de Pós-graduação', 'Mestrado (Dissertações)', 'Doutorado (Teses)', 'Total'],
                            ...typesData.map(row => [row.universidade, row.ppg, row.mestrado, row.doutorado, row.total])
                        ], 'tipos_trabalhos_ppg')}
                        onImage={() => exportToImage(viewModeTypes === 'table' ? 'table-types' : 'chart-types', 'tipos_trabalhos_ppg')}
                    />
                </div>
                {viewModeTypes === 'table' ? (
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
                ) : (
                    <TypesChart />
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
                            ['Universidade', 'Programa de Pós-graduação', 'Falta Resumo', 'Falta Palavras-chave'],
                            ...missingData.map(row => [row.universidade, row.ppg, row.falta_resumo, row.falta_palavras_chave])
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
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Falta Resumo</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Falta Palavras-chave</th>
                            </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                            {missingData.map((row, idx) => (
                                <tr key={idx} className="hover:bg-gray-50">
                                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{row.universidade}</td>
                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{row.ppg}</td>
                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-red-500 font-semibold">{row.falta_resumo}</td>
                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-orange-500 font-semibold">{row.falta_palavras_chave}</td>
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

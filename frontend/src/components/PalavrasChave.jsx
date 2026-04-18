import React, { useState, useEffect, useMemo } from 'react';
import Card from './Card';
import Spinner from './Spinner';
import { getKeywordsStats, getKeywordsByPPG, getKeywordsByYear, getKeywordsByGrade, getKeywordEvolution } from '../services/api';
import html2canvas from 'html2canvas';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LabelList } from 'recharts';
import { Table as TableIcon, BarChart3 as ChartIcon } from 'lucide-react';

const KeywordEvolutionSection = () => {
    const [kws, setKws] = useState([]);
    const [evoData, setEvoData] = useState([]);
    const [loadingEvo, setLoadingEvo] = useState(true);
    const [viewMode, setViewMode] = useState('comparison');
    const [targetKw, setTargetKw] = useState('');
    const [inputValue, setInputValue] = useState('');
    const [availableKeywords, setAvailableKeywords] = useState([]);

    useEffect(() => {
        const initLoad = async () => {
            try {
                setLoadingEvo(true);
                const stats = await getKeywordsStats(0); // 0 = sem limite para pegar todas as opções para o datalist
                const allKws = stats.keywords.map(k => k.palavra);
                setAvailableKeywords([...allKws].sort((a, b) => a.localeCompare(b, 'pt-BR')));
                
                const top5 = allKws.slice(0, 5);
                setKws(top5);
                if (top5.length > 0) setTargetKw(top5[0]);
                const data = await getKeywordEvolution(top5);
                setEvoData(data);
            } catch (e) {
                console.error("Failed to load keyword evolution", e);
            } finally {
                setLoadingEvo(false);
            }
        };
        initLoad();
    }, []);

    const handleAddKw = async (e) => {
        if (e.key === 'Enter' && inputValue.trim()) {
            const rawVal = inputValue.trim();
            // Tenta encontrar a versão formatada nas sugestões
            const match = availableKeywords.find(k => k.toLowerCase() === rawVal.toLowerCase());
            const newKw = match || rawVal;
            
            if (!kws.includes(newKw)) {
                const newKws = [...kws, newKw];
                setKws(newKws);
                setInputValue('');
                setLoadingEvo(true);
                try {
                    const data = await getKeywordEvolution(newKws);
                    setEvoData(data);
                    if (!targetKw || targetKw === '') setTargetKw(newKw);
                } catch (err) { }
                finally { setLoadingEvo(false); }
            }
        }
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
            const data = await getKeywordEvolution(newKws);
            setEvoData(data);
        } catch (err) { }
        finally { setLoadingEvo(false); }
    };

    const colors = ['#3b82f6', '#ec4899', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444', '#06b6d4', '#84cc16', '#6366f1', '#f97316', '#14b8a6'];
    
    const comparisonChartData = evoData.map(item => {
        const obj = { year: item.year };
        kws.forEach(k => {
            obj[k] = item.keywords[k] ? item.keywords[k].total : 0;
        });
        return obj;
    });

    const gradeChartData = evoData.map(item => {
        const obj = { year: item.year };
        if (targetKw && item.keywords[targetKw]) {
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

    return (
        <div className="bg-white rounded-lg shadow mb-8">
            <div className="p-6 border-b border-gray-200">
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6">
                    <h3 className="text-lg font-bold text-gray-900">Evolução Temporal de Palavras-Chave</h3>
                    <div className="flex bg-gray-100 rounded-lg p-1 border border-gray-200">
                        <button onClick={() => setViewMode('comparison')} className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${viewMode === 'comparison' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}>Comparação Geral</button>
                        <button onClick={() => setViewMode('grade')} className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${viewMode === 'grade' ? 'bg-white shadow-sm text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}>Por Nota CAPES</button>
                    </div>
                </div>
                
                <div className="flex flex-col gap-4 mb-4">
                    <div className="flex flex-col">
                        <label className="text-sm font-medium text-gray-700 mb-1">Palavras-chave selecionadas</label>
                        <div className="flex flex-wrap gap-2 items-center p-2 border border-gray-300 rounded-md bg-gray-50 min-h-[42px]">
                            {kws.map((kw, i) => (
                                <span key={kw} className="flex items-center gap-1 bg-white border border-gray-200 shadow-sm px-2 py-1 rounded-md text-sm text-gray-700">
                                    <div className="w-3 h-3 rounded-full" style={{ backgroundColor: colors[i % colors.length] }}></div>
                                    {kw}
                                    <button onClick={() => handleRemoveKw(kw)} className="text-gray-400 hover:text-red-500 ml-1">&times;</button>
                                </span>
                            ))}
                            <input 
                                type="text" 
                                list="keywords-suggestions"
                                value={inputValue} 
                                onChange={(e) => setInputValue(e.target.value)} 
                                onKeyDown={handleAddKw}
                                placeholder="Adicionar + Enter" 
                                className="flex-1 bg-transparent border-none focus:ring-0 text-sm min-w-[150px] p-1 outline-none"
                            />
                            <datalist id="keywords-suggestions">
                                {availableKeywords.map(kw => <option key={kw} value={kw} />)}
                            </datalist>
                        </div>
                    </div>

                    {viewMode === 'grade' && (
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

            <div className="p-6">
                {loadingEvo ? (
                    <div className="flex justify-center items-center h-[400px]">
                        <Spinner />
                    </div>
                ) : kws.length === 0 ? (
                    <div className="flex justify-center items-center h-[400px] text-gray-400 italic">
                        Adicione palavras-chave para ver a evolução.
                    </div>
                ) : viewMode === 'comparison' ? (
                    <div style={{ height: '400px' }} className="w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={comparisonChartData} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis dataKey="year" tick={{fontSize: 12, fill: '#666'}} tickMargin={10} />
                                <YAxis tick={{fontSize: 12, fill: '#666'}} />
                                <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' }} />
                                <Legend wrapperStyle={{ paddingTop: '20px' }} />
                                {kws.map((kw, i) => (
                                    <Line key={kw} type="monotone" dataKey={kw} stroke={colors[i % colors.length]} strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                                ))}
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                ) : (
                    <div style={{ height: '400px' }} className="w-full">
                        <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={gradeChartData} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis dataKey="year" tick={{fontSize: 12, fill: '#666'}} tickMargin={10} />
                                <YAxis tick={{fontSize: 12, fill: '#666'}} />
                                <Tooltip contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)' }} />
                                <Legend wrapperStyle={{ paddingTop: '20px' }} />
                                <Line type="monotone" dataKey="Nota 3" stroke="#ef4444" strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                                <Line type="monotone" dataKey="Nota 4" stroke="#f97316" strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                                <Line type="monotone" dataKey="Nota 5" stroke="#eab308" strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                                <Line type="monotone" dataKey="Nota 6" stroke="#22c55e" strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                                <Line type="monotone" dataKey="Nota 7" stroke="#3b82f6" strokeWidth={1.5} dot={{r: 4, strokeWidth: 1.5}} activeDot={{r: 6}} />
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                )}
            </div>
        </div>
    );
};

const PalavrasChave = ({ filters, refreshKey }) => {

    const [loading, setLoading] = useState(true);
    const [keywordsData, setKeywordsData] = useState([]);
    const [totalKeywords, setTotalKeywords] = useState(0);
    const [limit, setLimit] = useState(50);
    const [viewMode, setViewMode] = useState('table');
    const [rawKeywordsByPpg, setRawKeywordsByPpg] = useState([]);
    const [selectedPpgLabel, setSelectedPpgLabel] = useState("");
    const [selectedYearForPpg, setSelectedYearForPpg] = useState("Geral");
    const [ppgViewMode, setPpgViewMode] = useState('table');
    const [keywordsByYear, setKeywordsByYear] = useState([]);
    const [selectedYear, setSelectedYear] = useState("");
    const [yearViewMode, setYearViewMode] = useState('table');
    const [yearLimit, setYearLimit] = useState(10);
    const [gradeLimit, setGradeLimit] = useState(10);
    const [ppgLimit, setPpgLimit] = useState(10);
    const [keywordsByGrade, setKeywordsByGrade] = useState([]);
    const [gradeViewMode, setGradeViewMode] = useState('table');
    const [selectedGrade, setSelectedGrade] = useState("1");

    // Lógica de filtragem via useMemo com segurança
    const keywordsByPpg = useMemo(() => {
        if (!Array.isArray(rawKeywordsByPpg)) return [];
        return rawKeywordsByPpg.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawKeywordsByPpg, filters]);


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
        const loadData = async () => {
            setLoading(true);
            try {
                const [general, byPpg, byYear, byGrade] = await Promise.all([
                    getKeywordsStats(limit),
                    getKeywordsByPPG(),
                    getKeywordsByYear(),
                    getKeywordsByGrade()
                ]);
                setKeywordsData(general.keywords);
                setTotalKeywords(general.total);
                setRawKeywordsByPpg(byPpg);
                setKeywordsByYear(byYear);
                setKeywordsByGrade(byGrade);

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
    }, [limit, refreshKey]);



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
            const originalScrollLeft = element.scrollLeft;
            const originalOverflow = element.style.overflow;
            element.style.overflow = 'visible';

            const canvas = await html2canvas(element, {
                scale: 2,
                backgroundColor: '#ffffff',
                windowWidth: element.scrollWidth,
                width: element.scrollWidth
            });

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

    return (
        <div className="space-y-6">
            <KeywordEvolutionSection />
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
                        <div className="flex items-center gap-2">
                            <label htmlFor="limit-select" className="text-sm text-gray-600 font-medium">Exibir Top:</label>
                            <select
                                id="limit-select"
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
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Palavra', 'Frequência'],
                            ...keywordsData.map(row => [row.palavra, row.frequencia])
                        ], `palavras_chave_top_${limit}`)}
                        onImage={() => exportToImage(viewMode === 'table' ? 'table-keywords-general' : 'chart-keywords-general', `palavras_chave_top_${limit}`)}
                    />
                </div>
                {viewMode === 'table' ? (
                    <div id="table-keywords-general" className="overflow-x-auto p-6 bg-white">
                        <div className="mb-4 flex items-center justify-between">
                            <div className="text-sm text-gray-600 bg-blue-50 px-3 py-1 rounded-full border border-blue-100 font-medium">
                                Total de Palavras-Chave únicas encontradas: <span className="text-blue-700 font-bold">{totalKeywords.toLocaleString('pt-BR')}</span>
                            </div>
                        </div>
                        <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavra-chave</th>
                                    <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Frequência (aparições)</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {keywordsData.map((row, idx) => (
                                    <tr key={idx} className="hover:bg-gray-50">
                                        <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 border border-gray-200">{row.palavra}</td>
                                        <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">{row.frequencia}</td>
                                    </tr>
                                ))}
                                {keywordsData.length === 0 && (
                                    <tr>
                                        <td colSpan="2" className="px-6 py-8 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">Nenhuma palavra-chave encontrada.</td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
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
                            </div>
                        </div>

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
                            const selectedData = keywordsByPpg.find(p => p.label === selectedPpgLabel);
                            const periodData = selectedData?.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0 };
                            exportToCSV([
                                ['Universidade', 'PPG', 'Sigla', 'Período', 'Principais Palavras-chave', 'Total de Palavras-Chave', 'Total de Trabalhos'],
                                ...keywordsByPpg.map(row => {
                                    const rowPeriodData = row.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0, total_keywords: 0 };
                                    return [row.universidade, row.ppg, row.sigla || 'N/A', selectedYearForPpg, rowPeriodData.top_keywords.slice(0, ppgLimit).map(k => k.palavra).join("; "), rowPeriodData.total_keywords || 0, rowPeriodData.total_publications];
                                })
                            ], 'palavras_chave_por_ppg');
                        }}
                        onImage={() => exportToImage(ppgViewMode === 'table' ? 'table-keywords-ppg-container' : 'chart-keywords-ppg', 'palavras_chave_por_ppg')}
                    />
                </div>

                {ppgViewMode === 'table' ? (
                    <div id="table-keywords-ppg-container" className="p-6 bg-white">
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
                                <label htmlFor="ppg-table-limit-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Quantidade:</label>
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
                        <div id="table-keywords-ppg" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Universidade / PPG</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave ({selectedYearForPpg})</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Palavras-Chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {keywordsByPpg.map((row, idx) => {
                                        const periodData = row.years_data[selectedYearForPpg] || { top_keywords: [], total_publications: 0 };
                                        return (
                                            <tr key={idx} className="hover:bg-gray-50">
                                                <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-gray-900 border border-gray-200">
                                                    {row.label}
                                                </td>
                                                <td className="px-6 py-4 text-sm text-gray-600 border border-gray-200">
                                                    {periodData.top_keywords.slice(0, ppgLimit).map(k => k.palavra).join("; ") || <span className="text-gray-400 italic">Sem dados para este período</span>}
                                                </td>
                                                <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {periodData.total_keywords || 0}
                                                </td>
                                                <td className="px-6 py-4 whitespace-nowrap text-sm text-center text-gray-500 border border-gray-200">
                                                    {periodData.total_publications}
                                                </td>
                                            </tr>
                                        );
                                    })}
                                </tbody>
                            </table>
                        </div>
                    </div>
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
                    <div id="table-keywords-year-container" className="p-6 bg-white">
                        <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4 items-center border-b border-gray-100 pb-4">
                            <div className="flex items-center gap-3">
                                <label htmlFor="year-table-limit-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Quantidade:</label>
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
                        <div id="table-keywords-year" className="overflow-x-auto">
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
                                    {keywordsByYear.map((row, idx) => (
                                        <tr key={idx} className="hover:bg-gray-50">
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
                ) : (
                    <KeywordsByYearChart />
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
                                    title="Ver Gráfico"
                                >
                                    <ChartIcon size={18} />
                                </button>
                            </div>
                        </div>
                        {gradeViewMode === 'chart' && (
                            <div className="flex flex-col gap-3">
                                <div className="flex sm:items-center items-start gap-2 sm:flex-row flex-col">
                                    <label htmlFor="grade-select" className="text-sm text-gray-600 font-medium whitespace-nowrap min-w-[110px]">Selecionar Nota:</label>
                                    <select
                                        id="grade-select"
                                        value={selectedGrade}
                                        onChange={(e) => setSelectedGrade(e.target.value)}
                                        className="block w-full sm:w-32 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                    >
                                        {keywordsByGrade.map((row, idx) => (
                                            <option key={idx} value={row.nota}>Nota {row.nota}</option>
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
                            </div>
                        )}
                    </div>
                    <ActionButtons
                        onCsv={() => exportToCSV([
                            ['Nota CAPES', 'Principais Palavras-chave', 'Total Palavras-Chave', 'Total de Trabalhos'],
                            ...keywordsByGrade.map(row => [row.nota, row.top_keywords.slice(0, gradeLimit).map(k => k.palavra).join("; "), row.total_keywords || 0, row.total_publications])
                        ], 'palavras_chave_por_nota')}
                        onImage={() => exportToImage(gradeViewMode === 'table' ? 'table-keywords-grade-container' : 'chart-keywords-grade', 'palavras_chave_por_nota')}
                    />
                </div>

                {gradeViewMode === 'table' ? (
                    <div id="table-keywords-grade-container" className="p-6 bg-white">
                        <div className="mb-6 flex flex-wrap gap-x-8 gap-y-4 items-center border-b border-gray-100 pb-4">
                            <div className="flex items-center gap-3">
                                <label htmlFor="grade-table-limit-select" className="text-sm text-gray-700 font-semibold whitespace-nowrap">Quantidade:</label>
                                <select
                                    id="grade-table-limit-select"
                                    value={gradeLimit}
                                    onChange={(e) => setGradeLimit(Number(e.target.value))}
                                    className="block w-24 pl-3 pr-10 py-1.5 text-base border-gray-300 focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm rounded-md shadow-sm border"
                                >
                                    <option value={5}>5</option>
                                    <option value={10}>10</option>
                                    <option value={20}>20</option>
                                    <option value={30}>30</option>
                                </select>
                            </div>
                        </div>
                        <div id="table-keywords-grade" className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-200 border border-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Nota</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Palavras-Chave Mais Frequentes</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Palavras-Chave</th>
                                        <th className="px-6 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider border border-gray-200">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {keywordsByGrade.map((row, idx) => (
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
                ) : (
                    <KeywordsByGradeChart />
                )}
            </div>
        </div>
    );
};

export default PalavrasChave;

import React, { useState, useEffect, useMemo } from 'react';
import Card from './Card';
import Spinner from './Spinner';
import PyramidChart from './PyramidChart';
import { getSampleStats, getAnalysisTrackingStats, getPpgStatsByGrade, getPpgStatsByRegion } from '../services/api';
import { Table as TableIcon, Key, XCircle, Download, FileImage, ChevronDown, ChevronUp, FilePenLine, Quote, Info, BarChart3 as ChartIcon, BarChart2 as HistogramIcon, ChevronLeft, ChevronRight } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LabelList, Cell } from 'recharts';
import html2canvas from 'html2canvas';

const GradeBadge = ({ nota }) => {
    const val = parseInt(nota);
    let classes = "";

    if (val === 7) classes = "bg-blue-900 text-white border-blue-950";
    else if (val === 6) classes = "bg-blue-700 text-white border-blue-800";
    else if (val === 5) classes = "bg-blue-500 text-white border-blue-600";
    else if (val === 4) classes = "bg-blue-300 text-gray-600 border-blue-400";
    else classes = "bg-gray-100 text-gray-600 border-gray-200";

    return (
        <div className={`mx-auto flex items-center justify-center w-7 h-7 rounded-lg text-xs font-black shadow-sm border ${classes}`}>
            {nota || '?'}
        </div>
    );
};

const RegionBadge = ({ region }) => {
    if (!region) return null;

    const colors = {
        'NORTE': 'bg-emerald-100 text-emerald-700 border-emerald-200',
        'NORDESTE': 'bg-amber-100 text-amber-700 border-amber-200',
        'CENTRO-OESTE': 'bg-rose-100 text-rose-700 border-rose-200',
        'SUDESTE': 'bg-[#a16207]/10 text-[#a16207] border-[#a16207]/20',
        'SUL': 'bg-blue-100 text-blue-700 border-blue-200'
    };

    const colorClass = colors[region.toUpperCase()] || 'bg-gray-100 text-gray-600 border-gray-200';

    return (
        <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-widest border ${colorClass}`}>
            {region}
        </span>
    );
};

const TrackingPanel = ({ stats, onSelectAspect }) => {
    if (!stats) return null;

    const items = [
        { label: "Publicações Coletadas", value: stats.total_collected, icon: <TableIcon size={20} />, color: "from-blue-500 to-blue-700", target: 'dados_ppgs' },
        { label: "Análise de Palavras-chave", value: stats.keywords_analysis, icon: <Key size={20} />, color: "from-emerald-500 to-emerald-700", target: 'palavras_chave' },
        { label: "Análise de Resumos", value: stats.abstracts_analysis, icon: <FilePenLine size={20} />, color: "from-amber-500 to-amber-700" },
        { label: "Análise de Citações", value: stats.citations_analysis, icon: <Quote size={20} />, color: "from-purple-500 to-purple-700" },
    ];

    return (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-2 animate-in fade-in slide-in-from-top-4 duration-1000">
            {items.map((item, i) => (
                <Card
                    key={i}
                    onClick={() => item.target && onSelectAspect && onSelectAspect(item.target)}
                    className={`overflow-hidden border-none shadow-md transition-all duration-300 transform ${item.target ? 'cursor-pointer hover:shadow-xl hover:-translate-y-1 active:scale-95' : 'opacity-80'}`}
                >
                    <div className={`h-1 bg-gradient-to-r ${item.color}`} />
                    <div className="p-5 flex items-center gap-4 bg-white/50 backdrop-blur-sm">
                        <div className={`p-3 rounded-xl bg-gradient-to-br ${item.color} text-white shadow-lg`}>
                            {item.icon}
                        </div>
                        <div>
                            <p className="text-[9px] font-black text-gray-400 uppercase tracking-widest leading-none mb-1.5">{item.label}</p>
                            <h4 className="text-2xl font-black text-gray-800 tabular-nums leading-none tracking-tight">{item.value.toLocaleString('pt-BR')}</h4>
                        </div>
                    </div>
                </Card>
            ))}
        </div>
    );
};

const Amostra = ({ onSelectAspect, filters, refreshKey }) => {

    const [loading, setLoading] = useState(true);
    const [rawSampleData, setRawSampleData] = useState([]);
    const [trackingStats, setTrackingStats] = useState(null);
    const [expandedRows, setExpandedRows] = useState(new Set());
    const [gradeStats, setGradeStats] = useState([]);
    const [regionStats, setRegionStats] = useState([]);
    const [viewModeGrade, setViewModeGrade] = useState('table');
    const [viewModeRegion, setViewModeRegion] = useState('table');
    const [currentSlideGrade, setCurrentSlideGrade] = useState(0);
    const [currentSlideRegion, setCurrentSlideRegion] = useState(0);
    const [error, setError] = useState(null);

    const ActionButtons = ({ onCsv, onImage }) => (
        <div className="flex space-x-2">
            <button
                onClick={onCsv}
                className="px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-md text-sm font-medium transition-colors border border-blue-200 flex items-center gap-2"
            >
                <Download size={16} />
                Baixar CSV
            </button>
            <button
                onClick={onImage}
                className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-md text-sm font-medium transition-colors flex items-center gap-2"
            >
                <FileImage size={16} />
                Baixar Gráfico
            </button>
        </div>
    );

    // Filtragem dos dados da amostra via useMemo com segurança
    const sampleData = useMemo(() => {
        if (!Array.isArray(rawSampleData)) return [];
        return rawSampleData.filter(item => {
            const matchUni = !filters?.university || item.universidade === filters.university;
            const matchPpg = !filters?.ppg || item.ppg === filters.ppg;
            return matchUni && matchPpg;
        });
    }, [rawSampleData, filters]);


    const stats = useMemo(() => {
        const total = sampleData.length;
        if (total === 0) return { mapeado: "0", incompleto: "0", nao_mapeado: "0" };

        const counts = sampleData.reduce((acc, row) => {
            const status = row.status_mapeamento || "nao_mapeado";
            acc[status] = (acc[status] || 0) + 1;
            return acc;
        }, {});

        return {
            mapeado: ((counts.mapeado || 0) / total * 100).toFixed(1),
            incompleto: ((counts.incompleto || 0) / total * 100).toFixed(1),
            nao_mapeado: ((counts.nao_mapeado || 0) / total * 100).toFixed(1)
        };
    }, [sampleData]);

    useEffect(() => {
        const fetchData = async () => {
            try {
                const [data, statsData] = await Promise.all([
                    getSampleStats(),
                    getAnalysisTrackingStats()
                ]);

                if (data && data.length > 0) {
                    setRawSampleData(data);
                } else {
                    setError("Nenhum dado encontrado na amostra. Verifique o arquivo Excel no servidor.");
                }

                if (statsData) {
                    setTrackingStats(statsData);
                }

                getPpgStatsByGrade().then(setGradeStats).catch(e => console.error("Erro ao carregar estatísticas por nota:", e));
                getPpgStatsByRegion().then(setRegionStats).catch(e => console.error("Erro ao carregar estatísticas por região:", e));
            } catch (error) {
                console.error("Error fetching sample data:", error);
                setError("Erro ao carregar dados da amostra. O servidor pode estar offline ou o arquivo Excel inacessível.");
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [refreshKey]);



    const toggleRow = (idx) => {
        const newExpanded = new Set(expandedRows);
        if (newExpanded.has(idx)) newExpanded.delete(idx);
        else newExpanded.add(idx);
        setExpandedRows(newExpanded);
    };

    const exportToCSV = () => {
        const headers = ['Universidade', 'Região', 'PPG', 'Sigla', 'Nota 2021–2024', 'Nota 2025–2028', 'Ano Criação', 'Oferta', 'Área de Concentração', 'Linhas de Pesquisa', 'Fonte', 'Dissertações', 'Teses', 'Total no Banco', 'No Banco'];
        const rows = sampleData.map(row => [
            `"${row.universidade}"`,
            `"${row.regiao || ''}"`,
            `"${row.ppg}"`,
            row.sigla,
            row.nota_2025,
            row.nota_capes,
            row.ano_criacao,
            row.oferta,
            `"${row.area}"`,
            `"${(row.linhas || '').replace(/"/g, '""')}"`,
            `"${(row.fonte || '').replace(/"/g, '""')}"`,
            row.dissertacoes,
            row.teses,
            row.total_pubs,
            row.no_banco ? 'Sim' : 'Não'
        ]);

        const csvContent = [headers, ...rows].map(e => e.join(",")).join("\n");
        const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement("a");
        const url = URL.createObjectURL(blob);
        link.setAttribute("href", url);
        link.setAttribute("download", "amostra_completa_ppgs.csv");
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const exportToImage = (elementId, filename) => {
        const element = document.getElementById(elementId);
        if (!element) return;

        html2canvas(element, {
            backgroundColor: '#ffffff',
            scale: 2,
            logging: false,
            useCORS: true
        }).then(canvas => {
            const link = document.createElement('a');
            link.download = `${filename}.png`;
            link.href = canvas.toDataURL('image/png');
            link.click();
        });
    };

    const exportToCSV_Grade = (data, filename) => {
        const csvContent = data.map(e => e.join(",")).join("\n");
        const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement("a");
        const url = URL.createObjectURL(blob);
        link.setAttribute("href", url);
        link.setAttribute("download", `${filename}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const GradeComparisonChart = () => (
        <div className="h-[400px] w-full mt-6 bg-white p-4 rounded-xl border border-gray-100 shadow-inner">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart data={gradeStats} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#d1d5db" />
                    <XAxis
                        dataKey="nota"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#6b7280', fontSize: 12, fontWeight: 700 }}
                        label={{ value: 'NOTA CAPES', position: 'bottom', offset: 0, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <YAxis
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#9ca3af', fontSize: 12 }}
                        label={{ value: 'Nº DE TRABALHOS', angle: -90, position: 'insideLeft', offset: -10, dy: 60, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <Tooltip
                        contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                        cursor={{ fill: '#f3f4f6' }}
                    />
                    <Legend
                        iconType="circle"
                        align="center"
                        wrapperStyle={{ paddingTop: '20px', paddingLeft: '80px', fontSize: '11px', fontWeight: 700 }}
                    />
                    <Bar dataKey="dissertacoes" name="Dissertações" fill="#6366f1" radius={[4, 4, 0, 0]} barSize={30}>
                        <LabelList dataKey="dissertacoes" position="top" style={{ fill: '#6366f1', fontSize: 10, fontWeight: 800 }} />
                    </Bar>
                    <Bar dataKey="teses" name="Teses" fill="#0ea5e9" radius={[4, 4, 0, 0]} barSize={30}>
                        <LabelList dataKey="teses" position="top" style={{ fill: '#0ea5e9', fontSize: 10, fontWeight: 800 }} />
                    </Bar>
                </BarChart>
            </ResponsiveContainer>
        </div>
    );

    const GradeTotalChart = () => {
        const dataWithTotal = (gradeStats || []).map(d => ({
            ...d,
            total: (d?.dissertacoes || 0) + (d?.teses || 0)
        }));

        return (
            <div className="h-[400px] w-full mt-6 bg-white p-4 rounded-xl border border-gray-100 shadow-inner">
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dataWithTotal} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#d1d5db" />
                        <XAxis
                            dataKey="nota"
                            axisLine={false}
                            tickLine={false}
                            tick={{ fill: '#6b7280', fontSize: 12, fontWeight: 700 }}
                            label={{ value: 'NOTA CAPES', position: 'bottom', offset: 0, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                        />
                        <YAxis
                            axisLine={false}
                            tickLine={false}
                            tick={{ fill: '#9ca3af', fontSize: 12 }}
                            label={{ value: 'Nº DE TRABALHOS', angle: -90, position: 'insideLeft', offset: -10, dy: 60, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                        />
                        <Tooltip
                            contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                            cursor={{ fill: '#f3f4f6' }}
                        />
                        <Bar dataKey="total" name="Total de Trabalhos" radius={[6, 6, 0, 0]} barSize={50}>
                            {dataWithTotal.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={index % 2 === 0 ? '#4f46e5' : '#818cf8'} />
                            ))}
                            <LabelList dataKey="total" position="top" style={{ fill: '#4f46e5', fontSize: 11, fontWeight: 900 }} />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const RegionComparisonChart = () => (
        <div className="h-[400px] w-full mt-6 bg-white p-4 rounded-xl border border-gray-100 shadow-inner">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart data={regionStats} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#d1d5db" />
                    <XAxis
                        dataKey="regiao"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#6b7280', fontSize: 12, fontWeight: 700 }}
                        label={{ value: 'REGIÃO', position: 'bottom', offset: 0, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <YAxis
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#9ca3af', fontSize: 12 }}
                        label={{ value: 'Nº DE TRABALHOS', angle: -90, position: 'insideLeft', offset: -10, dy: 60, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <Tooltip
                        contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                        cursor={{ fill: '#f3f4f6' }}
                    />
                    <Legend
                        iconType="circle"
                        align="center"
                        wrapperStyle={{ paddingTop: '20px', paddingLeft: '65px', fontSize: '11px', fontWeight: 700 }}
                    />
                    <Bar dataKey="dissertacoes" name="Dissertações" fill="#6366f1" radius={[4, 4, 0, 0]} barSize={30}>
                        <LabelList dataKey="dissertacoes" position="top" style={{ fill: '#6366f1', fontSize: 10, fontWeight: 800 }} />
                    </Bar>
                    <Bar dataKey="teses" name="Teses" fill="#0ea5e9" radius={[4, 4, 0, 0]} barSize={30}>
                        <LabelList dataKey="teses" position="top" style={{ fill: '#0ea5e9', fontSize: 10, fontWeight: 800 }} />
                    </Bar>
                </BarChart>
            </ResponsiveContainer>
        </div>
    );

    const RegionTotalChart = () => {
        const dataWithTotal = (regionStats || []).map(d => ({
            ...d,
            total: (d?.dissertacoes || 0) + (d?.teses || 0)
        }));

        const regionColors = {
            'Norte': '#10b981',
            'Nordeste': '#f59e0b',
            'Centro-Oeste': '#f43f5e',
            'Sudeste': '#a16207',
            'Sul': '#3b82f6'
        };

        return (
            <div className="h-[400px] w-full mt-6 bg-white p-4 rounded-xl border border-gray-100 shadow-inner">
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dataWithTotal} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#d1d5db" />
                        <XAxis
                            dataKey="regiao"
                            axisLine={false}
                            tickLine={false}
                            tick={{ fill: '#6b7280', fontSize: 12, fontWeight: 700 }}
                            label={{ value: 'REGIÃO', position: 'bottom', offset: 0, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                        />
                        <YAxis
                            axisLine={false}
                            tickLine={false}
                            tick={{ fill: '#9ca3af', fontSize: 12 }}
                            label={{ value: 'Nº DE TRABALHOS', angle: -90, position: 'insideLeft', offset: -10, dy: 60, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                        />
                        <Tooltip
                            contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                            cursor={{ fill: '#f3f4f6' }}
                        />
                        <Bar dataKey="total" name="Total de Trabalhos" radius={[6, 6, 0, 0]} barSize={50}>
                            {dataWithTotal.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={regionColors[entry.regiao] || '#4f46e5'} />
                            ))}
                            <LabelList dataKey="total" position="top" style={{ fill: '#4f46e5', fontSize: 11, fontWeight: 900 }} />
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>
        );
    };

    const RegionPpgChart = () => (
        <div className="h-[400px] w-full mt-6 bg-white p-4 rounded-xl border border-gray-100 shadow-inner">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart data={regionStats || []} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#d1d5db" />
                    <XAxis
                        dataKey="regiao"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#6b7280', fontSize: 12, fontWeight: 700 }}
                        label={{ value: 'REGIÃO', position: 'bottom', offset: 0, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <YAxis
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: '#9ca3af', fontSize: 12 }}
                        label={{ value: 'QTD. PROGRAMAS', angle: -90, position: 'insideLeft', offset: -10, dy: 60, fill: '#6b7280', fontSize: 12, fontWeight: 800 }}
                    />
                    <Tooltip
                        contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                        cursor={{ fill: '#f3f4f6' }}
                    />
                    <Bar dataKey="ppgs" name="Quantidade de Programas" fill="#4f46e5" radius={[6, 6, 0, 0]} barSize={50}>
                        <LabelList dataKey="ppgs" position="top" style={{ fill: '#4f46e5', fontSize: 11, fontWeight: 900 }} />
                    </Bar>
                </BarChart>
            </ResponsiveContainer>
        </div>
    );

    if (loading) return (
        <div className="flex flex-col items-center justify-center p-20">
            <Spinner />
            <p className="mt-4 text-gray-500 font-medium">Carregando e processando informações da amostra...</p>
        </div>
    );

    if (error) return (
        <Card className="border-red-100 bg-red-50/30">
            <div className="flex flex-col items-center justify-center p-12 text-center">
                <div className="w-16 h-16 bg-red-100 text-red-500 rounded-full flex items-center justify-center mb-4">
                    <XCircle size={32} />
                </div>
                <h3 className="text-xl font-bold text-red-800 mb-2">Ops! Algo deu errado</h3>
                <p className="text-red-600 max-w-md">{error}</p>
                <button
                    onClick={() => window.location.reload()}
                    className="mt-6 px-6 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors font-bold shadow-md"
                >
                    Tentar Novamente
                </button>
            </div>
        </Card>
    );

    return (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-700 pb-12">



            <Card>
                <div className="p-6 border-b border-gray-100 flex flex-col md:flex-row justify-between items-start md:items-center bg-white gap-4">
                    <div className="flex items-center gap-4">
                        <div className="h-10 w-1.5 bg-indigo-600 rounded-full"></div>
                        <div>
                            <h3 className="text-xl font-black text-gray-800 tracking-tight">Análise da Amostra Experimental</h3>
                            <p className="text-sm text-gray-500 font-medium italic">Cruzamento de dados da CAPES/IES com monitoramento de scraping</p>
                        </div>
                    </div>
                    <div className="flex space-x-2 w-full md:w-auto">
                        <button
                            onClick={exportToCSV}
                            className="px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-md text-sm font-medium transition-colors border border-blue-200 flex items-center gap-2"
                        >
                            <Download size={16} />
                            Baixar CSV
                        </button>
                        <button
                            onClick={() => exportToImage('table-amostra-container', 'amostra_ppgs_completa')}
                            className="px-3 py-1.5 bg-blue-600 text-white hover:bg-blue-700 rounded-md text-sm font-medium transition-colors flex items-center gap-2"
                        >
                            <FileImage size={16} />
                            Baixar Imagem
                        </button>
                    </div>
                </div>

                <div id="table-amostra-container" className="p-4 bg-white overflow-hidden">
                    <div className="overflow-x-auto rounded-xl border border-gray-200 shadow-inner">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50/80">
                                <tr>
                                    <th className="px-5 py-4 text-left text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">IES</th>
                                    <th className="px-5 py-4 text-left text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">Programa (PPG)</th>
                                    <th className="px-2 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200 whitespace-nowrap">Sigla</th>
                                    <th className="px-2 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200 whitespace-nowrap">Nota 2021–2024</th>
                                    <th className="px-2 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200 whitespace-nowrap">Nota 2025–2028</th>
                                    <th className="px-4 py-4 text-left text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">Área de Concentração</th>
                                    <th className="px-3 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">Modalidade</th>
                                    <th className="px-4 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">Produção Mapeada</th>
                                    <th className="px-4 py-4 text-center text-[11px] font-black text-gray-500 uppercase tracking-widest border-b border-gray-200">Status</th>
                                    <th className="px-2 py-4 border-b border-gray-200 w-10"></th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-100">
                                {sampleData.map((row, idx) => {
                                    const isExpanded = expandedRows.has(idx);
                                    const rowKey = `${row.universidade}-${row.ppg}-${idx}`;
                                    return (
                                        <React.Fragment key={rowKey}>
                                            <tr
                                                onClick={() => toggleRow(idx)}
                                                className={`group cursor-pointer transition-all duration-200 ${isExpanded ? 'bg-indigo-50/40' : 'hover:bg-gray-50/80'}`}
                                            >
                                                <td className="px-5 py-5 text-xs font-black text-blue-900 border-l-4 border-transparent group-hover:border-blue-500 transition-all max-w-[120px] break-words leading-tight">
                                                    {row.universidade}
                                                </td>
                                                <td className="px-5 py-5 text-xs font-bold text-gray-700 min-w-[300px] max-w-[400px]">
                                                    {row.ppg}
                                                </td>
                                                <td className="px-2 py-5 whitespace-nowrap text-[11px] text-center font-black text-indigo-500">
                                                    {row.sigla}
                                                </td>
                                                <td className="px-2 py-5 whitespace-nowrap text-center">
                                                    <GradeBadge nota={row.nota_2025} />
                                                </td>
                                                <td className="px-2 py-5 whitespace-nowrap text-center">
                                                    <GradeBadge nota={row.nota_capes} />
                                                </td>
                                                <td className="px-4 py-5 text-[10px] text-gray-500 font-medium uppercase tracking-tight italic min-w-[200px] max-w-[300px]">
                                                    {row.area}
                                                </td>
                                                <td className="px-3 py-5 whitespace-nowrap text-center">
                                                    <span className="text-[10px] font-black text-gray-400 bg-gray-100 px-2 py-1 rounded border border-gray-200">
                                                        {row.oferta}
                                                    </span>
                                                    <div className="text-[9px] font-bold text-gray-300 mt-1 uppercase">De {row.ano_criacao}</div>
                                                </td>
                                                <td className="px-4 py-5 whitespace-nowrap text-center">
                                                    <div className="flex gap-1.5 justify-center">
                                                        <div className="flex flex-col items-center bg-blue-50 px-2.5 py-1.5 rounded-lg border border-blue-100 shadow-sm min-w-[42px]">
                                                            <span className="font-black text-blue-700 text-[11px]">{row.dissertacoes}</span>
                                                            <span className="text-[8px] text-blue-400 font-black uppercase tracking-tighter">Diss</span>
                                                        </div>
                                                        <div className="flex flex-col items-center bg-indigo-50 px-2.5 py-1.5 rounded-lg border border-indigo-100 shadow-sm min-w-[42px]">
                                                            <span className="font-black text-indigo-700 text-[11px]">{row.teses}</span>
                                                            <span className="text-[8px] text-indigo-400 font-black uppercase tracking-tighter">Teses</span>
                                                        </div>
                                                    </div>
                                                </td>
                                                <td className="px-4 py-5 whitespace-nowrap text-center">
                                                    {row.status_mapeamento === "mapeado" ? (
                                                        <div className="flex items-center justify-center gap-2 px-3 py-1.5 bg-emerald-50 text-emerald-700 rounded-full border border-emerald-100 shadow-sm">
                                                            <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse"></div>
                                                            <span className="text-[10px] font-black uppercase tracking-wider">Mapeado</span>
                                                        </div>
                                                    ) : row.status_mapeamento === "incompleto" ? (
                                                        <div className="flex items-center justify-center gap-2 px-3 py-1.5 bg-amber-50 text-amber-700 rounded-full border border-amber-200 shadow-sm">
                                                            <div className="w-2 h-2 bg-amber-400 rounded-full"></div>
                                                            <span className="text-[10px] font-black uppercase tracking-wider">Incompleto</span>
                                                        </div>
                                                    ) : (
                                                        <div className="flex items-center justify-center gap-2 px-3 py-1.5 bg-gray-50 text-gray-400 rounded-full border border-gray-200 opacity-60">
                                                            <div className="w-2 h-2 bg-gray-300 rounded-full"></div>
                                                            <span className="text-[10px] font-black uppercase tracking-wider">Não Mapeado</span>
                                                        </div>
                                                    )}
                                                </td>
                                                <td className="px-2 py-5 text-center">
                                                    <div className={`transition-all duration-300 ${isExpanded ? 'rotate-180 text-indigo-600 scale-125' : 'text-gray-300'}`}>
                                                        <ChevronDown size={22} />
                                                    </div>
                                                </td>
                                            </tr>
                                            {isExpanded && (
                                                <tr className="bg-gradient-to-r from-gray-50/50 to-indigo-50/20">
                                                    <td colSpan="10" className="px-8 py-8 border-b border-indigo-100/50">
                                                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 animate-in slide-in-from-top-2 duration-300">
                                                            <div className="lg:col-span-2 space-y-4">
                                                                <div className="flex items-center gap-2">
                                                                    <div className="h-4 w-1 bg-indigo-500 rounded-full"></div>
                                                                    <h4 className="text-[11px] font-black text-indigo-600 uppercase tracking-widest">Linhas de Pesquisa</h4>
                                                                </div>
                                                                <div className="bg-white p-6 rounded-2xl border border-indigo-50 shadow-sm relative overflow-hidden">
                                                                    <div className="absolute top-0 right-0 p-4 opacity-5">
                                                                        <Info size={100} />
                                                                    </div>
                                                                    <div className="relative z-10 space-y-3">
                                                                        {row.linhas ? (
                                                                            row.linhas.split(';').map((linha, lIdx) => (
                                                                                <div key={lIdx} className="flex gap-3 text-sm text-gray-600 leading-relaxed font-medium">
                                                                                    <span className="text-indigo-400 mt-1">•</span>
                                                                                    <span>{linha.trim()}</span>
                                                                                </div>
                                                                            ))
                                                                        ) : (
                                                                            <p className="text-sm text-gray-400 italic font-medium">
                                                                                As linhas de pesquisa não estão cadastradas para este programa na planilha de amostra.
                                                                            </p>
                                                                        )}
                                                                    </div>
                                                                </div>

                                                                {/* Informação de Região nos Detalhes */}
                                                                <div className="flex items-center gap-3 pt-2">
                                                                    <div className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Região Geográfica:</div>
                                                                    <RegionBadge region={row.regiao} />
                                                                </div>
                                                            </div>
                                                            <div className="space-y-6">
                                                                <div className="space-y-4">
                                                                    <div className="flex items-center gap-2">
                                                                        <div className="h-4 w-1 bg-blue-500 rounded-full"></div>
                                                                        <h4 className="text-[11px] font-black text-blue-600 uppercase tracking-widest">Fonte Digital</h4>
                                                                    </div>
                                                                    <div className="bg-blue-50/50 p-5 rounded-2xl border border-blue-100 shadow-sm group">
                                                                        <p className="text-[11px] text-gray-500 italic leading-relaxed break-words">
                                                                            {row.fonte || "Referência da fonte não informada."}
                                                                        </p>
                                                                    </div>
                                                                </div>
                                                                <div className="pt-4 space-y-3 border-t border-gray-100">
                                                                    <div className="flex justify-between items-center text-[10px] font-black uppercase tracking-tighter">
                                                                        <span className="text-gray-400">Total Produção Analisada</span>
                                                                        <span className="text-indigo-600 bg-white px-2 py-0.5 rounded shadow-sm border border-indigo-50">{row.total_pubs} Trabalhos</span>
                                                                    </div>
                                                                    <div className="flex justify-between items-center text-[10px] font-black uppercase tracking-tighter">
                                                                        <span className="text-gray-400">Filtro Excel vs DB</span>
                                                                        <span className={row.no_banco ? "text-emerald-600" : "text-amber-500"}>
                                                                            {row.no_banco ? "Equivalência Encontrada" : "Sem Correspondência"}
                                                                        </span>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    </td>
                                                </tr>
                                            )}
                                        </React.Fragment>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>
                    <div className="mt-4 flex items-center justify-between px-2">
                        <p className="text-[10px] text-gray-400 font-bold uppercase tracking-widest">
                            Total de registros na amostra: <span className="text-gray-600">{sampleData.length}</span>
                        </p>
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <div className="w-2.5 h-2.5 bg-emerald-500 rounded-full"></div>
                                <span className="text-[9px] font-black text-gray-500 uppercase">Mapeado no Banco ({stats.mapeado}%)</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <div className="w-2.5 h-2.5 bg-amber-400 rounded-full"></div>
                                <span className="text-[9px] font-black text-gray-500 uppercase">Mapeamento Incompleto ({stats.incompleto}%)</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <div className="w-2.5 h-2.5 bg-gray-300 rounded-full"></div>
                                <span className="text-[9px] font-black text-gray-500 uppercase">Não Mapeado ({stats.nao_mapeado}%)</span>
                            </div>
                        </div>
                    </div>
                </div>
            </Card>

            <div className="bg-white rounded-lg shadow mt-8">
                <div className="p-6 border-b border-gray-200 flex flex-col md:flex-row justify-between items-center bg-white rounded-t-lg gap-4">
                    <div className="flex flex-col md:flex-row items-start md:items-center gap-4">
                        <div className="flex items-center gap-3">
                            <div className="h-8 w-1 bg-indigo-600 rounded-full"></div>
                            <h3 className="text-lg font-bold text-gray-900">Trabalhos por Região</h3>
                        </div>

                        <div className="flex bg-gray-100 p-1 rounded-lg border border-gray-200 shadow-inner">
                            <button
                                onClick={() => setViewModeRegion('table')}
                                className={`p-2 rounded-md transition-all ${viewModeRegion === 'table' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                                title="Visualização em Tabela"
                            >
                                <TableIcon size={20} />
                            </button>
                            <button
                                onClick={() => setViewModeRegion('chart')}
                                className={`p-2 rounded-md transition-all ${viewModeRegion === 'chart' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                                title="Visualização em Gráfico"
                            >
                                <ChartIcon size={20} />
                            </button>
                        </div>

                        {viewModeRegion === 'chart' && (
                            <div className="flex items-center gap-2 bg-gray-50 px-3 py-1 rounded-full border border-gray-100">
                                <button
                                    onClick={() => setCurrentSlideRegion(prev => (prev === 0 ? 2 : prev - 1))}
                                    className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronLeft size={18} />
                                </button>
                                <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest min-w-[120px] text-center">
                                    {currentSlideRegion === 0 ? "Qtd. de Programas" : currentSlideRegion === 1 ? "Teses vs Dissert." : "Total de Trabalhos"}
                                </span>
                                <button
                                    onClick={() => setCurrentSlideRegion(prev => (prev === 2 ? 0 : prev + 1))}
                                    className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronRight size={18} />
                                </button>
                            </div>
                        )}
                    </div>

                    <ActionButtons
                        onCsv={() => exportToCSV_Grade([
                            ['Região', 'Qtd. Programas', 'Qtd. Dissertações', 'Qtd. Teses', 'Total Trabalhos'],
                            ...(regionStats || []).map(row => [row?.regiao || '', row?.ppgs || 0, row?.dissertacoes || 0, row?.teses || 0, (row?.dissertacoes || 0) + (row?.teses || 0)])
                        ], 'trabalhos_por_regiao')}
                        onImage={() => exportToImage('region-stats-content', `trabalhos_regiao_${viewModeRegion}_${currentSlideRegion}`)}
                    />
                </div>

                <div id="region-stats-content" className="p-6 bg-white rounded-b-lg">
                    {viewModeRegion === 'table' ? (
                        <div className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-300 border border-gray-300 rounded-lg overflow-hidden shadow-sm">
                                <thead className="bg-gray-100/50">
                                    <tr>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-gray-500 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Região Geográfica</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-emerald-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Qtd. Programas</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-indigo-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Qtd. Dissertações</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-blue-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Qtd. Teses</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-gray-800 uppercase tracking-widest border-b border-gray-300">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-300">
                                    {(regionStats || []).map((row, idx) => (
                                        <tr key={idx} className="hover:bg-indigo-50/10 transition-colors">
                                            <td className="px-4 py-2 whitespace-nowrap text-[11px] text-center font-bold text-gray-700 border-r border-gray-300">
                                                {row?.regiao}
                                            </td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-emerald-600 border-r border-gray-300">{(row?.ppgs || 0).toLocaleString()}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-indigo-600 border-r border-gray-300">{(row?.dissertacoes || 0).toLocaleString()}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-blue-600 border-r border-gray-300">{(row?.teses || 0).toLocaleString()}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-gray-800">{((row?.dissertacoes || 0) + (row?.teses || 0)).toLocaleString()}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    ) : (
                        <div className="animate-in fade-in zoom-in-95 duration-500">
                            {currentSlideRegion === 0 ? <RegionPpgChart /> : currentSlideRegion === 1 ? <RegionComparisonChart /> : <RegionTotalChart />}
                        </div>
                    )}
                </div>
            </div>

            <div className="bg-white rounded-lg shadow mt-8">
                <div className="p-6 border-b border-gray-200 flex flex-col md:flex-row justify-between items-center bg-white rounded-t-lg gap-4">
                    <div className="flex flex-col md:flex-row items-start md:items-center gap-4">
                        <div className="flex items-center gap-3">
                            <div className="h-8 w-1 bg-indigo-600 rounded-full"></div>
                            <h3 className="text-lg font-bold text-gray-900">Trabalhos por Nota da Capes</h3>
                        </div>

                        <div className="flex bg-gray-100 p-1 rounded-lg border border-gray-200 shadow-inner">
                            <button
                                onClick={() => setViewModeGrade('table')}
                                className={`p-2 rounded-md transition-all ${viewModeGrade === 'table' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                                title="Visualização em Tabela"
                            >
                                <TableIcon size={20} />
                            </button>
                            <button
                                onClick={() => setViewModeGrade('chart')}
                                className={`p-2 rounded-md transition-all ${viewModeGrade === 'chart' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                                title="Visualização em Gráfico"
                            >
                                <ChartIcon size={20} />
                            </button>
                        </div>

                        {viewModeGrade === 'chart' && (
                            <div className="flex items-center gap-2 bg-gray-50 px-3 py-1 rounded-full border border-gray-100">
                                <button
                                    onClick={() => setCurrentSlideGrade(prev => (prev === 0 ? 1 : 0))}
                                    className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronLeft size={18} />
                                </button>
                                <span className="text-[10px] font-black text-gray-400 uppercase tracking-widest min-w-[120px] text-center">
                                    {currentSlideGrade === 0 ? "Teses vs Dissert." : "Total"}
                                </span>
                                <button
                                    onClick={() => setCurrentSlideGrade(prev => (prev === 1 ? 0 : 1))}
                                    className="p-1 hover:bg-gray-200 rounded-full transition-colors text-gray-500"
                                >
                                    <ChevronRight size={18} />
                                </button>
                            </div>
                        )}
                    </div>

                    <ActionButtons
                        onCsv={() => exportToCSV_Grade([
                            ['Nota Capes', 'Qtd. Dissertações', 'Qtd. Teses', 'Total Trabalhos'],
                            ...(gradeStats || []).map(row => [row?.nota || '', row?.dissertacoes || 0, row?.teses || 0, (row?.dissertacoes || 0) + (row?.teses || 0)])
                        ], 'trabalhos_por_nota_capes')}
                        onImage={() => exportToImage('grade-stats-content', `trabalhos_nota_capes_${viewModeGrade}_${currentSlideGrade}`)}
                    />
                </div>
                <div id="grade-stats-content" className="p-6 bg-white rounded-b-lg">
                    {viewModeGrade === 'table' ? (
                        <div className="overflow-x-auto">
                            <table className="min-w-full divide-y divide-gray-300 border border-gray-300 rounded-lg overflow-hidden shadow-sm">
                                <thead className="bg-gray-100/50">
                                    <tr>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-gray-500 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Nota Capes</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-indigo-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Qtd. Dissertações</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-blue-600 uppercase tracking-widest border-b border-gray-300 border-r border-gray-300">Qtd. Teses</th>
                                        <th className="px-4 py-2 text-center text-[10px] font-bold text-gray-800 uppercase tracking-widest border-b border-gray-300">Total Trabalhos</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-300">
                                    {(gradeStats || []).map((row, idx) => (
                                        <tr key={idx} className="hover:bg-indigo-50/10 transition-colors">
                                            <td className="px-4 py-2 whitespace-nowrap text-[11px] text-center font-bold text-gray-700 border-r border-gray-300">{row?.nota}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-indigo-600 border-r border-gray-300">{(row?.dissertacoes || 0).toLocaleString()}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-blue-600 border-r border-gray-300">{(row?.teses || 0).toLocaleString()}</td>
                                            <td className="px-4 py-2 whitespace-nowrap text-xs text-center font-bold text-gray-800">{((row?.dissertacoes || 0) + (row?.teses || 0)).toLocaleString()}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    ) : (
                        <div className="animate-in fade-in zoom-in-95 duration-500">
                            {currentSlideGrade === 0 ? <GradeComparisonChart /> : <GradeTotalChart />}
                        </div>
                    )}
                </div>
            </div>
            <div className="pt-8">
                <PyramidChart />
            </div>
        </div>
    );
};

export default Amostra;

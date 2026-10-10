import React, { useState, useEffect } from 'react';
import NavBar from '../components/NavBar';
import Pagination from '../components/Pagination';
import { getVectorizationSummary } from '../services/api';
import { Layers, Database, Cpu, Share2, Info, ChevronRight, Activity, HelpCircle, X, Sparkles, BookOpen, Tag } from 'lucide-react';

const Vetorizacao = () => {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState(1);
    const [pageSize] = useState(50);
    const [showImportance, setShowImportance] = useState(false);
    const [dataset, setDataset] = useState('completo'); // 'completo' ou 'reduzido'

    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                const res = await getVectorizationSummary(page, pageSize, dataset);
                setData(res);
            } catch (error) {
                console.error("Erro ao buscar dados de vetorização", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [page, pageSize, dataset]);

    const steps = [
        {
            title: "Concatenação",
            icon: <Database className="text-blue-500" />,
            desc: "União dos campos textuais (Título + Palavras-chave + Resumo) em um único bloco de dados bruto."
        },
        {
            title: "Processamento PLN",
            icon: <Cpu className="text-purple-500" />,
            desc: "Tokenização, remoção de stopwords e lematização usando spaCy Large."
        },
        {
            title: "Vetorização & IA",
            icon: <Layers className="text-indigo-500" />,
            desc: "Conversão de texto em vetores numéricos via TF-IDF e Embeddings da OpenAI (3072 dimensões)."
        },
        {
            title: "Similaridade de Cosseno",
            icon: <Activity className="text-rose-500" />,
            desc: "Cálculo da distância angular entre vetores para definir a relevância de cada trabalho em relação ao centroide temático."
        },
        {
            title: "Projeção 3D (PCA)",
            icon: <Share2 className="text-emerald-500" />,
            desc: "Redução de dimensionalidade (PCA) para transformar vetores complexos em coordenadas (X, Y, Z) visualizáveis."
        }
    ];

    return (
        <div className="min-h-screen bg-gray-50 pb-12">
            <NavBar />

            <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-8">
                <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden mb-8">
                    <div className="p-8 flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-gradient-to-r from-indigo-50 to-white">
                        <div className="flex-1">
                            <div className="flex items-center gap-3 mb-2">
                                <div className="p-2 bg-indigo-600 rounded-lg shadow-md">
                                    <Activity className="text-white" size={24} />
                                </div>
                                <h1 className="text-2xl font-bold text-gray-900">Análise Comparativa de Vetorização</h1>
                            </div>
                            <p className="text-gray-600 max-w-2xl text-sm leading-relaxed">
                                Visualize o processamento estatístico (TF-IDF) em comparação com o processamento semântico de IA (OpenAI). A IA identifica proximidade mesmo com palavras diferentes.
                            </p>
                        </div>

                            <div data-testid="vet-total-card" className="bg-indigo-700 px-8 py-4 rounded-xl shadow-lg text-white flex flex-col items-center justify-center min-w-[200px]">
                                <span className="text-indigo-200 text-[10px] uppercase font-bold tracking-widest mb-1">Total Processado</span>
                                <div data-testid="vet-total" className="text-4xl font-black">{data?.total || '...'}</div>
                            <span className="text-indigo-200 text-[10px] mt-1 italic text-center">Publicações</span>
                        </div>
                    </div>

                    <div className="p-8 relative border-t border-gray-100">
                        <div className="flex justify-between items-center mb-8">
                            <h2 className="text-sm font-bold text-gray-400 uppercase tracking-widest">Pipeline de Dados</h2>
                            <button
                                data-testid="vet-importance-toggle"
                                onClick={() => setShowImportance(!showImportance)}
                                className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold transition-all ${showImportance ? 'bg-indigo-600 text-white shadow-md' : 'bg-indigo-50 text-indigo-700 hover:bg-indigo-100'}`}
                            >
                                {showImportance ? <X size={14} /> : <HelpCircle size={14} />}
                                Por que usar IA?
                            </button>
                        </div>

                        {showImportance && (
                            <div className="mb-8 p-6 bg-amber-50 rounded-xl border border-amber-100 animate-in fade-in slide-in-from-top-2">
                                <p className="text-sm text-amber-900 leading-relaxed font-medium">
                                    Enquanto o **TF-IDF** foca na frequência exata de palavras, os **Embeddings de IA** entendem o significado. Ex: Um trabalho sobre "Mobilidade Urbana" e outro sobre "Trânsito nas Cidades" serão considerados próximos pela IA, mesmo que não compartilhem palavras idênticas.
                                </p>
                            </div>
                        )}

                        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
                            {steps.map((step, index) => (
                                <div key={index} className="relative flex flex-col items-center text-center p-4 rounded-xl border border-transparent hover:border-gray-50 transition-all duration-300">
                                    <div className="h-14 w-14 rounded-full bg-white shadow-sm border border-gray-100 flex items-center justify-center mb-4 text-2xl group-hover:scale-110 transition-transform">
                                        {step.icon}
                                    </div>
                                    <h3 className="font-bold text-gray-900 mb-2 text-sm">{step.title}</h3>
                                    <p className="text-[11px] text-gray-500 leading-relaxed">{step.desc}</p>
                                    {index < steps.length - 1 && (
                                        <div className="hidden md:block absolute top-10 -right-4 text-gray-200">
                                            <ChevronRight size={24} />
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

                <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                    <div className="p-6 border-b border-gray-100 flex flex-col sm:flex-row sm:items-center justify-between bg-gray-50/50 gap-4">
                        <div className="flex flex-col sm:flex-row sm:items-center gap-4">
                            <div className="flex items-center gap-2">
                                <h2 className="text-lg font-bold text-gray-900">Dataset de Vetores</h2>
                                <span className="text-[10px] font-bold bg-amber-100 text-amber-700 px-2 py-0.5 rounded">MODO COMPARATIVO</span>
                            </div>
                            
                            {/* Dataset selector pills */}
                            <div className="flex bg-gray-200/60 p-0.5 rounded-lg gap-0.5 w-fit border border-gray-200">
                                <button
                                    data-testid="vet-dataset-completo"
                                    onClick={() => { setDataset('completo'); setPage(1); }}
                                    className={`flex items-center gap-1.5 px-3.5 py-1 rounded-md text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'completo' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-400 hover:text-gray-900'}`}
                                >
                                    <BookOpen size={11} />
                                    <span>Completo</span>
                                </button>
                                <button
                                    data-testid="vet-dataset-reduzido"
                                    onClick={() => { setDataset('reduzido'); setPage(1); }}
                                    className={`flex items-center gap-1.5 px-3.5 py-1 rounded-md text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'reduzido' ? 'bg-emerald-600 text-white shadow-sm' : 'text-gray-400 hover:text-gray-900'}`}
                                >
                                    <Tag size={11} />
                                    <span>Reduzido</span>
                                </button>
                                <button
                                    data-testid="vet-dataset-pares"
                                    onClick={() => { setDataset('pares'); setPage(1); }}
                                    className={`flex items-center gap-1.5 px-3.5 py-1 rounded-md text-[10px] font-black uppercase tracking-widest transition-all ${dataset === 'pares' ? 'bg-teal-600 text-white shadow-sm' : 'text-gray-400 hover:text-gray-900'}`}
                                >
                                    <Layers size={11} />
                                    <span>Pares</span>
                                </button>
                            </div>
                        </div>
                        <div className="text-xs text-gray-500 font-medium">
                            {data?.total || 0} registros encontrados
                        </div>
                    </div>
                    <div data-testid="vet-table" className="overflow-x-auto">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-bold text-gray-500 uppercase tracking-wider w-auto">Publicação</th>
                                    <th className="px-6 py-3 text-center text-[10px] font-bold text-gray-400 uppercase tracking-wider bg-gray-50/50 border-x border-gray-100 w-48">TF-IDF (Estatístico)</th>
                                    <th className="px-6 py-3 text-center text-[10px] font-bold text-amber-600 uppercase tracking-wider border-x border-amber-50 bg-amber-50/20 w-48">OpenAI (IA Semântica)</th>
                                </tr>
                                <tr>
                                    <th className="px-6 py-1"></th>
                                    <th className="px-6 py-2 text-center text-[9px] text-gray-400 bg-gray-50/50 border-x border-gray-100">Similaridade | Coordenadas</th>
                                    <th className="px-6 py-2 text-center text-[9px] text-amber-500 border-x border-amber-50 bg-amber-50/20">Similaridade | Coordenadas</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {loading ? (
                                    [...Array(10)].map((_, i) => (
                                        <tr key={i} className="animate-pulse">
                                            <td colSpan="3" className="px-6 py-4 h-16 bg-gray-50/30"></td>
                                        </tr>
                                    ))
                                ) : (
                                    data?.sample?.map((s, index) => (
                                        <tr key={index} data-testid="vet-row" className="group hover:bg-gray-50/80 transition-colors">
                                            <td className="px-6 py-4 border-l-4 border-l-transparent group-hover:border-l-indigo-500 transition-all">
                                                <div className="text-sm font-bold text-gray-900 leading-tight max-w-2xl break-words">{s.titulo}</div>
                                                <div className="flex items-center gap-2 mt-1">
                                                    <span className="text-[10px] text-gray-400 font-mono">ID: {s.publication_id}</span>
                                                    <span className="text-[10px] text-gray-500 italic truncate max-w-md">{s.lematizacao?.substring(0, 100)}...</span>
                                                </div>
                                            </td>

                                            {/* Colunas TF-IDF */}
                                            <td className="px-6 py-4 text-center bg-gray-50/20 border-x border-gray-50">
                                                <div className="flex flex-col items-center gap-1">
                                                    <div className="px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-600">
                                                        {parseFloat(s.similaridade || 0).toFixed(4)}
                                                    </div>
                                                    <div className="flex gap-1">
                                                        {s.coordenadas ? JSON.parse(s.coordenadas).map((c, i) => (
                                                            <span key={i} className="text-[9px] font-mono text-gray-400">
                                                                {c.toFixed(1)}
                                                            </span>
                                                        )) : '-'}
                                                    </div>
                                                </div>
                                            </td>

                                            {/* Colunas IA */}
                                            <td className="px-6 py-4 text-center border-x border-amber-50 bg-amber-50/10">
                                                <div className="flex flex-col items-center gap-1">
                                                    {s.similaridade_ia ? (
                                                        <>
                                                            <div className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-100 text-amber-700">
                                                                {parseFloat(s.similaridade_ia).toFixed(4)}
                                                            </div>
                                                            <div className="flex gap-1">
                                                                {s.coordenadas_ia ? JSON.parse(s.coordenadas_ia).map((c, i) => (
                                                                    <span key={i} className="text-[9px] font-mono text-amber-500 font-bold">
                                                                        {c.toFixed(1)}
                                                                    </span>
                                                                )) : '-'}
                                                            </div>
                                                        </>
                                                    ) : (
                                                        <span className="text-[10px] text-gray-400 italic">Pendente</span>
                                                    )}
                                                </div>
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                    {data && (
                        <Pagination
                            currentPage={page}
                            totalCount={data.total}
                            pageSize={pageSize}
                            onPageChange={(p) => setPage(p)}
                        />
                    )}
                </div>
            </main>
        </div>
    );
};

export default Vetorizacao;

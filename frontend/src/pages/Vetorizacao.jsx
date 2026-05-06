import React, { useState, useEffect } from 'react';
import NavBar from '../components/NavBar';
import Pagination from '../components/Pagination';
import { getVectorizationSummary } from '../services/api';
import { Layers, Database, Cpu, Share2, Info, ChevronRight, Activity, HelpCircle, X } from 'lucide-react';

const Vetorizacao = () => {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState(1);
    const [pageSize] = useState(50);
    const [showImportance, setShowImportance] = useState(false);

    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                const res = await getVectorizationSummary(page, pageSize);
                setData(res);
            } catch (error) {
                console.error("Erro ao buscar dados de vetorização", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [page, pageSize]);

    const steps = [
        {
            title: "Concatenação",
            icon: <Database className="text-blue-500" />,
            desc: "União dos campos textuais (Título + Palavras-chave + Resumo) em um único bloco de dados bruto."
        },
        {
            title: "Pré-processamento (PLN)",
            icon: <Cpu className="text-purple-500" />,
            desc: "Tokenização, remoção de stopwords (preservando termos técnicos) e lematização usando o modelo spaCy Large."
        },
        {
            title: "Vetorização (TF-IDF)",
            icon: <Layers className="text-indigo-500" />,
            desc: "Conversão de texto em representação numérica baseada na relevância estatística dos termos (TF-IDF + LSA)."
        },
        {
            title: "Projeção 3D (PCA)",
            icon: <Share2 className="text-emerald-500" />,
            desc: "Redução de 300 dimensões para eixos (X, Y, Z) e cálculo de similaridade de cosseno em relação à média global."
        }
    ];

    return (
        <div className="min-h-screen bg-gray-50 pb-12">
            <NavBar />

            <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-8">
                {/* Header com Estatísticas ao lado */}
                <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden mb-8">
                    <div className="p-8 flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-gradient-to-r from-indigo-50 to-white">
                        <div className="flex-1">
                            <div className="flex items-center gap-3 mb-2">
                                <div className="p-2 bg-indigo-600 rounded-lg shadow-md">
                                    <Activity className="text-white" size={24} />
                                </div>
                                <h1 className="text-2xl font-bold text-gray-900">Processo de Vetorização e Análise de PLN</h1>
                            </div>
                            <p className="text-gray-600 max-w-2xl text-sm leading-relaxed">
                                A vetorização transforma textos acadêmicos em coordenadas matemáticas, permitindo que o sistema identifique proximidade temática entre pesquisas de forma automatizada e precisa.
                            </p>
                        </div>

                        <div className="bg-indigo-700 px-8 py-4 rounded-xl shadow-lg text-white flex flex-col items-center justify-center min-w-[200px]">
                            <span className="text-indigo-200 text-[10px] uppercase font-bold tracking-widest mb-1">Total Processado</span>
                            <div className="text-4xl font-black">{data?.total || '...'}</div>
                            <span className="text-indigo-200 text-[10px] mt-1 italic text-center">Publicações</span>
                        </div>
                    </div>

                    {/* Explicação das Etapas com "Porque é importante" clicável */}
                    <div className="p-8 relative border-t border-gray-100">
                        <div className="flex justify-between items-center mb-8">
                            <h2 className="text-sm font-bold text-gray-400 uppercase tracking-widest">Fluxo do Pipeline</h2>
                            <button
                                onClick={() => setShowImportance(!showImportance)}
                                className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold transition-all ${showImportance ? 'bg-indigo-600 text-white shadow-md' : 'bg-indigo-50 text-indigo-700 hover:bg-indigo-100'}`}
                            >
                                {showImportance ? <X size={14} /> : <HelpCircle size={14} />}
                                Por que isso é importante?
                            </button>
                        </div>

                        {showImportance && (
                            <div className="mb-8 p-6 bg-indigo-50 rounded-xl border border-indigo-100 animate-in fade-in slide-in-from-top-2">
                                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                    <div className="flex gap-3">
                                        <div className="h-6 w-6 rounded-full bg-indigo-600 flex-shrink-0 flex items-center justify-center text-[10px] font-bold text-white">1</div>
                                        <div>
                                            <h4 className="text-sm font-bold text-indigo-900">Mapeamento Temático</h4>
                                            <p className="text-xs text-indigo-700 mt-1">Identifica conexões entre universidades sem depender de tags manuais ou limitadas.</p>
                                        </div>
                                    </div>
                                    <div className="flex gap-3">
                                        <div className="h-6 w-6 rounded-full bg-indigo-600 flex-shrink-0 flex items-center justify-center text-[10px] font-bold text-white">2</div>
                                        <div>
                                            <h4 className="text-sm font-bold text-indigo-900">Análise de Redes</h4>
                                            <p className="text-xs text-indigo-700 mt-1">Base matemática para a visualização da malha 3D de colaboração científica.</p>
                                        </div>
                                    </div>
                                    <div className="flex gap-3">
                                        <div className="h-6 w-6 rounded-full bg-indigo-600 flex-shrink-0 flex items-center justify-center text-[10px] font-bold text-white">3</div>
                                        <div>
                                            <h4 className="text-sm font-bold text-indigo-900">Detecção de Outliers</h4>
                                            <p className="text-xs text-indigo-700 mt-1">Encontra pesquisas de nicho ou inovadoras que fogem do padrão comum da base.</p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        )}

                        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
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

                {/* Tabela Expandida com Paginação */}
                <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                    <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-gray-50/50">
                        <div className="flex items-center gap-2">
                            <h2 className="text-lg font-bold text-gray-900">Dados da Vetorização</h2>
                            <span className="text-[10px] font-bold bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded">FULL DATASET</span>
                        </div>
                        <div className="text-xs text-gray-500 font-medium">
                            Mostrando {data?.sample?.length || 0} de {data?.total || 0} registros
                        </div>
                    </div>
                    <div className="overflow-x-auto">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-6 py-3 text-left text-xs font-bold text-gray-500 uppercase tracking-wider">Publicação</th>
                                    <th className="px-6 py-3 text-left text-xs font-bold text-gray-500 uppercase tracking-wider">PLN (Lemmas)</th>
                                    <th className="px-6 py-3 text-center text-xs font-bold text-gray-500 uppercase tracking-wider">Similaridade</th>
                                    <th className="px-6 py-3 text-center text-xs font-bold text-gray-500 uppercase tracking-wider">Coordenadas 3D (PCA)</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {loading ? (
                                    [...Array(10)].map((_, i) => (
                                        <tr key={i} className="animate-pulse">
                                            <td colSpan="4" className="px-6 py-4 h-16 bg-gray-50/30"></td>
                                        </tr>
                                    ))
                                ) : (
                                    data?.sample?.map((s, index) => (
                                        <tr key={index} className="group hover:bg-gray-50/80 transition-colors">
                                            <td className="px-6 py-4 border-l-4 border-l-transparent group-hover:border-l-indigo-500 transition-all">
                                                <div className="text-sm font-bold text-gray-900 leading-tight max-w-[300px] break-words">{s.titulo}</div>
                                                <div className="flex items-center gap-2 mt-1">
                                                    <span className="text-[10px] text-gray-400 uppercase tracking-tight font-mono">Pub ID: {s.publication_id}</span>
                                                    <span className={`text-[10px] font-mono uppercase tracking-tight ${s.tipo_documento === 'Tese'
                                                        ? 'text-blue-600'
                                                        : 'text-emerald-600'
                                                        }`}>
                                                        {s.tipo_documento}
                                                    </span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4">
                                                <div className="text-[11px] text-gray-500 leading-snug italic max-w-md max-h-24 overflow-y-auto pr-2 custom-scrollbar" title={s.lematizacao}>
                                                    {s.lematizacao}
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 text-center">
                                                <div className={`inline-block px-2.5 py-1 rounded text-xs font-bold border ${parseFloat(s.similaridade) > 0.15
                                                    ? 'bg-emerald-50 text-emerald-700 border-emerald-100'
                                                    : 'bg-indigo-50 text-indigo-700 border-indigo-100'
                                                    }`}>
                                                    {parseFloat(s.similaridade || 0).toFixed(4)}
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 text-center">
                                                <div className="flex justify-center gap-1">
                                                    {s.coordenadas ? JSON.parse(s.coordenadas).map((c, i) => (
                                                        <span key={i} className="text-[10px] font-mono font-bold text-gray-500 bg-gray-100 px-1.5 py-0.5 rounded min-w-[45px]">
                                                            {c.toFixed(2)}
                                                        </span>
                                                    )) : 'N/A'}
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

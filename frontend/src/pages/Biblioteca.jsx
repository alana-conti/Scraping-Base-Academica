import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import NavBar from '../components/NavBar';
import { getSavedPublications, removeSavedPublication, getSavedAnalyses, removeSavedAnalysis } from '../services/api';
import { AuthContext } from '../contexts/AuthContext';
import { BookmarkMinus, BarChart2, Trash2, Library, Target, ExternalLink, ChevronDown, ChevronUp, ArrowLeft } from 'lucide-react';
import PdfCell from '../components/PdfCell';
import TopicoEspecifico from '../components/TopicoEspecifico';

const Biblioteca = () => {
    const { user, loading: authLoading } = useContext(AuthContext);
    const navigate = useNavigate();
    
    const [activeTab, setActiveTab] = useState('publicacoes');
    const [publications, setPublications] = useState([]);
    const [analyses, setAnalyses] = useState([]);
    const [loading, setLoading] = useState(true);
    const [expandedPubId, setExpandedPubId] = useState(null);
    const [viewingAnalysis, setViewingAnalysis] = useState(null);

    const fetchData = async () => {
        setLoading(true);
        try {
            if (activeTab === 'publicacoes') {
                const pubs = await getSavedPublications();
                setPublications(pubs);
            } else {
                const an = await getSavedAnalyses();
                setAnalyses(an);
            }
        } catch (error) {
            console.error("Erro ao buscar dados", error);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (authLoading) return;
        if (!user) {
            navigate('/');
            return;
        }
        fetchData();
    }, [activeTab, user, authLoading]);

    const handleRemovePublication = async (pubId) => {
        try {
            await removeSavedPublication(pubId);
            setPublications(prev => prev.filter(p => p.id !== pubId));
        } catch (e) {
            console.error("Erro", e);
        }
    };

    const handleRemoveAnalysis = async (analysisId) => {
        if (!window.confirm("Deseja realmente apagar esta análise salva?")) return;
        try {
            await removeSavedAnalysis(analysisId);
            setAnalyses(prev => prev.filter(a => a.id !== analysisId));
        } catch (e) {
            console.error("Erro", e);
        }
    };

    const handleLoadAnalysis = (analysis) => {
        setViewingAnalysis(analysis);
    };

    if (authLoading) {
        return (
            <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <div className="w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin"></div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-gray-50 flex flex-col font-sans">
            <NavBar />
            <div className="flex-1 w-full max-w-7xl mx-auto py-8 px-4 sm:px-6 lg:px-8 space-y-6">
                <div className="flex items-center gap-3 mb-6">
                    <div className="p-3 bg-indigo-100 rounded-xl">
                        <Library className="text-indigo-600" size={24} />
                    </div>
                    <div>
                        <h1 className="text-2xl font-bold text-gray-900">Minha Biblioteca</h1>
                        <p className="text-sm text-gray-500">Gerencie suas publicações e análises salvas.</p>
                    </div>
                </div>

                {/* Tabs */}
                <div data-testid="biblioteca-tabs" className="flex space-x-1 bg-gray-200/50 p-1 rounded-xl w-fit">
                    <button
                        data-testid="biblioteca-tab-publicacoes"
                        onClick={() => setActiveTab('publicacoes')}
                        className={`flex items-center gap-2 px-6 py-2.5 text-sm font-medium rounded-lg transition-all ${
                            activeTab === 'publicacoes' 
                                ? 'bg-white text-indigo-700 shadow-sm' 
                                : 'text-gray-600 hover:text-gray-900 hover:bg-gray-200'
                        }`}
                    >
                        <Library size={18} />
                        Publicações Salvas
                    </button>
                    <button
                        data-testid="biblioteca-tab-analises"
                        onClick={() => setActiveTab('analises')}
                        className={`flex items-center gap-2 px-6 py-2.5 text-sm font-medium rounded-lg transition-all ${
                            activeTab === 'analises' 
                                ? 'bg-white text-indigo-700 shadow-sm' 
                                : 'text-gray-600 hover:text-gray-900 hover:bg-gray-200'
                        }`}
                    >
                        <BarChart2 size={18} />
                        Análises Personalizadas
                    </button>
                </div>

                {/* Content */}
                {loading ? (
                    <div className="py-20 flex justify-center"><div className="w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin"></div></div>
                ) : activeTab === 'publicacoes' ? (
                    <div data-testid="biblioteca-pubs" className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
                        {publications.length === 0 ? (
                            <div data-testid="biblioteca-empty" className="p-12 text-center text-gray-500">
                                <BookmarkMinus size={48} className="mx-auto mb-4 text-gray-300" />
                                <p className="text-lg font-medium">Você ainda não salvou nenhuma publicação.</p>
                                <p className="text-sm mt-1">Navegue pelas publicações e clique no ícone de salvar para adicioná-las aqui.</p>
                            </div>
                        ) : (
                            <div className="overflow-x-auto">
                                <table className="w-full text-left">
                                    <thead className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase">
                                        <tr>
                                            <th className="px-4 py-3 w-16 text-center">Remover</th>
                                            <th className="px-4 py-3">Título</th>
                                            <th className="px-4 py-3 w-40">Universidade / PPG</th>
                                            <th className="px-4 py-3 w-20">Ano</th>
                                            <th className="px-4 py-3 w-20 text-center">PDF</th>
                                            <th className="px-4 py-3 w-32">Data do Salvo</th>
                                            <th className="px-4 py-3 w-10"></th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-gray-100 text-sm">
                                        {publications.map(pub => (
                                            <React.Fragment key={pub.id}>
                                                <tr data-testid="saved-pub-row" className="hover:bg-indigo-50/50 transition-colors cursor-pointer" onClick={() => setExpandedPubId(expandedPubId === pub.id ? null : pub.id)}>
                                                <td className="px-4 py-3 text-center" onClick={(e) => e.stopPropagation()}>
                                                    <button 
                                                        data-testid="saved-pub-remove"
                                                        onClick={(e) => { e.stopPropagation(); handleRemovePublication(pub.id); }}
                                                        className="text-red-400 hover:text-red-600 p-1.5 rounded-full hover:bg-red-50 transition-colors"
                                                        title="Remover da Biblioteca"
                                                    >
                                                        <BookmarkMinus size={18} />
                                                    </button>
                                                </td>
                                                <td className="px-4 py-3">
                                                    <div className="font-medium text-gray-900 mb-1">{pub.titulo}</div>
                                                    <div className="text-xs text-gray-500">Autor: {pub.autor}</div>
                                                </td>
                                                <td className="px-4 py-3 text-gray-500 text-xs">
                                                    {pub.universidade}<br/>
                                                    {pub.sigla !== 'N/A' && <span className="font-semibold">{pub.sigla}</span>}
                                                </td>
                                                <td className="px-4 py-3 text-gray-500">{pub.ano || '-'}</td>
                                                <td className="px-4 py-3 text-center" onClick={(e) => e.stopPropagation()}>
                                                    <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                                </td>
                                                <td className="px-4 py-3 text-gray-400 text-xs">
                                                    {new Date(pub.saved_at).toLocaleDateString()}
                                                </td>
                                                <td className="px-4 py-3 text-center text-gray-400">
                                                    {expandedPubId === pub.id ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
                                                </td>
                                            </tr>
                                            {expandedPubId === pub.id && (
                                                <tr className="bg-indigo-50/10 shadow-inner">
                                                    <td colSpan="7" className="px-10 py-5 border-b border-gray-100">
                                                        <div className="flex flex-col gap-4 text-xs text-gray-700">
                                                            <div className="w-full">
                                                                <div className="flex items-center justify-between mb-2 border-b border-gray-200 pb-1">
                                                                    <p className="font-semibold text-gray-900">Resumo</p>
                                                                    {pub.tipo_documento && (
                                                                        <span className={`px-2 py-0.5 text-[10px] font-bold rounded uppercase tracking-widest border ${
                                                                            pub.tipo_documento.toLowerCase() === 'tese' ? 'bg-blue-50 text-blue-600 border-blue-200' : 'bg-emerald-50 text-emerald-600 border-emerald-200'
                                                                        }`}>
                                                                            {pub.tipo_documento}
                                                                        </span>
                                                                    )}
                                                                </div>
                                                                <p className="text-justify leading-relaxed max-h-40 overflow-y-auto pr-2 bg-white p-3 rounded border border-gray-100 shadow-sm mt-2">{pub.resumo || 'Resumo não disponibilizado na fonte.'}</p>
                                                            </div>
                                                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-1">
                                                                <div>
                                                                    <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Autoria</p>
                                                                    <div className="space-y-1 mt-2">
                                                                        <p><span className="font-medium text-gray-500">Autor(a):</span> {pub.autor || 'N/A'}</p>
                                                                        <p><span className="font-medium text-gray-500">Orientador(a):</span> {pub.orientador || 'N/A'}</p>
                                                                        <p><span className="font-medium text-gray-500">Coorientador(a):</span> {pub.coorientador || 'N/A'}</p>
                                                                    </div>
                                                                    <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1 mt-4">Palavras-chave</p>
                                                                    <p className="italic text-indigo-700 mt-2">{pub.palavras_chave || 'N/A'}</p>
                                                                </div>
                                                                <div>
                                                                    <p className="font-semibold text-gray-900 mb-2 border-b border-gray-200 pb-1">Acesso Externo</p>
                                                                    <div className="mt-2 text-left flex items-center gap-2">
                                                                        <PdfCell link_pdf={pub.link_pdf} caminho_local={pub.caminho_local} pub_id={pub.id} />
                                                                        {pub.fonte_url && <a href={pub.fonte_url} target="_blank" rel="noopener noreferrer" className="w-fit text-[11px] bg-indigo-50 text-indigo-600 hover:bg-indigo-100 border border-indigo-200 px-3 py-1.5 rounded flex items-center gap-1 font-medium transition-colors"><ExternalLink size={12}/> Abrir no Repositório Fonte</a>}
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    </td>
                                                </tr>
                                            )}
                                            </React.Fragment>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                    </div>
                ) : viewingAnalysis ? (
                    <div className="space-y-6 animate-in slide-in-from-right-8 duration-500">
                        <div className="flex items-center gap-4 bg-white p-4 rounded-xl shadow-sm border border-gray-200">
                            <button 
                                onClick={() => setViewingAnalysis(null)}
                                className="flex items-center gap-2 px-3 py-1.5 text-sm font-medium text-gray-600 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
                            >
                                <ArrowLeft size={16} />
                                Voltar para Minhas Análises
                            </button>
                            <h2 className="text-xl font-bold text-gray-900 line-clamp-1 border-l-2 pl-4 border-gray-300">
                                {viewingAnalysis.title}
                            </h2>
                        </div>
                        <TopicoEspecifico initialBasketIds={viewingAnalysis.basket_ids} readOnly={true} />
                    </div>
                ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                        {analyses.length === 0 ? (
                            <div className="col-span-full p-12 text-center text-gray-500 bg-white rounded-xl shadow-sm border border-gray-200">
                                <Target size={48} className="mx-auto mb-4 text-gray-300" />
                                <p className="text-lg font-medium">Nenhuma análise salva.</p>
                                <p className="text-sm mt-1">Use a aba de Tópico Específico para criar e salvar seus recortes analíticos.</p>
                            </div>
                        ) : (
                            analyses.map(analysis => (
                                <div key={analysis.id} className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 flex flex-col hover:border-indigo-300 transition-all hover:shadow-md">
                                    <div className="flex justify-between items-start mb-4">
                                        <div className="p-2 bg-indigo-50 rounded-lg text-indigo-600">
                                            <BarChart2 size={24} />
                                        </div>
                                        <button 
                                            onClick={() => handleRemoveAnalysis(analysis.id)}
                                            className="text-gray-400 hover:text-red-500 p-1 transition-colors"
                                            title="Excluir Análise"
                                        >
                                            <Trash2 size={16} />
                                        </button>
                                    </div>
                                    <h3 className="text-lg font-bold text-gray-900 line-clamp-2 mb-1" title={analysis.title}>{analysis.title}</h3>
                                    <p className="text-xs text-gray-400 mb-6 flex items-center gap-1">
                                        Salvo em {new Date(analysis.saved_at).toLocaleDateString()}
                                    </p>
                                    
                                    <div className="mt-auto space-y-4">
                                        <div className="bg-gray-50 rounded-lg p-3 flex justify-between items-center text-sm">
                                            <span className="text-gray-500 font-medium">Tamanho da Amostra</span>
                                            <span className="font-bold text-gray-900">{analysis.basket_ids.length} trabalhos</span>
                                        </div>
                                        <button 
                                            onClick={() => handleLoadAnalysis(analysis)}
                                            className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-sm transition-colors flex items-center justify-center gap-2"
                                        >
                                            <BarChart2 size={16} />
                                            Visualizar Análise
                                        </button>
                                    </div>
                                </div>
                            ))
                        )}
                    </div>
                )}
            </div>
        </div>
    );
};

export default Biblioteca;

import React, { useState, useEffect, useContext } from 'react';
import { Settings, Cpu, RefreshCw, CheckCircle, AlertCircle, Clock, Filter, List, BarChart3 } from 'lucide-react';
import NavBar from '../components/NavBar';
import Card from '../components/Card';
import Button from '../components/Button';
import ScrapeModal from '../components/ScrapeModal';
import { AuthContext } from '../contexts/AuthContext';
import { 
    startScrape, 
    startEmbeddingsBatch, 
    collectEmbeddingsBatch, 
    getEmbeddingsBatchStatus,
    getUniversities,
    processAIAnalytics
} from '../services/api';

const StatCard = ({ title, value, icon: Icon, colorClass, loading = false, isId = false }) => (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 flex items-center justify-between">
        <div className="flex-1 min-w-0">
            <p className="text-[10px] font-black text-gray-400 uppercase tracking-widest mb-1">{title}</p>
            {loading ? (
                <div className="h-8 w-24 bg-gray-100 animate-pulse rounded"></div>
            ) : (
                <p className={`${isId ? 'text-[11px] break-all font-mono leading-relaxed' : 'text-lg font-bold'} text-gray-900`} title={value}>
                    {value}
                </p>
            )}
        </div>
        <div className={`p-3 rounded-lg ${colorClass} ml-4 shrink-0`}>
            <Icon size={24} />
        </div>
    </div>
);

const AdminControl = () => {
    const { user } = useContext(AuthContext);
    const [scraping, setScraping] = useState(false);
    const [isScrapeModalOpen, setIsScrapeModalOpen] = useState(false);
    
    const [batchLoading, setBatchLoading] = useState(false);
    const [collectLoading, setCollectLoading] = useState(false);
    const [processLoading, setProcessLoading] = useState(false);
    const [statusLoading, setStatusLoading] = useState(false);
    const [batchStatus, setBatchStatus] = useState(null);
    const [message, setMessage] = useState(null);

    // Batch Config State
    const [selectedUniversity, setSelectedUniversity] = useState('');
    const [batchLimit, setBatchLimit] = useState('');
    const [universities, setUniversitiesList] = useState([]);

    const fetchInitialData = async () => {
        setStatusLoading(true);
        try {
            const [statusData, univsData] = await Promise.all([
                getEmbeddingsBatchStatus(),
                getUniversities()
            ]);
            setBatchStatus(statusData);
            setUniversitiesList(univsData);
        } catch (error) {
            console.error("Erro ao buscar dados iniciais", error);
        } finally {
            setStatusLoading(false);
        }
    };

    useEffect(() => {
        if (user && user.role === 'admin') {
            fetchInitialData();
        }
    }, [user]);

    const handleScrape = async (universitiesToScrape) => {
        setIsScrapeModalOpen(false);
        setScraping(true);
        try {
            await startScrape(universitiesToScrape);
            setMessage({ type: 'success', text: "Scraping finalizado com sucesso!" });
        } catch (error) {
            console.error("Failed to start scrape", error);
            setMessage({ type: 'error', text: "Erro ao realizar scraping" });
        } finally {
            setScraping(false);
        }
    };

    const handleStartBatch = async () => {
        const univText = selectedUniversity ? `da ${selectedUniversity}` : "de todas as universidades";
        const limitText = batchLimit ? `limitado a ${batchLimit} registros` : "sem limite de registros";
        
        if (!window.confirm(`Deseja enviar novos dados ${univText} para a OpenAI ${limitText}?`)) return;
        
        setBatchLoading(true);
        try {
            const res = await startEmbeddingsBatch(
                selectedUniversity || null, 
                batchLimit ? parseInt(batchLimit) : null
            );
            
            if (res.status === 'success') {
                setMessage({ type: 'success', text: `Lote iniciado: ${res.batch_id} (${res.count} registros)` });
                fetchInitialData();
            } else {
                setMessage({ type: 'info', text: res.message });
            }
        } catch (error) {
            setMessage({ type: 'error', text: 'Falha ao iniciar lote.' });
        } finally {
            setBatchLoading(false);
        }
    };

    const handleCollectBatch = async () => {
        setCollectLoading(true);
        try {
            const res = await collectEmbeddingsBatch();
            if (res.status === 'success') {
                setMessage({ type: 'success', text: res.message });
                fetchInitialData();
            } else {
                setMessage({ type: 'info', text: res.message });
            }
        } catch (error) {
            setMessage({ type: 'error', text: 'Falha ao coletar resultados.' });
        } finally {
            setCollectLoading(false);
        }
    };

    const handleProcessAnalytics = async () => {
        setProcessLoading(true);
        try {
            const res = await processAIAnalytics();
            if (res.status === 'success') {
                setMessage({ type: 'success', text: `${res.message} Variância explicada: ${res.variance_explained}` });
            } else {
                setMessage({ type: 'info', text: res.message });
            }
        } catch (error) {
            setMessage({ type: 'error', text: 'Falha no processamento analítico.' });
        } finally {
            setProcessLoading(false);
        }
    };

    if (!user || user.role !== 'admin') {
        return (
            <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <h1 className="text-2xl font-bold text-gray-800 mb-2">Acesso Negado</h1>
                <p className="text-gray-600">Você não tem permissão para visualizar esta página.</p>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-gray-50 flex flex-col">
            <NavBar />
            <div className="flex-1 w-full max-w-7xl mx-auto py-8 sm:px-6 lg:px-8 space-y-6">
                
                <div className="flex justify-between items-center px-4 sm:px-0">
                    <div className="flex items-center gap-3">
                        <Settings className="text-indigo-600" size={28} />
                        <h1 className="text-2xl font-bold text-gray-900">Painel de Controle do Sistema</h1>
                    </div>
                    {message && (
                        <div className={`px-4 py-2 rounded-lg flex items-center gap-2 text-sm font-medium animate-in slide-in-from-top-4 ${
                            message.type === 'success' ? 'bg-emerald-50 text-emerald-700 border border-emerald-100' :
                            message.type === 'error' ? 'bg-rose-50 text-rose-700 border border-rose-100' :
                            'bg-blue-50 text-blue-700 border border-blue-100'
                        }`}>
                            {message.type === 'success' ? <CheckCircle size={16} /> : <AlertCircle size={16} />}
                            {message.text}
                            <button onClick={() => setMessage(null)} className="ml-2 hover:text-gray-900">&times;</button>
                        </div>
                    )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 px-4 sm:px-0">
                    <StatCard 
                        title="Status do Lote" 
                        value={batchStatus?.status || 'Nenhum ativo'} 
                        icon={Cpu} 
                        colorClass={batchStatus?.status === 'completed' ? 'bg-emerald-50 text-emerald-600' : 'bg-blue-50 text-blue-600'} 
                        loading={statusLoading}
                    />
                    <StatCard 
                        title="ID do Último Job" 
                        value={batchStatus?.id || '-'} 
                        icon={Clock} 
                        colorClass="bg-indigo-50 text-indigo-600" 
                        loading={statusLoading}
                        isId={true}
                    />
                    <StatCard 
                        title="Progresso" 
                        value={batchStatus?.request_counts ? `${batchStatus.request_counts.completed}/${batchStatus.request_counts.total}` : '0/0'} 
                        icon={RefreshCw} 
                        colorClass="bg-purple-50 text-purple-600" 
                        loading={statusLoading}
                    />
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 px-4 sm:px-0">
                    {/* SCRAPING CONTROLS */}
                    <Card title="Controles de Dados">
                        <div className="p-4 flex flex-col space-y-4">
                            <div className="flex flex-col space-y-4">
                                <Button onClick={() => setIsScrapeModalOpen(true)} loading={scraping}>
                                    Iniciar Scraping
                                </Button>
                                <div className="text-sm text-gray-500">
                                    Inicia a coleta de novos dados das universidades selecionadas.
                                </div>
                            </div>
                        </div>
                    </Card>

                    {/* OPENAI BATCH CONTROLS */}
                    <Card title="Processamento dos Embeddings via IA (OpenAI Batch)">
                        <div className="p-4 space-y-6">
                            {/* Filter Section */}
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 bg-gray-50 p-4 rounded-xl border border-gray-100">
                                <div className="space-y-1">
                                    <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex items-center gap-1">
                                        <Filter size={10} /> Universidade
                                    </label>
                                    <select 
                                        value={selectedUniversity} 
                                        onChange={(e) => setSelectedUniversity(e.target.value)}
                                        className="w-full bg-white border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                                    >
                                        <option value="">Todas as Universidades</option>
                                        {universities.map(u => (
                                            <option key={u.id} value={u.name}>{u.name}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="space-y-1">
                                    <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex items-center gap-1">
                                        <List size={10} /> Limite de Registros
                                    </label>
                                    <input 
                                        type="number" 
                                        placeholder="Ex: 100 (Opcional)" 
                                        value={batchLimit}
                                        onChange={(e) => setBatchLimit(e.target.value)}
                                        className="w-full bg-white border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                                    />
                                </div>
                            </div>

                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                                <Button 
                                    onClick={handleStartBatch} 
                                    loading={batchLoading}
                                    variant="primary"
                                    className="text-xs"
                                >
                                    1. Enviar Lote
                                </Button>
                                <Button 
                                    onClick={handleCollectBatch} 
                                    loading={collectLoading}
                                    variant={batchStatus?.status === 'completed' ? 'primary' : 'secondary'}
                                    disabled={batchStatus?.status !== 'completed'}
                                    className="text-xs"
                                >
                                    2. Coletar
                                </Button>
                                <Button 
                                    onClick={handleProcessAnalytics} 
                                    loading={processLoading}
                                    variant="secondary"
                                    className="text-xs"
                                >
                                    3. Analisar IA
                                </Button>
                            </div>
                            <div className="text-sm text-gray-500">
                                <p>O processamento via Batch API oferece 50% de desconto. Após coletar, execute a Análise de IA para gerar similaridades e visualização 3D.</p>
                            </div>
                        </div>
                    </Card>
                </div>

                <div className="px-4 sm:px-0">
                    <div className="bg-amber-50 border border-amber-100 rounded-xl p-4 flex gap-4">
                        <AlertCircle className="text-amber-600 shrink-0" size={24} />
                        <div className="text-sm text-amber-800">
                            <p className="font-bold">Aviso de Custos e Performance</p>
                            <p>Operações de scraping e embeddings consomem recursos significativos. Evite disparar múltiplos processos simultâneos. Os resultados da OpenAI devem ser coletados manualmente após a conclusão do job.</p>
                        </div>
                    </div>
                </div>
            </div>

            <ScrapeModal 
                isOpen={isScrapeModalOpen} 
                onClose={() => setIsScrapeModalOpen(false)} 
                onStart={handleScrape} 
            />
        </div>
    );
};

export default AdminControl;

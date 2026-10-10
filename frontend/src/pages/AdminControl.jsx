import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { Settings, Cpu, RefreshCw, CheckCircle, AlertCircle, Clock, Filter, List, BarChart3, BookOpen, Layers, UserCheck, ShieldAlert, Check, X, Copy } from 'lucide-react';
import NavBar from '../components/NavBar';
import Card from '../components/Card';
import Button from '../components/Button';
import Pagination from '../components/Pagination';
import ScrapeModal from '../components/ScrapeModal';
import Tabs from '../components/Tabs';
import AuthorMergePanel from '../components/AuthorMergePanel';
import { AuthContext } from '../contexts/AuthContext';
import { 
    startScrape, 
    startEmbeddingsBatch, 
    collectEmbeddingsBatch, 
    getEmbeddingsBatchStatus,
    getUniversities,
    processAIAnalytics,
    startPageDetectBatch,
    collectCitationDetectionResults,
    startParsingBatch,
    collectParsingBatch,
    getPendingConflicts,
    previewConflictResolution,
    resolveConflict,
    getBatchJobs,
    checkBatchJobStatus,
    batchOpenAlexEvidence,
    getOpenAlexExpansion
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

const CONFLICTS_PAGE_SIZE = 25;

const REFERENCE_JOB_TYPES = ['page_detection', 'citation_parsing', 'vision_fallback'];

const BatchJobsCard = ({ title, jobTypes, batchJobs, checkingJobId, collectingJobId, onCheck, onCollect }) => {
    const jobs = jobTypes ? batchJobs.filter(j => jobTypes.includes(j.job_type)) : batchJobs;
    return (
        <Card title={title} className="text-left">
            <div className="p-4">
                {jobs.length === 0 ? (
                    <p className="text-sm text-gray-400 italic">Nenhum batch job registrado.</p>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-xs">
                            <thead>
                                <tr className="border-b border-gray-200">
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Tipo</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Status</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Modelo</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Requests</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Enviado</th>
                                    <th className="text-right py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Ações</th>
                                </tr>
                            </thead>
                            <tbody>
                                {jobs.map((job) => {
                                    const typeBadge = {
                                        embeddings: { bg: 'bg-blue-100', text: 'text-blue-700', label: 'Embeddings' },
                                        page_detection: { bg: 'bg-indigo-100', text: 'text-indigo-700', label: 'Fase 1' },
                                        citation_parsing: { bg: 'bg-purple-100', text: 'text-purple-700', label: 'Fase 2' },
                                        vision_fallback: { bg: 'bg-amber-100', text: 'text-amber-700', label: 'Vision' },
                                    }[job.job_type] || { bg: 'bg-gray-100', text: 'text-gray-700', label: job.job_type };

                                    const statusBadge = {
                                        completed: { bg: 'bg-emerald-100', text: 'text-emerald-700' },
                                        collected: { bg: 'bg-emerald-100', text: 'text-emerald-700' },
                                        in_progress: { bg: 'bg-blue-100', text: 'text-blue-700' },
                                        pending: { bg: 'bg-yellow-100', text: 'text-yellow-700' },
                                        failed: { bg: 'bg-rose-100', text: 'text-rose-700' },
                                        expired: { bg: 'bg-rose-100', text: 'text-rose-700' },
                                        cancelled: { bg: 'bg-gray-100', text: 'text-gray-500' },
                                    }[job.status] || { bg: 'bg-gray-100', text: 'text-gray-700' };

                                    const isCollected = job.status === 'collected';
                                    const canCollect = job.status === 'completed';
                                    const canCheckStatus = !['completed', 'collecting', 'collected'].includes(job.status);

                                    return (
                                        <tr key={job.id} className="border-b border-gray-50 hover:bg-gray-50 transition-colors">
                                            <td className="py-2.5 px-3">
                                                <span className={`${typeBadge.bg} ${typeBadge.text} font-extrabold text-[9px] uppercase px-2 py-0.5 rounded`}>
                                                    {typeBadge.label}
                                                </span>
                                            </td>
                                            <td className="py-2.5 px-3">
                                                <span className={`${statusBadge.bg} ${statusBadge.text} font-bold text-[10px] uppercase px-2 py-0.5 rounded`}>
                                                    {job.status === 'collected' ? 'coletado' : job.status}
                                                </span>
                                            </td>
                                            <td className="py-2.5 px-3 text-gray-600 font-medium">{job.model_used || '-'}</td>
                                            <td className="py-2.5 px-3 text-gray-600 font-mono">
                                                {job.request_count_completed}/{job.request_count_total}
                                                {job.request_count_failed > 0 && (
                                                    <span className="text-rose-500 ml-1">({job.request_count_failed} falha)</span>
                                                )}
                                            </td>
                                            <td className="py-2.5 px-3 text-gray-400 text-[10px]">
                                                {job.submitted_at ? new Date(job.submitted_at).toLocaleString('pt-BR') : '-'}
                                            </td>
                                            <td className="py-2.5 px-3">
                                                <div className="flex gap-1.5 justify-end">
                                                    <button
                                                        onClick={() => onCheck(job.id)}
                                                        disabled={checkingJobId === job.id || !canCheckStatus}
                                                        className={`px-2.5 py-1 rounded border text-[10px] font-bold transition-all flex items-center gap-1 ${
                                                            canCheckStatus
                                                                ? 'bg-white border-gray-200 text-gray-600 hover:bg-slate-50 hover:text-gray-900 disabled:opacity-50'
                                                                : 'bg-gray-50 border-gray-100 text-gray-300 cursor-not-allowed'
                                                        }`}
                                                    >
                                                        {checkingJobId === job.id ? (
                                                            <RefreshCw size={10} className="animate-spin" />
                                                        ) : (
                                                            <Cpu size={10} />
                                                        )}
                                                        Verificar
                                                    </button>
                                                    <button
                                                        onClick={() => onCollect(job)}
                                                        disabled={collectingJobId === job.id || isCollected || !canCollect}
                                                        className={`px-2.5 py-1 rounded border text-[10px] font-bold transition-all flex items-center gap-1 ${
                                                            isCollected
                                                                ? 'bg-emerald-50 border-emerald-200 text-emerald-700 cursor-not-allowed'
                                                                : !canCollect
                                                                    ? 'bg-gray-50 border-gray-100 text-gray-300 cursor-not-allowed'
                                                                    : 'bg-indigo-50 border-indigo-200 text-indigo-700 hover:bg-indigo-100 disabled:opacity-50'
                                                        }`}
                                                    >
                                                        {collectingJobId === job.id ? (
                                                            <RefreshCw size={10} className="animate-spin" />
                                                        ) : (
                                                            <CheckCircle size={10} />
                                                        )}
                                                        {isCollected ? 'Coletado' : 'Coletar'}
                                                    </button>
                                                </div>
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </Card>
    );
};

const AdminControl = () => {
    const { user, loading } = useContext(AuthContext);
    const navigate = useNavigate();
    const [scraping, setScraping] = useState(false);
    const [isScrapeModalOpen, setIsScrapeModalOpen] = useState(false);
    const [activeTab, setActiveTab] = useState('embeddings');
    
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
    const [processMode, setProcessMode] = useState('completo');

    // Citations Mapping Batch State
    const [citationsPdLimit, setCitationsPdLimit] = useState(10);
    const [citationsLog, setCitationsLog] = useState([]);
    const [runningCitationsJob, setRunningCitationsJob] = useState(false);

    // Curation State
    const [conflicts, setConflicts] = useState([]);
    const [conflictsPage, setConflictsPage] = useState(1);
    const [totalConflictReferences, setTotalConflictReferences] = useState(0);
    const [totalConflictAuthors, setTotalConflictAuthors] = useState(0);
    const [loadingConflicts, setLoadingConflicts] = useState(false);
    const [resolvingId, setResolvingId] = useState(null);
    const [curateActions, setCurateActions] = useState({});
    const [copiedTitle, setCopiedTitle] = useState(null);

    // Batch Jobs State
    const [batchJobs, setBatchJobs] = useState([]);
    const [checkingJobId, setCheckingJobId] = useState(null);
    const [collectingJobId, setCollectingJobId] = useState(null);

    // OpenAlex Evidence State (2.0 obra-primeiro, 2.1 expansão)
    const [openalexEvidence, setOpenalexEvidence] = useState({});
    const [openalexExpansion, setOpenalexExpansion] = useState({});
    const [loadingOpenAlex, setLoadingOpenAlex] = useState(false);
    const [openalexRateLimited, setOpenalexRateLimited] = useState(null); // { retryAfter, at, until }

    const formatRetryAfter = (seconds) => {
        if (!seconds || seconds <= 0) return 'em breve';
        if (seconds < 60) return `em ${seconds}s`;
        const m = Math.ceil(seconds / 60);
        if (m < 60) return `em ${m} min`;
        const h = Math.floor(m / 60);
        const rem = m % 60;
        return rem ? `em ${h}h ${rem}min` : `em ${h}h`;
    };

    const fetchOpenAlexForPage = async (items) => {
        if (!items || items.length === 0) return;
        // se ainda em janela de rate limit, não queima quota
        if (openalexRateLimited && Date.now() < openalexRateLimited.until) return;
        const ids = items.map(c => c.id);
        setLoadingOpenAlex(true);
        try {
            const batch = await batchOpenAlexEvidence(ids);
            // lote pode voltar como {results, rate_limited, retry_after} em 429
            if (batch && batch.rate_limited) {
                const retryAfter = parseInt(batch.retry_after || batch.retryAfter || 60, 10);
                setOpenalexRateLimited({ retryAfter, at: Date.now(), until: Date.now() + retryAfter * 1000 });
                const results = batch.results || {};
                setOpenalexEvidence(prev => ({ ...prev, ...results }));
                setMessage({ type: 'error', text: `Quota OpenAlex esgotada. Tente novamente ${formatRetryAfter(retryAfter)} (Retry-After ${retryAfter}s). Evidências em cache continuam visíveis.` });
                return;
            }
            // resposta normal é mapa id->evidence (sem wrapper)
            setOpenalexEvidence(prev => ({ ...prev, ...batch }));
            // sucesso limpa flag se já expirou
            if (openalexRateLimited && Date.now() >= openalexRateLimited.until) setOpenalexRateLimited(null);
        } catch (e) {
            console.error("Erro ao buscar evidência OpenAlex:", e);
            if (e.isRateLimited) {
                const retryAfter = parseInt(e.retryAfter || 60, 10);
                setOpenalexRateLimited({ retryAfter, at: Date.now(), until: Date.now() + retryAfter * 1000 });
                setMessage({ type: 'error', text: `Quota OpenAlex esgotada. Tente novamente ${formatRetryAfter(retryAfter)}.` });
            }
        } finally {
            setLoadingOpenAlex(false);
        }
    };

    const handleExpandOpenAlex = async (refId) => {
        if (openalexRateLimited && Date.now() < openalexRateLimited.until) {
            setMessage({ type: 'error', text: `Quota OpenAlex esgotada. Tente novamente ${formatRetryAfter(Math.ceil((openalexRateLimited.until - Date.now())/1000))}.` });
            return;
        }
        try {
            const data = await getOpenAlexExpansion(refId);
            setOpenalexExpansion(prev => ({ ...prev, [refId]: data }));
            if (data && data.reason === 'rate_limited') {
                const retryAfter = parseInt(data.retry_after || 60, 10);
                setOpenalexRateLimited({ retryAfter, at: Date.now(), until: Date.now() + retryAfter * 1000 });
                setMessage({ type: 'error', text: `Quota OpenAlex esgotada na expansão. Tente novamente ${formatRetryAfter(retryAfter)}.` });
            }
        } catch (e) {
            console.error("Erro ao buscar expansão OpenAlex:", e);
            if (e.isRateLimited) {
                const retryAfter = parseInt(e.retryAfter || 60, 10);
                setOpenalexRateLimited({ retryAfter, at: Date.now(), until: Date.now() + retryAfter * 1000 });
                // se tem dados parciais no erro, aproveita
                if (e.data) setOpenalexExpansion(prev => ({ ...prev, [refId]: e.data }));
                setMessage({ type: 'error', text: `Quota OpenAlex esgotada. Tente novamente ${formatRetryAfter(retryAfter)} (expansão).` });
            } else {
                setMessage({ type: 'error', text: "Falha ao buscar expansão OpenAlex." });
            }
        }
    };

    const fetchConflicts = async (page = conflictsPage) => {
        setLoadingConflicts(true);
        try {
            const data = await getPendingConflicts(
                (page - 1) * CONFLICTS_PAGE_SIZE,
                CONFLICTS_PAGE_SIZE
            );
            const items = data?.items || [];
            setConflicts(items);
            setTotalConflictReferences(data?.total || 0);
            setTotalConflictAuthors(data?.total_authors || 0);
            
            // Preserva decisões não enviadas ao navegar entre páginas.
            setCurateActions(prev => {
                const nextActions = { ...prev };
                items.forEach(c => {
                    (c.authors || []).forEach(a => {
                        const key = `${c.id}-${a.author_id}`;
                        if (!nextActions[key]) {
                            nextActions[key] = {
                                action: a.candidates && a.candidates.length > 0 ? 'associate' : 'create_new',
                                candidateId: a.candidates && a.candidates.length > 0 ? a.candidates[0].candidate_id : '',
                                newName: a.author_name || '',
                                autoResolveAlias: false,
                                applyToAllPending: false
                            };
                        }
                    });
                });
                return nextActions;
            });
            // 2.0: busca evidência obra-primeiro em lote para a página (evita N+1)
            fetchOpenAlexForPage(items);
        } catch (error) {
            console.error("Erro ao buscar conflitos de autor:", error);
            setMessage({ type: 'error', text: "Erro ao buscar conflitos de autor." });
        } finally {
            setLoadingConflicts(false);
        }
    };

    const fetchBatchJobs = async () => {
        try {
            const data = await getBatchJobs(20);
            setBatchJobs(data || []);
        } catch (error) {
            console.error("Erro ao buscar batch jobs:", error);
        }
    };

    const handleCheckJobStatus = async (jobId) => {
        setCheckingJobId(jobId);
        try {
            const updated = await checkBatchJobStatus(jobId);
            setBatchJobs(prev => prev.map(j => j.id === jobId ? { ...j, ...updated } : j));
            setMessage({ type: 'success', text: `Status atualizado: ${updated.status}` });
        } catch (error) {
            console.error("Erro ao verificar status:", error);
            setMessage({ type: 'error', text: "Erro ao verificar status do batch." });
        } finally {
            setCheckingJobId(null);
        }
    };

    const handleCollectFromBatchJob = async (job) => {
        setCollectingJobId(job.id);
        try {
            let res;
            if (job.job_type === 'embeddings') {
                res = await collectEmbeddingsBatch(null, null, job.id);
            } else if (job.job_type === 'page_detection' || job.job_type === 'vision_fallback') {
                res = await collectCitationDetectionResults(job.id);
            } else if (job.job_type === 'citation_parsing') {
                res = await collectParsingBatch(job.id);
            }
            if (res?.status === 'success') {
                setMessage({ type: 'success', text: res.message });
                await fetchBatchJobs();
            } else {
                setMessage({ type: 'info', text: res?.message || 'Coleta concluída.' });
                await fetchBatchJobs();
            }
        } catch (error) {
            console.error("Erro ao coletar batch:", error);
            setMessage({ type: 'error', text: "Erro ao coletar resultados do batch." });
        } finally {
            setCollectingJobId(null);
        }
    };

    const handleCurateChange = (refId, field, value) => {
        setCurateActions(prev => ({
            ...prev,
            [refId]: {
                ...prev[refId],
                [field]: value
            }
        }));
    };

    const handleCopyTitle = (title, key) => {
        navigator.clipboard.writeText(title);
        setCopiedTitle(key);
        setTimeout(() => setCopiedTitle(null), 2000);
    };

    const submitResolution = async (refId, authorId) => {
        const key = `${refId}-${authorId}`;
        const actionState = curateActions[key];
        if (!actionState) return;

        setResolvingId(key);
        try {
            let { action, candidateId, newName, autoResolveAlias, applyToAllPending } = actionState;

            // Se "Criar Novo" mas o nome não foi alterado, trata como "Aprovar"
            if (action === 'create_new') {
                const ref = conflicts.find(c => c.id === refId);
                const author = ref?.authors?.find(a => a.author_id === authorId);
                if (author && newName.trim() === author.author_name.trim()) {
                    action = 'keep_current';
                }
            }

            const shouldApplyToAllPending = applyToAllPending
                && (action === 'create_new' || action === 'keep_current');

            if (shouldApplyToAllPending) {
                const preview = await previewConflictResolution(refId, authorId);
                const actionLabel = action === 'create_new' ? 'criar o novo autor para' : 'aprovar';
                const confirmed = window.confirm(
                    `Esta ação irá ${actionLabel} ${preview.pending_links} vínculo(s) pendente(s) deste autor provisório. Deseja continuar?`
                );
                if (!confirmed) return;
            }

            const res = await resolveConflict(
                refId,
                authorId,
                action,
                action === 'associate' ? parseInt(candidateId) : null,
                action === 'create_new' ? newName : null,
                action === 'associate' ? (autoResolveAlias || false) : false,
                shouldApplyToAllPending
            );

            if (res.status === 'success') {
                const resolvedMessage = res.resolved_links > 1
                    ? `${res.resolved_links} conflitos resolvidos com sucesso!`
                    : "Conflito resolvido com sucesso!";
                setMessage({ type: 'success', text: resolvedMessage });

                const removeAllAuthorOccurrences = (action === 'associate' && autoResolveAlias)
                    || shouldApplyToAllPending;

                setConflicts(prev => prev.reduce((updatedConflicts, conflict) => {
                    const shouldRemoveAuthor = conflict.id === refId || removeAllAuthorOccurrences;
                    const authors = shouldRemoveAuthor
                        ? conflict.authors.filter(author => author.author_id !== authorId)
                        : conflict.authors;

                    if (authors.length > 0) {
                        updatedConflicts.push(authors === conflict.authors ? conflict : { ...conflict, authors });
                    }

                    return updatedConflicts;
                }, []));

                setCurateActions(prev => Object.fromEntries(
                    Object.entries(prev).filter(([actionKey]) => {
                        const [conflictRefId, conflictAuthorId] = actionKey.split('-').map(Number);
                        const isResolvedAuthor = conflictAuthorId === authorId;
                        const isCurrentConflict = conflictRefId === refId;

                        return !(isResolvedAuthor && (isCurrentConflict || removeAllAuthorOccurrences));
                    })
                ));

                if (typeof res.total === 'number') {
                    setTotalConflictReferences(res.total);
                    const lastValidPage = Math.max(1, Math.ceil(res.total / CONFLICTS_PAGE_SIZE));
                    if (conflictsPage > lastValidPage) {
                        setConflictsPage(lastValidPage);
                    }
                }
                if (typeof res.total_authors === 'number') {
                    setTotalConflictAuthors(res.total_authors);
                }
            } else {
                setMessage({ type: 'error', text: res.message || "Erro ao resolver conflito." });
            }
        } catch (error) {
            console.error("Erro ao resolver conflito:", error);
            setMessage({
                type: 'error',
                text: error.response?.data?.detail || "Falha na comunicação com o servidor."
            });
        } finally {
            setResolvingId(null);
        }
    };

    const fetchInitialData = async () => {
        setStatusLoading(true);
        try {
            const [statusData, univsData] = await Promise.all([
                getEmbeddingsBatchStatus(),
                getUniversities()
            ]);
            setBatchStatus(statusData);
            setUniversitiesList(univsData);
            await fetchBatchJobs();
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

    useEffect(() => {
        if (user && user.role === 'admin' && activeTab === 'conflitos') {
            fetchConflicts(conflictsPage);
        }
    }, [user, conflictsPage, activeTab]);

    const adminTabs = [
        { id: 'embeddings', label: 'Embeddings' },
        { id: 'referencias', label: 'Referências' },
        { id: 'autores', label: 'Autores' },
        { id: 'conflitos', label: `Conflitos de Autor${totalConflictAuthors > 0 ? ` (${totalConflictAuthors})` : ''}` },
    ];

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
        const modeText = processMode === 'reduzido' ? "no modo REDUZIDO (título + palavras-chave)" : "no modo COMPLETO (título + palavras + resumo)";
        
        if (!window.confirm(`Deseja enviar novos dados ${univText} para a OpenAI ${limitText} ${modeText}?`)) return;
        
        setBatchLoading(true);
        try {
            const res = await startEmbeddingsBatch(
                selectedUniversity || null, 
                batchLimit ? parseInt(batchLimit) : null,
                processMode
            );
            
            if (res.status === 'success') {
                setMessage({ type: 'success', text: `Lote iniciado: ${res.batch_id} (${res.count} registros)` });
                fetchInitialData();
                fetchBatchJobs();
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
            const res = await collectEmbeddingsBatch(null, batchStatus?.mode || null);
            if (res.status === 'success') {
                setMessage({ type: 'success', text: res.message });
                fetchInitialData();
                fetchBatchJobs();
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
            const res = await processAIAnalytics(batchStatus?.mode || null);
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

    const runCitationsPipelineStep = async (stepName, apiCall) => {
        setRunningCitationsJob(true);
        const timestamp = new Date().toLocaleTimeString();
        setCitationsLog(prev => [`[${timestamp}] [Pipeline] Iniciando ${stepName}...`, ...prev]);
        try {
            const res = await apiCall();
            const logTimestamp = new Date().toLocaleTimeString();
            if (res.status === 'success') {
                setCitationsLog(prev => [
                    `[${logTimestamp}] [Resultado] Sucesso: ${res.message || 'Sem retorno de mensagem.'}`,
                    ...prev
                ]);
                setMessage({ type: 'success', text: `Citações: ${res.message}` });
                fetchBatchJobs();
            } else {
                setCitationsLog(prev => [
                    `[${logTimestamp}] [Resultado] ${res.status?.toUpperCase() || 'INFO'}: ${res.message || 'Sem retorno de mensagem.'}`,
                    ...prev
                ]);
                setMessage({ type: 'info', text: res.message });
                fetchBatchJobs();
            }
        } catch (error) {
            const errTimestamp = new Date().toLocaleTimeString();
            setCitationsLog(prev => [`[${errTimestamp}] [ERRO] Falha técnica ao executar: ${error.message || error}`, ...prev]);
            setMessage({ type: 'error', text: `Falha técnica: ${error.message || error}` });
        } finally {
            setRunningCitationsJob(false);
        }
    };

    if (loading) {
        return (
            <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <RefreshCw className="animate-spin text-indigo-600 mb-2" size={24} />
                <p className="text-gray-600">Carregando...</p>
            </div>
        );
    }

    if (!user || user.role !== 'admin') {
        return (
            <div data-testid="access-denied" className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <h1 className="text-2xl font-bold text-gray-800 mb-2">Acesso Negado</h1>
                <p className="text-gray-600">Você não tem permissão para visualizar esta página.</p>
                <button
                    onClick={() => navigate('/')}
                    className="mt-6 px-6 py-2.5 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors text-sm font-medium"
                >
                    Voltar ao início
                </button>
            </div>
        );
    }

    return (
        <div data-testid="admin-page" className="min-h-screen bg-gray-50 flex flex-col">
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

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 px-4 sm:px-0">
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
                        title="Modo de Processamento" 
                        value={batchStatus?.mode ? (batchStatus.mode.charAt(0).toUpperCase() + batchStatus.mode.slice(1)) : '-'} 
                        icon={Layers} 
                        colorClass="bg-amber-50 text-amber-600" 
                        loading={statusLoading}
                    />
                    <StatCard 
                        title="Progresso" 
                        value={batchStatus?.request_counts ? `${batchStatus.request_counts.completed}/${batchStatus.request_counts.total}` : '0/0'} 
                        icon={RefreshCw} 
                        colorClass="bg-purple-50 text-purple-600" 
                        loading={statusLoading}
                    />
                </div>

                <div className="px-4 sm:px-0">
                    <Card title="Controles de Dados">
                        <div className="p-4 flex flex-col space-y-4">
                            <div className="flex flex-col space-y-4">
                                <Button data-testid="admin-start-scraping" onClick={() => setIsScrapeModalOpen(true)} loading={scraping}>
                                    Iniciar Scraping
                                </Button>
                                <div className="text-sm text-gray-500">
                                    Inicia a coleta de novos dados das universidades selecionadas.
                                </div>
                            </div>
                        </div>
                    </Card>
                </div>

                <div className="px-4 sm:px-0">
                    <Tabs tabs={adminTabs} activeTab={activeTab} onTabChange={setActiveTab} />
                </div>

                {activeTab === 'embeddings' && (
                <div className="grid grid-cols-1 gap-6 px-4 sm:px-0">

                    {/* OPENAI BATCH CONTROLS */}
                    <Card title="Processamento dos Embeddings via IA (OpenAI Batch)">
                        <div className="p-4 space-y-6">
                            {/* Filter Section */}
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 bg-gray-50 p-4 rounded-xl border border-gray-100">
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
                                        <Layers size={10} /> Modo de Processamento
                                    </label>
                                    <select 
                                        value={processMode} 
                                        onChange={(e) => setProcessMode(e.target.value)}
                                        className="w-full bg-white border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                                    >
                                        <option value="completo">Completo (Título+Palavras+Resumo)</option>
                                        <option value="reduzido">Reduzido (Título+Palavras)</option>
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
                                    data-testid="admin-batch-start"
                                    onClick={handleStartBatch} 
                                    loading={batchLoading}
                                    variant="primary"
                                    className="text-xs"
                                >
                                    1. Enviar Lote
                                </Button>
                                <Button 
                                    data-testid="admin-batch-collect"
                                    onClick={handleCollectBatch} 
                                    loading={collectLoading}
                                    variant={batchStatus?.status === 'completed' ? 'primary' : 'secondary'}
                                    disabled={batchStatus?.status !== 'completed'}
                                    className="text-xs"
                                >
                                    2. Coletar
                                </Button>
                                <Button 
                                    data-testid="admin-batch-analyze"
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

                    <BatchJobsCard
                        title="Batches de Embeddings"
                        jobTypes={['embeddings']}
                        batchJobs={batchJobs}
                        checkingJobId={checkingJobId}
                        collectingJobId={collectingJobId}
                        onCheck={handleCheckJobStatus}
                        onCollect={handleCollectFromBatchJob}
                    />
                </div>
                )}

                {activeTab === 'referencias' && (
                <div className="grid grid-cols-1 gap-6 px-4 sm:px-0">

                    {/* CITATIONS MAPPING BATCH CONTROLS */}
                    <Card title="Mapeamento de Referências Acadêmicas (OpenAI Batch)" className="lg:col-span-2 text-left">
                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 p-4">
                            {/* Left part: Controls (takes 2 cols on lg) */}
                            <div className="lg:col-span-2 space-y-6">
                                {/* Alert / Warning about paid tests */}
                                <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex gap-3 text-amber-800 text-xs">
                                    <AlertCircle size={20} className="text-amber-500 flex-shrink-0" />
                                    <div>
                                        <p className="font-extrabold">Aviso de Custos e Faturamento</p>
                                        <p className="mt-1 leading-relaxed text-amber-700 font-medium">
                                            A extração utiliza a API OpenAI em lote (Batch Mode), que custa 50% menos e é assíncrona. Conforme as diretrizes, não realize testes de faturamento real sem confirmação manual. A coleta deve ser feita após a conclusão de cada job na plataforma OpenAI.
                                        </p>
                                    </div>
                                </div>

                                {/* Limits Configuration Section */}
                                <div className="bg-gray-50 p-4 rounded-xl border border-gray-100 max-w-xs">
                                    <div className="space-y-1">
                                        <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex items-center gap-1">
                                            <Filter size={10} /> Limite PDFs (Fase 1)
                                        </label>
                                        <input 
                                            type="number" 
                                            placeholder="Padrão: 10" 
                                            value={citationsPdLimit}
                                            onChange={(e) => setCitationsPdLimit(e.target.value)}
                                            className="w-full bg-white border border-gray-200 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-indigo-500 outline-none font-bold"
                                        />
                                    </div>
                                </div>

                                <div className="space-y-4">
                                    {/* FASE 1: Detecção de Páginas */}
                                    <div className="p-4 bg-slate-50 rounded-xl border border-slate-100 flex flex-col sm:flex-row gap-4 items-center justify-between">
                                        <div className="space-y-1 text-left w-full sm:w-auto">
                                            <div className="flex items-center gap-1.5">
                                                <span className="bg-indigo-100 text-indigo-700 font-extrabold text-[9px] uppercase px-2 py-0.5 rounded">Fase 1</span>
                                                <span className="text-[10px] font-bold text-gray-400">gpt-5.4-nano</span>
                                            </div>
                                            <h4 className="text-xs font-black text-gray-800 mt-1">Identificar Páginas Bibliográficas</h4>
                                            <p className="text-[10px] text-gray-500 leading-normal max-w-sm">
                                                Envia as últimas páginas dos PDFs pendentes para identificar a faixa exata da bibliografia. PDFs escaneados ficam sinalizados para reprocessamento quando o fallback vision estiver disponível.
                                            </p>
                                        </div>
                                        <div className="flex gap-2 w-full sm:w-auto shrink-0 justify-end">
                                            <Button 
                                                onClick={() => runCitationsPipelineStep("Disparo Fase 1", () => startPageDetectBatch(citationsPdLimit ? parseInt(citationsPdLimit) : null))} 
                                                loading={runningCitationsJob}
                                                variant="primary"
                                                className="text-xs px-4"
                                            >
                                                Disparar
                                            </Button>
                                        </div>
                                    </div>

                                    {/* FASE 2: Parsing das Referências */}
                                    <div className="p-4 bg-slate-50 rounded-xl border border-slate-100 flex flex-col sm:flex-row gap-4 items-center justify-between">
                                        <div className="space-y-1 text-left w-full sm:w-auto">
                                            <div className="flex items-center gap-1.5">
                                                <span className="bg-indigo-100 text-indigo-700 font-extrabold text-[9px] uppercase px-2 py-0.5 rounded">Fase 2</span>
                                                <span className="text-[10px] font-bold text-gray-400">gpt-5.4-mini</span>
                                            </div>
                                            <h4 className="text-xs font-black text-gray-800 mt-1">Estruturar Citações ABNT em Lotes</h4>
                                            <p className="text-[10px] text-gray-500 leading-normal max-w-sm">
                                                Processa as páginas de referências em blocos de 4 páginas e extrai metadados estruturados de autor, título, ano, tipo e universidade.
                                            </p>
                                        </div>
                                        <div className="flex gap-2 w-full sm:w-auto shrink-0 justify-end">
                                            <Button 
                                                onClick={() => runCitationsPipelineStep("Disparo Fase 2", () => startParsingBatch())} 
                                                loading={runningCitationsJob}
                                                variant="primary"
                                                className="text-xs px-4"
                                            >
                                                Disparar
                                            </Button>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Right part: Console Log Box (takes 1 col on lg) */}
                            <div className="bg-gray-900 border border-gray-800 text-slate-300 rounded-xl shadow-lg p-5 flex flex-col h-[380px] lg:h-auto lg:min-h-[300px]">
                                <h3 className="text-xs font-black text-slate-500 uppercase tracking-widest mb-3 pb-2 border-b border-slate-800 flex items-center justify-between text-left">
                                    <span>Console de Eventos</span>
                                    {runningCitationsJob && <RefreshCw size={12} className="animate-spin text-indigo-400" />}
                                </h3>
                                <div className="flex-1 overflow-y-auto space-y-2 font-mono text-[10px] select-text scrollbar-thin text-left">
                                    {citationsLog.length === 0 ? (
                                        <p className="text-slate-600 italic">Aguardando início de tarefas acadêmicas no pipeline...</p>
                                    ) : (
                                        citationsLog.map((log, idx) => (
                                            <div key={idx} className="border-l-2 border-indigo-500/30 pl-2 leading-relaxed whitespace-pre-wrap break-all text-slate-300">
                                                {log}
                                            </div>
                                        ))
                                    )}
                                </div>
                            </div>
                        </div>
                    </Card>

                    <BatchJobsCard
                        title="Batches de Referências"
                        jobTypes={REFERENCE_JOB_TYPES}
                        batchJobs={batchJobs}
                        checkingJobId={checkingJobId}
                        collectingJobId={collectingJobId}
                        onCheck={handleCheckJobStatus}
                        onCollect={handleCollectFromBatchJob}
                    />
                </div>
                )}

                {activeTab === 'autores' && (
                <div className="px-4 sm:px-0">
                    <AuthorMergePanel onMessage={setMessage} />
                </div>
                )}

                {activeTab === 'conflitos' && (
                <div className="grid grid-cols-1 gap-6 px-4 sm:px-0">
                    {/* CURATION OF CONFLICTS CARD */}
                    <Card 
                        title="Curadoria de Conflitos e Iniciais Parecidas" 
                        className="lg:col-span-2 text-left"
                        headerExtra={
                            loadingConflicts ? (
                                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-gray-100 text-gray-500 border border-gray-200 animate-pulse">
                                    Carregando...
                                </span>
                            ) : (
                                <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold border ${
                                    totalConflictAuthors > 0
                                        ? 'bg-rose-50 text-rose-700 border-rose-200' 
                                        : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                                }`}>
                                    <span className={`w-2 h-2 rounded-full ${
                                        totalConflictAuthors > 0 ? 'bg-rose-500 animate-pulse' : 'bg-emerald-500'
                                    }`} />
                                    {totalConflictAuthors} {totalConflictAuthors === 1 ? 'autor pendente' : 'autores pendentes'}
                                    {totalConflictReferences > 0 && ` em ${totalConflictReferences} ${totalConflictReferences === 1 ? 'referência' : 'referências'}`}
                                </span>
                            )
                        }
                    >
                        <div className="p-4 space-y-6">
                            {/* Alert explaining curatorship */}
                            <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-4 flex gap-3 text-indigo-900 text-xs">
                                <ShieldAlert size={20} className="text-indigo-600 flex-shrink-0" />
                                <div>
                                    <p className="font-extrabold">Mapeamento e Desambiguação de Autores</p>
                                    <p className="mt-1 leading-relaxed text-indigo-800 font-medium">
                                        Variações na grafia da ABNT ou siglas idênticas que pertencem a pessoas distintas (ex: CONTI, Alana e CONTI, Amanda) foram identificadas. Use a curadoria manual para consolidar os registros no banco de dados canônico.
                                    </p>
                                </div>
                            </div>

                            {openalexRateLimited && Date.now() < openalexRateLimited.until && (
                                <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex gap-3 text-amber-900 text-xs">
                                    <AlertCircle size={20} className="text-amber-600 flex-shrink-0" />
                                    <div className="flex-1">
                                        <p className="font-extrabold">Quota OpenAlex atingida — evidências em pausa</p>
                                        <p className="mt-1 leading-relaxed text-amber-800 font-medium">
                                            A API retornou <span className="font-black">429</span> com <span className="font-mono font-bold">Retry-After {openalexRateLimited.retryAfter}s</span> ({formatRetryAfter(openalexRateLimited.retryAfter)}). Novas buscas estão suspensas; dados em cache (TTL 30d) continuam visíveis. Tente novamente após o prazo — meia-noite UTC para quota diária.
                                        </p>
                                        <div className="mt-2 flex gap-2">
                                            <button
                                                type="button"
                                                onClick={() => setOpenalexRateLimited(null)}
                                                className="text-[10px] font-black uppercase tracking-widest bg-white border border-amber-200 text-amber-700 rounded-lg px-3 py-1 hover:bg-amber-50"
                                            >
                                                Dispensar aviso
                                            </button>
                                            <button
                                                type="button"
                                                onClick={() => { setOpenalexRateLimited(null); fetchOpenAlexForPage(conflicts); }}
                                                disabled={Date.now() < openalexRateLimited.until}
                                                className="text-[10px] font-black uppercase tracking-widest bg-amber-600 text-white rounded-lg px-3 py-1 hover:bg-amber-700 disabled:opacity-50 disabled:cursor-not-allowed"
                                            >
                                                Tentar novamente
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Curation List Content */}
                            {loadingConflicts ? (
                                <div className="p-8 text-center text-gray-400">
                                    <RefreshCw className="animate-spin text-indigo-600 inline mb-2" size={24} />
                                    <p className="text-sm font-semibold">Carregando conflitos pendentes...</p>
                                </div>
                            ) : totalConflictAuthors === 0 ? (
                                <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-6 flex flex-col items-center justify-center text-center">
                                    <div className="bg-emerald-100 text-emerald-800 p-3 rounded-full mb-3 shadow-inner">
                                        <Check size={28} />
                                    </div>
                                    <p className="text-sm font-extrabold text-emerald-800">Nenhum conflito de autor pendente!</p>
                                    <p className="text-xs text-emerald-600 font-bold mt-1">A integridade e desambiguação de autores de referência canônicos está 100% garantida.</p>
                                </div>
                            ) : conflicts.length === 0 ? (
                                <div className="bg-slate-50 border border-slate-200 rounded-xl p-6 text-center">
                                    <p className="text-sm font-extrabold text-slate-700">Nenhum conflito restante nesta página.</p>
                                    <p className="text-xs text-slate-500 font-medium mt-1">Use a paginação abaixo para continuar a curadoria.</p>
                                </div>
                            ) : (
                                <div className="space-y-6">
                                    {conflicts.map(c => {
                                        return (
                                            <div key={c.id} className="bg-slate-50 border border-slate-200 rounded-xl p-5 grid grid-cols-1 md:grid-cols-2 gap-6 transition-all hover:shadow-sm">
                                                {/* Left: Metadata */}
                                                <div className="space-y-3">
                                                    <div className="flex items-center gap-2">
                                                        <span className="bg-rose-100 text-rose-800 text-[10px] font-black px-2 py-0.5 rounded-md uppercase tracking-wider">
                                                            Ambiguidade Suspeita
                                                        </span>
                                                        <span className="text-[10px] text-gray-400 font-bold font-mono">Referência ID: #{c.id}</span>
                                                    </div>
                                                    
                                                    <div className="bg-slate-900 border border-slate-800 text-slate-100 font-mono p-3 rounded-lg text-[11px] leading-relaxed select-text shadow-inner">
                                                        <p className="text-slate-400 text-[9px] uppercase tracking-widest font-black mb-1">Referência Bruta Extraída:</p>
                                                        {c.raw_text}
                                                    </div>

                                                    <div className="grid grid-cols-2 gap-3 text-[11px]">
                                                        <div className="bg-white border border-gray-150 rounded-lg p-2.5 shadow-sm">
                                                            <span className="text-gray-400 block font-bold text-[9px] uppercase tracking-wider mb-0.5">Título Mapeado:</span>
                                                            <span className="font-extrabold text-gray-800 truncate block" title={c.parsed_title}>{c.parsed_title || '-'}</span>
                                                        </div>
                                                        <div className="bg-white border border-gray-150 rounded-lg p-2.5 shadow-sm">
                                                            <span className="text-gray-400 block font-bold text-[9px] uppercase tracking-wider mb-0.5">Ano / Tipo:</span>
                                                            <span className="font-extrabold text-gray-800">{c.parsed_year || '-'} | {c.publication_type || '-'}</span>
                                                        </div>
                                                    </div>

                                                     <div className="text-[10px] text-gray-400 leading-normal border-t border-slate-200 pt-2 flex flex-col gap-0.5">
                                                        <p><span className="font-extrabold uppercase text-gray-500">Universidade Citada:</span> <span className="font-medium text-gray-700 font-bold">{c.university || 'N/A'}</span></p>
                                                        <p className="truncate" title={c.publication_title}>
                                                            <span className="font-extrabold uppercase text-gray-500">Extraído de:</span> <span className="font-medium text-gray-600 italic">"{c.publication_title}"</span>
                                                        </p>
                                                    </div>

                                                    {/* OpenAlex Evidence 2.0 */}
                                                    {(() => {
                                                        const ev = openalexEvidence[String(c.id)];
                                                        if (!ev) {
                                                            return loadingOpenAlex ? (
                                                                <div className="bg-sky-50 border border-sky-100 rounded-lg p-2.5 flex items-center gap-2 text-sky-700 text-[10px] font-bold">
                                                                    <RefreshCw size={12} className="animate-spin" /> Buscando evidência OpenAlex...
                                                                </div>
                                                            ) : null;
                                                        }
                                                        if (ev.reason === 'rate_limited') {
                                                            return (
                                                                <div className="bg-amber-50 border border-amber-200 rounded-lg p-2.5 text-amber-900 text-[10px] font-bold flex items-center gap-2">
                                                                    <AlertCircle size={12} className="text-amber-600" />
                                                                    Quota OpenAlex 429 — Retry-After {ev.retry_after || 60}s ({formatRetryAfter(ev.retry_after || 60)}). Cache intacto.
                                                                </div>
                                                            );
                                                        }
                                                        if (ev.reason === 'transient_error') {
                                                            return (
                                                                <div className="bg-orange-50 border border-orange-200 rounded-lg p-2.5 text-orange-900 text-[10px] font-bold">
                                                                    OpenAlex indisponível (5xx/timeout) — tente novamente em instantes. Não cacheado.
                                                                </div>
                                                            );
                                                        }
                                                        const isHigh = ev.confidence === 'HIGH' && ev.mapped_author;
                                                        const work = ev.work;
                                                        const mapped = ev.mapped_author;
                                                        const openalexUrl = work?.openalex_id ? work.openalex_id.replace('https://openalex.org/', 'https://openalex.org/works/') : null;
                                                        // tenta extrair A id para link
                                                        const authorUrl = mapped?.openalex_author_id || null;
                                                        return (
                                                            <div className={`rounded-lg p-2.5 border text-[10px] leading-relaxed ${isHigh ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-gray-50 border-gray-200 text-gray-600'}`}>
                                                                <div className="flex items-center gap-1.5 mb-1">
                                                                    <span className={`font-black px-1.5 py-0.5 rounded text-[9px] uppercase tracking-wider ${isHigh ? 'bg-emerald-600 text-white' : 'bg-gray-200 text-gray-700'}`}>
                                                                        OpenAlex {ev.confidence || 'NO_MATCH'}
                                                                    </span>
                                                                    {ev.cache_hit && <span className="text-[9px] text-gray-400 font-bold">(cache)</span>}
                                                                    {isHigh && work && (
                                                                        <a href={openalexUrl} target="_blank" rel="noreferrer" className="text-emerald-700 underline font-bold truncate">
                                                                            {work.display_name?.slice(0, 40) || 'obra'} ({work.publication_year || '?'})
                                                                        </a>
                                                                    )}
                                                                    {!isHigh && <span className="italic">sem obra HIGH (título+ano)</span>}
                                                                </div>
                                                                {isHigh && mapped && (
                                                                    <div className="flex flex-col gap-0.5">
                                                                        <p className="font-bold">
                                                                            Sugestão: <span className="font-black">{mapped.display_name || '?'}</span>
                                                                            {authorUrl && (
                                                                                <a href={authorUrl} target="_blank" rel="noreferrer" className="ml-1 underline text-emerald-700">
                                                                                    {authorUrl.split('/').pop()}
                                                                                </a>
                                                                            )}
                                                                            <span className="ml-1 text-gray-500">↔ {c.authors.find(a => a.author_id)?.author_name || ''} (surname+initial+ordem)</span>
                                                                        </p>
                                                                        <p className="text-[9px] text-emerald-700 font-medium">Pivô título+ano exato. Use Mesclar para criar alias e vincular openalex_author_id.</p>
                                                                    </div>
                                                                )}
                                                            </div>
                                                        );
                                                    })()}

                                                    {/* OpenAlex Expansion 2.1 */}
                                                    {(() => {
                                                        const exp = openalexExpansion[String(c.id)];
                                                        const ev = openalexEvidence[String(c.id)];
                                                        const isHighAnchor = ev?.confidence === 'HIGH' && ev?.mapped_author;
                                                        if (!isHighAnchor) return null;
                                                        if (exp && exp.reason === 'rate_limited') {
                                                            return (
                                                                <div className="bg-amber-50 border border-amber-200 rounded-lg p-2.5 text-amber-900 text-[10px] font-bold flex items-center gap-2">
                                                                    <AlertCircle size={12} className="text-amber-600" />
                                                                    Quota 429 na expansão — Retry-After {exp.retry_after || 60}s ({formatRetryAfter(exp.retry_after || 60)}).
                                                                </div>
                                                            );
                                                        }
                                                        if (!exp) {
                                                            return (
                                                                <button
                                                                    type="button"
                                                                    onClick={() => handleExpandOpenAlex(c.id)}
                                                                    className="w-full text-[10px] font-black uppercase tracking-widest bg-sky-50 hover:bg-sky-100 border border-sky-200 text-sky-700 rounded-lg px-3 py-1.5"
                                                                >
                                                                    Buscar outras refs deste autor no OpenAlex (2.1)
                                                                </button>
                                                            );
                                                        }
                                                        const sugg = exp.suggestions || [];
                                                        if (sugg.length === 0) {
                                                            return <div className="text-[10px] text-gray-500 italic bg-gray-50 border border-gray-200 rounded-lg p-2">Nenhuma outra referência pendente com título+ano HIGH neste autor (cache TTL 30d).</div>;
                                                        }
                                                        return (
                                                            <div className="bg-sky-50 border border-sky-200 rounded-lg p-2.5 space-y-1">
                                                                <p className="text-[10px] font-black text-sky-800 uppercase tracking-wider">
                                                                    Expansão 2.1 — {exp.openalex_author_id?.split('/').pop()} — {sugg.length} sugestão(ões) agrupada(s)
                                                                </p>
                                                                <p className="text-[9px] text-sky-700 font-medium">Pivô título+ano HIGH. Lote assistido requer Mesclar + alias explícito (auto_resolve_alias).</p>
                                                                <ul className="space-y-1 max-h-32 overflow-y-auto">
                                                                    {sugg.slice(0, 5).map(s => (
                                                                        <li key={s.reference_id} className="text-[10px] font-bold text-sky-900 truncate">
                                                                            #{s.reference_id} {s.parsed_title?.slice(0, 35)} ({s.parsed_year}) → {s.author_name}
                                                                        </li>
                                                                    ))}
                                                                    {sugg.length > 5 && <li className="text-[9px] text-sky-600">+{sugg.length - 5} mais...</li>}
                                                                </ul>
                                                            </div>
                                                        );
                                                    })()}
                                                </div>

                                                {/* Right: Decision Panel — Nested Authors */}
                                                <div className="flex flex-col justify-between bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-4">
                                                    <div className="space-y-3">
                                                        <h4 className="text-[10px] font-black text-indigo-900 uppercase tracking-widest flex items-center gap-1">
                                                            <UserCheck size={12} /> Autores Conflitantes ({c.authors.length})
                                                        </h4>
                                                        
                                                        <div className="space-y-3">
                                                            {c.authors.map(author => {
                                                                const key = `${c.id}-${author.author_id}`;
                                                                const actionState = curateActions[key] || { action: 'create_new', candidateId: '', newName: '' };
                                                                return (
                                                                    <div key={author.author_id} className="bg-slate-50 border border-slate-250 rounded-lg p-3 space-y-2">
                                                                        <div className="flex items-center gap-2 mb-1">
                                                                            <span className="bg-amber-100 text-amber-800 text-[9px] font-black px-1.5 py-0.5 rounded uppercase tracking-wider">
                                                                                Conflito
                                                                            </span>
                                                                            <span className="text-[11px] font-extrabold text-gray-800">{author.author_name}</span>
                                                                        </div>

                                                                        {/* Action Buttons */}
                                                                        <div className="grid grid-cols-3 gap-1.5">
                                                                            <button
                                                                                type="button"
                                                                                onClick={() => handleCurateChange(key, 'action', 'associate')}
                                                                                title="Substitui este autor pelo candidato selecionado na lista"
                                                                                className={`px-1.5 py-1.5 rounded border text-[9px] font-bold transition-all text-center ${
                                                                                    actionState.action === 'associate'
                                                                                        ? 'bg-indigo-50 border-indigo-200 text-indigo-700 shadow-sm'
                                                                                        : 'bg-white border-gray-200 text-gray-500 hover:text-gray-900 hover:bg-slate-50'
                                                                                }`}
                                                                            >
                                                                                Mesclar
                                                                            </button>
                                                                            <button
                                                                                type="button"
                                                                                onClick={() => handleCurateChange(key, 'action', 'create_new')}
                                                                                title="Cria um novo autor canônico com o nome digitado abaixo"
                                                                                className={`px-1.5 py-1.5 rounded border text-[9px] font-bold transition-all text-center ${
                                                                                    actionState.action === 'create_new'
                                                                                        ? 'bg-indigo-50 border-indigo-200 text-indigo-700 shadow-sm'
                                                                                        : 'bg-white border-gray-200 text-gray-500 hover:text-gray-900 hover:bg-slate-50'
                                                                                }`}
                                                                            >
                                                                                Criar Novo
                                                                            </button>
                                                                            <button
                                                                                type="button"
                                                                                onClick={() => handleCurateChange(key, 'action', 'keep_current')}
                                                                                title="Mantém o autor atual como está, sem alterar"
                                                                                className={`px-1.5 py-1.5 rounded border text-[9px] font-bold transition-all text-center ${
                                                                                    actionState.action === 'keep_current'
                                                                                        ? 'bg-indigo-50 border-indigo-200 text-indigo-700 shadow-sm'
                                                                                        : 'bg-white border-gray-200 text-gray-500 hover:text-gray-900 hover:bg-slate-50'
                                                                                }`}
                                                                            >
                                                                                Aprovar
                                                                            </button>
                                                                        </div>

                                                                        {/* Action Details */}
                                                                        <div className="text-xs leading-normal">
                                                                            {actionState.action === 'associate' && (
                                                                                <div className="space-y-1">
                                                                                    <label className="block text-[9px] font-black text-gray-400 uppercase tracking-wider">
                                                                                        Autor Canônico Alvo:
                                                                                    </label>
                                                                                    {author.candidates && author.candidates.length > 0 ? (
                                                                                        <select
                                                                                            value={actionState.candidateId}
                                                                                            onChange={e => handleCurateChange(key, 'candidateId', e.target.value)}
                                                                                            className="w-full bg-white border border-gray-200 rounded-lg px-2 py-1 text-[11px] focus:ring-2 focus:ring-indigo-500 outline-none font-bold text-gray-700"
                                                                                        >
                                                                                            {author.candidates.map(cand => (
                                                                                                <option key={cand.candidate_id} value={cand.candidate_id}>
                                                                                                    {cand.candidate_name} (ID: #{cand.candidate_id}){cand.source_publication_title ? ` — "${cand.source_publication_title.slice(0, 30)}..."` : ''}
                                                                                                </option>
                                                                                            ))}
                                                                                        </select>
                                                                                    ) : (
                                                                                        <p className="text-[10px] text-amber-600 font-medium italic">
                                                                                            Sem candidatos. Use "Criar Novo" ou "Aprovar".
                                                                                        </p>
                                                                                    )}
                                                                                    <label className="flex items-center gap-1.5 mt-1 cursor-pointer select-none">
                                                                                        <input
                                                                                            type="checkbox"
                                                                                            checked={actionState.autoResolveAlias || false}
                                                                                            onChange={(e) => handleCurateChange(key, 'autoResolveAlias', e.target.checked)}
                                                                                            className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                                                                                        />
                                                                                        <span className="text-[10px] text-gray-500 font-medium">
                                                                                            Resolver automaticamente para este autor no futuro
                                                                                        </span>
                                                                                    </label>
                                                                                </div>
                                                                            )}

                                                                            {actionState.action === 'create_new' && (
                                                                                <div className="space-y-1">
                                                                                    <label className="block text-[9px] font-black text-gray-400 uppercase tracking-wider">
                                                                                        Nome Canônico:
                                                                                    </label>
                                                                                    <input
                                                                                        type="text"
                                                                                        value={actionState.newName}
                                                                                        onChange={e => handleCurateChange(key, 'newName', e.target.value)}
                                                                                        className="w-full bg-white border border-gray-200 rounded-lg px-2 py-1 text-[11px] focus:ring-2 focus:ring-indigo-500 outline-none font-bold text-gray-700"
                                                                                        placeholder="Ex: CONTI, Alana"
                                                                                    />
                                                                                    <label className="flex items-center gap-1.5 mt-1 cursor-pointer select-none">
                                                                                        <input
                                                                                            type="checkbox"
                                                                                            checked={actionState.applyToAllPending || false}
                                                                                            onChange={(e) => handleCurateChange(key, 'applyToAllPending', e.target.checked)}
                                                                                            className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                                                                                        />
                                                                                        <span className="text-[10px] text-gray-500 font-medium">
                                                                                            Aplicar a todos os vínculos pendentes deste autor provisório
                                                                                        </span>
                                                                                    </label>
                                                                                </div>
                                                                            )}

                                                                            {actionState.action === 'keep_current' && (
                                                                                <div className="space-y-1">
                                                                                    <p className="text-[10px] text-indigo-700 font-bold">
                                                                                        Aprovar: <span className="font-extrabold">{author.author_name}</span>
                                                                                    </p>
                                                                                    <label className="flex items-center gap-1.5 mt-1 cursor-pointer select-none">
                                                                                        <input
                                                                                            type="checkbox"
                                                                                            checked={actionState.applyToAllPending || false}
                                                                                            onChange={(e) => handleCurateChange(key, 'applyToAllPending', e.target.checked)}
                                                                                            className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                                                                                        />
                                                                                        <span className="text-[10px] text-gray-500 font-medium">
                                                                                            Aplicar a todos os vínculos pendentes deste autor provisório
                                                                                        </span>
                                                                                    </label>
                                                                                </div>
                                                                            )}
                                                                        </div>

                                                                        {/* Origin + Resolve Row */}
                                                                        <div className="flex items-center justify-between gap-2 pt-1 border-t border-slate-100">
                                                                            {actionState.action === 'associate' && actionState.candidateId && (() => {
                                                                                const selectedCand = author.candidates?.find(c => String(c.candidate_id) === String(actionState.candidateId));
                                                                                if (!selectedCand?.source_publication_title) return null;
                                                                                const copyKey = `src-${key}-${selectedCand.candidate_id}`;
                                                                                return (
                                                                                    <div className="flex items-center gap-1.5 min-w-0 flex-1">
                                                                                        <BookOpen size={11} className="text-indigo-400 flex-shrink-0" />
                                                                                        <p className="text-[9px] font-bold text-indigo-700 truncate" title={selectedCand.source_publication_title}>
                                                                                            &ldquo;{selectedCand.source_publication_title}&rdquo;
                                                                                        </p>
                                                                                        <button
                                                                                            type="button"
                                                                                            onClick={() => handleCopyTitle(selectedCand.source_publication_title, copyKey)}
                                                                                            className="text-indigo-400 hover:text-indigo-700 transition-colors flex-shrink-0 p-0.5"
                                                                                            title="Copiar título"
                                                                                        >
                                                                                            {copiedTitle === copyKey ? <Check size={10} className="text-emerald-500" /> : <Copy size={10} />}
                                                                                        </button>
                                                                                    </div>
                                                                                );
                                                                            })()}
                                                                            <Button
                                                                                onClick={() => submitResolution(c.id, author.author_id)}
                                                                                loading={resolvingId === key}
                                                                                variant="primary"
                                                                                className="text-[9px] font-black uppercase tracking-widest px-3 py-1 flex items-center gap-1 h-7 bg-indigo-600 hover:bg-indigo-700 flex-shrink-0"
                                                                            >
                                                                                <UserCheck size={10} />
                                                                                <span>Resolver</span>
                                                                            </Button>
                                                                        </div>
                                                                    </div>
                                                                );
                                                            })}
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}

                            {!loadingConflicts && (
                                <Pagination
                                    currentPage={conflictsPage}
                                    totalCount={totalConflictReferences}
                                    pageSize={CONFLICTS_PAGE_SIZE}
                                    onPageChange={setConflictsPage}
                                />
                            )}
                        </div>
                    </Card>
                </div>
                )}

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

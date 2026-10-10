import React, { useState, useEffect } from 'react';
import { ArrowRightLeft, RefreshCw, CheckCircle, XCircle, AlertTriangle, X } from 'lucide-react';
import Button from './Button';
import { getMergePreview, mergeAuthors } from '../services/api';

const ALIAS_STATUS_LABEL = {
    ok: 'Criar alias',
    taken_by_other: 'Nome já é alias de outro autor',
    already_exists: 'Já é alias do principal',
};

const AuthorMergeModal = ({ isOpen, onClose, keep, items, onComplete }) => {
    const [phase, setPhase] = useState('review');
    const [preview, setPreview] = useState(null);
    const [previewLoading, setPreviewLoading] = useState(false);
    const [previewError, setPreviewError] = useState(null);
    const [aliasChoice, setAliasChoice] = useState({});
    const [results, setResults] = useState({});

    useEffect(() => {
        if (isOpen && keep && items?.length > 0) {
            setPhase('review');
            setPreview(null);
            setPreviewError(null);
            setResults({});
            fetchPreview();
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isOpen]);

    const fetchPreview = async () => {
        setPreviewLoading(true);
        setPreviewError(null);
        try {
            const data = await getMergePreview(keep.id, items.map((a) => a.id));
            setPreview(data);
            const initial = {};
            (data?.items || []).forEach((it) => {
                initial[it.id] = it.alias_status === 'ok';
            });
            setAliasChoice(initial);
        } catch (error) {
            console.error('Erro ao carregar preview:', error);
            setPreviewError(error.response?.data?.detail || 'Falha ao carregar o preview da unificação.');
        } finally {
            setPreviewLoading(false);
        }
    };

    if (!isOpen) return null;

    const executableItems = (preview?.items || []).filter((it) => !it.openalex_conflict);
    const blockedItems = (preview?.items || []).filter((it) => it.openalex_conflict);

    const handleConfirm = async () => {
        setPhase('running');
        const next = {};
        executableItems.forEach((it) => {
            next[it.id] = { status: 'pending', message: '' };
        });
        setResults(next);
        let ok = 0;
        let fail = 0;
        for (const it of executableItems) {
            setResults((prev) => ({ ...prev, [it.id]: { status: 'running', message: '' } }));
            try {
                const res = await mergeAuthors(keep.id, it.id, aliasChoice[it.id] !== false);
                ok += 1;
                const moved = res.moved_links ?? 0;
                setResults((prev) => ({
                    ...prev,
                    [it.id]: { status: 'ok', message: `${moved} ${moved === 1 ? 'vínculo movido' : 'vínculos movidos'}` },
                }));
            } catch (error) {
                fail += 1;
                setResults((prev) => ({
                    ...prev,
                    [it.id]: {
                        status: 'error',
                        message: error.response?.data?.detail || 'Falha ao unificar.',
                    },
                }));
            }
        }
        setPhase('done');
        onComplete?.({ ok, fail, total: executableItems.length });
    };

    const doneCount = Object.values(results).filter((r) => r.status === 'ok' || r.status === 'error').length;

    const renderStatus = (itemId) => {
        const r = results[itemId];
        if (!r || r.status === 'pending') {
            return <span className="text-gray-300 text-[11px] font-medium">Pendente</span>;
        }
        if (r.status === 'running') {
            return (
                <span className="inline-flex items-center gap-1 text-indigo-600 text-[11px] font-bold">
                    <RefreshCw size={11} className="animate-spin" /> Unificando...
                </span>
            );
        }
        if (r.status === 'ok') {
            return (
                <span className="inline-flex items-center gap-1 text-emerald-700 text-[11px] font-bold">
                    <CheckCircle size={12} /> {r.message}
                </span>
            );
        }
        return (
            <span className="inline-flex items-center gap-1 text-rose-700 text-[11px] font-bold" title={r.message}>
                <XCircle size={12} /> Falhou
            </span>
        );
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 overflow-y-auto w-full h-full p-4">
            <div className="relative mx-auto p-5 border shadow-lg rounded-xl bg-white w-full max-w-3xl max-h-[90vh] flex flex-col">
                <h3 className="text-base leading-6 font-extrabold text-gray-900 flex justify-between items-center gap-2">
                    <span className="inline-flex items-center gap-2">
                        <ArrowRightLeft size={16} className="text-indigo-600" />
                        {phase === 'done'
                            ? 'Unificação concluída'
                            : `Absorver ${items?.length ?? 0} ${(items?.length ?? 0) === 1 ? 'autor' : 'autores'} em “${keep?.canonical_name}”?`}
                    </span>
                    <button
                        onClick={onClose}
                        disabled={phase === 'running'}
                        className="text-gray-400 hover:text-gray-600 focus:outline-none disabled:opacity-30"
                    >
                        <span className="sr-only">Fechar</span>
                        <X size={20} />
                    </button>
                </h3>

                {phase !== 'done' && (
                    <p className="mt-1 text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5 font-medium flex items-center gap-1.5">
                        <AlertTriangle size={12} className="shrink-0" />
                        Ação irreversível: os autores absorvidos serão removidos e seus vínculos transferidos para o principal.
                    </p>
                )}

                <div className="mt-3 overflow-y-auto flex-1">
                    {previewLoading ? (
                        <div className="p-8 text-center text-gray-400">
                            <RefreshCw className="animate-spin text-indigo-600 inline mb-2" size={24} />
                            <p className="text-sm font-semibold">Calculando preview...</p>
                        </div>
                    ) : previewError ? (
                        <div className="p-4 text-center">
                            <p className="text-sm text-rose-700 font-semibold">{previewError}</p>
                            <Button variant="secondary" className="text-xs mt-3" onClick={fetchPreview}>
                                Tentar novamente
                            </Button>
                        </div>
                    ) : preview ? (
                        <>
                            <table className="w-full text-xs">
                                <thead>
                                    <tr className="border-b border-gray-200">
                                        <th className="text-left py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]">Autor a absorver</th>
                                        <th className="text-center py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]" title="Vínculos de referência que serão transferidos">Vínculos</th>
                                        <th className="text-center py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]" title="Publicações distintas afetadas">Publicações</th>
                                        <th className="text-center py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]" title="Aliases aprovados que vêm junto">Aliases</th>
                                        <th className="text-center py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]" title="Referências já vinculadas ao principal: serão deduplicadas sem perda">Em comum</th>
                                        <th className="text-left py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]">Nome vira alias?</th>
                                        {(phase === 'running' || phase === 'done') && (
                                            <th className="text-left py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]">Status</th>
                                        )}
                                    </tr>
                                </thead>
                                <tbody>
                                    {preview.items.map((it) => (
                                        <tr key={it.id} className={`border-b border-gray-50 ${it.openalex_conflict ? 'bg-gray-50 opacity-70' : ''}`}>
                                            <td className="py-2 px-2">
                                                <span className="font-extrabold text-gray-800">{it.canonical_name}</span>
                                                <span className="text-gray-400 font-mono text-[10px] ml-1.5">#{it.id}</span>
                                                {it.openalex_conflict && (
                                                    <span className="block text-[10px] text-rose-700 font-bold mt-0.5">
                                                        Bloqueado: OpenAlex divergente do principal. Resolva o vínculo antes de unificar.
                                                    </span>
                                                )}
                                            </td>
                                            <td className="py-2 px-2 text-center font-bold text-gray-700">{it.n_links}</td>
                                            <td className="py-2 px-2 text-center font-bold text-gray-700">{it.n_publications}</td>
                                            <td className="py-2 px-2 text-center font-bold text-gray-700">{it.n_aliases}</td>
                                            <td className="py-2 px-2 text-center text-gray-500">{it.n_overlap}</td>
                                            <td className="py-2 px-2">
                                                {it.openalex_conflict ? (
                                                    <span className="text-gray-300 italic text-[11px]">—</span>
                                                ) : (
                                                    <label
                                                        className={`flex items-center gap-1.5 select-none ${it.alias_status === 'ok' && phase === 'review' ? 'cursor-pointer' : 'cursor-not-allowed'}`}
                                                        title={ALIAS_STATUS_LABEL[it.alias_status]}
                                                    >
                                                        <input
                                                            type="checkbox"
                                                            checked={it.alias_status === 'ok' ? aliasChoice[it.id] !== false : false}
                                                            disabled={it.alias_status !== 'ok' || phase !== 'review'}
                                                            onChange={(e) =>
                                                                setAliasChoice((prev) => ({ ...prev, [it.id]: e.target.checked }))
                                                            }
                                                            className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500 disabled:opacity-40"
                                                        />
                                                        <span className="text-[11px] text-gray-600 font-medium">
                                                            {it.alias_status === 'ok' ? 'Sim' : ALIAS_STATUS_LABEL[it.alias_status]}
                                                        </span>
                                                    </label>
                                                )}
                                            </td>
                                            {(phase === 'running' || phase === 'done') && (
                                                <td className="py-2 px-2">
                                                    {it.openalex_conflict
                                                        ? <span className="text-gray-300 text-[11px] font-medium">Ignorado</span>
                                                        : renderStatus(it.id)}
                                                    {results[it.id]?.status === 'error' && (
                                                        <span className="block text-[10px] text-rose-600 font-medium mt-0.5">
                                                            {results[it.id].message}
                                                        </span>
                                                    )}
                                                </td>
                                            )}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>

                            {blockedItems.length > 0 && phase === 'review' && (
                                <p className="mt-2 text-[11px] text-gray-500 italic">
                                    {blockedItems.length} {blockedItems.length === 1 ? 'item bloqueado será ignorado' : 'itens bloqueados serão ignorados'} na execução.
                                </p>
                            )}
                        </>
                    ) : null}
                </div>

                {preview && !previewError && (
                    <div className="mt-3 pt-3 border-t border-gray-100 flex flex-col sm:flex-row gap-3 sm:items-center justify-between">
                        <p className="text-xs text-gray-700 font-bold">
                            Total: {preview.totals.n_links} {preview.totals.n_links === 1 ? 'vínculo' : 'vínculos'} em{' '}
                            {preview.totals.n_publications} {preview.totals.n_publications === 1 ? 'publicação' : 'publicações'} ·{' '}
                            {preview.totals.n_aliases} {preview.totals.n_aliases === 1 ? 'alias' : 'aliases'}
                            {preview.totals.n_overlap > 0 && (
                                <span className="text-gray-500 font-medium"> ({preview.totals.n_overlap} em comum — deduplicados)</span>
                            )}
                        </p>
                        <div className="flex gap-2 shrink-0">
                            {phase === 'review' && (
                                <>
                                    <Button variant="secondary" className="text-xs" onClick={onClose}>
                                        Voltar
                                    </Button>
                                    <Button
                                        variant="primary"
                                        className="text-[11px] font-black uppercase tracking-widest flex items-center gap-1"
                                        onClick={handleConfirm}
                                        disabled={executableItems.length === 0}
                                    >
                                        <ArrowRightLeft size={12} />
                                        Confirmar unificação{executableItems.length > 0 ? ` (${executableItems.length})` : ''}
                                    </Button>
                                </>
                            )}
                            {phase === 'running' && (
                                <span className="inline-flex items-center gap-2 text-xs text-indigo-600 font-bold px-2">
                                    <RefreshCw size={12} className="animate-spin" />
                                    Unificando {doneCount}/{executableItems.length}...
                                </span>
                            )}
                            {phase === 'done' && (
                                <Button variant="primary" className="text-xs" onClick={onClose}>
                                    Fechar
                                </Button>
                            )}
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};

export default AuthorMergeModal;

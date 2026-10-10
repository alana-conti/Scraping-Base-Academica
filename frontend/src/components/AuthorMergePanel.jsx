import React, { useState, useEffect } from 'react';
import { Users, Search, ArrowRightLeft, RefreshCw, Star, AlertCircle, ArrowLeftRight } from 'lucide-react';
import Card from './Card';
import Button from './Button';
import Pagination from './Pagination';
import AuthorMergeModal from './AuthorMergeModal';
import { getCanonicalAuthors } from '../services/api';

const AUTHORS_PAGE_SIZE = 25;

const AuthorMergePanel = ({ onMessage }) => {
    const [authors, setAuthors] = useState([]);
    const [total, setTotal] = useState(0);
    const [page, setPage] = useState(1);
    const [search, setSearch] = useState('');
    const [searchInput, setSearchInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [principalId, setPrincipalId] = useState(null);
    const [selectedIds, setSelectedIds] = useState({});
    const [authorById, setAuthorById] = useState({});
    const [modalOpen, setModalOpen] = useState(false);

    const fetchAuthors = async (pageNum = page, searchTerm = search) => {
        setLoading(true);
        try {
            const data = await getCanonicalAuthors(
                searchTerm || null,
                (pageNum - 1) * AUTHORS_PAGE_SIZE,
                AUTHORS_PAGE_SIZE
            );
            const list = data?.items || [];
            setAuthors(list);
            setTotal(data?.total || 0);
            setAuthorById((prev) => {
                const next = { ...prev };
                list.forEach((a) => {
                    next[a.id] = a;
                });
                return next;
            });
        } catch (error) {
            console.error('Erro ao buscar autores:', error);
            onMessage?.({ type: 'error', text: 'Erro ao buscar autores canônicos.' });
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchAuthors(1, search);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [search]);

    useEffect(() => {
        fetchAuthors(page, search);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [page]);

    const handleSearch = (e) => {
        e.preventDefault();
        setPage(1);
        setSearch(searchInput.trim());
    };

    const selectedList = Object.keys(selectedIds)
        .filter((id) => selectedIds[id] && Number(id) !== principalId)
        .map((id) => Number(id));
    const principal = principalId != null ? authorById[principalId] || null : null;
    const estimatedLinks = selectedList.reduce(
        (sum, id) => sum + (authorById[id]?.n_references || 0),
        0
    );

    const handleSetPrincipal = (id) => {
        setSelectedIds((prev) => {
            if (!prev[id]) return prev;
            const next = { ...prev };
            delete next[id];
            return next;
        });
        setPrincipalId(id);
    };

    const handleToggleSelected = (id, checked) => {
        if (checked && id === principalId) {
            onMessage?.({ type: 'error', text: 'O autor principal não pode ser absorvido. Escolha outro autor para absorver.' });
            return;
        }
        setSelectedIds((prev) => {
            const next = { ...prev };
            if (checked) next[id] = true;
            else delete next[id];
            return next;
        });
    };

    const handleClear = () => {
        setPrincipalId(null);
        setSelectedIds({});
    };

    const handleModalComplete = ({ ok, fail }) => {
        if (ok > 0 && fail === 0) {
            onMessage?.({ type: 'success', text: `${ok} ${ok === 1 ? 'autor unificado' : 'autores unificados'} com sucesso!` });
        } else if (ok > 0 && fail > 0) {
            onMessage?.({ type: 'error', text: `${ok} unificados, ${fail} ${fail === 1 ? 'falhou' : 'falharam'}. Veja o detalhe no relatório.` });
        } else if (fail > 0) {
            onMessage?.({ type: 'error', text: `Nenhum autor unificado (${fail} ${fail === 1 ? 'falha' : 'falhas'}). Veja o detalhe no relatório.` });
        }
    };

    const handleModalClose = () => {
        setModalOpen(false);
        handleClear();
        fetchAuthors(page, search);
    };

    const modalItems = selectedList.map((id) => authorById[id] || { id, canonical_name: `#${id}` });

    return (
        <Card
            title="Autores Canônicos e Unificação"
            headerExtra={
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold bg-indigo-50 text-indigo-700 border border-indigo-200">
                    <Users size={12} />
                    {total} {total === 1 ? 'autor' : 'autores'}
                </span>
            }
        >
            <div className="p-4 space-y-4">
                <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-4 flex gap-3 text-indigo-900 text-xs">
                    <ArrowLeftRight size={20} className="text-indigo-600 flex-shrink-0" />
                    <div>
                        <p className="font-extrabold">Unificação manual de autores duplicados</p>
                        <p className="mt-1 leading-relaxed text-indigo-800 font-medium">
                            Defina o autor <strong>principal</strong> (destino) e marque quantos autores quiser para <strong>absorver</strong>.
                            A unificação transfere todos os vínculos de referências e os aliases já aprovados.
                            A seleção é mantida ao buscar ou trocar de página.
                        </p>
                    </div>
                </div>

                {(principal || selectedList.length > 0) && (
                    <div className="sticky top-0 z-10 bg-amber-50 border border-amber-200 rounded-xl p-4 flex flex-col sm:flex-row gap-3 sm:items-center justify-between shadow-sm">
                        <div className="text-xs space-y-1">
                            <p>
                                <span className="font-black text-amber-700 uppercase text-[10px] tracking-wider">Principal: </span>
                                <span className="font-bold text-gray-900">
                                    {principal ? `${principal.canonical_name} (#${principal.id})` : '— defina abaixo (estrela) —'}
                                </span>
                            </p>
                            <p className="text-gray-700 font-medium">
                                {selectedList.length} {selectedList.length === 1 ? 'autor para absorver' : 'autores para absorver'}
                                {estimatedLinks > 0 && <span> · ~{estimatedLinks} vínculos</span>}
                            </p>
                        </div>
                        <div className="flex gap-2 shrink-0">
                            <button
                                type="button"
                                onClick={handleClear}
                                className="px-3 py-1.5 rounded border border-gray-200 bg-white text-gray-500 text-[11px] font-bold hover:text-gray-900"
                            >
                                Limpar
                            </button>
                            <Button
                                onClick={() => setModalOpen(true)}
                                disabled={principalId == null || selectedList.length === 0}
                                variant="primary"
                                className="text-[11px] font-black uppercase tracking-widest flex items-center gap-1"
                            >
                                <ArrowRightLeft size={12} />
                                Revisar e unificar
                            </Button>
                        </div>
                    </div>
                )}

                <form onSubmit={handleSearch} className="flex gap-2">
                    <div className="relative flex-1">
                        <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                        <input
                            type="text"
                            value={searchInput}
                            onChange={(e) => setSearchInput(e.target.value)}
                            placeholder="Buscar por nome (ex: CONTI)..."
                            className="w-full bg-white border border-gray-200 rounded-lg pl-9 pr-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                        />
                    </div>
                    <Button type="submit" variant="secondary" className="text-xs">Buscar</Button>
                    {(search || searchInput) && (
                        <Button
                            type="button"
                            variant="secondary"
                            className="text-xs"
                            onClick={() => { setSearchInput(''); setSearch(''); setPage(1); }}
                        >
                            Limpar
                        </Button>
                    )}
                </form>

                {loading ? (
                    <div className="p-8 text-center text-gray-400">
                        <RefreshCw className="animate-spin text-indigo-600 inline mb-2" size={24} />
                        <p className="text-sm font-semibold">Carregando autores...</p>
                    </div>
                ) : authors.length === 0 ? (
                    <p className="text-sm text-gray-400 italic p-4 text-center">Nenhum autor encontrado.</p>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-xs">
                            <thead>
                                <tr className="border-b border-gray-200">
                                    <th className="text-center py-2 px-2 font-black text-gray-400 uppercase tracking-widest text-[9px]">Absorver</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Autor</th>
                                    <th className="text-center py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Refs</th>
                                    <th className="text-center py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Pendentes</th>
                                    <th className="text-left py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Aliases</th>
                                    <th className="text-right py-2 px-3 font-black text-gray-400 uppercase tracking-widest text-[9px]">Principal</th>
                                </tr>
                            </thead>
                            <tbody>
                                {authors.map((a) => {
                                    const isPrincipal = a.id === principalId;
                                    const isSelected = !!selectedIds[a.id];
                                    return (
                                        <tr
                                            key={a.id}
                                            className={`border-b border-gray-50 transition-colors ${
                                                isPrincipal ? 'bg-emerald-50/60' : isSelected ? 'bg-rose-50/60' : 'hover:bg-gray-50'
                                            }`}
                                        >
                                            <td className="py-2.5 px-2 text-center">
                                                <input
                                                    type="checkbox"
                                                    checked={isSelected}
                                                    disabled={isPrincipal}
                                                    onChange={(e) => handleToggleSelected(a.id, e.target.checked)}
                                                    title={isPrincipal ? 'O autor principal não pode ser absorvido' : `Absorver ${a.canonical_name}`}
                                                    className="w-4 h-4 rounded border-gray-300 text-rose-600 focus:ring-rose-500 cursor-pointer disabled:opacity-30 disabled:cursor-not-allowed"
                                                />
                                            </td>
                                            <td className="py-2.5 px-3">
                                                <span className="font-extrabold text-gray-800">{a.canonical_name}</span>
                                                <span className="text-gray-400 font-mono text-[10px] ml-1.5">#{a.id}</span>
                                                {a.openalex_author_id && (
                                                    <span className="block text-[9px] text-sky-600 font-mono truncate max-w-[220px]" title={a.openalex_author_id}>
                                                        {a.openalex_author_id}
                                                    </span>
                                                )}
                                            </td>
                                            <td className="py-2.5 px-3 text-center font-bold text-gray-700">{a.n_references}</td>
                                            <td className="py-2.5 px-3 text-center">
                                                {a.n_pending > 0 ? (
                                                    <span className="bg-rose-100 text-rose-700 font-bold text-[10px] px-2 py-0.5 rounded">{a.n_pending}</span>
                                                ) : (
                                                    <span className="text-gray-300">0</span>
                                                )}
                                            </td>
                                            <td className="py-2.5 px-3 text-gray-500 max-w-[240px]">
                                                {a.aliases?.length > 0 ? (
                                                    <span className="truncate block" title={a.aliases.map(al => al.alias_name).join('; ')}>
                                                        {a.aliases.map(al => al.alias_name).join('; ')}
                                                    </span>
                                                ) : (
                                                    <span className="text-gray-300 italic">—</span>
                                                )}
                                            </td>
                                            <td className="py-2.5 px-3">
                                                <div className="flex justify-end">
                                                    <button
                                                        type="button"
                                                        onClick={() => handleSetPrincipal(a.id)}
                                                        title="Definir como autor principal (destino da unificação)"
                                                        className={`px-2.5 py-1 rounded border text-[10px] font-bold transition-all inline-flex items-center gap-1 ${
                                                            isPrincipal
                                                                ? 'bg-emerald-600 border-emerald-600 text-white'
                                                                : 'bg-white border-gray-200 text-gray-500 hover:text-emerald-700 hover:border-emerald-300'
                                                        }`}
                                                    >
                                                        <Star size={10} className={isPrincipal ? 'fill-current' : ''} />
                                                        {isPrincipal ? 'Principal' : 'Definir'}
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

                {!loading && (
                    <Pagination
                        currentPage={page}
                        totalCount={total}
                        pageSize={AUTHORS_PAGE_SIZE}
                        onPageChange={setPage}
                    />
                )}

                {!principal && selectedList.length === 0 && (
                    <p className="text-[11px] text-gray-400 italic flex items-center gap-1">
                        <AlertCircle size={11} /> Dica: use a busca para localizar duplicatas (ex: sobrenome), defina o principal com a estrela e marque os autores a absorver.
                    </p>
                )}
            </div>

            <AuthorMergeModal
                isOpen={modalOpen}
                onClose={handleModalClose}
                keep={principal || (principalId != null ? { id: principalId, canonical_name: `#${principalId}` } : null)}
                items={modalItems}
                onComplete={handleModalComplete}
            />
        </Card>
    );
};

export default AuthorMergePanel;

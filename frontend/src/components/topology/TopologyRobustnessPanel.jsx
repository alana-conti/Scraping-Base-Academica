import React, { useState, useEffect, useRef, useCallback } from 'react';
import Card from '../Card';
import MetricCard from '../MetricCard';
import { Activity, ShieldCheck, Scale, AlertCircle, Layers, Sliders, Globe, Building2, Award, RefreshCw } from 'lucide-react';
import HelpTooltip from './HelpTooltip';
import { getTopologyRobustness, getTopologyRobustnessMulticriteria } from '../../services/api';

const TopologyRobustnessPanel = ({ robustness: initialRobustness, engine = 'ai', dataset = 'completo', k = 10, filters = {}, thresholdMethod = 'mean' }) => {
    const [partitionMode, setPartitionMode] = useState('ppg'); // 'ppg' | 'regiao' | 'nota' | 'multicriteria'
    const [loading, setLoading] = useState(false);
    const [data, setData] = useState(initialRobustness || null);
    const [multicriteriaData, setMulticriteriaData] = useState(initialRobustness?.multicriteria_summary ? initialRobustness : null);

    // QW6: cache por partição + AbortController para 1 critério por vez
    const cacheRef = useRef(new Map()); // key -> payload
    const abortRef = useRef(null);

    const cacheKey = useCallback((mode) => {
        const uni = filters.university || '';
        const ppg = filters.ppg || '';
        return [engine, dataset, k, thresholdMethod, uni, ppg, mode].join('|');
    }, [engine, dataset, k, thresholdMethod, filters.university, filters.ppg]);

    // Semeia cache com initialRobustness se vier preenchido (compat quando Topologia.jsx usava full com includeRobustness)
    useEffect(() => {
        if (initialRobustness && !cacheRef.current.has(cacheKey('ppg'))) {
            // tenta distribuir: se for multicriteria, semeia multicriteria; senão ppg
            if (initialRobustness.multicriteria_summary) {
                cacheRef.current.set(cacheKey('multicriteria'), initialRobustness);
                setMulticriteriaData(initialRobustness);
            } else if (initialRobustness.spearman_rank_correlation !== undefined) {
                // heurística: assume ppg quando single
                cacheRef.current.set(cacheKey('ppg'), initialRobustness);
                setData(initialRobustness);
            }
        }
    }, [initialRobustness, cacheKey]);

    const loadPartitionData = useCallback(async (mode, { force = false } = {}) => {
        const key = cacheKey(mode);
        // HIT em cache local (sem request) — QW6 economiza 1 RTT + 1 pipeline
        if (!force && cacheRef.current.has(key)) {
            const cached = cacheRef.current.get(key);
            if (mode === 'multicriteria') setMulticriteriaData(cached);
            else setData(cached);
            return;
        }
        // Aborta request anterior pendente para evitar race quando usuário clica rápido PPG→Região→Nota ou altera k
        if (abortRef.current) {
            try { abortRef.current.abort(); } catch {}
        }
        const controller = new AbortController();
        abortRef.current = controller;
        setLoading(true);
        try {
            const uni = filters.university || null;
            const ppg = filters.ppg || null;
            let res;
            if (mode === 'multicriteria') {
                res = await getTopologyRobustnessMulticriteria(engine, dataset, k, uni, ppg, thresholdMethod, { signal: controller.signal });
                if (!controller.signal.aborted) {
                    // LRU simples: mantém últimas 8 partições
                    if (cacheRef.current.size >= 8) {
                        const firstKey = cacheRef.current.keys().next().value;
                        cacheRef.current.delete(firstKey);
                    }
                    cacheRef.current.set(key, res);
                    setMulticriteriaData(res);
                }
            } else {
                res = await getTopologyRobustness(mode, engine, dataset, k, uni, ppg, thresholdMethod, { signal: controller.signal });
                if (!controller.signal.aborted) {
                    if (cacheRef.current.size >= 8) {
                        const firstKey = cacheRef.current.keys().next().value;
                        cacheRef.current.delete(firstKey);
                    }
                    cacheRef.current.set(key, res);
                    setData(res);
                }
            }
        } catch (err) {
            if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED' || err?.name === 'AbortError') return;
            if (abortRef.current?.signal?.aborted) return;
            console.error('Erro ao carregar dados de robustez por partição:', err);
        } finally {
            if (abortRef.current === controller) abortRef.current = null;
            // só desliga loading se este controller ainda for o atual
            setLoading(false);
        }
    }, [cacheKey, engine, dataset, k, filters.university, filters.ppg, thresholdMethod]);

    const handlePartitionChange = (mode) => {
        if (mode === partitionMode) return;
        setPartitionMode(mode);
        // loadPartitionData será disparado pelo useEffect abaixo (1 request, com cache)
    };

    useEffect(() => {
        loadPartitionData(partitionMode);
        return () => {
            if (abortRef.current) {
                try { abortRef.current.abort(); } catch {}
            }
        };
    }, [loadPartitionData, partitionMode]);

    const r_s = data?.spearman_rank_correlation ?? 1.0;
    const r_s_sub = data?.spearman_subsampled_correlation ?? 1.0;
    const stability = data?.stability_index || 'ALTA';
    const drift = data?.centroid_drift ?? 0.0;
    const list = data?.observed_vs_balanced_drift || [];
    const multicriteriaList = multicriteriaData?.multicriteria_summary || [];

    const getPartitionLabel = (mode = partitionMode) => {
        switch (mode) {
            case 'regiao': return 'Regiões Geográficas';
            case 'nota': return 'Nota CAPES';
            case 'multicriteria': return 'Comparativo Multicritério';
            default: return 'Programas de Pós-Graduação (PPGs)';
        }
    };

    return (
        <div className="space-y-6">
            {/* Seletor da Partição de Agrupamento em Análise */}
            <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                <div className="flex items-center gap-2">
                    <Sliders size={18} className="text-indigo-600" />
                    <div>
                        <h4 className="font-bold text-gray-900 text-xs">Partição de Agrupamento para Teste de Estabilidade</h4>
                        <p className="text-[11px] text-gray-500">Altera o critério de subgrupos para avaliar a imunidade a viés de volume.</p>
                    </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 bg-gray-100 p-1 rounded-xl w-full md:w-auto">
                    <button
                        onClick={() => handlePartitionChange('ppg')}
                        className={`flex-1 md:flex-none px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all flex items-center justify-center gap-1.5 ${partitionMode === 'ppg' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        <Building2 size={13} />
                        Por PPG
                    </button>
                    <button
                        onClick={() => handlePartitionChange('regiao')}
                        className={`flex-1 md:flex-none px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all flex items-center justify-center gap-1.5 ${partitionMode === 'regiao' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        <Globe size={13} />
                        Por Região
                    </button>
                    <button
                        onClick={() => handlePartitionChange('nota')}
                        className={`flex-1 md:flex-none px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all flex items-center justify-center gap-1.5 ${partitionMode === 'nota' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        <Award size={13} />
                        Por Nota CAPES
                    </button>
                    <button
                        onClick={() => handlePartitionChange('multicriteria')}
                        className={`flex-1 md:flex-none px-3 py-1.5 text-[11px] font-bold rounded-lg transition-all flex items-center justify-center gap-1.5 ${partitionMode === 'multicriteria' ? 'bg-purple-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
                    >
                        <Layers size={13} />
                        Matriz Multicritério
                    </button>
                </div>
            </div>

            {loading ? (
                <div className="flex items-center justify-center p-12 bg-white rounded-2xl border border-gray-100 shadow-sm text-gray-400 gap-2">
                    <RefreshCw size={20} className="animate-spin text-indigo-600" />
                    <span className="text-xs font-semibold">Calculando métricas de robustez para {getPartitionLabel()}...</span>
                </div>
            ) : (
                <>
                    {/* Metricas de Robustez da Partição Ativa */}
                    {partitionMode !== 'multicriteria' && (
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 animate-in fade-in duration-300">
                            <MetricCard
                                title="Spearman (Obs. vs Bal.)"
                                value={r_s.toFixed(4)}
                                icon={Activity}
                                color="indigo"
                                subtitle={`Estabilidade (${getPartitionLabel()})`}
                                tooltip="Mede a correlação dos rankings entre a estrutura bruta observada e a estrutura balanceada com pesos iguais por grupo (rs ≥ 0.85 indica alta imunidade a viés de volume)."
                            />
                            <MetricCard
                                title="Spearman (Obs. vs Monte Carlo)"
                                value={r_s_sub.toFixed(4)}
                                icon={Activity}
                                color="sky"
                                subtitle="Estabilidade por Subamostragem"
                                tooltip="Mede a correlação dos rankings entre a estrutura observada e a simulação de subamostragem aleatória (Bootstrap) de X publicações por grupo."
                            />
                            <MetricCard
                                title="Deslocamento (Drift Δ)"
                                value={drift.toFixed(4)}
                                icon={Scale}
                                color="blue"
                                subtitle="Distância angular de cosseno"
                                tooltip="Mede o deslocamento em distância de cosseno entre o centroide global bruto da amostra e o centroide balanceado."
                            />
                            <MetricCard
                                title="Índice de Estabilidade"
                                value={stability}
                                icon={ShieldCheck}
                                color={stability === 'ALTA' ? 'emerald' : stability === 'MODERADA' ? 'amber' : 'red'}
                                subtitle="Consistência estatística global"
                                tooltip="Classificação estatística da imunidade da topologia a assimetrias amostrais (ALTA para rs ≥ 0.88, MODERADA entre 0.70 e 0.88, BAIXA se < 0.70)."
                            />
                        </div>
                    )}

                    {/* Banner Didático de Fundamentação Conceitual */}
                    <div className="p-5 bg-white rounded-2xl border border-gray-100 shadow-sm flex items-start gap-4">
                        <div className="p-3 bg-indigo-50 text-indigo-600 rounded-xl flex-shrink-0">
                            <AlertCircle size={20} />
                        </div>
                        <div className="text-xs text-gray-600 leading-relaxed">
                            <h4 className="font-bold text-gray-900 text-sm mb-1">Ancoragem do Centroide Observado vs. Normalização por Partição</h4>
                            <p>
                                O <b>Centroide Observado</b> reflete a gravidade física bruta integral de todo o corpus e permanece <b>invariante/ancorado</b>. As técnicas de <b>Balanceamento (Média das Médias)</b> e <b>Subamostragem Monte Carlo</b> recalculam a distribuição para neutralizar o viés quantitativo dependendo da partição escolhida (por PPG, por Região Geográfica ou por Nota CAPES).
                            </p>
                        </div>
                    </div>

                    {/* Visão de Matriz Comparativa Multicritério */}
                    {partitionMode === 'multicriteria' && (
                        <Card title={
                            <div className="flex flex-wrap items-center gap-2">
                                <Layers size={18} className="text-purple-600" />
                                <span className="font-bold text-gray-900">Matriz Comparativa Sintética de Estabilidade Multicritério</span>
                                <HelpTooltip text="Síntese comparativa de estabilidade avaliada simultaneamente pelos 3 critérios de partição do corpus (PPGs, Regiões Geográficas e Notas CAPES)." title="Matriz Comparativa Multicritério" />
                            </div>
                        }>
                            <div className="overflow-x-auto">
                                <table className="w-full text-left text-xs">
                                    <thead>
                                        <tr className="border-b border-gray-100 bg-gray-50/50 text-gray-400 font-bold uppercase tracking-wider">
                                            <th className="p-3">Critério de Partição</th>
                                            <th className="p-3 text-center">Nº de Subgrupos</th>
                                            <th className="p-3 text-right">Spearman Obs vs Bal (rs)</th>
                                            <th className="p-3 text-right">Spearman Obs vs Amost (rs)</th>
                                            <th className="p-3 text-right">Drift Balanceado (Δ)</th>
                                            <th className="p-3 text-right">Drift Amostrado (Δ)</th>
                                            <th className="p-3 text-center">Índice de Estabilidade</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-gray-100 font-medium text-gray-700">
                                        {multicriteriaList.map((row, idx) => (
                                            <tr key={idx} className="hover:bg-purple-50/30 transition-colors">
                                                <td className="p-3 font-bold text-gray-900 flex items-center gap-2">
                                                    {row.criterion === 'PPG' && <Building2 size={16} className="text-indigo-600" />}
                                                    {row.criterion === 'Região Geográfica' && <Globe size={16} className="text-emerald-600" />}
                                                    {row.criterion === 'Nota CAPES' && <Award size={16} className="text-amber-600" />}
                                                    {row.criterion_label}
                                                </td>
                                                <td className="p-3 text-center font-semibold text-gray-600">{row.groups_count}</td>
                                                <td className="p-3 text-right font-mono font-bold text-indigo-600">{row.spearman_bal.toFixed(4)}</td>
                                                <td className="p-3 text-right font-mono font-bold text-sky-600">{row.spearman_sub.toFixed(4)}</td>
                                                <td className="p-3 text-right font-mono text-gray-600">{row.drift_bal.toFixed(4)}</td>
                                                <td className="p-3 text-right font-mono text-gray-600">{row.drift_sub.toFixed(4)}</td>
                                                <td className="p-3 text-center">
                                                    <span className={`px-2.5 py-1 rounded-full text-[10px] font-extrabold uppercase ${row.stability === 'ALTA' ? 'bg-emerald-100 text-emerald-800' : row.stability === 'MODERADA' ? 'bg-amber-100 text-amber-800' : 'bg-red-100 text-red-800'}`}>
                                                        {row.stability}
                                                    </span>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </Card>
                    )}

                    {/* Quadro Explicativo Distintivo das 3 Técnicas de Centroide */}
                    <Card title={
                        <div className="flex flex-wrap items-center gap-2">
                            <Layers size={18} className="text-indigo-600" />
                            <span className="font-bold text-gray-900">Distinção Metodológica entre as 3 Técnicas de Análise Topológica</span>
                            <HelpTooltip text="Explicação metodológica detalhada comparando a estrutura bruta (Observada), a média não ponderada (Balanceada) e a amostragem por simulação (Monte Carlo)." title="Distinção das 3 Técnicas" />
                        </div>
                    }>
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            {/* Técnica 1: Bruta Observada */}
                            <div className="p-4 rounded-xl border border-indigo-200 bg-indigo-50/40 flex flex-col justify-between space-y-3">
                                <div>
                                    <div className="flex items-center justify-between mb-2">
                                        <span className="px-2.5 py-1 bg-indigo-600 text-white font-extrabold text-[10px] uppercase rounded-full tracking-wider">
                                            Técnica 1
                                        </span>
                                        <span className="text-[10px] font-bold text-indigo-700 uppercase">Ponderada por Volume</span>
                                    </div>
                                    <h4 className="font-bold text-gray-900 text-sm">1. Estrutura Bruta (Observada)</h4>
                                    <p className="text-xs text-gray-600 mt-1.5 leading-relaxed">
                                        Pondera cada publicação individualmente na amostra total. Reflete o centroide empírico integral do banco de dados.
                                    </p>
                                </div>
                                <div className="pt-2 border-t border-indigo-100 text-[11px] space-y-1">
                                    <p className="font-bold text-indigo-900">Tratamento do Viés:</p>
                                    <p className="text-gray-600">Não neutralizado. Instituições com grande volume de teses atraem o centroide global em sua direção.</p>
                                </div>
                            </div>

                            {/* Técnica 2: Média das Médias */}
                            <div className="p-4 rounded-xl border border-sky-200 bg-sky-50/40 flex flex-col justify-between space-y-3">
                                <div>
                                    <div className="flex items-center justify-between mb-2">
                                        <span className="px-2.5 py-1 bg-sky-600 text-white font-extrabold text-[10px] uppercase rounded-full tracking-wider">
                                            Técnica 2
                                        </span>
                                        <span className="text-[10px] font-bold text-sky-700 uppercase">Isometria por Grupo</span>
                                    </div>
                                    <h4 className="font-bold text-gray-900 text-sm">2. Média das Médias (Balanceada)</h4>
                                    <p className="text-xs text-gray-600 mt-1.5 leading-relaxed">
                                        Concede peso estatístico idêntico a cada programa/região (<code className="font-mono bg-white px-1 rounded border">1/M ∑ C_g</code>), equalizando o impacto entre grandes e pequenos grupos.
                                    </p>
                                </div>
                                <div className="pt-2 border-t border-sky-100 text-[11px] space-y-1">
                                    <p className="font-bold text-sky-900">Tratamento do Viés:</p>
                                    <p className="text-gray-600">Totalmente neutralizado. Elimina a dominância quantitativa das grandes universidades.</p>
                                </div>
                            </div>

                            {/* Técnica 3: Monte Carlo / Subamostragem */}
                            <div className="p-4 rounded-xl border border-amber-200 bg-amber-50/40 flex flex-col justify-between space-y-3">
                                <div>
                                    <div className="flex items-center justify-between mb-2">
                                        <span className="px-2.5 py-1 bg-amber-600 text-white font-extrabold text-[10px] uppercase rounded-full tracking-wider">
                                            Técnica 3
                                        </span>
                                        <span className="text-[10px] font-bold text-amber-700 uppercase">Simulação Amostral</span>
                                    </div>
                                    <h4 className="font-bold text-gray-900 text-sm">3. Subamostragem Monte Carlo</h4>
                                    <p className="text-xs text-gray-600 mt-1.5 leading-relaxed">
                                        Sorteia repetidamente um número fixo X de trabalhos por grupo em 20 iterações (Bootstrap), obtendo o centroide amostral médio.
                                    </p>
                                </div>
                                <div className="pt-2 border-t border-amber-100 text-[11px] space-y-1">
                                    <p className="font-bold text-amber-900">Tratamento do Viés:</p>
                                    <p className="text-gray-600">Validação empírica. Testa a estabilidade estocástica contra flutuações e variações amostrais.</p>
                                </div>
                            </div>
                        </div>
                    </Card>

                    {/* Tabela de Comparação Completa da Partição Selecionada */}
                    {partitionMode !== 'multicriteria' && (
                        <Card title={
                            <div className="flex flex-wrap items-center justify-between w-full">
                                <div className="flex flex-wrap items-center gap-2">
                                    <Scale size={18} className="text-indigo-600" />
                                    <span className="font-bold text-gray-900">Deslocamento de Centralidade e Rankings — {getPartitionLabel()} ({list.length})</span>
                                    <HelpTooltip text="Compara a variação de posição no ranking de cada grupo sob as 3 técnicas de centroide para verificar se o volume documental distorce a classificação." title="Deslocamento de Centralidade e Rankings" />
                                </div>
                            </div>
                        }>
                            <div className="overflow-x-auto">
                                <table className="w-full text-left text-xs">
                                    <thead>
                                        <tr className="border-b border-gray-100 bg-gray-50/50 text-gray-400 font-bold uppercase tracking-wider">
                                            <th className="p-3">Grupo / Instituição</th>
                                            <th className="p-3 text-center">Docs</th>
                                            <th className="p-3 text-right">1. Observado</th>
                                            <th className="p-3 text-right">2. Balanceado</th>
                                            <th className="p-3 text-right">3. Amostrado</th>
                                            <th className="p-3 text-right">Deslocamento (Δ)</th>
                                            <th className="p-3 text-center">Ranks (Obs vs Bal vs Amost)</th>
                                            <th className="p-3 text-center">Variação de Ranking</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-gray-100 font-medium text-gray-700">
                                        {list.map((item, idx) => {
                                            const obsC = item.centralidade_observada ?? item.observed_centrality ?? 0;
                                            const balC = item.centralidade_balanceada ?? item.balanced_centrality ?? 0;
                                            const subC = item.centralidade_amostrada ?? item.subsampled_centrality ?? balC;
                                            const delta = item.delta_centralidade ?? (balC - obsC);
                                            const rankChange = item.rank_change ?? item.rank_shift ?? 0;
                                            const obsRank = item.observed_rank ?? (idx + 1);
                                            const balRank = item.balanced_rank ?? (idx + 1);
                                            const subRank = item.subsampled_rank ?? balRank;
                                            const totalDocs = item.total_docs ?? '-';

                                            return (
                                                <tr key={idx} className="hover:bg-indigo-50/30 transition-colors">
                                                    <td className="p-3 font-bold text-gray-900">{item.group_key}</td>
                                                    <td className="p-3 text-center text-gray-500">{totalDocs}</td>
                                                    <td className="p-3 text-right font-mono font-bold text-indigo-600">{obsC.toFixed(4)}</td>
                                                    <td className="p-3 text-right font-mono font-bold text-sky-600">{balC.toFixed(4)}</td>
                                                    <td className="p-3 text-right font-mono font-bold text-amber-600">{subC.toFixed(4)}</td>
                                                    <td className="p-3 text-right font-mono text-gray-600">{delta > 0 ? `+${delta.toFixed(4)}` : delta.toFixed(4)}</td>
                                                    <td className="p-3 text-center font-mono text-[11px]">
                                                        <span className="text-indigo-600 font-bold">#{obsRank}</span>
                                                        <span className="text-gray-300 mx-1">→</span>
                                                        <span className="text-sky-600 font-bold">#{balRank}</span>
                                                        <span className="text-gray-300 mx-1">→</span>
                                                        <span className="text-amber-600 font-bold">#{subRank}</span>
                                                    </td>
                                                    <td className="p-3 text-center">
                                                        <span className={`px-2.5 py-1 rounded-full text-[10px] font-extrabold flex items-center justify-center gap-1 w-fit mx-auto ${rankChange === 0 ? 'bg-gray-100 text-gray-600' : rankChange > 0 ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}`}>
                                                            {rankChange > 0 ? `+${rankChange} posições` : rankChange < 0 ? `${rankChange} posições` : 'Inalterado'}
                                                        </span>
                                                    </td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        </Card>
                    )}
                </>
            )}
        </div>
    );
};

export default TopologyRobustnessPanel;

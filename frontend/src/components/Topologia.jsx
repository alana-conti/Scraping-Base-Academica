import React, { useState, useEffect } from 'react';
import TopologyControls from './topology/TopologyControls';
import TopologyFieldPanel from './topology/TopologyFieldPanel';
import TopologyPPGPanel from './topology/TopologyPPGPanel';
import TopologyRegionPanel from './topology/TopologyRegionPanel';
import TopologyCapesPanel from './topology/TopologyCapesPanel';
import TopologyRobustnessPanel from './topology/TopologyRobustnessPanel';

import {
    getTopologySummary,
    getTopologyDocuments,
    getTopologyGroups,
    getTopologyRobustness,
    getTopologyRobustnessMulticriteria,
    getTopologyFull,
} from '../services/api';

import { Compass, Building2, Globe, Award, ShieldCheck, RefreshCw } from 'lucide-react';

const Topologia = ({ filters = {}, refreshKey = 0, engine = 'ai', dataset = 'completo' }) => {
    const [subTab, setSubTab] = useState('campo'); // 'campo' | 'ppg' | 'regiao' | 'capes' | 'robustez'
    const [k, setK] = useState(10);
    const [thresholdMethod, setThresholdMethod] = useState('mean'); // 'mean' | 'median'
    const [loading, setLoading] = useState(true);

    const [summary, setSummary] = useState(null);
    const [documents, setDocuments] = useState([]);
    const [groups, setGroups] = useState([]);
    const [robustness, setRobustness] = useState(null);

    // Carregar dados — 1× pipeline via GET /analytics/topology/full (dedup)
    const fetchData = async () => {
        setLoading(true);
        try {
            const uni = filters.university || null;
            const ppg = filters.ppg || null;

            // Tenta full (1 RTT, 1× pipeline); fallback para legado se full 404 em deploy antigo
            const tryFull = async (args) => {
                try {
                    return await getTopologyFull(args);
                } catch (e) {
                    if (e?.response?.status === 404) return null;
                    throw e;
                }
            };

            if (subTab === 'campo') {
                const full = await tryFull({ engine, dataset, k, university: uni, ppg, thresholdMethod, groupBy: 'ppg', includeGroups: false, includeRobustness: false, skip: 0, limit: 10000 });
                if (full) {
                    setSummary(full.summary);
                    setDocuments(full.documents?.data || []);
                } else {
                    const [sumRes, docsRes] = await Promise.all([
                        getTopologySummary(engine, dataset, k, uni, ppg, thresholdMethod),
                        getTopologyDocuments(engine, dataset, k, uni, ppg, 0, 10000, thresholdMethod),
                    ]);
                    setSummary(sumRes);
                    setDocuments(docsRes.data || []);
                }
            } else if (subTab === 'ppg' || subTab === 'regiao' || subTab === 'capes') {
                const groupBy = subTab === 'ppg' ? 'ppg' : subTab === 'regiao' ? 'regiao' : 'nota';
                const full = await tryFull({ engine, dataset, k, university: uni, ppg, thresholdMethod, groupBy, includeGroups: true, includeRobustness: false, skip: 0, limit: 10000 });
                if (full) {
                    setSummary(full.summary); // disponível em full para reuso futuro
                    setGroups(full.groups || []);
                    setDocuments(full.documents?.data || []);
                } else {
                    const [groupsRes, docsRes] = await Promise.all([
                        getTopologyGroups(groupBy, engine, dataset, k, uni, ppg, thresholdMethod),
                        getTopologyDocuments(engine, dataset, k, uni, ppg, 0, 10000, thresholdMethod),
                    ]);
                    setGroups(groupsRes || []);
                    setDocuments(docsRes.data || []);
                }
            } else if (subTab === 'robustez') {
                const full = await tryFull({ engine, dataset, k, university: uni, ppg, thresholdMethod, groupBy: 'ppg', includeGroups: false, includeRobustness: true, skip: 0, limit: 10000 });
                if (full?.robustness) {
                    setRobustness(full.robustness);
                } else {
                    const robRes = await getTopologyRobustnessMulticriteria(engine, dataset, k, uni, ppg, thresholdMethod);
                    setRobustness(robRes);
                }
            }
        } catch (err) {
            console.error('Erro ao carregar dados da Topologia:', err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, [subTab, k, thresholdMethod, filters, refreshKey, engine, dataset]);

    return (
        <div className="space-y-6 animate-in fade-in duration-500">
            {/* Header com Navegação de Sub-Abas da Topologia */}
            <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0">
                    <button
                        onClick={() => setSubTab('campo')}
                        title="Visão do Campo: Analisa a distribuição global das publicações no espaço vetorial, identificando o centroide da área e os 4 quadrantes da tipologia cognitiva (Núcleos, Especialidades e Periferias)."
                        className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-xl transition-all focus:outline-none focus:ring-0 ${subTab === 'campo'
                            ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                            : 'text-gray-600 hover:bg-gray-50'
                            }`}
                    >
                        <Compass size={16} />
                        <span>1. Visão do Campo</span>
                    </button>

                    <button
                        onClick={() => setSubTab('ppg')}
                        title="Análise por PPGs: Compara a centralidade, densidade local, integração interinstitucional e homofilia de cada Programa de Pós-Graduação."
                        className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-xl transition-all focus:outline-none focus:ring-0 ${subTab === 'ppg'
                            ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                            : 'text-gray-600 hover:bg-gray-50'
                            }`}
                    >
                        <Building2 size={16} />
                        <span>2. Análise por PPGs</span>
                    </button>

                    <button
                        onClick={() => setSubTab('regiao')}
                        title="Regiões Geográficas: Examina a coesão interna e a integração do conhecimento produzido pelas diferentes regiões do Brasil (Sul, Sudeste, Nordeste, etc.)."
                        className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-xl transition-all focus:outline-none focus:ring-0 ${subTab === 'regiao'
                            ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                            : 'text-gray-600 hover:bg-gray-50'
                            }`}
                    >
                        <Globe size={16} />
                        <span>3. Regiões Geográficas</span>
                    </button>

                    <button
                        onClick={() => setSubTab('capes')}
                        title="Nota CAPES: Avalia como a qualidade e maturidade acadêmica dos programas (notas 3 a 7) influenciam seu alinhamento ao centro da comunidade científica."
                        className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-xl transition-all focus:outline-none focus:ring-0 ${subTab === 'capes'
                            ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                            : 'text-gray-600 hover:bg-gray-50'
                            }`}
                    >
                        <Award size={16} />
                        <span>4. Nota CAPES</span>
                    </button>

                    <button
                        onClick={() => setSubTab('robustez')}
                        title="Robustez & Estabilidade: Testa a sensibilidade do espaço vetorial contra assimetrias no volume de publicações, comparando a estrutura observada com uma estrutura balanceada via coeficiente de Spearman (rs)."
                        className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-xl transition-all focus:outline-none focus:ring-0 ${subTab === 'robustez'
                            ? 'bg-indigo-600 text-white shadow-md shadow-indigo-100'
                            : 'text-gray-600 hover:bg-gray-50'
                            }`}
                    >
                        <ShieldCheck size={16} />
                        <span>5. Robustez & Estabilidade</span>
                    </button>
                </div>
            </div>

            {/* Controls Bar (k-NN selector e threshold method) */}
            <TopologyControls
                k={k}
                setK={setK}
                thresholdMethod={thresholdMethod}
                setThresholdMethod={setThresholdMethod}
                onRefresh={fetchData}
                loading={loading}
            />

            {/* Conteúdo Dinâmico conforme a Sub-Aba Ativa */}
            {loading ? (
                <div className="flex flex-col items-center justify-center p-24 bg-white rounded-2xl border border-gray-100 shadow-sm text-gray-400 gap-3">
                    <RefreshCw size={32} className="animate-spin text-indigo-600" />
                    <p className="text-xs font-bold text-gray-600">Calculando estrutura topológica do espaço vetorial...</p>
                </div>
            ) : (
                <>
                    {subTab === 'campo' && <TopologyFieldPanel summary={summary} documents={documents} />}
                    {subTab === 'ppg' && <TopologyPPGPanel groups={groups} documents={documents} thresholdMethod={thresholdMethod} />}
                    {subTab === 'regiao' && <TopologyRegionPanel groups={groups} documents={documents} thresholdMethod={thresholdMethod} />}
                    {subTab === 'capes' && <TopologyCapesPanel groups={groups} documents={documents} thresholdMethod={thresholdMethod} />}
                    {subTab === 'robustez' && <TopologyRobustnessPanel robustness={robustness} engine={engine} dataset={dataset} k={k} filters={filters} thresholdMethod={thresholdMethod} />}
                </>
            )}
        </div>
    );
};

export default Topologia;

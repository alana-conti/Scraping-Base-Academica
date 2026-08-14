import React, { useState } from 'react';
import TopologyTargetRadial3DChart from './TopologyTargetRadial3DChart';
import TopologySimilarityHistogramChart from './TopologySimilarityHistogramChart';
import HelpTooltip from './HelpTooltip';

/**
 * Container Unificado de Proximidade & Histograma de Similaridade (IPG / IPL)
 * 
 * Funciona na Visão do Campo e nos Painéis de Grupos Específicos (PPG, Região, Nota CAPES).
 * Abas:
 * 1. 🌐 Alvo 3D (Esferas Concêntricas)
 * 2. 📊 Histograma de Similaridade (2D com passo 0,02 e Linha Global Pontilhada)
 * 3. 🔲 Visão Lado a Lado (Alvo 3D + Histograma 2D)
 */
export default function TopologyProximity3DContainer({
    summary = null,
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    // 'target3d' | 'histogram2d' | 'sideBySide'
    const [viewTab, setViewTab] = useState('target3d');

    const groupTitleLabel = selectedGroupKey ? ` — ${selectedGroupKey}` : '';

    return (
        <div className="space-y-4 pt-4 border-t border-gray-200 mt-6">
            {/* Cabeçalho do Bloco */}
            <div className="flex flex-wrap items-center justify-between gap-3 bg-gray-50/80 p-3 rounded-xl border border-gray-200">
                <div className="flex items-center gap-2">
                    <span className="font-extrabold text-sm text-gray-900">
                        Análise Espacial & Frequência de Similaridade ({centroidType === 'global' ? 'IPG' : 'IPL'}{groupTitleLabel})
                    </span>
                    <HelpTooltip
                        text="Representação espacial e estatística da similaridade com o centroide. O Histograma 2D exibe a frequência por faixa de 0,02 e, nos grupos específicos, sobrepõe a Linha de Dispersão Global Pontilhada do campo nacional para comparação."
                        title="Proximidade & Histograma de Similaridade"
                    />
                </div>

                {/* Seletor de Abas */}
                <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-300 text-xs font-bold shadow-xs">
                    <button
                        onClick={() => setViewTab('target3d')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'target3d' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>🌐 Alvo 3D (Esferas Concêntricas)</span>
                    </button>

                    <button
                        onClick={() => setViewTab('histogram2d')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'histogram2d' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>📊 Histograma de Similaridade (2D)</span>
                    </button>

                    <button
                        onClick={() => setViewTab('sideBySide')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'sideBySide' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>🔲 Visão Lado a Lado</span>
                    </button>
                </div>
            </div>

            {/* Conteúdo conforme a Aba Ativa */}
            {viewTab === 'target3d' && (
                <TopologyTargetRadial3DChart
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewTab === 'histogram2d' && (
                <TopologySimilarityHistogramChart
                    summary={summary}
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewTab === 'sideBySide' && (
                <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs space-y-2">
                        <div className="flex items-center justify-between border-b pb-2 border-gray-100">
                            <span className="text-xs font-bold text-indigo-900">🌐 Alvo 3D — Esferas Concêntricas</span>
                            <span className="text-[10px] text-gray-500 font-semibold">Distância Spherical ao Centroide (0,0,0)</span>
                        </div>
                        <TopologyTargetRadial3DChart
                            documents={documents}
                            centroidType={centroidType}
                            selectedGroupKey={selectedGroupKey}
                        />
                    </div>

                    <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs space-y-2">
                        <div className="flex items-center justify-between border-b pb-2 border-gray-100">
                            <span className="text-xs font-bold text-indigo-900">📊 Histograma de Frequência de Similaridade (2D)</span>
                            <span className="text-[10px] text-gray-500 font-semibold">Frequência por Faixa de 0,02 & Referência Global</span>
                        </div>
                        <TopologySimilarityHistogramChart
                            summary={summary}
                            documents={documents}
                            centroidType={centroidType}
                            selectedGroupKey={selectedGroupKey}
                        />
                    </div>
                </div>
            )}
        </div>
    );
}

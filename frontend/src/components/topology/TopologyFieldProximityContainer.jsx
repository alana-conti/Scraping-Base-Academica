import React, { useState } from 'react';
import TopologyTargetRadial3DChart from './TopologyTargetRadial3DChart';
import TopologySimilarityHistogramChart from './TopologySimilarityHistogramChart';
import HelpTooltip from './HelpTooltip';

/**
 * Container exclusivo para a Visão do Campo
 * 
 * Permite alternar entre:
 * 1. Alvo 3D (Esferas Concêntricas de Proximidade)
 * 2. Histograma de Distribuição de Similaridade (2D)
 * 3. Visão Lado a Lado (Alvo 3D + Histograma de Similaridade 2D)
 */
export default function TopologyFieldProximityContainer({
    summary = null,
    documents = [],
}) {
    // 'target3d' | 'histogram2d' | 'sideBySide'
    const [viewTab, setViewTab] = useState('target3d');

    return (
        <div className="space-y-4 pt-4 border-t border-gray-200 mt-6">
            {/* Cabeçalho do Bloco da Visão do Campo */}
            <div className="flex flex-wrap items-center justify-between gap-3 bg-gray-50/80 p-3 rounded-xl border border-gray-200">
                <div className="flex items-center gap-2">
                    <span className="font-extrabold text-sm text-gray-900">
                        Análise Espacial & Frequência de Similaridade (IPG)
                    </span>
                    <HelpTooltip
                        text="Examina visualmente a proximidade e o alinhamento das publicações em relação ao Centroide Geral do Campo. Permite comparar o posicionamento 3D das teses com o Histograma de Frequência de Similaridade (2D) para identificar a curva empírica de distribuição."
                        title="Proximidade & Histograma de Similaridade"
                    />
                </div>

                {/* Seletor de Abas da Visão do Campo */}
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
                    centroidType="global"
                />
            )}

            {viewTab === 'histogram2d' && (
                <TopologySimilarityHistogramChart
                    summary={summary}
                    documents={documents}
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
                            centroidType="global"
                        />
                    </div>

                    <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs space-y-2">
                        <div className="flex items-center justify-between border-b pb-2 border-gray-100">
                            <span className="text-xs font-bold text-indigo-900">📊 Histograma de Frequência de Similaridade (2D)</span>
                            <span className="text-[10px] text-gray-500 font-semibold">Distribuição de Trabalhos por Faixa de IPG</span>
                        </div>
                        <TopologySimilarityHistogramChart
                            summary={summary}
                            documents={documents}
                        />
                    </div>
                </div>
            )}
        </div>
    );
}

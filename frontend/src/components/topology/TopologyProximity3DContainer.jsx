import React, { useState } from 'react';
import TopologyTargetRadial3DChart from './TopologyTargetRadial3DChart';
import TopologyDistanceDistribution3DChart from './TopologyDistanceDistribution3DChart';
import HelpTooltip from './HelpTooltip';

export default function TopologyProximity3DContainer({
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
}) {
    // 'target3d' | 'distribution3d' | 'sideBySide3d'
    const [viewTab, setViewTab] = useState('target3d');

    return (
        <div className="space-y-4 pt-4 border-t border-gray-200 mt-6">
            {/* Cabeçalho do Bloco 3D */}
            <div className="flex flex-wrap items-center justify-between gap-3 bg-gray-50/80 p-3 rounded-xl border border-gray-200">
                <div className="flex items-center gap-2">
                    <span className="font-extrabold text-sm text-gray-900">
                        Visualização Tridimensional (3D) — Posição em 3 Zonas ({centroidType === 'global' ? 'IPG' : 'IPL'})
                    </span>
                    <HelpTooltip
                        text="Representação interativa em 3 dimensões do espaço vetorial das publicações. Permite rotacionar, aproximar (zoom) e examinar o enquadramento exato dos trabalhos no Núcleo (Esfera/Plano Indigo Top 20%), Zona Intermediária (Azul 60%) e Periferia (Laranja Bottom 20%)."
                        title="Malha 3D das 3 Zonas"
                    />
                </div>

                {/* Seletor de Abas 3D */}
                <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-gray-300 text-xs font-bold shadow-xs">
                    <button
                        onClick={() => setViewTab('target3d')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'target3d' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>🌐 Alvo 3D (Esferas Concêntricas)</span>
                    </button>

                    <button
                        onClick={() => setViewTab('distribution3d')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'distribution3d' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>📊 Distribuição 3D (Planos de Corte)</span>
                    </button>

                    <button
                        onClick={() => setViewTab('sideBySide3d')}
                        className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${viewTab === 'sideBySide3d' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'}`}
                    >
                        <span>🔲 Lado a Lado 3D</span>
                    </button>
                </div>
            </div>

            {/* Conteúdo Renderizado conforme a Aba */}
            {viewTab === 'target3d' && (
                <TopologyTargetRadial3DChart
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewTab === 'distribution3d' && (
                <TopologyDistanceDistribution3DChart
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewTab === 'sideBySide3d' && (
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
                            <span className="text-xs font-bold text-indigo-900">📊 Distribuição 3D — Planos de Corte</span>
                            <span className="text-[10px] text-gray-500 font-semibold">Espaço (Similaridade X, Densidade Y, PCA 3 Z)</span>
                        </div>
                        <TopologyDistanceDistribution3DChart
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

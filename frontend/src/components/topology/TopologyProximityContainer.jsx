import React, { useState } from 'react';
import { Target, BarChart2, Columns, HelpCircle } from 'lucide-react';
import TopologyTargetRadialChart from './TopologyTargetRadialChart';
import TopologyDistanceDistributionChart from './TopologyDistanceDistributionChart';

export default function TopologyProximityContainer({
    documents = [],
    centroidType = 'global', // 'global' | 'ppg' | 'regiao' | 'capes'
    selectedGroupKey = '',
    title = 'Análise de Proximidade ao Centroide'
}) {
    // Modo de exibição: 'alt1' (Alvo Radial) | 'alt3' (Distribuição KDE) | 'both' (Lado a lado)
    const [viewMode, setViewMode] = useState('alt1');
    const [showExplanation, setShowExplanation] = useState(false);

    return (
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-xs space-y-4">
            {/* Cabeçalho do Card com Seleção de Alternativa */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-gray-100">
                <div className="flex flex-wrap items-center gap-2">
                    <Target size={18} className="text-indigo-600" />
                    <span className="font-bold text-gray-900 text-sm sm:text-base">{title}</span>
                    <button
                        onClick={() => setShowExplanation(!showExplanation)}
                        className={`p-1 rounded-lg transition-all ${showExplanation ? 'bg-indigo-100 text-indigo-700' : 'text-gray-400 hover:text-gray-600 hover:bg-gray-100'}`}
                        title="Explicação das Alternativas 1 e 3"
                    >
                        <HelpCircle size={16} />
                    </button>
                </div>

                {/* Seletor de Modo/Alternativa */}
                <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl text-xs font-bold">
                    <button
                        onClick={() => setViewMode('alt1')}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${viewMode === 'alt1' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                        <Target size={14} />
                        <span>Alt 1: Alvo Radial</span>
                    </button>
                    <button
                        onClick={() => setViewMode('alt3')}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${viewMode === 'alt3' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                        <BarChart2 size={14} />
                        <span>Alt 3: Distribuição KDE</span>
                    </button>
                    <button
                        onClick={() => setViewMode('both')}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${viewMode === 'both' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                        <Columns size={14} />
                        <span>Lado a Lado</span>
                    </button>
                </div>
            </div>

            {/* Banner de Explicação Expansível Inline */}
            {showExplanation && (
                <div className="p-4 bg-slate-900 text-slate-100 rounded-xl text-xs space-y-2 leading-relaxed">
                    <div className="flex items-center justify-between font-bold text-indigo-300">
                        <span>💡 Comparação entre as Alternativas de Proximidade</span>
                        <button onClick={() => setShowExplanation(false)} className="text-slate-400 hover:text-white">✕</button>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                        <div className="p-3 bg-slate-800/80 rounded-lg border border-slate-700">
                            <p className="font-bold text-indigo-400 mb-1">🎯 Alternativa 1: Alvo Radial Concêntrico</p>
                            <p className="text-slate-300 text-[11px]">
                                O Centroide (Geral ou do Grupo) é fixado no ponto zero (0,0). O raio representa a distância física ao centroide (1 - Similaridade). Permite visualizar intuitivamente as teses na <b>Zona Core</b>, <b>Intermediária</b> ou <b>Periferia</b>.
                            </p>
                        </div>
                        <div className="p-3 bg-slate-800/80 rounded-lg border border-slate-700">
                            <p className="font-bold text-purple-400 mb-1">📊 Alternativa 3: Distribuição de Densidade (KDE & BeeSwarm)</p>
                            <p className="text-slate-300 text-[11px]">
                                Exibe o espectro contínuo de distância com a curva probabilística de densidade (KDE). Em análises por grupo, sobrepõe a curva do grupo contra a curva média nacional para verificar se o grupo é mais denso ou mais disperso.
                            </p>
                        </div>
                    </div>
                </div>
            )}

            {/* Renderização do Conteúdo de acordo com o viewMode */}
            {viewMode === 'alt1' && (
                <TopologyTargetRadialChart
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewMode === 'alt3' && (
                <TopologyDistanceDistributionChart
                    documents={documents}
                    centroidType={centroidType}
                    selectedGroupKey={selectedGroupKey}
                />
            )}

            {viewMode === 'both' && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-1">
                    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/60">
                        <h4 className="font-bold text-xs text-indigo-900 mb-2 flex items-center gap-1.5">
                            <Target size={14} className="text-indigo-600" />
                            Alternativa 1: Alvo Radial Concêntrico
                        </h4>
                        <TopologyTargetRadialChart
                            documents={documents}
                            centroidType={centroidType}
                            selectedGroupKey={selectedGroupKey}
                        />
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/60">
                        <h4 className="font-bold text-xs text-purple-900 mb-2 flex items-center gap-1.5">
                            <BarChart2 size={14} className="text-purple-600" />
                            Alternativa 3: Distribuição KDE & BeeSwarm
                        </h4>
                        <TopologyDistanceDistributionChart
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

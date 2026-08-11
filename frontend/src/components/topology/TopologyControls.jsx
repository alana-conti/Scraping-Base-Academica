import React from 'react';
import { Sliders, Layers, RefreshCw } from 'lucide-react';

const TopologyControls = ({ k, setK, thresholdMethod, setThresholdMethod, onRefresh, loading }) => {
    return (
        <div className="bg-white p-4 rounded-2xl border border-gray-100 shadow-sm flex flex-col md:flex-row items-center justify-between gap-4 mb-6">
            <div className="flex items-center gap-3">
                <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-xl">
                    <Sliders size={18} />
                </div>
                <div>
                    <h4 className="text-xs font-bold text-gray-900 uppercase tracking-wider">Parâmetros Topológicos</h4>
                    <p className="text-[10px] text-gray-400">Ajuste os vizinhos (k-NN) e a métrica de limiar de corte dos 4 quadrantes.</p>
                </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 w-full md:w-auto">
                <div className="flex items-center gap-3 bg-gray-50 px-4 py-2 rounded-xl border border-gray-100 min-w-[220px]">
                    <Layers size={14} className="text-indigo-500" />
                    <span className="text-xs font-bold text-gray-700 whitespace-nowrap">Vizinhos (k): <span className="text-indigo-600 font-extrabold">{k}</span></span>
                    <input
                        type="range"
                        min="5"
                        max="50"
                        step="1"
                        value={k}
                        onChange={(e) => setK(parseInt(e.target.value, 10))}
                        className="w-full h-2 bg-indigo-100 rounded-lg appearance-none cursor-pointer accent-indigo-600"
                    />
                </div>

                {thresholdMethod && setThresholdMethod && (
                    <div className="flex items-center gap-1 bg-gray-50 p-1 rounded-xl border border-gray-100">
                        <button
                            onClick={() => setThresholdMethod('median')}
                            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${thresholdMethod === 'median' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                            title="Limiar por Mediana (padrão; mais robusto contra outliers)"
                        >
                            Mediana
                        </button>
                        <button
                            onClick={() => setThresholdMethod('mean')}
                            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${thresholdMethod === 'mean' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                            title="Limiar por Média (Útil para distribuições simétricas)"
                        >
                            Média
                        </button>
                    </div>
                )}

                {onRefresh && (
                    <button
                        onClick={onRefresh}
                        disabled={loading}
                        className="p-2.5 rounded-xl bg-gray-50 border border-gray-100 text-gray-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors disabled:opacity-50"
                        title="Recalcular Topologia"
                    >
                        <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
                    </button>
                )}
            </div>
        </div>
    );
};

export default TopologyControls;

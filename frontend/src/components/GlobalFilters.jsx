import React from 'react';
import { Filter, X, Search, RotateCw } from 'lucide-react';


const GlobalFilters = ({ filters, onFilterChange, universities, ppgs, onClear, onRefresh, refreshing }) => {

    return (
        <div data-testid="global-filters" className="bg-white rounded-xl shadow-sm border border-gray-100 p-4 mb-6 flex flex-col md:flex-row items-center justify-center gap-6">
            <div className="flex flex-wrap gap-6 justify-center">
                {/* Universidade Select */}
                <div className="flex flex-col min-w-[220px]">
                    <label className="text-[10px] font-bold text-gray-400 uppercase tracking-tighter mb-1 text-center">Universidade</label>
                    <select
                        data-testid="filter-university"
                        value={filters.university}
                        onChange={(e) => onFilterChange('university', e.target.value)}
                        className="bg-gray-50 border border-gray-200 text-gray-700 text-xs rounded-lg focus:ring-indigo-500 focus:border-indigo-500 block w-full p-2.5 transition-all outline-none text-center"
                    >
                        <option value="">Todas as Universidades</option>
                        {universities.map((uni) => (
                            <option key={uni.id || uni.name} value={uni.name}>
                                {uni.name}
                            </option>
                        ))}
                    </select>
                </div>

                {/* PPG Select */}
                <div className="flex flex-col min-w-[300px]">
                    <label className="text-[10px] font-bold text-gray-400 uppercase tracking-tighter mb-1 text-center">Programa (PPG)</label>
                    <select
                        data-testid="filter-ppg"
                        value={filters.ppg}
                        onChange={(e) => onFilterChange('ppg', e.target.value)}
                        className="bg-gray-50 border border-gray-200 text-gray-700 text-xs rounded-lg focus:ring-indigo-500 focus:border-indigo-500 block w-full p-2.5 transition-all outline-none text-center"
                    >
                        <option value="">Todos os Programas</option>
                        {ppgs.map((ppg) => (
                            <option key={ppg} value={ppg}>
                                {ppg}
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            {/* Refresh & Clear Buttons */}
            <div className="flex items-center gap-3 md:border-l md:pl-6 border-gray-100">
                <button
                    data-testid="filters-refresh"
                    onClick={onRefresh}
                    disabled={refreshing}
                    className={`flex items-center gap-1.5 px-4 py-2 text-xs font-bold rounded-lg transition-all uppercase border ${refreshing
                        ? 'bg-gray-50 text-gray-400 border-gray-100'
                        : 'bg-indigo-50 text-indigo-600 border-indigo-100 hover:bg-indigo-600 hover:text-white hover:shadow-md hover:shadow-indigo-100'
                        }`}
                    title="Sincronizar com o banco de dados"
                >
                    <RotateCw size={14} className={refreshing ? 'animate-spin' : ''} />
                    {refreshing ? 'Atualizando...' : 'Atualizar'}
                </button>

                {(filters.university || filters.ppg) && (
                    <button
                        data-testid="filters-clear"
                        onClick={onClear}
                        className="flex items-center gap-1.5 px-4 py-2 text-xs font-bold text-gray-400 hover:text-red-500 transition-colors uppercase border border-dashed border-gray-200 rounded-lg hover:border-red-200 hover:bg-red-50"
                    >
                        <X size={14} />
                        Limpar
                    </button>
                )}
            </div>

        </div>
    );
};


export default GlobalFilters;

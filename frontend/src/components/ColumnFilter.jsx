import React, { useState, useEffect, useRef } from 'react';
import { ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';

const ColumnFilter = ({ 
    isOpen, 
    onClose, 
    filterKey, 
    filterValue, 
    onFilterChange, 
    universities = [],
    sortConfig = null,
    onSortChange = null,
    sortKey = null
}) => {
    const [localValue, setLocalValue] = useState(filterValue || '');
    const [sortDirection, setSortDirection] = useState('asc');
    const dropdownRef = useRef(null);

    useEffect(() => {
        setLocalValue(filterValue || '');
    }, [filterValue, isOpen]);

    useEffect(() => {
        if (sortConfig && sortConfig.key === filterKey) {
            setSortDirection(sortConfig.direction);
        } else {
            setSortDirection('asc');
        }
    }, [sortConfig, filterKey]);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
                onClose();
            }
        };

        if (isOpen) {
            document.addEventListener('mousedown', handleClickOutside);
        }

        return () => {
            document.removeEventListener('mousedown', handleClickOutside);
        };
    }, [isOpen, onClose]);

    const handleApply = () => {
        onFilterChange(filterKey, localValue);
        onClose();
    };

    const handleClear = () => {
        setLocalValue('');
        onFilterChange(filterKey, '');
        onClose();
    };

    const handleSort = (direction) => {
        if (onSortChange && sortKey) {
            if (isSorted && currentSortDirection === direction) {
                onSortChange(sortKey, null);
            } else {
                onSortChange(sortKey, direction);
            }
            onClose();
        }
    };

    if (!isOpen) return null;

    const isUniversity = filterKey === 'universidade';
    const isAno = filterKey === 'ano';
    const isSorted = sortConfig && sortKey && sortConfig.key === sortKey;
    const currentSortDirection = isSorted ? sortConfig.direction : null;

    return (
        <div 
            ref={dropdownRef}
            className="absolute z-50 mt-1 bg-white rounded-lg shadow-xl border border-gray-200 p-3 min-w-[220px]"
            style={{ top: '100%', left: 0 }}
        >
            <div className="text-xs font-semibold text-gray-700 mb-2 uppercase tracking-wide">
                Filtrar por {filterKey}
            </div>
            
            {isUniversity ? (
                <select
                    value={localValue}
                    onChange={(e) => setLocalValue(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500 mb-3"
                >
                    <option value="">Todas</option>
                    {universities.map(uni => (
                        <option key={uni.id} value={uni.name}>{uni.name}</option>
                    ))}
                </select>
            ) : (
                <input
                    type="text"
                    value={localValue}
                    onChange={(e) => setLocalValue(e.target.value)}
                    onKeyDown={(e) => {
                        if (e.key === ' ') {
                            e.stopPropagation();
                        }
                        if (e.key === 'Enter') {
                            handleApply();
                        }
                    }}
                    placeholder={isAno ? 'Ex: 2023' : `Digite para filtrar...`}
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500 mb-3"
                />
            )}

            <div className="flex gap-2 mb-3">
                <button
                    onClick={handleClear}
                    className="flex-1 px-3 py-1.5 text-xs text-gray-600 hover:bg-gray-100 rounded transition-colors"
                >
                    Limpar
                </button>
                <button
                    onClick={handleApply}
                    className="flex-1 px-3 py-1.5 text-xs bg-indigo-600 text-white hover:bg-indigo-700 rounded transition-colors"
                >
                    Aplicar
                </button>
            </div>

            {onSortChange && (
                <>
                    <div className="border-t border-gray-200 pt-2 mt-2">
                        <div className="text-xs font-semibold text-gray-700 mb-2 uppercase tracking-wide flex items-center gap-1">
                            <ArrowUpDown className="h-3 w-3" />
                            Ordenar
                        </div>
                        <div className="flex gap-2">
                            <button
                                onClick={() => handleSort('asc')}
                                className={`flex-1 flex items-center justify-center gap-1 px-2 py-1.5 text-xs rounded transition-colors ${
                                    isSorted && currentSortDirection === 'asc' 
                                        ? 'bg-indigo-100 text-indigo-700 border border-indigo-300' 
                                        : 'text-gray-600 hover:bg-gray-100 border border-gray-200'
                                }`}
                            >
                                <ArrowUp className="h-3 w-3" />
                                Cresc.
                            </button>
                            <button
                                onClick={() => handleSort('desc')}
                                className={`flex-1 flex items-center justify-center gap-1 px-2 py-1.5 text-xs rounded transition-colors ${
                                    isSorted && currentSortDirection === 'desc' 
                                        ? 'bg-indigo-100 text-indigo-700 border border-indigo-300' 
                                        : 'text-gray-600 hover:bg-gray-100 border border-gray-200'
                                }`}
                            >
                                <ArrowDown className="h-3 w-3" />
                                Decresc.
                            </button>
                        </div>
                    </div>
                </>
            )}
        </div>
    );
};

export default ColumnFilter;

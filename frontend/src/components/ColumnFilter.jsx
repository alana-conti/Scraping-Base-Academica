import React, { useState, useEffect, useRef } from 'react';

const ColumnFilter = ({ 
    isOpen, 
    onClose, 
    filterKey, 
    filterValue, 
    onFilterChange, 
    universities = [] 
}) => {
    const [localValue, setLocalValue] = useState(filterValue || '');
    const dropdownRef = useRef(null);

    useEffect(() => {
        setLocalValue(filterValue || '');
    }, [filterValue, isOpen]);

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

    if (!isOpen) return null;

    const isUniversity = filterKey === 'universidade';
    const isAno = filterKey === 'ano';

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
                    type={isAno ? 'text' : 'text'}
                    value={localValue}
                    onChange={(e) => setLocalValue(e.target.value)}
                    placeholder={isAno ? 'Ex: 2023' : `Digite para filtrar...`}
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500 mb-3"
                />
            )}

            <div className="flex gap-2">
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
        </div>
    );
};

export default ColumnFilter;

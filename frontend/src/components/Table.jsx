import React, { useState } from 'react';
import { Filter } from 'lucide-react';
import ColumnFilter from './ColumnFilter';

const Table = ({ 
    data, 
    columns, 
    filters = {}, 
    onFilterChange, 
    universities = [],
    sortConfig = null,
    onSortChange = null
}) => {
    const [openFilterColumn, setOpenFilterColumn] = useState(null);

    if (!data || data.length === 0) {
        return <div className="p-4 text-center text-gray-500">No data available</div>;
    }

    const handleFilterClick = (filterKey) => {
        setOpenFilterColumn(openFilterColumn === filterKey ? null : filterKey);
    };

    const handleFilterApply = (filterKey, value) => {
        if (onFilterChange) {
            onFilterChange(filterKey, value);
        }
        setOpenFilterColumn(null);
    };

    const handleSortApply = (key, direction) => {
        if (onSortChange) {
            onSortChange(key, direction);
        }
    };

    const renderHeader = (col, idx) => {
        const hasActiveFilter = col.filterable && filters[col.filterKey];
        const isSorted = sortConfig && col.sortKey && sortConfig.key === col.sortKey;
        
        const headerContent = (
            <div className="flex items-center gap-1">
                <span>{col.header}</span>
                {col.filterable && (
                    <button
                        onClick={(e) => {
                            e.stopPropagation();
                            handleFilterClick(col.filterKey);
                        }}
                        className={`p-0.5 rounded hover:bg-gray-200 transition-colors ${hasActiveFilter || isSorted ? 'text-indigo-600' : 'text-gray-400'}`}
                        title="Filtrar e Ordenar"
                    >
                        <Filter className="h-4 w-4" />
                    </button>
                )}
            </div>
        );

        return (
            <th
                key={idx}
                scope="col"
                className={`px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider relative ${col.headerClassName || ''}`}
            >
                {headerContent}
                {col.filterable && openFilterColumn === col.filterKey && (
                    <ColumnFilter
                        isOpen={true}
                        onClose={() => setOpenFilterColumn(null)}
                        filterKey={col.filterKey}
                        filterValue={filters[col.filterKey]}
                        onFilterChange={handleFilterApply}
                        universities={universities}
                        sortConfig={sortConfig}
                        onSortChange={handleSortApply}
                        sortKey={col.sortKey}
                    />
                )}
            </th>
        );
    };

    return (
        <div className="flex flex-col">
            <div className="-my-2 overflow-x-auto sm:-mx-6 lg:-mx-8">
                <div className="py-2 align-middle inline-block min-w-full sm:px-6 lg:px-8">
                    <div className="shadow overflow-hidden border-b border-gray-200 sm:rounded-lg">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    {columns.map((col, idx) => renderHeader(col, idx))}
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {data.map((row, rowIdx) => (
                                    <tr key={row.id || rowIdx}>
                                        {columns.map((col, colIdx) => (
                                            <td key={colIdx} className={`px-6 py-4 text-sm text-gray-500 ${col.className || 'whitespace-nowrap'}`}>
                                                {col.render ? col.render(row) : row[col.accessor]}
                                            </td>
                                        ))}
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Table;

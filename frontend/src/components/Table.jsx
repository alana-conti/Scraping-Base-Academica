import React, { useState, useEffect } from 'react';
import { Filter, GripVertical, CheckSquare, Square } from 'lucide-react';
import Checkbox from './Checkbox';
import {
    DndContext,
    closestCenter,
    KeyboardSensor,
    PointerSensor,
    useSensor,
    useSensors,
} from '@dnd-kit/core';
import {
    arrayMove,
    SortableContext,
    sortableKeyboardCoordinates,
    horizontalListSortingStrategy,
    useSortable,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import ColumnFilter from './ColumnFilter';

const SortableHeader = ({ col, hasActiveFilter, isSorted, filters, openFilterColumn, onFilterClick, onFilterApply, onSortApply, sortConfig, universities }) => {
    const {
        attributes,
        listeners,
        setNodeRef,
        transform,
        transition,
        isDragging,
    } = useSortable({ id: col.accessor || col.header });

    const style = {
        transform: CSS.Transform.toString(transform),
        transition,
        zIndex: isDragging ? 10 : 'auto',
    };

    const headerContent = (
        <div className="flex items-center gap-1 select-none">
            <span
                className={`p-0.5 ${isDragging ? 'text-indigo-600' : 'text-gray-400'}`}
                title="Arraste para reordenar"
            >
                <GripVertical className="h-4 w-4" />
            </span>
            <span className="cursor-default">{col.header}</span>
            {col.filterable && (
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        onFilterClick(col.filterKey);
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
            ref={setNodeRef}
            style={style}
            scope="col"
            {...attributes}
            {...listeners}
            className={`px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider relative cursor-grab active:cursor-grabbing ${col.headerClassName || ''} ${isDragging ? 'opacity-70 bg-indigo-50 shadow-lg' : 'hover:bg-gray-100'}`}
        >
            {headerContent}
            {col.filterable && openFilterColumn === col.filterKey && (
                <ColumnFilter
                    isOpen={true}
                    onClose={() => onFilterClick(null)}
                    filterKey={col.filterKey}
                    filterValue={filters[col.filterKey]}
                    onFilterChange={onFilterApply}
                    universities={universities}
                    sortConfig={sortConfig}
                    onSortChange={onSortApply}
                    sortKey={col.sortKey}
                />
            )}
        </th>
    );
};
const Table = ({ 
    data, 
    columns: initialColumns, 
    filters = {}, 
    onFilterChange, 
    universities = [],
    sortConfig = null,
    onSortChange = null,
    onColumnsChange = null,
    selectedIds = [],
    onSelectionChange = null
}) => {
    const [columns, setColumns] = useState(initialColumns);
    const [openFilterColumn, setOpenFilterColumn] = useState(null);

    useEffect(() => {
        setColumns(initialColumns);
    }, [initialColumns]);

    const sensors = useSensors(
        useSensor(PointerSensor, {
            activationConstraint: {
                distance: 8,
            },
        }),
        useSensor(KeyboardSensor, {
            coordinateGetter: sortableKeyboardCoordinates,
        })
    );

    if (!data || data.length === 0) {
        return <div className="p-4 text-center text-gray-500">No data available</div>;
    }

    const handleDragEnd = (event) => {
        const { active, over } = event;

        if (active.id !== over.id) {
            setColumns((items) => {
                const oldIndex = items.findIndex((item) => (item.accessor || item.header) === active.id);
                const newIndex = items.findIndex((item) => (item.accessor || item.header) === over.id);
                const newColumns = arrayMove(items, oldIndex, newIndex);
                
                if (onColumnsChange) {
                    onColumnsChange(newColumns);
                }
                
                return newColumns;
            });
        }
    };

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

    const columnIds = columns.map(col => col.accessor || col.header);

    return (
        <div className="flex flex-col">
            <div className="-my-2 overflow-x-auto sm:-mx-6 lg:-mx-8">
                <div className="py-2 align-middle inline-block min-w-full sm:px-6 lg:px-8">
                    <div className="shadow overflow-hidden border-b border-gray-200 sm:rounded-lg">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    {onSelectionChange && (
                                        <th className="px-6 py-3 bg-gray-50 text-left">
                                            <Checkbox
                                                checked={data.length > 0 && selectedIds.length === data.length}
                                                onChange={(e) => {
                                                    if (e.target.checked) {
                                                        onSelectionChange(data.map(row => row.id));
                                                    } else {
                                                        onSelectionChange([]);
                                                    }
                                                }}
                                            />
                                        </th>
                                    )}
                                    <DndContext
                                        sensors={sensors}
                                        collisionDetection={closestCenter}
                                        onDragEnd={handleDragEnd}
                                    >
                                        <SortableContext
                                            items={columnIds}
                                            strategy={horizontalListSortingStrategy}
                                        >
                                            {columns.map((col, idx) => {
                                                const hasActiveFilter = col.filterable && filters[col.filterKey];
                                                const isSorted = sortConfig && col.sortKey && sortConfig.key === col.sortKey;
                                                
                                                return (
                                                    <SortableHeader
                                                        key={col.accessor || col.header}
                                                        col={col}
                                                        hasActiveFilter={hasActiveFilter}
                                                        isSorted={isSorted}
                                                        filters={filters}
                                                        openFilterColumn={openFilterColumn}
                                                        onFilterClick={handleFilterClick}
                                                        onFilterApply={handleFilterApply}
                                                        onSortApply={handleSortApply}
                                                        sortConfig={sortConfig}
                                                        universities={universities}
                                                    />
                                                );
                                            })}
                                        </SortableContext>
                                    </DndContext>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {data.map((row, rowIdx) => (
                                    <tr key={row.id || rowIdx} className={selectedIds.includes(row.id) ? 'bg-indigo-50' : ''}>
                                        {onSelectionChange && (
                                            <td className="px-6 py-4 whitespace-nowrap">
                                                <Checkbox
                                                    checked={selectedIds.includes(row.id)}
                                                    onChange={() => {
                                                        const newSelected = selectedIds.includes(row.id)
                                                            ? selectedIds.filter(id => id !== row.id)
                                                            : [...selectedIds, row.id];
                                                        onSelectionChange(newSelected);
                                                    }}
                                                />
                                            </td>
                                        )}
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

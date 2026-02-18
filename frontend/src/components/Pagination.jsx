import React from 'react';
import Button from './Button';

const Pagination = ({ currentPage, totalCount, pageSize, onPageChange }) => {
    const totalPages = Math.ceil(totalCount / pageSize);

    if (totalPages <= 1) return null;

    const handlePrevious = () => {
        if (currentPage > 1) {
            onPageChange(currentPage - 1);
        }
    };

    const handleNext = () => {
        if (currentPage < totalPages) {
            onPageChange(currentPage + 1);
        }
    };

    return (
        <div className="flex items-center justify-between border-t border-gray-200 bg-white px-4 py-3 sm:px-6 mt-4">
            <div className="hidden sm:flex sm:flex-1 sm:items-center sm:justify-between">
                <div>
                    <p className="text-sm text-gray-700">
                        Mostrando <span className="font-medium">{(currentPage - 1) * pageSize + 1}</span> até{' '}
                        <span className="font-medium">
                            {Math.min(currentPage * pageSize, totalCount)}
                        </span>{' '}
                        de <span className="font-medium">{totalCount}</span> resultados
                    </p>
                </div>
                <div>
                    <nav className="isolate inline-flex -space-x-px rounded-md shadow-sm" aria-label="Pagination">
                        <Button
                            variant="secondary"
                            onClick={handlePrevious}
                            disabled={currentPage === 1}
                            className="mr-2"
                        >
                            Anterior
                        </Button>
                        <span className="inline-flex items-center px-4 py-2 text-sm font-semibold text-gray-700 ring-1 ring-inset ring-gray-300 focus:outline-offset-0">
                            Página {currentPage} de {totalPages}
                        </span>
                        <Button
                            variant="secondary"
                            onClick={handleNext}
                            disabled={currentPage === totalPages}
                            className="ml-2"
                        >
                            Próxima
                        </Button>
                    </nav>
                </div>
            </div>
            {/* Mobile View */}
            <div className="flex flex-1 justify-between sm:hidden">
                <Button
                    variant="secondary"
                    onClick={handlePrevious}
                    disabled={currentPage === 1}
                >
                    Anterior
                </Button>
                <Button
                    variant="secondary"
                    onClick={handleNext}
                    disabled={currentPage === totalPages}
                >
                    Próxima
                </Button>
            </div>
        </div>
    );
};

export default Pagination;

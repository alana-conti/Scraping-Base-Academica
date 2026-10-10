import React from 'react';
import Button from './Button';

const Pagination = ({ currentPage, totalCount, pageSize, onPageChange }) => {
    const totalPages = Math.ceil(totalCount / pageSize);

    if (totalCount === 0) return null;

    const showNavigation = totalPages > 1;

    const handleFirst = () => {
        onPageChange(1);
    };

    const handleLast = () => {
        onPageChange(totalPages);
    };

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
        <div data-testid="pagination" className="flex items-center justify-between border-t border-gray-200 bg-white px-4 py-3 sm:px-6 mt-4">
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
                {showNavigation && (
                    <div>
                        <nav className="isolate inline-flex -space-x-px rounded-md shadow-sm" aria-label="Pagination">
                            <Button
                                variant="secondary"
                                data-testid="pagination-first"
                                onClick={handleFirst}
                                disabled={currentPage === 1}
                            >
                                &lt;&lt;
                            </Button>
                            <Button
                                variant="secondary"
                                data-testid="pagination-prev"
                                onClick={handlePrevious}
                                disabled={currentPage === 1}
                            >
                                &lt;
                            </Button>
                            <span data-testid="pagination-info" className="inline-flex items-center px-4 py-2 text-sm font-semibold text-gray-700 ring-1 ring-inset ring-gray-300 focus:outline-offset-0">
                                Página {currentPage} de {totalPages}
                            </span>
                            <Button
                                variant="secondary"
                                data-testid="pagination-next"
                                onClick={handleNext}
                                disabled={currentPage === totalPages}
                            >
                                &gt;
                            </Button>
                            <Button
                                variant="secondary"
                                data-testid="pagination-last"
                                onClick={handleLast}
                                disabled={currentPage === totalPages}
                            >
                                &gt;&gt;
                            </Button>
                        </nav>
                    </div>
                )}
            </div>
            {/* Mobile View */}
            {showNavigation && (
                <div className="flex flex-1 justify-between sm:hidden gap-2">
                    <Button
                        variant="secondary"
                        onClick={handleFirst}
                        disabled={currentPage === 1}
                    >
                        &lt;&lt;
                    </Button>
                    <Button
                        variant="secondary"
                        onClick={handlePrevious}
                        disabled={currentPage === 1}
                    >
                        &lt;
                    </Button>
                    <Button
                        variant="secondary"
                        onClick={handleNext}
                        disabled={currentPage === totalPages}
                    >
                        &gt;
                    </Button>
                    <Button
                        variant="secondary"
                        onClick={handleLast}
                        disabled={currentPage === totalPages}
                    >
                        &gt;&gt;
                    </Button>
                </div>
            )}
        </div>
    );
};

export default Pagination;

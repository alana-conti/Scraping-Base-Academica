import React, { useState, useEffect } from 'react';
import axios from 'axios';
import NavBar from '../components/NavBar';
import Card from '../components/Card';
import Button from '../components/Button';
import Table from '../components/Table';
import Spinner from '../components/Spinner';
import Tabs from '../components/Tabs';
import Pagination from '../components/Pagination';
import { getPublications, startFurbScrape, downloadCSV, downloadExcel, getStats, api } from '../services/api';

const Dashboard = () => {
    const [publications, setPublications] = useState([]);
    const [stats, setStats] = useState({ total: 0, teses: 0, dissertacoes: 0 });
    const [loading, setLoading] = useState(false);
    const [scraping, setScraping] = useState(false);
    const [activeTab, setActiveTab] = useState('all');

    // Pagination State
    const [currentPage, setCurrentPage] = useState(1);
    const [totalCount, setTotalCount] = useState(0);
    const PAGE_SIZE = 50;

    // Sorting State
    const [sortConfig, setSortConfig] = useState({ key: 'id', direction: 'asc' });

    const fetchData = async () => {
        setLoading(true);
        try {
            const skip = (currentPage - 1) * PAGE_SIZE;

            // Stats
            const statsData = await getStats();
            setStats(statsData);

            // Publications with Sorting
            // Note: api.get is used directly here to pass sort params if getPublications doesn't support them yet
            // Or we update getPublications in api.js. Let's use api.get directly for custom params to be safe.
            const response = await api.get('/publications/', {
                params: {
                    skip,
                    limit: PAGE_SIZE,
                    type: activeTab,
                    sort_by: sortConfig.key,
                    order: sortConfig.direction
                }
            });

            setPublications(response.data.data);
            setTotalCount(response.data.total);

        } catch (error) {
            console.error("Failed to fetch data", error);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, [currentPage, activeTab, sortConfig]);

    const handleTabChange = (tabId) => {
        setActiveTab(tabId);
        setCurrentPage(1);
    };

    const handleScrape = async () => {
        setScraping(true);
        try {
            await startFurbScrape();
            alert("Scraping finalizado com sucesso!");
            fetchData();
        } catch (error) {
            console.error("Failed to start scrape", error);
            alert("Erro ao realizar scraping");
        } finally {
            setScraping(false);
        }
    };

    const requestSort = (key) => {
        let direction = 'asc';
        if (sortConfig.key === key && sortConfig.direction === 'asc') {
            direction = 'desc';
        }
        setSortConfig({ key, direction });
    };

    const columns = [
        { header: 'ID', accessor: 'id' },
        { header: 'Título', accessor: 'titulo' },
        { header: 'Autor', accessor: 'autor' },
        { header: 'Tipo', accessor: 'tipo_documento' },
        {
            header: (
                <button
                    onClick={() => requestSort('ano')}
                    className="flex items-center font-bold text-gray-700 hover:text-black focus:outline-none"
                    title="Ordenar por Ano"
                >
                    Ano
                    {sortConfig.key === 'ano' && (
                        <span className="ml-1 text-xs">
                            {sortConfig.direction === 'asc' ? '▲' : '▼'}
                        </span>
                    )}
                </button>
            ),
            accessor: 'ano'
        },
        { header: 'Orientador', accessor: 'orientador' },
        { header: 'Coorientador', accessor: 'coorientador', render: (row) => row.coorientador || 'N/A' },
        { header: 'Assuntos', accessor: 'assuntos' },
        {
            header: 'Resumo IA',
            render: (row) => row.resumo_llm ? <span title={row.resumo_llm}>{row.resumo_llm.substring(0, 50)}...</span> : 'N/A'
        },
        { header: 'Universidade', render: (row) => 'FURB' },

        // New Independent Columns
        {
            header: 'Documento',
            render: (row) => row.link_pdf ? (
                <a href={row.link_pdf} target="_blank" rel="noopener noreferrer" className="text-red-600 hover:text-red-900 flex justify-center" title="Acessar Documento (PDF)">
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" viewBox="0 0 20 20" fill="currentColor">
                        <path fillRule="evenodd" d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4zm2 6a1 1 0 011-1h6a1 1 0 110 2H7a1 1 0 01-1-1zm1 3a1 1 0 100 2h6a1 1 0 100-2H7z" clipRule="evenodd" />
                    </svg>
                </a>
            ) : <span className="text-center text-gray-300 block">-</span>
        },
        {
            header: 'Repositório de Origem',
            render: (row) => (
                <a href={row.fonte_url} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:text-indigo-900 flex justify-center" title="Acessar Fonte">
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" viewBox="0 0 20 20" fill="currentColor">
                        <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
                        <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
                    </svg>
                </a>
            )
        },
        {
            header: 'Referência',
            render: (row) => row.referencia ? (
                <div className="max-w-xs truncate text-sm" title={row.referencia}>
                    {row.referencia}
                </div>
            ) : (
                <span className="text-gray-400 text-xs italic">N/A</span>
            )
        }
    ];

    const tabs = [
        { id: 'all', label: 'Todas' },
        { id: 'Tese', label: 'Teses' },
        { id: 'Dissertação', label: 'Dissertações' },
    ];

    return (
        <>
            <NavBar />
            <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
                <div className="px-4 py-6 sm:px-0">

                    <div className="grid grid-cols-1 gap-6 mb-6 lg:grid-cols-3">
                        <Card title="Controles">
                            <div className="flex flex-col space-y-4">
                                <Button onClick={handleScrape} loading={scraping}>
                                    Iniciar Scraping
                                </Button>
                                <div className="text-sm text-gray-500">
                                    Inicia a coleta de novos dados.
                                </div>
                            </div>
                        </Card>

                        <Card title="Exportar">
                            <div className="flex flex-col space-y-4">
                                <Button variant="secondary" onClick={downloadCSV}>Download CSV</Button>
                                <Button variant="secondary" onClick={downloadExcel}>Download Excel</Button>
                            </div>
                        </Card>

                        <Card title="Estatísticas">
                            <div className="flex flex-col space-y-2">
                                <div className="flex justify-between items-center">
                                    <span className="text-gray-500">Total:</span>
                                    <span className="text-2xl font-bold">{stats.total}</span>
                                </div>
                                <div className="flex justify-between items-center border-t pt-2">
                                    <span className="text-gray-500">Teses:</span>
                                    <span className="font-semibold text-green-600">{stats.teses}</span>
                                </div>
                                <div className="flex justify-between items-center">
                                    <span className="text-gray-500">Dissertações:</span>
                                    <span className="font-semibold text-blue-600">{stats.dissertacoes}</span>
                                </div>
                            </div>
                        </Card>
                    </div>

                    <Card title="Dados Coletados">
                        <div className="mb-4 flex justify-between items-center">
                            <Tabs tabs={tabs} activeTab={activeTab} onTabChange={handleTabChange} />
                            <Button variant="secondary" onClick={fetchData} className="text-sm">
                                Atualizar Lista
                            </Button>
                        </div>
                        {loading ? (
                            <Spinner className="py-10" />
                        ) : (
                            <>
                                <Table data={publications} columns={columns} />
                                <Pagination
                                    currentPage={currentPage}
                                    totalCount={totalCount}
                                    pageSize={PAGE_SIZE}
                                    onPageChange={setCurrentPage}
                                />
                            </>
                        )}
                    </Card>

                </div>
            </div>
        </>
    );
};

export default Dashboard;

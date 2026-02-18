import React, { useState, useEffect } from 'react'
import NavBar from '../components/NavBar'
import Card from '../components/Card'
import Button from '../components/Button'
import Table from '../components/Table'
import Spinner from '../components/Spinner'
import { getPublications, startFurbScrape, downloadCSV, downloadExcel } from '../services/api'

const Dashboard = () => {
    const [publications, setPublications] = useState([])
    const [loading, setLoading] = useState(false)
    const [scraping, setScraping] = useState(false)

    const fetchData = async () => {
        setLoading(true)
        try {
            const data = await getPublications()
            setPublications(data)
        } catch (error) {
            console.error("Failed to fetch data", error)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        fetchData()
    }, [])

    const handleScrape = async () => {
        setScraping(true)
        try {
            await startFurbScrape()
            alert("Scraping started in background! Refresh list in a few minutes.")
            // Ideally we poll for status, but for now just wait or manual refresh
        } catch (error) {
            console.error("Failed to start scrape", error)
            alert("Error starting scrape")
        } finally {
            setScraping(false)
        }
    }

    const columns = [
        { header: 'ID', accessor: 'id' },
        { header: 'Título', accessor: 'titulo' },
        { header: 'Autor', accessor: 'autor' },
        { header: 'Tipo', accessor: 'tipo_documento' },
        { header: 'Ano', accessor: 'ano' },
        { header: 'Orientador', accessor: 'orientador' },
        { header: 'Assuntos', accessor: 'assuntos' },
        {
            header: 'Resumo IA',
            render: (row) => row.resumo_llm ? <span title={row.resumo_llm}>{row.resumo_llm.substring(0, 50)}...</span> : 'N/A'
        },
        { header: 'Universidade', render: (row) => row.university ? row.university.name : 'N/A' },
        {
            header: 'Ações', render: (row) => (
                <div className="flex space-x-2">
                    <a href={row.fonte_url} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:text-indigo-900">
                        Fonte
                    </a>
                    {row.link_pdf && (
                        <a href={row.link_pdf} target="_blank" rel="noopener noreferrer" className="text-red-600 hover:text-red-900">
                            PDF
                        </a>
                    )}
                </div>
            )
        },
    ]

    return (
        <>
            <NavBar />
            <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
                <div className="px-4 py-6 sm:px-0">

                    <div className="grid grid-cols-1 gap-6 mb-6 lg:grid-cols-3">
                        <Card title="Controls">
                            <div className="flex flex-col space-y-4">
                                <Button onClick={handleScrape} disabled={scraping}>
                                    {scraping ? <span className="flex items-center"><Spinner size="sm" className="mr-2" /> Scraping...</span> : "Start FURB Scraper"}
                                </Button>
                                <div className="text-sm text-gray-500">
                                    Trigger the background scraper task.
                                </div>
                            </div>
                        </Card>

                        <Card title="Exports">
                            <div className="flex flex-col space-y-4">
                                <Button variant="secondary" onClick={downloadCSV}>Download CSV</Button>
                                <Button variant="secondary" onClick={downloadExcel}>Download Excel</Button>
                            </div>
                        </Card>

                        <Card title="Stats">
                            <div className="text-2xl font-bold">{publications.length}</div>
                            <div className="text-gray-500">Total Publications</div>
                        </Card>
                    </div>

                    <Card title="Collected Data">
                        <div className="mb-4 flex justify-end">
                            <Button variant="secondary" onClick={fetchData} className="text-sm">
                                Refresh List
                            </Button>
                        </div>
                        {loading ? (
                            <Spinner className="py-10" />
                        ) : (
                            <Table data={publications} columns={columns} />
                        )}
                    </Card>

                </div>
            </div>
        </>
    )
}

export default Dashboard

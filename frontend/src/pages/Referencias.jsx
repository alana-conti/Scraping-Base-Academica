import { useEffect, useState } from 'react';
import NavBar from '../components/NavBar';
import CitationsAnalysis from '../components/CitationsAnalysis';
import { BookOpen, Search, Filter, ListTree } from 'lucide-react';
import { getCitationAnalyticsSummary } from '../services/api';

const Referencias = () => {
    const [totalCitingPublications, setTotalCitingPublications] = useState(null);

    useEffect(() => {
        getCitationAnalyticsSummary()
            .then(data => setTotalCitingPublications(data.total_citing_publications ?? 0))
            .catch(error => console.error('Erro ao carregar total de trabalhos analisados:', error));
    }, []);

    return (
        <div className="min-h-screen bg-gray-50 pb-12">
            <NavBar />
            <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-8">
                <section className="mb-8 overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
                    <div className="flex flex-col gap-6 bg-gradient-to-r from-indigo-50 to-white p-6 md:flex-row md:items-center md:justify-between">
                        <div className="max-w-3xl">
                            <div className="mb-2 flex items-center gap-3">
                                <div className="rounded-lg bg-indigo-600 p-2 text-white shadow-md">
                                    <BookOpen size={24} />
                                </div>
                                <h1 className="text-2xl font-bold text-gray-900">Referências Bibliográficas</h1>
                            </div>
                            <p className="text-sm leading-relaxed text-gray-600">
                                Consulte as ocorrências de citação extraídas do acervo. Cada linha relaciona uma obra citada à tese ou dissertação que a utilizou, permitindo conferir a origem dos dados das redes e dos indicadores.
                            </p>
                        </div>
                        <div data-testid="ref-total-card" className="rounded-xl bg-indigo-700 px-6 py-4 text-center text-white shadow-lg">
                            <span className="block text-[10px] font-bold uppercase tracking-widest text-indigo-200">Trabalhos analisados</span>
                            <span data-testid="ref-total" className="mt-1 block text-3xl font-black">{totalCitingPublications ?? '...'}</span>
                            <span className="mt-2 block text-[10px] font-bold uppercase tracking-widest text-indigo-200">Consulta rastreável</span>
                            <span className="mt-1 block text-sm font-semibold">Obra citada ↔ publicação citante</span>
                        </div>
                    </div>
                    <div className="grid grid-cols-1 gap-4 border-t border-gray-100 p-6 md:grid-cols-3">
                        <div className="flex gap-3 text-sm text-gray-600">
                            <Search className="mt-0.5 shrink-0 text-indigo-600" size={18} />
                            <span><strong className="text-gray-900">Localize a obra citada.</strong> Pesquise por autor, título, tipo ou instituição.</span>
                        </div>
                        <div className="flex gap-3 text-sm text-gray-600">
                            <Filter className="mt-0.5 shrink-0 text-indigo-600" size={18} />
                            <span><strong className="text-gray-900">Restrinja pela publicação citante.</strong> Informe parte do título da tese ou dissertação para consultar somente sua bibliografia.</span>
                        </div>
                        <div className="flex gap-3 text-sm text-gray-600">
                            <ListTree className="mt-0.5 shrink-0 text-indigo-600" size={18} />
                            <span><strong className="text-gray-900">Audite a origem.</strong> A última coluna indica qual publicação do acervo realizou a citação.</span>
                        </div>
                    </div>
                </section>
                <CitationsAnalysis listOnly listPageSize={50} showHeader={false} />
            </main>
        </div>
    );
};

export default Referencias;

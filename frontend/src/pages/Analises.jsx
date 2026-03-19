import React, { useState } from 'react';
import NavBar from '../components/NavBar';
import DadosPPG from '../components/DadosPPG';
import PalavrasChave from '../components/PalavrasChave';
import Amostra from '../components/Amostra';

const Analises = () => {
    const [selectedAspect, setSelectedAspect] = useState('amostra');

    const renderContent = () => {
        switch (selectedAspect) {
            case 'amostra':
                return <Amostra onSelectAspect={setSelectedAspect} />;
            case 'dados_ppgs':
                return <DadosPPG />;
            case 'palavras_chave':
                return <PalavrasChave />;
            default:
                return (
                    <div className="p-4 text-gray-500">
                        Selecione um aspecto para visualizar a análise.
                    </div>
                );
        }
    };

    return (
        <div className="min-h-screen bg-gray-50 flex flex-col">
            <NavBar />

            <div className="flex flex-1 max-w-7xl mx-auto w-full pt-6 px-4 sm:px-6 lg:px-8">
                {/* Sidebar */}
                <aside className="w-64 flex-shrink-0 pr-6">
                    <div className="bg-white rounded-lg shadow p-4 sticky top-6">
                        <h2 className="text-lg font-medium text-gray-900 mb-4 border-b pb-2">Grupos de Análise</h2>
                        <nav className="space-y-1">
                            <button
                                onClick={() => setSelectedAspect('amostra')}
                                className={`w-full flex items-center px-3 py-2 text-sm font-medium rounded-md ${selectedAspect === 'amostra'
                                    ? 'bg-indigo-50 text-indigo-700'
                                    : 'text-gray-700 hover:bg-gray-50 hover:text-gray-900'
                                    }`}
                            >
                                Amostra
                            </button>
                            <button
                                onClick={() => setSelectedAspect('dados_ppgs')}
                                className={`w-full flex items-center px-3 py-2 text-sm font-medium rounded-md ${selectedAspect === 'dados_ppgs'
                                    ? 'bg-indigo-50 text-indigo-700'
                                    : 'text-gray-700 hover:bg-gray-50 hover:text-gray-900'
                                    }`}
                            >
                                Dados por PPG
                            </button>
                            <button
                                onClick={() => setSelectedAspect('palavras_chave')}
                                className={`w-full flex items-center px-3 py-2 text-sm font-medium rounded-md ${selectedAspect === 'palavras_chave'
                                    ? 'bg-indigo-50 text-indigo-700'
                                    : 'text-gray-700 hover:bg-gray-50 hover:text-gray-900'
                                    }`}
                            >
                                Palavras-chave
                            </button>
                            {/* Future aspects can be added here */}
                        </nav>
                    </div>
                </aside>

                {/* Main Content Area */}
                <main className="flex-1 min-w-0">
                    {renderContent()}
                </main>
            </div>
        </div>
    );
};

export default Analises;

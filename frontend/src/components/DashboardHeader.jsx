import React from 'react';
import MetricCard from './MetricCard';
import { Database, Key, FileText, Layout } from 'lucide-react';

const DashboardHeader = ({ stats, loading }) => {
    if (loading) {
        return (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
                {[1, 2, 3, 4].map((i) => (
                    <div key={i} className="h-32 bg-gray-100 animate-pulse rounded-xl border border-gray-200"></div>
                ))}
            </div>
        );
    }

    if (!stats) return null;

    // Calcular algumas porcentagens para as métricas
    const qualityPerc = stats.total_collected > 0 
        ? ((stats.keywords_analysis / stats.total_collected) * 100).toFixed(1) 
        : 0;

    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            <MetricCard 
                title="Total Coletado" 
                value={<>{stats.total_collected?.toLocaleString('pt-BR')} <span className="text-sm font-bold text-gray-400">trabalhos</span></>} 
                icon={Database} 
                color="blue"
            />
            <MetricCard 
                title="Análise de Palavras-chave" 
                value={<>{stats.keywords_analysis?.toLocaleString('pt-BR')} <span className="text-sm font-bold text-gray-400">trabalhos</span></>} 
                icon={Key} 
                color="green"
            />
            <MetricCard 
                title="Análise de Resumos" 
                value={<>{stats.abstracts_analysis?.toLocaleString('pt-BR')} <span className="text-sm font-bold text-gray-400">trabalhos</span></>} 
                icon={FileText} 
                color="purple"
            />
            <MetricCard 
                title="Análise de Citações" 
                value={<>{stats.citations_analysis?.toLocaleString('pt-BR')} <span className="text-sm font-bold text-gray-400">trabalhos</span></>} 
                icon={Layout} 
                color="orange"
            />
        </div>
    );

};

export default DashboardHeader;

import React from 'react';
import { CheckCircle2, AlertCircle } from 'lucide-react';

const CompletenessIndicator = ({ pub }) => {
    if (!pub) return null;

    const checkEmpty = (val) => {
        if (val === null || val === undefined) return true;
        if (typeof val === 'string' && (val.trim() === '' || val.trim().toLowerCase() === 'n/a')) return true;
        return false;
    };

    const requirements = [
        { key: 'titulo', label: 'Título' },
        { key: 'autor', label: 'Autor' },
        { key: 'orientador', label: 'Orientador' },
        { key: 'resumo', label: 'Resumo' },
        { key: 'palavras_chave', label: 'Palavras-chave' },
        { key: 'ano', label: 'Ano' },
        { key: 'link_pdf', label: 'PDF' }
    ];

    const missingFields = requirements
        .filter(req => checkEmpty(pub[req.key]))
        .map(req => req.label);

    const isComplete = missingFields.length === 0;

    if (isComplete) {
        return (
            <div title="Dados completos" className="flex items-center justify-center shrink-0">
                <CheckCircle2 className="text-green-500" size={16} />
            </div>
        );
    }

    return (
        <div 
            title={`Dados incompletos. Faltam: ${missingFields.join(', ')}`} 
            className="flex items-center justify-center shrink-0 cursor-help"
        >
            <AlertCircle className="text-amber-500" size={16} />
        </div>
    );
};

export default CompletenessIndicator;

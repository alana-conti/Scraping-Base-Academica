import React, { useState, useEffect, useRef } from 'react';
import { FileText, ChevronDown, Globe, HardDrive } from 'lucide-react';
import { getLocalPdfUrl } from '../services/api';

const PdfCell = ({ link_pdf, caminho_local, pub_id }) => {
    const [isOpen, setIsOpen] = useState(false);
    const containerRef = useRef(null);

    // Fechar dropdown ao clicar fora
    useEffect(() => {
        const handleClickOutside = (event) => {
            if (containerRef.current && !containerRef.current.contains(event.target)) {
                setIsOpen(false);
            }
        };
        window.addEventListener('mousedown', handleClickOutside);
        return () => window.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const hasWeb = !!link_pdf && link_pdf !== 'N/A';
    const hasLocal = !!caminho_local && caminho_local !== 'N/A';

    if (!hasWeb && !hasLocal) {
        return <span className="text-gray-300 italic text-[10px] block text-center">-</span>;
    }

    const webLinks = hasWeb ? link_pdf.split('|').map(l => l.trim()) : [];
    const localLinks = hasLocal ? caminho_local.split('|').map(l => l.trim()) : [];

    // Se houver apenas UM link total (Web ou Local), mantém botão simples
    // Mas o usuário quer os dois na tabela, então vamos sempre usar o dropdown se ambos existirem,
    // ou botão direto se apenas um tipo existir e for único.
    
    const totalItems = webLinks.length + localLinks.length;

    const renderDropdownContent = () => (
        <div className="absolute left-1/2 -translate-x-1/2 mt-2 w-56 origin-top rounded-xl bg-white shadow-2xl ring-1 ring-black ring-opacity-5 focus:outline-none z-50 overflow-hidden border border-gray-100 animate-in fade-in zoom-in duration-200">
            <div className="py-1">
                {hasWeb && (
                    <>
                        <p className="px-4 py-2 text-[10px] font-black text-indigo-400 uppercase tracking-widest bg-indigo-50/30 border-b border-indigo-50 mb-1 flex items-center gap-2">
                            <Globe size={10} /> Site Institucional
                        </p>
                        {webLinks.map((link, idx) => (
                            <a
                                key={`web-${idx}`}
                                href={link}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="group flex items-center px-4 py-2 text-xs text-gray-700 hover:bg-indigo-50 hover:text-indigo-700 transition-colors"
                                onClick={() => setIsOpen(false)}
                            >
                                <FileText size={14} className="mr-3 text-indigo-400 group-hover:text-indigo-600" />
                                <span className={webLinks.length > 1 ? "font-bold" : ""}>
                                    {webLinks.length > 1 ? `Parte ${idx + 1}` : 'Acessar Original'}
                                </span>
                            </a>
                        ))}
                    </>
                )}

                {hasLocal && (
                    <>
                        <div className={hasWeb ? "mt-2 pt-1 border-t border-gray-100" : ""}>
                            <p className="px-4 py-2 text-[10px] font-black text-red-400 uppercase tracking-widest bg-red-50/30 border-b border-red-50 mb-1 flex items-center gap-2">
                                <HardDrive size={10} /> PDF Local
                            </p>
                            {localLinks.map((_, idx) => (
                                <a
                                    key={`local-${idx}`}
                                    href={getLocalPdfUrl(pub_id, idx + 1)}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="group flex items-center px-4 py-2 text-xs text-gray-700 hover:bg-red-50 hover:text-red-700 transition-colors"
                                    onClick={() => setIsOpen(false)}
                                >
                                    <FileText size={14} className="mr-3 text-red-400 group-hover:text-red-600" />
                                    <span className={localLinks.length > 1 ? "font-bold" : ""}>
                                        {localLinks.length > 1 ? `Parte ${idx + 1}` : 'PDF'}
                                    </span>
                                </a>
                            ))}
                        </div>
                    </>
                )}
            </div>
        </div>
    );

    return (
        <div className="flex justify-center relative" ref={containerRef} onClick={(e) => e.stopPropagation()}>
            <button 
                onClick={(e) => {
                    e.stopPropagation();
                    setIsOpen(!isOpen);
                }}
                className={`p-2 rounded-lg transition-all border shadow-sm flex items-center gap-1 group ${
                    isOpen ? 'ring-2 ring-red-200 bg-red-100 border-red-200' : 'bg-white hover:bg-gray-50 border-gray-200'
                }`}
                title={hasWeb && hasLocal ? "Opções de PDF (Web e Local)" : "Abrir PDF"}
            >
                <div className="flex -space-x-1">
                     {hasWeb && <Globe size={16} className="text-indigo-500 group-hover:scale-110 transition-transform relative z-10" />}
                     {hasLocal && <HardDrive size={16} className="text-red-500 group-hover:scale-110 transition-transform" />}
                </div>
                <ChevronDown size={12} className={`text-gray-400 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`} />
            </button>
            
            {isOpen && renderDropdownContent()}
        </div>
    );
};

export default PdfCell;

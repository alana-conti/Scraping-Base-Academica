import React, { useState } from 'react';
import { Info, X } from 'lucide-react';

const HelpTooltip = ({ text, title }) => {
    const [isOpen, setIsOpen] = useState(false);

    return (
        <>
            <button
                type="button"
                onClick={(e) => {
                    e.stopPropagation();
                    setIsOpen(prev => !prev);
                }}
                className={`inline-flex items-center justify-center w-5 h-5 rounded-full text-xs font-extrabold transition-all cursor-pointer focus:outline-none ml-1.5 flex-shrink-0 ${
                    isOpen
                        ? 'bg-indigo-600 text-white shadow-sm ring-2 ring-indigo-300'
                        : 'bg-indigo-50 border border-indigo-200 text-indigo-600 hover:bg-indigo-600 hover:text-white'
                }`}
                title={isOpen ? "Ocultar explicação" : "Clique para ver a explicação metodológica"}
                aria-label="Mais informações"
            >
                ?
            </button>

            {isOpen && (
                <div className="basis-full w-full mt-3 p-4 bg-slate-900 text-slate-100 text-xs rounded-xl border border-slate-700 shadow-sm font-normal leading-relaxed animate-in fade-in duration-200">
                    <div className="flex items-center justify-between pb-2 mb-2 border-b border-slate-800">
                        <div className="flex items-center gap-2 font-bold text-indigo-300 text-[11px] uppercase tracking-wider">
                            <Info size={15} className="text-indigo-400 flex-shrink-0" />
                            <span>{title || 'Explicação Metodológica'}</span>
                        </div>
                        <button
                            type="button"
                            onClick={(e) => {
                                e.stopPropagation();
                                setIsOpen(false);
                            }}
                            className="text-slate-400 hover:text-white p-1 rounded-md hover:bg-slate-800 transition-colors cursor-pointer"
                        >
                            <X size={14} />
                        </button>
                    </div>
                    <p className="text-slate-200 font-medium leading-relaxed text-xs">
                        {text}
                    </p>
                </div>
            )}
        </>
    );
};

export default HelpTooltip;

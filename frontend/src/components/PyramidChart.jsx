import React, { useState, useEffect } from 'react';
import { getCapesPyramid, getProgramsByGrade } from '../services/api';
import { ChevronRight, ChevronLeft, Info, School, GraduationCap, X } from 'lucide-react';
import Spinner from './Spinner';

const ProgramDetailsModal = ({ isOpen, onClose, grade, period, programs }) => {
    if (!isOpen) return null;

    const periodLabel = period === "2021_2024" ? "2021–2024" : "2025–2028";

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
            <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden animate-in zoom-in-95 duration-200">
                <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-gray-50/50">
                    <div>
                        <h3 className="text-xl font-black text-gray-800">Programas com Nota {grade}</h3>
                        <p className="text-sm text-gray-500 font-medium tracking-tight">Quadriênio {periodLabel}</p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-white rounded-full transition-all text-gray-400 hover:text-gray-600 shadow-sm border border-transparent hover:border-gray-100">
                        <X size={20} />
                    </button>
                </div>
                <div className="p-6 max-h-[60vh] overflow-y-auto">
                    {programs.length === 0 ? (
                        <p className="text-center text-gray-400 py-10 italic">Nenhum programa encontrado para esta faixa.</p>
                    ) : (
                        <div className="space-y-3">
                            {programs.map((p, idx) => (
                                <div key={idx} className="flex flex-col p-4 rounded-xl border border-gray-100 hover:border-indigo-200 hover:bg-indigo-50/30 transition-all group">
                                    <div className="flex items-start gap-3">
                                        <div className="mt-1 p-2 bg-white rounded-lg border border-gray-100 group-hover:border-indigo-100 shadow-sm text-indigo-500">
                                            <School size={16} />
                                        </div>
                                        <div className="flex-1">
                                            <div className="flex justify-between items-start">
                                                <h4 className="font-black text-blue-900 text-sm leading-tight">{p.universidade}</h4>
                                                <span className="text-[10px] font-black bg-white px-2 py-0.5 rounded-full border border-gray-100 text-gray-400 uppercase tracking-widest">{p.sigla_ies}</span>
                                            </div>
                                            <div className="flex items-center gap-2 mt-1">
                                                <GraduationCap size={12} className="text-gray-300" />
                                                <p className="text-xs text-gray-600 font-bold uppercase tracking-tight">{p.programa}</p>
                                                {p.sigla_ppg && (
                                                    <span className="text-[10px] font-black text-indigo-500">[{p.sigla_ppg}]</span>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
                <div className="p-4 bg-gray-50 border-t border-gray-100 text-right">
                    <button
                        onClick={onClose}
                        className="px-6 py-2 bg-indigo-600 text-white rounded-lg font-black text-xs uppercase tracking-widest hover:bg-indigo-700 shadow-lg shadow-indigo-200 transition-all border-b-4 border-indigo-800 active:border-b-0 active:translate-y-1"
                    >
                        Fechar
                    </button>
                </div>
            </div>
        </div>
    );
};

const PyramidTier = ({ grade, count, total, onClick, colorClass, delay }) => {
    // Width logic: bottom is wider, top is narrower
    // Grades: 1 to 7. 1 is bottom, 7 is top.
    const widths = {
        "7": "w-[30%]",
        "6": "w-[45%]",
        "5": "w-[60%]",
        "4": "w-[75%]",
        "3": "w-[90%]",
        "2": "w-[95%]",
        "1": "w-[100%]"
    };

    return (
        <div
            onClick={() => onClick(grade)}
            className={`relative group flex items-center justify-center h-16 cursor-pointer transition-all duration-500 hover:scale-[1.02] active:scale-95 z-[${grade}] ${widths[grade]} mx-auto`}
            style={{ animationDelay: `${delay}ms` }}
        >
            {/* Pyramid segment shape using clip-path could work, but flexbox with centered widths is more robust for responsive */}
            <div className={`absolute inset-0 ${colorClass} shadow-xl border-x border-white/20 transition-all duration-300 group-hover:brightness-110 flex items-center justify-between px-4 overflow-hidden`}>
                <div className="flex flex-col items-center">
                    <span className="text-[9px] font-black text-white/40 uppercase tracking-tighter leading-none">Nota</span>
                    <span className="text-lg font-black text-white">{grade}</span>
                </div>

                <div className="flex flex-col items-center">
                    <span className="text-[9px] font-black text-white/40 uppercase tracking-tighter leading-none">Programas</span>
                    <span className="text-lg font-black text-white">{count}</span>
                </div>
            </div>
        </div>
    );
};

const PyramidChart = () => {
    const [period, setPeriod] = useState("2025_2028");
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [modalData, setModalData] = useState({ isOpen: false, grade: null, programs: [] });

    useEffect(() => {
        const fetchPyramidData = async () => {
            setLoading(true);
            try {
                const result = await getCapesPyramid();
                setData(result);
            } catch (error) {
                console.error("Error loading pyramid data:", error);
            } finally {
                setLoading(false);
            }
        };
        fetchPyramidData();
    }, []);

    const handleTierClick = async (grade) => {
        try {
            const programs = await getProgramsByGrade(grade, period);
            setModalData({ isOpen: true, grade, programs });
        } catch (error) {
            console.error("Error loading programs for grade:", grade);
        }
    };

    if (loading) return (
        <div className="flex flex-col items-center justify-center p-12 bg-white rounded-3xl border border-gray-100 shadow-sm">
            <Spinner />
            <p className="mt-4 text-xs font-black text-gray-400 uppercase tracking-widest">Calculando Pirâmide CAPES...</p>
        </div>
    );

    if (!data) return null;

    const currentNotes = data[period] || {};
    const totalPrograms = Object.values(currentNotes).reduce((a, b) => a + b, 0);

    const periodLabels = {
        "2021_2024": "Avaliação 2021–2024",
        "2025_2028": "Avaliação 2025–2028"
    };

    const periodDescription = {
        "2021_2024": "Notas consolidadas do quadriênio anterior.",
        "2025_2028": "Notas parciais/estimadas para o quadriênio atual."
    };

    return (
        <div className="space-y-6">
            <div className="bg-white p-8 rounded-3xl border border-gray-100 shadow-sm relative overflow-hidden group">
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6 relative z-10">
                    <div>
                        <div className="flex items-center gap-3 mb-1">
                            <div className="p-2 bg-indigo-500 text-white rounded-lg shadow-lg shadow-indigo-100">
                                <GraduationCap size={20} />
                            </div>
                            <h3 className="text-2xl font-black text-gray-800 tracking-tight">Programas por Nota da CAPES</h3>
                        </div>
                        <p className="text-sm font-medium text-gray-500">Pirâmide de excelência acadêmica dos PPGs cadastrados</p>
                    </div>

                    <div className="flex flex-col items-end gap-3">
                        <div className="flex bg-gray-100 p-1 rounded-xl border border-gray-200 shadow-inner">
                            {Object.keys(periodLabels).map(p => (
                                <button
                                    key={p}
                                    onClick={() => setPeriod(p)}
                                    className={`px-4 py-2 text-xs font-black uppercase tracking-widest rounded-lg transition-all duration-300 ${period === p
                                        ? 'bg-white text-indigo-600 shadow-md transform scale-105'
                                        : 'text-gray-400 hover:text-gray-600'
                                        }`}
                                >
                                    {p.replace('_', '–')}
                                </button>
                            ))}
                        </div>
                        <div className="flex items-center gap-2 px-3 py-1 bg-indigo-50 text-indigo-600 rounded-full border border-indigo-100">
                            <Info size={12} />
                            <span className="text-[10px] font-black uppercase tracking-wider">{periodDescription[period]}</span>
                        </div>
                    </div>
                </div>

                <div className="mt-12 flex flex-col items-center">
                    <div className="w-full max-w-2xl space-y-1">
                        {/* Legend row */}
                        <div className="flex justify-between w-full mb-4 px-10 text-[10px] font-black text-gray-400 uppercase tracking-widest border-b border-gray-50 pb-2">
                            <span>Escala de Excelência</span>
                            <span>Quantia de Programas</span>
                        </div>

                        {/* The Piramid Tiers */}
                        <PyramidTier grade="7" count={currentNotes["7"]} onClick={handleTierClick} colorClass="bg-blue-900" delay={100} />
                        <PyramidTier grade="6" count={currentNotes["6"]} onClick={handleTierClick} colorClass="bg-blue-800" delay={200} />
                        <PyramidTier grade="5" count={currentNotes["5"]} onClick={handleTierClick} colorClass="bg-blue-700" delay={300} />
                        <PyramidTier grade="4" count={currentNotes["4"]} onClick={handleTierClick} colorClass="bg-blue-600" delay={400} />
                        <PyramidTier grade="3" count={currentNotes["3"]} onClick={handleTierClick} colorClass="bg-blue-500" delay={500} />
                        {/* Grades 1 and 2 usually not used in Stricto Sensu high-tier DR searches, but can be added if needed */}
                        {(currentNotes["2"] > 0 || currentNotes["1"] > 0) && (
                            <>
                                <PyramidTier grade="2" count={currentNotes["2"]} onClick={handleTierClick} colorClass="bg-blue-400" delay={600} />
                                <PyramidTier grade="1" count={currentNotes["1"]} onClick={handleTierClick} colorClass="bg-blue-300" delay={700} />
                            </>
                        )}

                        <div className="pt-8 flex justify-center">
                            <div className="px-10 py-4 bg-indigo-900/5 backdrop-blur-sm rounded-2xl border-2 border-indigo-900/10 flex items-center gap-6">
                                <div className="text-center">
                                    <div className="text-3xl font-black text-indigo-900">{totalPrograms}</div>
                                    <div className="text-[9px] font-black text-indigo-400 uppercase tracking-[0.2em] -mt-1">PPGs Totais</div>
                                </div>
                                <div className="h-10 w-px bg-indigo-200"></div>
                                <div className="text-left">
                                    <div className="text-sm font-black text-indigo-900 leading-tight">Ano de Coleta</div>
                                    <div className="text-[10px] font-bold text-indigo-400/80 uppercase">Baseline 2025</div>
                                </div>
                            </div>
                        </div>

                        <div className="pt-6 text-center">
                            <p className="text-[10px] text-gray-300 font-bold uppercase tracking-widest flex items-center justify-center gap-2">
                                <Info size={12} />
                                Clique em uma faixa para explorar universidades correspondentes
                            </p>
                        </div>
                    </div>
                </div>
            </div>

            <ProgramDetailsModal
                isOpen={modalData.isOpen}
                onClose={() => setModalData({ ...modalData, isOpen: false })}
                grade={modalData.grade}
                period={period}
                programs={modalData.programs}
            />
        </div>
    );
};

export default PyramidChart;

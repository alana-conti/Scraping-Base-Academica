import React, { useState, useEffect, useMemo, useRef } from 'react';
import createPlotlyComponent from 'react-plotly.js/factory';
import Plotly from 'plotly.js-dist-min';
import { getMotionChartData } from '../services/api';
import Spinner from './Spinner';
import Card from './Card';
import { Play, Pause, RotateCcw, ShieldAlert, Sparkles, Star, Users, Database, Globe, HelpCircle, Layers } from 'lucide-react';

const Plot = createPlotlyComponent(Plotly);

const RoslingChart = ({ filters = {}, engine = 'ai', dataset = 'completo' }) => {
    const [loading, setLoading] = useState(true);
    const [motionData, setMotionData] = useState([]);
    const [currentYear, setCurrentYear] = useState(2000);
    const [isPlaying, setIsPlaying] = useState(false);
    const [playbackSpeed, setPlaybackSpeed] = useState(1000); // ms por ano (1000ms = 1x)
    const [selectedPPG, setSelectedPPG] = useState(null);
    const [xAxisMetric, setXAxisMetric] = useState('relevancia'); // 'relevancia' ou 'idade_media'
    const [showExplanation, setShowExplanation] = useState(false);
    const playIntervalRef = useRef(null);

    // Mapeamento de cores regionais idêntico à Tematica.jsx
    const regionColors = {
        'NORTE': '#0055d4',
        'NORDESTE': '#ff8c00',
        'CENTRO-OESTE': '#00a86b',
        'SUDESTE': '#d11141',
        'SUL': '#6a0dad',
        'N/A': '#d1d5db'
    };

    // 1. Carrega os dados de série temporal acumulados do backend
    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                const data = await getMotionChartData(engine, dataset);
                setMotionData(data);
            } catch (error) {
                console.error("Erro ao carregar dados do gráfico de Hans Rosling:", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [engine, dataset]);

    // 2. Controla o timer de reprodução automática (Play / Pause)
    useEffect(() => {
        if (isPlaying) {
            playIntervalRef.current = setInterval(() => {
                setCurrentYear(prevYear => {
                    if (prevYear >= 2026) {
                        setIsPlaying(false);
                        clearInterval(playIntervalRef.current);
                        return 2026;
                    }
                    return prevYear + 1;
                });
            }, playbackSpeed);
        } else {
            if (playIntervalRef.current) {
                clearInterval(playIntervalRef.current);
            }
        }

        return () => {
            if (playIntervalRef.current) {
                clearInterval(playIntervalRef.current);
            }
        };
    }, [isPlaying, playbackSpeed]);

    // 3. Aplica filtros globais de universidade e PPG nos dados
    const filteredMotionData = useMemo(() => {
        return motionData.filter(item => {
            const matchesUniv = !filters.university || item.universidade === filters.university;
            const matchesPpg = !filters.ppg || item.ppg_nome === filters.ppg;
            return matchesUniv && matchesPpg;
        });
    }, [motionData, filters]);

    // 4. Agrupa os dados do ano atual para exibição no gráfico
    const dataForCurrentYear = useMemo(() => {
        return filteredMotionData.filter(d => d.ano === currentYear);
    }, [filteredMotionData, currentYear]);

    // 5. Estrutura as séries do Plotly (uma por região para legendas interativas)
    const plotData = useMemo(() => {
        const ALL_REGIONS = ['NORTE', 'NORDESTE', 'CENTRO-OESTE', 'SUDESTE', 'SUL', 'N/A'];

        // Mapeia os dados do ano corrente por região
        const regionsMap = {};
        ALL_REGIONS.forEach(r => {
            regionsMap[r] = [];
        });

        dataForCurrentYear.forEach(d => {
            const reg = (d.regiao || 'N/A').toUpperCase();
            if (regionsMap[reg]) {
                regionsMap[reg].push(d);
            } else {
                regionsMap['N/A'].push(d);
            }
        });

        return ALL_REGIONS.map(region => {
            const points = regionsMap[region];
            return {
                name: region,
                x: points.map(d => xAxisMetric === 'relevancia' ? d.relevancia : d.idade_media),
                y: points.map(d => d.coesao),
                mode: 'markers+text',
                type: 'scatter',
                marker: {
                    size: points.map(d => Math.max(10, Math.sqrt(d.volume) * 4.8)), // Dimensão 3: Tamanho proporcional ao volume acumulado
                    color: regionColors[region] || '#d1d5db', // Dimensão 4: Cor por região
                    opacity: 0.75,
                    line: { width: 1.5, color: '#ffffff' }
                },
                text: points.map(d => d.ppg_sigla),
                textposition: 'middle center',
                textfont: {
                    color: '#000000',
                    size: 9,
                    font: { weight: 'bold' }
                },
                customdata: points.map(d => d.ppg_id),
                hovertemplate: points.map(d => `
                    <b>${d.ppg_sigla} - ${d.universidade}</b><br>
                    Programa: <i>${d.ppg_nome}</i><br>
                    Região: <b>${d.regiao}</b> | Nota CAPES: <b>${d.nota}</b><br>
                    Volume Acumulado: <b>${d.volume} publicações</b><br>
                    Coesão Semântica (Y): <b>${d.coesao.toFixed(4)}</b><br>
                    ${xAxisMetric === 'relevancia' ? `Relevância Média (X): <b>${d.relevancia.toFixed(4)}</b>` : `Idade do Programa (X): <b>${d.idade_media !== undefined ? d.idade_media.toFixed(1) : '0.0'} anos</b>`}<br>
                    <extra></extra>
                `)
            };
        });
    }, [dataForCurrentYear, xAxisMetric]);

    // 6. Configura o layout 2D do Plotly
    const layout = {
        autosize: true,
        height: 520,
        margin: { l: 70, r: 30, t: 40, b: 60 },
        xaxis: {
            title: xAxisMetric === 'relevancia'
                ? 'Relevância Temática Média (Alinhamento ao Centroide Global)'
                : 'Idade do Programa (Anos desde a Primeira Publicação)',
            range: xAxisMetric === 'relevancia'
                ? (engine === 'ai' ? [0, 1.1] : [0, 0.6])
                : [0, 30],
            dtick: xAxisMetric === 'relevancia'
                ? (engine === 'ai' ? undefined : 0.02)
                : 2,
            tick0: xAxisMetric === 'relevancia'
                ? (engine === 'ai' ? undefined : 0)
                : 0,
            gridcolor: '#e5e7eb',
            zeroline: false
        },
        yaxis: {
            title: 'Coesão Temática (Similaridade Intra-Cluster)',
            range: [0, 1.1],
            gridcolor: '#e5e7eb',
            zeroline: false
        },
        hovermode: 'closest',
        legend: {
            orientation: 'h',
            yanchor: 'bottom',
            y: 1.02,
            xanchor: 'right',
            x: 1,
            font: { size: 9 },
            bgcolor: 'rgba(255,255,255,0.7)',
        },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(249, 250, 251, 0.85)',
    };

    // 7. Acessa a trajetória histórica do PPG selecionado ao longo de todos os anos
    const selectedPPGHistory = useMemo(() => {
        if (!selectedPPG) return null;
        return filteredMotionData
            .filter(d => d.ppg_id === selectedPPG.ppg_id && d.ano <= currentYear)
            .sort((a, b) => a.ano - b.ano);
    }, [selectedPPG, filteredMotionData, currentYear]);

    const handlePlotClick = (event) => {
        if (event && event.points && event.points[0]) {
            const ppgId = event.points[0].customdata;
            const ppgData = dataForCurrentYear.find(d => d.ppg_id === ppgId);
            if (ppgData) {
                setSelectedPPG(ppgData);
            }
        }
    };

    if (loading) return <Spinner className="py-20" />;

    return (
        <div className="space-y-6">
            {/* Bloco do Gráfico e Controles ocupando a largura total (100%) */}
            <div className="space-y-4">
                <Card title={
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center w-full gap-4">
                        <div className="flex items-center gap-3">
                            <Sparkles size={22} className="text-amber-500 animate-pulse" />
                            <div className="flex flex-col">
                                <h3 className="font-bold text-gray-900 leading-none">Análise de Movimento Cientométrico</h3>
                                <span className="text-[10px] text-gray-400 font-medium mt-1">Evolução Cientométrica de 5 Dimensões (2000 a 2026)</span>
                            </div>
                        </div>
                        <button
                            onClick={() => setShowExplanation(!showExplanation)}
                            className="flex items-center gap-1.5 text-[10px] font-black uppercase tracking-widest text-indigo-500 hover:text-indigo-700 transition-colors w-fit border border-indigo-200/50 bg-white hover:bg-slate-50 px-3 py-1.5 rounded-lg shadow-sm shrink-0"
                        >
                            <HelpCircle size={13} />
                            <span>{showExplanation ? 'Fechar Ajuda' : 'Como Funciona?'}</span>
                        </button>
                    </div>
                }>
                    <div className="space-y-6">

                        {showExplanation && (
                            <div className="bg-indigo-50/50 p-4 rounded-xl border border-indigo-100/50 animate-in fade-in slide-in-from-top-1 duration-300 text-left text-xs">
                                <p className="text-[11px] text-indigo-700 leading-relaxed font-medium">
                                    <b className="font-black text-indigo-900 uppercase tracking-wide">💡 O que estamos visualizando?</b><br />
                                    Inspirado nos famosos gráficos de movimento de **Hans Rosling (Gapminder)**, este painel dinâmico plota a trajetória evolutiva acumulada dos PPGs sob 5 dimensões:
                                </p>
                                <ul className="list-disc list-inside text-[10.5px] text-indigo-800 space-y-1.5 mt-2 ml-1 leading-relaxed font-semibold">
                                    <li><strong className="text-indigo-900">Eixo X (Métricas)</strong>: Alterna entre a similaridade semântica média do acervo com a mainstream nacional (Relevância) e a maturidade do PPG (Idade do Programa desde a primeira publicação registrada).</li>
                                    <li><strong className="text-indigo-900">Eixo Y (Foco)</strong>: A coesão temática interna (grau de similaridade conceitual média entre as teses/dissertações do próprio PPG).</li>
                                    <li><strong className="text-indigo-900">Tamanho da Bolha</strong>: Volume acumulado de trabalhos defendidos, ilustrando a escala histórica do curso.</li>
                                    <li><strong className="text-indigo-900">Cor da Bolha</strong>: Divisão geográfica oficial do país.</li>
                                    <li><strong className="text-indigo-900">Tempo (Animação)</strong>: Reprodução de 2000 a 2026 mostrando a expansão temática e atração científica dos programas.</li>
                                </ul>
                            </div>
                        )}

                        {/* Seletor do Eixo X */}
                        <div className="flex flex-col sm:flex-row items-center justify-between bg-slate-50 border border-slate-200/60 rounded-xl p-3 gap-3">
                            <span className="text-[10px] font-black text-slate-500 uppercase tracking-widest flex items-center gap-1.5">
                                <Database size={14} className="text-indigo-500" /> Mapeamento do Eixo X (Métrica):
                            </span>
                            <div className="flex items-center gap-4">
                                <div className="flex bg-white border border-gray-200 rounded-lg p-1 shadow-sm shrink-0">
                                    <button
                                        onClick={() => setXAxisMetric('relevancia')}
                                        className={`px-3 py-1 rounded-md text-[10px] font-black uppercase tracking-wider transition-all ${xAxisMetric === 'relevancia' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-400 hover:bg-slate-50'}`}
                                    >
                                        Relevância Temática
                                    </button>
                                    <button
                                        onClick={() => setXAxisMetric('idade_media')}
                                        className={`px-3 py-1 rounded-md text-[10px] font-black uppercase tracking-wider transition-all ${xAxisMetric === 'idade_media' ? 'bg-indigo-600 text-white shadow-sm' : 'text-gray-400 hover:bg-slate-50'}`}
                                    >
                                        Idade do Programa
                                    </button>
                                </div>
                                <div className="bg-indigo-600 text-white font-mono font-black text-xs px-3 py-1.5 rounded-lg shadow-sm tracking-wider">
                                    {currentYear}
                                </div>
                            </div>
                        </div>

                        {/* O Gráfico do Plotly */}
                        <div className="relative bg-white rounded-2xl border border-gray-150 overflow-hidden shadow-inner h-[520px]">
                            {dataForCurrentYear.length > 0 ? (
                                <Plot
                                    data={plotData}
                                    layout={layout}
                                    onClick={handlePlotClick}
                                    config={{ responsive: true, displayModeBar: false }}
                                    style={{ width: '100%', height: '100%' }}
                                    useResizeHandler={true}
                                />
                            ) : (
                                <div className="h-full flex items-center justify-center text-gray-400">
                                    <Globe size={48} className="mx-auto mb-4 opacity-20" />
                                    <p>Nenhum dado registrado para o ano {currentYear}.</p>
                                </div>
                            )}

                            {/* Marca d'água do ano no fundo do gráfico - posicionada no canto inferior direito e mais visível */}
                            <div className="absolute bottom-16 right-10 pointer-events-none select-none overflow-hidden leading-none">
                                <span className="text-[140px] font-black text-slate-300/60 font-mono tracking-tighter">
                                    {currentYear}
                                </span>
                            </div>
                        </div>

                        {/* Controles de Reprodução Temporal */}
                        <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 flex flex-col md:flex-row items-center gap-6 shadow-sm">

                            {/* Botões Play, Pause, Reset */}
                            <div className="flex items-center gap-2 shrink-0">
                                {isPlaying ? (
                                    <button
                                        onClick={() => setIsPlaying(false)}
                                        className="p-3 bg-indigo-600 text-white hover:bg-indigo-700 rounded-xl transition-all shadow-md flex items-center justify-center hover:scale-105"
                                        title="Pausar Animação"
                                    >
                                        <Pause size={18} />
                                    </button>
                                ) : (
                                    <button
                                        onClick={() => {
                                            if (currentYear >= 2026) setCurrentYear(2000);
                                            setIsPlaying(true);
                                        }}
                                        className="p-3 bg-indigo-600 text-white hover:bg-indigo-700 rounded-xl transition-all shadow-md flex items-center justify-center hover:scale-105"
                                        title="Iniciar Animação"
                                    >
                                        <Play size={18} className="ml-0.5" />
                                    </button>
                                )}
                                <button
                                    onClick={() => {
                                        setIsPlaying(false);
                                        setCurrentYear(2000);
                                    }}
                                    className="p-3 bg-white border border-gray-250 text-gray-600 hover:bg-gray-100 rounded-xl transition-all shadow-sm flex items-center justify-center"
                                    title="Reiniciar em 2000"
                                >
                                    <RotateCcw size={18} />
                                </button>
                            </div>

                            {/* Slider Temporal */}
                            <div className="flex-1 w-full flex items-center gap-3">
                                <span className="text-[10px] font-black text-gray-400 font-mono">2000</span>
                                <input
                                    type="range"
                                    min="2000"
                                    max="2026"
                                    value={currentYear}
                                    onChange={(e) => {
                                        setIsPlaying(false);
                                        setCurrentYear(parseInt(e.target.value));
                                    }}
                                    className="w-full h-2.5 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-indigo-600 focus:outline-none"
                                />
                                <span className="text-[10px] font-black text-gray-400 font-mono">2026</span>
                            </div>

                            {/* Controles de Velocidade */}
                            <div className="flex items-center bg-white border border-gray-200 rounded-xl p-1 shrink-0 shadow-sm">
                                <button
                                    onClick={() => setPlaybackSpeed(1500)}
                                    className={`px-3 py-1.5 rounded-lg text-[9px] font-black tracking-wider transition-all uppercase ${playbackSpeed === 1500 ? 'bg-indigo-50 text-indigo-700 font-bold' : 'text-gray-400 hover:bg-slate-50'}`}
                                >
                                    0.5x
                                </button>
                                <button
                                    onClick={() => setPlaybackSpeed(1000)}
                                    className={`px-3 py-1.5 rounded-lg text-[9px] font-black tracking-wider transition-all uppercase ${playbackSpeed === 1000 ? 'bg-indigo-50 text-indigo-700 font-bold' : 'text-gray-400 hover:bg-slate-50'}`}
                                >
                                    1.0x
                                </button>
                                <button
                                    onClick={() => setPlaybackSpeed(400)}
                                    className={`px-3 py-1.5 rounded-lg text-[9px] font-black tracking-wider transition-all uppercase ${playbackSpeed === 400 ? 'bg-indigo-50 text-indigo-700 font-bold' : 'text-gray-400 hover:bg-slate-50'}`}
                                >
                                    2.0x
                                </button>
                            </div>
                        </div>
                    </div>
                </Card>
            </div>

            {/* Detalhes da Trajetória Histórica posicionados abaixo do gráfico */}
            <div className="w-full">
                <Card title="Trajetória Histórica">
                    <div className="p-4 space-y-4 text-xs text-left min-h-[200px] flex flex-col justify-between">
                        {selectedPPG ? (
                            <div className="space-y-4 animate-in fade-in duration-300 flex-1">
                                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
                                    <div>
                                        <div className="flex items-center gap-1.5">
                                            <span className="bg-indigo-100 text-indigo-800 text-[10px] font-black px-2 py-0.5 rounded uppercase">
                                                {selectedPPG.ppg_sigla}
                                            </span>
                                            <span className="text-[10px] text-gray-400 font-bold">{selectedPPG.universidade}</span>
                                        </div>
                                        <h4 className="font-extrabold text-gray-800 mt-1 leading-snug">{selectedPPG.ppg_nome}</h4>
                                    </div>
                                    <div className="flex items-center gap-4 bg-slate-50 border border-slate-100 rounded-xl px-4 py-2 text-[10px] shrink-0">
                                        <div>
                                            <span className="text-gray-400 block font-bold uppercase text-[9px] mb-0.5">Nota CAPES:</span>
                                            <span className="font-extrabold text-gray-800 flex items-center gap-1"><Star size={11} className="text-amber-500 fill-amber-500" /> {selectedPPG.nota}</span>
                                        </div>
                                        <div className="border-l border-gray-200 h-8"></div>
                                        <div>
                                            <span className="text-gray-400 block font-bold uppercase text-[9px] mb-0.5">Vol. Acumulado:</span>
                                            <span className="font-extrabold text-gray-800">{selectedPPG.volume} trabalhos</span>
                                        </div>
                                    </div>
                                </div>

                                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2 border-t border-gray-100">
                                    {/* Lista de Trajetória Temporal */}
                                    <div className="space-y-2">
                                        <h5 className="text-[9px] font-black text-slate-400 uppercase tracking-widest">
                                            Evolução Recente ({xAxisMetric === 'relevancia' ? 'Relevância' : 'Idade do Programa'} | Coesão)
                                        </h5>
                                        <div className="space-y-1.5 max-h-[140px] overflow-y-auto scrollbar-thin pr-1 font-mono text-[10px]">
                                            {selectedPPGHistory && selectedPPGHistory.slice(-5).map(hist => (
                                                <div key={hist.ano} className="flex justify-between items-center text-gray-600 border-l border-gray-200 pl-2">
                                                    <span className="font-bold">{hist.ano}:</span>
                                                    <span>
                                                        {xAxisMetric === 'relevancia'
                                                            ? `Relevância Média: ${hist.relevancia.toFixed(3)}`
                                                            : `Idade do Programa: ${hist.idade_media !== undefined ? hist.idade_media.toFixed(1) : '0.0'}a`
                                                        } | Coesão Temática: {hist.coesao.toFixed(3)}
                                                    </span>
                                                </div>
                                            ))}
                                        </div>
                                    </div>

                                    {/* Palavras-chave Fortes */}
                                    <div className="space-y-2">
                                        <h5 className="text-[9px] font-black text-slate-400 uppercase tracking-widest flex items-center gap-1">
                                            <Layers size={11} className="text-indigo-500" /> Temas Predominantes do Programa
                                        </h5>
                                        <div className="flex flex-wrap gap-1.5 mt-1">
                                            {selectedPPG.top_words && selectedPPG.top_words.length > 0 ? (
                                                selectedPPG.top_words.map(w => (
                                                    <span key={w} className="bg-slate-100 text-slate-700 px-2 py-1 rounded text-[10px] font-semibold border border-slate-200 shadow-sm">
                                                        {w}
                                                    </span>
                                                ))
                                            ) : (
                                                <span className="text-[10px] text-gray-400 italic">Sem palavras catalogadas.</span>
                                            )}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        ) : (
                            <div className="text-center text-gray-400 flex-1 flex flex-col justify-center items-center py-8">
                                <Users size={32} className="opacity-20 mb-2" />
                                <p className="font-semibold text-xs leading-normal">Nenhum programa selecionado</p>
                                <p className="text-[10px] text-gray-400 mt-1 leading-normal max-w-[200px]">Clique em qualquer bolha de PPG no gráfico acima para visualizar sua trajetória histórica completa e temas fortes.</p>
                            </div>
                        )}
                    </div>
                </Card>
            </div>
        </div>
    );
};

export default RoslingChart;

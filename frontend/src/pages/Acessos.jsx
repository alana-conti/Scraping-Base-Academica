import React, { useState, useEffect, useContext, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { AuthContext } from '../contexts/AuthContext';
import NavBar from '../components/NavBar';
import Card from '../components/Card';
import Button from '../components/Button';
import Spinner from '../components/Spinner';
import { api, updateUser, getPopularSearches, getPopularPublications, getUsageTimeseries, getZeroResultSearches, getEngagement, getSearchInsights, getCollectionInterest } from '../services/api';
import { Trash2, Edit2, X, Users, UserCheck, Activity, Shield, Search, Star, ExternalLink, BookmarkCheck, TrendingUp, SearchX, MousePointerClick, Building2, ArrowUp, ArrowDown } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip as RechartsTooltip, Legend, BarChart, Bar, XAxis, YAxis, CartesianGrid, LabelList, LineChart, Line } from 'recharts';

const USAGE_SERIES = [
    { key: 'sessoes', label: 'Sessões', color: '#0ea5e9' },
    { key: 'buscas', label: 'Buscas', color: '#4f46e5' },
    { key: 'visualizacoes', label: 'PDFs abertos', color: '#10b981' },
    { key: 'analises', label: 'Publicações analisadas', color: '#f59e0b' },
    { key: 'logins', label: 'Logins', color: '#8b5cf6' },
];
const USAGE_PERIODS = [7, 30, 90];

const ASPECT_LABELS = {
    amostra: 'Amostra',
    dados_ppgs: 'Dados por PPG',
    palavras_chave: 'Palavras-chave',
    tematica: 'Temática',
    topologia: 'Topologia',
    referencias: 'Referências',
    topico_especifico: 'Tópico Específico',
};
const MODE_LABELS = { keyword: 'Simples', semantic: 'Semântica (IA)', desconhecido: 'Sem registro' };

const pct = (part, total) => (total ? Math.round((part / total) * 100) : 0);

// Lista ranqueada simples: rótulo à esquerda, valor/selos à direita.
const RankList = ({ items, testId, empty, render }) => (
    items.length === 0 ? (
        <p className="text-sm text-gray-400 italic py-3">{empty}</p>
    ) : (
        <ul className="divide-y divide-gray-100">
            {items.map((item, idx) => (
                <li key={idx} data-testid={testId} className="flex items-center justify-between gap-3 py-2 text-sm">
                    {render(item)}
                </li>
            ))}
        </ul>
    )
);

const InterestBadges = ({ item }) => (
    <span className="shrink-0 flex items-center gap-1 text-[10px] font-bold">
        <span className="text-green-600 bg-green-50 px-1.5 py-0.5 rounded" title="PDFs abertos">{item.views}</span>
        <span className="text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded" title="Salvamentos">{item.saves}</span>
        <span className="text-orange-600 bg-orange-50 px-1.5 py-0.5 rounded" title="Publicações analisadas">{item.analyses}</span>
    </span>
);

const formatDay = (iso) => {
    const [, m, d] = iso.split('-');
    return `${d}/${m}`;
};

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4'];

const EditUserModal = ({ isOpen, onClose, userToEdit, onSave }) => {
    const [formData, setFormData] = useState({
        username: '',
        email: '',
        role: '',
        faixa_etaria: '',
        ocupacao: '',
        nivel_escolaridade: '',
        universidade: '',
        programa_pos_graduacao: ''
    });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    useEffect(() => {
        if (userToEdit) {
            setFormData({
                username: userToEdit.username || '',
                email: userToEdit.email || '',
                role: userToEdit.role || 'leitor',
                faixa_etaria: userToEdit.faixa_etaria || '',
                ocupacao: userToEdit.ocupacao || '',
                nivel_escolaridade: userToEdit.nivel_escolaridade || '',
                universidade: userToEdit.universidade || '',
                programa_pos_graduacao: userToEdit.programa_pos_graduacao || ''
            });
        }
    }, [userToEdit]);

    if (!isOpen) return null;

    const handleChange = (e) => {
        setFormData({ ...formData, [e.target.name]: e.target.value });
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError('');
        setLoading(true);
        try {
            await updateUser(userToEdit.id, formData);
            onSave();
            onClose();
        } catch (err) {
            setError(err.response?.data?.detail || 'Erro ao atualizar usuário.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div data-testid="edit-user-modal" className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md overflow-hidden animate-in fade-in zoom-in duration-200">
                <div className="flex justify-between items-center p-6 border-b border-gray-100">
                    <h2 className="text-xl font-semibold text-gray-800">Editar Usuário</h2>
                    <button onClick={onClose} className="text-gray-400 hover:text-gray-600 transition-colors">
                        <X size={20} />
                    </button>
                </div>
                
                <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[70vh] overflow-y-auto">
                    {error && (
                        <div className="p-3 text-sm text-red-600 bg-red-50 rounded-lg">
                            {error}
                        </div>
                    )}

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Nome de Usuário *</label>
                        <input type="text" name="username" required value={formData.username} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none" />
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">E-mail *</label>
                        <input type="email" name="email" required value={formData.email} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none" />
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Perfil *</label>
                        <select data-testid="edit-user-role" name="role" required value={formData.role} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none bg-white">
                            <option value="leitor">Leitor</option>
                            <option value="admin">Administrador</option>
                        </select>
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Ocupação *</label>
                        <select name="ocupacao" required value={formData.ocupacao} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none bg-white">
                            <option value="" disabled>Selecione...</option>
                            <option value="Estudante">Estudante</option>
                            <option value="Pesquisador">Pesquisador</option>
                            <option value="Bolsista">Bolsista</option>
                            <option value="Professor">Professor</option>
                            <option value="Profissional do Mercado">Profissional do Mercado</option>
                            <option value="Outros">Outros</option>
                        </select>
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Nível de Escolaridade *</label>
                        <select name="nivel_escolaridade" required value={formData.nivel_escolaridade} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none bg-white">
                            <option value="" disabled>Selecione...</option>
                            <option value="Ensino Fundamental">Ensino Fundamental</option>
                            <option value="Ensino Médio">Ensino Médio</option>
                            <option value="Graduação">Graduação</option>
                            <option value="Especialização">Especialização</option>
                            <option value="Mestrado">Mestrado</option>
                            <option value="Doutorado">Doutorado</option>
                            <option value="Pós-Doutorado">Pós-Doutorado</option>
                        </select>
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Universidade (Opcional)</label>
                        <input type="text" name="universidade" value={formData.universidade} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none" />
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Programa de Pós-Graduação (Opcional)</label>
                        <input type="text" name="programa_pos_graduacao" value={formData.programa_pos_graduacao} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none" />
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Faixa Etária (Opcional)</label>
                        <select name="faixa_etaria" value={formData.faixa_etaria} onChange={handleChange} className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none bg-white">
                            <option value="">Prefiro não informar</option>
                            <option value="18-24">18 a 24 anos</option>
                            <option value="25-34">25 a 34 anos</option>
                            <option value="35-44">35 a 44 anos</option>
                            <option value="45-54">45 a 54 anos</option>
                            <option value="55+">55 anos ou mais</option>
                        </select>
                    </div>

                    <div className="pt-4">
                        <Button type="submit" className="w-full justify-center" loading={loading}>
                            Salvar Alterações
                        </Button>
                    </div>
                </form>
            </div>
        </div>
    );
};

const StatCard = ({ title, value, icon: Icon, colorClass }) => (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 flex items-center justify-between">
        <div>
            <p className="text-sm font-medium text-gray-500 mb-1">{title}</p>
            <p className="text-2xl font-bold text-gray-900">{value}</p>
        </div>
        <div className={`p-3 rounded-lg ${colorClass}`}>
            <Icon size={24} />
        </div>
    </div>
);

const Acessos = () => {
    const { user, loading: authLoading } = useContext(AuthContext);
    const navigate = useNavigate();
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);
    
    const [isEditModalOpen, setIsEditModalOpen] = useState(false);
    const [userToEdit, setUserToEdit] = useState(null);
    
    const [popularSearches, setPopularSearches] = useState([]);
    const [popularPublications, setPopularPublications] = useState([]);
    const [loadingAnalytics, setLoadingAnalytics] = useState(false);
    const [analyticsError, setAnalyticsError] = useState(null);

    const [usageDays, setUsageDays] = useState(30);
    const [usageSeries, setUsageSeries] = useState([]);
    const [loadingUsage, setLoadingUsage] = useState(false);
    const [zeroResultSearches, setZeroResultSearches] = useState([]);
    const [engagement, setEngagement] = useState(null);
    const [searchInsights, setSearchInsights] = useState(null);
    const [collectionInterest, setCollectionInterest] = useState(null);

    const fetchUsers = async () => {
        try {
            const response = await api.get('/users');
            setUsers(response.data);
        } catch (error) {
            console.error('Failed to fetch users', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchAnalytics = async () => {
        setLoadingAnalytics(true);
        setAnalyticsError(null);
        try {
            const [searches, pubs] = await Promise.all([
                getPopularSearches(),
                getPopularPublications()
            ]);
            setPopularSearches(Array.isArray(searches) ? searches : []);
            setPopularPublications(Array.isArray(pubs) ? pubs : []);
        } catch (error) {
            console.error('Failed to fetch analytics', error);
            setAnalyticsError('Erro ao carregar dados de acessos populares.');
        } finally {
            setLoadingAnalytics(false);
        }
    };

    useEffect(() => {
        if (user && user.role === 'admin') {
            fetchUsers();
            fetchAnalytics();
            getZeroResultSearches()
                .then(data => setZeroResultSearches(Array.isArray(data) ? data : []))
                .catch(error => console.error('Failed to fetch zero-result searches', error));
        }
    }, [user]);

    useEffect(() => {
        if (!user || user.role !== 'admin') return;
        let cancelled = false;
        setLoadingUsage(true);
        getUsageTimeseries(usageDays)
            .then(data => { if (!cancelled) setUsageSeries(Array.isArray(data) ? data : []); })
            .catch(error => console.error('Failed to fetch usage timeseries', error))
            .finally(() => { if (!cancelled) setLoadingUsage(false); });
        // Os demais painéis seguem o mesmo período do "Uso Diário"
        [[getEngagement, setEngagement], [getSearchInsights, setSearchInsights], [getCollectionInterest, setCollectionInterest]]
            .forEach(([fetcher, setter]) => {
                fetcher(usageDays)
                    .then(data => { if (!cancelled) setter(data); })
                    .catch(error => console.error('Failed to fetch usage panel', error));
            });
        return () => { cancelled = true; };
    }, [user, usageDays]);

    const usageTotals = useMemo(() => (
        USAGE_SERIES.reduce((acc, s) => {
            acc[s.key] = usageSeries.reduce((sum, d) => sum + (d[s.key] || 0), 0);
            return acc;
        }, {})
    ), [usageSeries]);

    const handleDelete = async (id) => {
        if (!window.confirm("Tem certeza que deseja excluir este usuário?")) return;
        
        try {
            await api.delete(`/users/${id}`);
            alert("Usuário excluído com sucesso.");
            fetchUsers();
        } catch (error) {
            console.error('Failed to delete user', error);
            alert(error.response?.data?.detail || "Erro ao excluir usuário.");
        }
    };

    const handleEdit = (u) => {
        setUserToEdit(u);
        setIsEditModalOpen(true);
    };

    const stats = useMemo(() => {
        if (!users.length) return null;

        const totalUsers = users.length;
        const admins = users.filter(u => u.role === 'admin').length;
        const leitores = users.filter(u => u.role === 'leitor').length;
        
        const sevenDaysAgo = new Date();
        sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
        const recentLogins = users.filter(u => u.last_login && new Date(u.last_login) > sevenDaysAgo).length;

        const ocupacaoCount = users.reduce((acc, u) => {
            const o = u.ocupacao || 'Não informado';
            acc[o] = (acc[o] || 0) + 1;
            return acc;
        }, {});
        const ocupacaoData = Object.entries(ocupacaoCount).map(([name, value]) => ({ name, value }));

        const escolaridadeCount = users.reduce((acc, u) => {
            const e = u.nivel_escolaridade || 'Não informado';
            acc[e] = (acc[e] || 0) + 1;
            return acc;
        }, {});
        const escolaridadeData = Object.entries(escolaridadeCount).map(([name, value]) => ({ name, value }));

        return { 
            total: totalUsers, 
            admins, 
            leitores, 
            recentLogins, 
            ocupacaoData: ocupacaoData.sort((a,b) => b.value - a.value), 
            escolaridadeData: escolaridadeData.sort((a,b) => b.value - a.value) 
        };
    }, [users]);

    if (authLoading) {
        return (
            <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <Spinner className="py-10" />
            </div>
        );
    }

    if (!user || user.role !== 'admin') {
        return (
            <div data-testid="access-denied" className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
                <h1 className="text-2xl font-bold text-gray-800 mb-2">Acesso Negado</h1>
                <p className="text-gray-600">Você não tem permissão para visualizar esta página.</p>
                <button
                    onClick={() => navigate('/')}
                    className="mt-6 px-6 py-2.5 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors text-sm font-medium"
                >
                    Voltar ao início
                </button>
            </div>
        );
    }

    return (
        <div data-testid="acessos-page" className="min-h-screen bg-gray-50 flex flex-col">
            <NavBar />
            <div className="flex-1 w-full max-w-7xl mx-auto py-8 sm:px-6 lg:px-8 space-y-6">
                
                <div className="flex justify-between items-center px-4 sm:px-0">
                    <h1 className="text-2xl font-bold text-gray-900">Visão Geral de Acessos</h1>
                </div>

                {loading ? (
                    <Spinner className="py-10" />
                ) : (
                    <>
                        {stats && (
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 px-4 sm:px-0">
                                <StatCard title="Total de Cadastros" value={stats.total} icon={Users} colorClass="bg-blue-50 text-blue-600" />
                                <StatCard title="Acessos Recentes (7d)" value={stats.recentLogins} icon={Activity} colorClass="bg-green-50 text-green-600" />
                                <StatCard title="Administradores" value={stats.admins} icon={Shield} colorClass="bg-purple-50 text-purple-600" />
                                <StatCard title="Leitores Comuns" value={stats.leitores} icon={UserCheck} colorClass="bg-orange-50 text-orange-600" />
                            </div>
                        )}


                        <div className="px-4 sm:px-0">
                            <Card title={
                                <div className="flex items-center gap-2">
                                    <TrendingUp size={18} className="text-indigo-600" />
                                    <span>Uso Diário</span>
                                </div>
                            } headerExtra={
                                    <div className="flex gap-1" role="group" aria-label="Período">
                                        {USAGE_PERIODS.map(d => (
                                            <button
                                                key={d}
                                                type="button"
                                                data-testid={`usage-period-${d}`}
                                                onClick={() => setUsageDays(d)}
                                                className={`text-xs px-2.5 py-1 rounded-md font-medium transition-colors ${usageDays === d ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                                            >
                                                {d}d
                                            </button>
                                        ))}
                                    </div>
                            }>
                                <div data-testid="usage-timeseries">
                                    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-4">
                                        {USAGE_SERIES.map(s => (
                                            <div key={s.key} className="rounded-lg bg-gray-50 px-3 py-2">
                                                <p className="text-[11px] text-gray-500 flex items-center gap-1.5">
                                                    <span className="inline-block w-2 h-2 rounded-full" style={{ backgroundColor: s.color }} />
                                                    {s.label}
                                                </p>
                                                <p data-testid={`usage-total-${s.key}`} className="text-lg font-bold text-gray-900">{usageTotals[s.key] ?? 0}</p>
                                            </div>
                                        ))}
                                    </div>
                                    {loadingUsage ? (
                                        <div className="h-64 flex items-center justify-center">
                                            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600"></div>
                                        </div>
                                    ) : (
                                        <div className="h-64">
                                            <ResponsiveContainer width="100%" height="100%">
                                                <LineChart data={usageSeries} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
                                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                                                    <XAxis dataKey="date" tickFormatter={formatDay} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} minTickGap={16} />
                                                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} width={36} />
                                                    <RechartsTooltip
                                                        labelFormatter={formatDay}
                                                        contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                                                    />
                                                    {USAGE_SERIES.map(s => (
                                                        <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2} dot={false} />
                                                    ))}
                                                </LineChart>
                                            </ResponsiveContainer>
                                        </div>
                                    )}
                                    <p className="text-[11px] text-gray-400 mt-2">
                                        Sessão = uma aba aberta no sistema, com ou sem login (sem cookie). Visitantes únicos, origem e dispositivos ficam no Umami.
                                    </p>
                                </div>
                            </Card>
                        </div>


                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 px-4 sm:px-0">
                            <Card title={
                                <div className="flex items-center gap-2">
                                    <MousePointerClick size={18} className="text-sky-600" />
                                    <span>Sessões e Análises ({usageDays}d)</span>
                                </div>
                            }>
                                <div data-testid="engagement-summary">
                                    {!engagement ? (
                                        <Spinner className="py-6" />
                                    ) : (
                                        <>
                                            <div className="grid grid-cols-3 gap-3 mb-4">
                                                <div className="rounded-lg bg-gray-50 px-3 py-2">
                                                    <p className="text-[11px] text-gray-500">Sessões</p>
                                                    <p data-testid="engagement-sessions" className="text-lg font-bold text-gray-900">{engagement.sessions}</p>
                                                </div>
                                                <div className="rounded-lg bg-gray-50 px-3 py-2">
                                                    <p className="text-[11px] text-gray-500">Sem login</p>
                                                    <p data-testid="engagement-anonymous" className="text-lg font-bold text-gray-900">
                                                        {pct(engagement.anonymous_sessions, engagement.sessions)}%
                                                    </p>
                                                </div>
                                                <div className="rounded-lg bg-gray-50 px-3 py-2" title="Sessões com busca em que um PDF foi aberto depois da busca">
                                                    <p className="text-[11px] text-gray-500">Busca → PDF aberto</p>
                                                    <p data-testid="engagement-conversion" className="text-lg font-bold text-gray-900">
                                                        {pct(engagement.search_to_pdf_sessions, engagement.search_sessions)}%
                                                    </p>
                                                    <p className="text-[10px] text-gray-400">{engagement.search_to_pdf_sessions} de {engagement.search_sessions} sessões</p>
                                                </div>
                                            </div>
                                            <p className="text-xs font-semibold text-gray-600 mb-1">Grupos de análise abertos</p>
                                            <RankList
                                                items={engagement.analyses}
                                                testId="engagement-aspect-row"
                                                empty="Nenhuma análise aberta no período."
                                                render={(a) => (
                                                    <>
                                                        <span className="text-gray-800">{ASPECT_LABELS[a.aspecto] || a.aspecto}</span>
                                                        <span className="shrink-0 text-xs font-bold text-sky-700 bg-sky-50 px-2 py-0.5 rounded">{a.count}</span>
                                                    </>
                                                )}
                                            />
                                            {(engagement.engines.length > 0 || engagement.datasets.length > 0) && (
                                                <p className="text-[11px] text-gray-500 mt-3">
                                                    Trocas de configuração —{' '}
                                                    {[...engagement.engines.map(e => `motor ${e.motor === 'ai' ? 'IA' : e.motor.toUpperCase()}: ${e.count}`),
                                                      ...engagement.datasets.map(d => `base ${d.dataset}: ${d.count}`)].join(' · ')}
                                                </p>
                                            )}
                                        </>
                                    )}
                                </div>
                            </Card>

                            <Card title={
                                <div className="flex items-center gap-2">
                                    <Building2 size={18} className="text-emerald-600" />
                                    <span>Interesse no Acervo ({usageDays}d)</span>
                                </div>
                            }>
                                <div data-testid="collection-interest">
                                    {!collectionInterest ? (
                                        <Spinner className="py-6" />
                                    ) : (
                                        <>
                                            <p className="text-[11px] text-gray-500 mb-2">
                                                PDFs abertos · salvamentos · publicações analisadas
                                            </p>
                                            <p className="text-xs font-semibold text-gray-600 mb-1">Universidades</p>
                                            <RankList
                                                items={collectionInterest.universities.slice(0, 5)}
                                                testId="interest-university-row"
                                                empty="Sem interações no período."
                                                render={(u) => (
                                                    <>
                                                        <span className="text-gray-800 truncate" title={u.universidade}>{u.universidade}</span>
                                                        <InterestBadges item={u} />
                                                    </>
                                                )}
                                            />
                                            <p className="text-xs font-semibold text-gray-600 mt-4 mb-1">Programas (PPGs)</p>
                                            <RankList
                                                items={collectionInterest.ppgs}
                                                testId="interest-ppg-row"
                                                empty="Sem interações no período."
                                                render={(p) => (
                                                    <>
                                                        <span className="text-gray-800 truncate" title={`${p.ppg} — ${p.universidade}`}>
                                                            {p.ppg.replace(/^Programa de P[óo]s-?gradua[çc][ãa]o (em |de )?/i, '')} <span className="text-gray-400 text-xs">· {p.universidade}</span>
                                                        </span>
                                                        <InterestBadges item={p} />
                                                    </>
                                                )}
                                            />
                                        </>
                                    )}
                                </div>
                            </Card>
                        </div>

                        <div className="px-4 sm:px-0">
                            <Card title={
                                <div className="flex items-center gap-2">
                                    <Search size={18} className="text-indigo-600" />
                                    <span>Qualidade da Busca ({usageDays}d)</span>
                                </div>
                            }>
                                <div data-testid="search-insights">
                                    {!searchInsights ? (
                                        <Spinner className="py-6" />
                                    ) : (
                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                            <div>
                                                <p className="text-xs font-semibold text-gray-600 mb-1">Modo de busca</p>
                                                <RankList
                                                    items={searchInsights.modes}
                                                    testId="search-mode-row"
                                                    empty="Nenhuma busca no período."
                                                    render={(m) => (
                                                        <>
                                                            <span className="text-gray-800">{MODE_LABELS[m.mode] || m.mode}</span>
                                                            <span className="shrink-0 text-xs text-gray-500">
                                                                <strong className="text-gray-900">{m.count}</strong> buscas ·{' '}
                                                                <span className={m.zero ? 'text-red-600 font-semibold' : ''}>{pct(m.zero, m.count)}% sem resultado</span>
                                                            </span>
                                                        </>
                                                    )}
                                                />
                                                <p className="text-xs font-semibold text-gray-600 mt-4 mb-1">Termos em alta (vs. período anterior)</p>
                                                <RankList
                                                    items={searchInsights.trending}
                                                    testId="trending-term-row"
                                                    empty="Nenhuma busca no período."
                                                    render={(t) => {
                                                        const delta = t.count - t.previous;
                                                        return (
                                                            <>
                                                                <span className="text-gray-800 truncate" title={t.term}>{t.term}</span>
                                                                <span className="shrink-0 flex items-center gap-1 text-xs">
                                                                    <strong className="text-gray-900">{t.count}</strong>
                                                                    {delta !== 0 && (
                                                                        <span className={`flex items-center ${delta > 0 ? 'text-green-600' : 'text-red-500'}`}>
                                                                            {delta > 0 ? <ArrowUp size={12} /> : <ArrowDown size={12} />}{Math.abs(delta)}
                                                                        </span>
                                                                    )}
                                                                </span>
                                                            </>
                                                        );
                                                    }}
                                                />
                                            </div>
                                            <div>
                                                <p className="text-xs font-semibold text-gray-600 mb-1">Quem busca (por ocupação)</p>
                                                <RankList
                                                    items={searchInsights.by_profile}
                                                    testId="search-profile-row"
                                                    empty="Nenhuma busca no período."
                                                    render={(p) => (
                                                        <>
                                                            <span className="text-gray-800 min-w-0">
                                                                <span className="block">{p.perfil}</span>
                                                                <span className="block text-[11px] text-gray-400 truncate" title={p.top_terms.join(', ')}>
                                                                    {p.top_terms.join(', ')}
                                                                </span>
                                                            </span>
                                                            <span className="shrink-0 text-xs font-bold text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded">{p.count}</span>
                                                        </>
                                                    )}
                                                />
                                                <p className="text-xs font-semibold text-gray-600 mt-4 mb-1">Filtros mais usados</p>
                                                <RankList
                                                    items={searchInsights.filters}
                                                    testId="search-filter-row"
                                                    empty="Nenhum filtro usado no período."
                                                    render={(f) => (
                                                        <>
                                                            <span className="text-gray-800 truncate" title={f.filter}>{f.filter}</span>
                                                            <span className="shrink-0 text-xs font-bold text-gray-600">{f.count}</span>
                                                        </>
                                                    )}
                                                />
                                            </div>
                                        </div>
                                    )}
                                </div>
                            </Card>
                        </div>

                        {stats && (
                            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 px-4 sm:px-0">
                                <Card title="Distribuição por Ocupação">
                                    <div className="h-64">
                                        <ResponsiveContainer width="100%" height="100%">
                                            <BarChart data={stats.ocupacaoData} layout="vertical" margin={{ top: 20, right: 60, left: 20, bottom: 20 }}>
                                                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f0f0f0" />
                                                <XAxis type="number" hide />
                                                <YAxis dataKey="name" type="category" width={140} tick={{fontSize: 11}} axisLine={false} tickLine={false} />
                                                <RechartsTooltip cursor={{fill: '#f8fafc'}} />
                                                <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={24}>
                                                    {stats.ocupacaoData.map((entry, index) => (
                                                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                                    ))}
                                                    <LabelList dataKey="value" position="right" style={{ fontSize: '12px', fontWeight: 'bold', fill: '#4b5563' }} offset={12} />
                                                </Bar>
                                            </BarChart>
                                        </ResponsiveContainer>
                                    </div>
                                </Card>

                                <Card title="Distribuição por Escolaridade">
                                    <div className="h-64">
                                        <ResponsiveContainer width="100%" height="100%">
                                            <BarChart data={stats.escolaridadeData} layout="vertical" margin={{ top: 20, right: 60, left: 20, bottom: 20 }}>
                                                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f0f0f0" />
                                                <XAxis type="number" hide />
                                                <YAxis dataKey="name" type="category" width={140} tick={{fontSize: 11}} axisLine={false} tickLine={false} />
                                                <RechartsTooltip cursor={{fill: '#f8fafc'}} />
                                                <Bar dataKey="value" fill="#6366f1" radius={[0, 4, 4, 0]} barSize={24}>
                                                    <LabelList dataKey="value" position="right" style={{ fontSize: '12px', fontWeight: 'bold', fill: '#4b5563' }} offset={12} />
                                                </Bar>
                                            </BarChart>
                                        </ResponsiveContainer>
                                    </div>
                                </Card>
                            </div>
                        )}

                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 px-4 sm:px-0">
                            <Card title={
                                <div className="flex items-center gap-2">
                                    <Search size={18} className="text-indigo-600" />
                                    <span>Top 10 Termos de Busca</span>
                                </div>
                            }>
                                {loadingAnalytics ? (
                                    <div className="h-80 flex flex-col items-center justify-center text-gray-400">
                                        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mb-4"></div>
                                    </div>
                                ) : popularSearches.length > 0 ? (
                                    <div className="h-80">
                                        <ResponsiveContainer width="100%" height="100%">
                                            <BarChart data={popularSearches} layout="vertical" margin={{ top: 5, right: 60, left: 10, bottom: 5 }}>
                                                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f0f0f0" />
                                                <XAxis type="number" hide />
                                                <YAxis 
                                                    dataKey="term" 
                                                    type="category" 
                                                    width={180} 
                                                    tick={{fontSize: 10, fontWeight: 500}} 
                                                    axisLine={false} 
                                                    tickLine={false}
                                                    tickFormatter={(val) => val.length > 30 ? val.substring(0, 27) + '...' : val}
                                                />
                                                <RechartsTooltip 
                                                    cursor={{fill: '#f9fafb'}}
                                                    contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'}}
                                                />
                                                <Bar dataKey="count" fill="#4f46e5" radius={[0, 4, 4, 0]} barSize={20}>
                                                    <LabelList dataKey="count" position="right" style={{fontSize: '11px', fill: '#4f46e5', fontWeight: 'bold'}} offset={12} />
                                                </Bar>
                                            </BarChart>
                                        </ResponsiveContainer>
                                    </div>
                                ) : (
                                    <div className="h-40 flex items-center justify-center text-gray-400 text-sm italic">
                                        Nenhuma busca registrada ainda.
                                    </div>
                                )}
                            </Card>

                            <Card title={
                                <div className="flex items-center gap-2">
                                    <Star size={18} className="text-yellow-500" />
                                    <span>Publicações mais Populares</span>
                                </div>
                            }>
                                <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2 custom-scrollbar">
                                    {loadingAnalytics ? (
                                        <div className="flex flex-col items-center justify-center py-12 text-gray-400">
                                            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mb-4"></div>
                                            <p>Carregando análises...</p>
                                        </div>
                                    ) : analyticsError ? (
                                        <div className="text-center py-12 text-red-500 bg-red-50 rounded-lg border border-red-100">
                                            <p className="text-sm font-medium">{analyticsError}</p>
                                        </div>
                                    ) : popularPublications.length === 0 ? (
                                        <div className="text-center py-12 text-gray-400 bg-gray-50 rounded-lg border border-dashed border-gray-200">
                                            <Activity size={24} className="mx-auto mb-2 opacity-20" />
                                            <p className="text-sm">Nenhum dado de acesso registrado ainda.</p>
                                        </div>
                                    ) : (
                                        popularPublications.map((p, idx) => (
                                            <div key={p.id} className="p-3 rounded-lg border border-gray-100 hover:border-indigo-200 hover:bg-indigo-50/30 transition-all group">
                                                <div className="flex justify-between items-start gap-3">
                                                    <div className="flex-1">
                                                        <p className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">#{idx + 1} • ID: {p.id}</p>
                                                        <h3 className="text-xs font-semibold text-gray-800 line-clamp-2 leading-relaxed group-hover:text-indigo-700 transition-colors" title={p.titulo}>
                                                            {p.titulo}
                                                        </h3>
                                                    </div>
                                                    <div className="flex flex-col items-end gap-1">
                                                        <span className="flex items-center gap-1 text-[10px] font-bold text-green-600 bg-green-50 px-1.5 py-0.5 rounded" title="Visualizações">
                                                            <Activity size={10} /> {p.access_count}
                                                        </span>
                                                        <span className="flex items-center gap-1 text-[10px] font-bold text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded" title="Salvamentos">
                                                            <BookmarkCheck size={10} /> {p.save_count}
                                                        </span>
                                                        <span className="flex items-center gap-1 text-[10px] font-bold text-orange-600 bg-orange-50 px-1.5 py-0.5 rounded" title="Uso em Análises">
                                                            <Shield size={10} /> {p.analysis_count}
                                                        </span>
                                                    </div>
                                                </div>
                                            </div>
                                        ))
                                    )}
                                </div>
                            </Card>
                        </div>

                        <div className="px-4 sm:px-0">
                            <Card title={
                                <div className="flex items-center gap-2">
                                    <SearchX size={18} className="text-red-500" />
                                    <span>Buscas sem Resultado</span>
                                </div>
                            }>
                                <div data-testid="zero-result-searches">
                                    {zeroResultSearches.length === 0 ? (
                                        <p className="text-sm text-gray-400 italic py-4 text-center">
                                            Nenhuma busca sem resultado registrada.
                                        </p>
                                    ) : (
                                        <>
                                            <p className="text-xs text-gray-500 mb-3">
                                                Termos que os usuários procuraram e o acervo não atendeu — candidatos a novas coletas.
                                            </p>
                                            <ul className="divide-y divide-gray-100">
                                                {zeroResultSearches.map(item => (
                                                    <li key={item.term} data-testid="zero-result-row" className="flex items-center justify-between py-2 text-sm">
                                                        <span className="text-gray-800 truncate pr-4" title={item.term}>{item.term}</span>
                                                        <span className="shrink-0 text-xs font-bold text-red-600 bg-red-50 px-2 py-0.5 rounded">
                                                            {item.count}×
                                                        </span>
                                                    </li>
                                                ))}
                                            </ul>
                                        </>
                                    )}
                                </div>
                            </Card>
                        </div>

                        <div className="px-4 sm:px-0">
                            <Card title="Lista de Usuários">
                                <div className="overflow-x-auto">
                                    <table className="min-w-full divide-y divide-gray-200">
                                        <thead className="bg-gray-50">
                                            <tr>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Usuário</th>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Perfil</th>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Ocupação</th>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Escolaridade</th>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Último Acesso</th>
                                                <th scope="col" className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Ações</th>
                                            </tr>
                                        </thead>
                                        <tbody className="bg-white divide-y divide-gray-200">
                                            {users.map((u) => (
                                                <tr key={u.id} data-testid="user-row" className="hover:bg-gray-50 transition-colors">
                                                    <td className="px-6 py-4 whitespace-nowrap">
                                                        <div className="flex items-center">
                                                            <div className="flex-shrink-0 h-8 w-8 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-700 font-bold uppercase text-xs">
                                                                {u.username.charAt(0)}
                                                            </div>
                                                            <div className="ml-3">
                                                                <div className="text-sm font-medium text-gray-900">{u.username}</div>
                                                                <div className="text-xs text-gray-500">Criado em: {u.created_at ? new Date(u.created_at).toLocaleDateString() : '-'}</div>
                                                            </div>
                                                        </div>
                                                    </td>
                                                    <td className="px-6 py-4 whitespace-nowrap">
                                                        <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${
                                                            u.role === 'admin' ? 'bg-purple-100 text-purple-800' : 'bg-orange-100 text-orange-800'
                                                        }`}>
                                                            {u.role}
                                                        </span>
                                                    </td>
                                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{u.ocupacao || '-'}</td>
                                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{u.nivel_escolaridade || '-'}</td>
                                                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                                                        {u.last_login ? new Date(u.last_login).toLocaleString() : 'Nunca acessou'}
                                                    </td>
                                                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                                                        <div className="flex items-center gap-3">
                                                            <button data-testid="user-edit-button" onClick={() => handleEdit(u)} className="text-blue-600 hover:text-blue-900 transition-colors" title="Editar Usuário">
                                                                <Edit2 size={18} />
                                                            </button>
                                                            {u.role !== 'admin' && (
                                                                <button onClick={() => handleDelete(u.id)} className="text-red-600 hover:text-red-900 transition-colors" title="Excluir Usuário">
                                                                    <Trash2 size={18} />
                                                                </button>
                                                            )}
                                                        </div>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            </Card>
                        </div>
                    </>
                )}
            </div>
            
            <EditUserModal 
                isOpen={isEditModalOpen} 
                onClose={() => setIsEditModalOpen(false)} 
                userToEdit={userToEdit} 
                onSave={fetchUsers} 
            />
        </div>
    );
};

export default Acessos;

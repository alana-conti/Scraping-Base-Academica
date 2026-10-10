import React, { useState, useContext, useEffect } from 'react';
import { AuthContext } from '../contexts/AuthContext';
import { X, ArrowLeft, Mail, Key, ShieldCheck } from 'lucide-react';
import Button from './Button';

const AuthModal = ({ isOpen, onClose }) => {
    const { login, register, forgotPassword, resetPassword } = useContext(AuthContext);
    const [mode, setMode] = useState('login'); // 'login', 'register', 'forgot_password', 'reset_password'
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [successMessage, setSuccessMessage] = useState('');

    const [formData, setFormData] = useState({
        username: '',
        email: '',
        password: '',
        password_confirm: '',
        reset_code: '',
        faixa_etaria: '',
        ocupacao: '',
        nivel_escolaridade: '',
        universidade: '',
        programa_pos_graduacao: ''
    });

    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (e) => {
            if (e.key === 'Escape') onClose();
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, onClose]);

    if (!isOpen) return null;

    const handleChange = (e) => {
        setFormData({ ...formData, [e.target.name]: e.target.value });
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError('');
        setSuccessMessage('');
        setLoading(true);

        try {
            if (mode === 'login') {
                await login(formData.username, formData.password);
                onClose();
            } else if (mode === 'register') {
                if (formData.password !== formData.password_confirm) {
                    throw new Error("As senhas não coincidem.");
                }
                await register(formData);
                onClose();
            } else if (mode === 'forgot_password') {
                const res = await forgotPassword(formData.username);
                setSuccessMessage(res.message);
                setMode('reset_password');
            } else if (mode === 'reset_password') {
                const res = await resetPassword(formData.username, formData.reset_code, formData.password);
                setSuccessMessage(res.message);
                setTimeout(() => {
                    setMode('login');
                    setSuccessMessage('');
                }, 2000);
            }
        } catch (err) {
            setError(err.response?.data?.detail || err.message || 'Ocorreu um erro. Verifique seus dados.');
        } finally {
            setLoading(false);
        }
    };

    const renderHeader = () => {
        switch(mode) {
            case 'register': return 'Criar Conta';
            case 'forgot_password': return 'Recuperar Senha';
            case 'reset_password': return 'Nova Senha';
            default: return 'Entrar';
        }
    };

    return (
        <div data-testid="auth-modal" className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md overflow-hidden animate-in fade-in zoom-in duration-200">
                <div className="flex justify-between items-center p-6 border-b border-gray-100">
                    <div className="flex items-center gap-2">
                        {(mode === 'forgot_password' || mode === 'reset_password') && (
                            <button onClick={() => setMode('login')} className="p-1 hover:bg-gray-100 rounded-full text-gray-500">
                                <ArrowLeft size={18} />
                            </button>
                        )}
                        <h2 className="text-xl font-semibold text-gray-800">
                            {renderHeader()}
                        </h2>
                    </div>
                    <button onClick={onClose} className="text-gray-400 hover:text-gray-600 transition-colors">
                        <X size={20} />
                    </button>
                </div>
                
                <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
                    {error && (
                        <div data-testid="auth-error" className="p-3 text-sm text-red-600 bg-red-50 rounded-lg flex gap-2 items-center">
                            <ShieldCheck size={16} />
                            {error}
                        </div>
                    )}
                    {successMessage && (
                        <div className="p-3 text-sm text-green-600 bg-green-50 rounded-lg flex gap-2 items-center">
                            <Mail size={16} />
                            {successMessage}
                        </div>
                    )}

                    {/* Email / Username for Login, Forgot Password, and Reset Password */}
                    {mode !== 'register' && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">E-mail / Usuário *</label>
                            <div className="relative">
                                <input
                                    data-testid="auth-username-input"
                                    type="text"
                                    name="username"
                                    required
                                    disabled={mode === 'reset_password'}
                                    value={formData.username}
                                    onChange={handleChange}
                                    placeholder="exemplo@email.com"
                                    className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all disabled:bg-gray-50 disabled:text-gray-500"
                                />
                                <Mail className="absolute left-3 top-2.5 text-gray-400" size={18} />
                            </div>
                        </div>
                    )}

                    {/* Registration Fields: Separate Username and Email */}
                    {mode === 'register' && (
                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Nome de Usuário (Login) *</label>
                                <div className="relative">
                                    <input
                                        data-testid="auth-register-username-input"
                                        type="text"
                                        name="username"
                                        required
                                        value={formData.username}
                                        onChange={handleChange}
                                        placeholder="seu_usuario"
                                        className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                                    />
                                    <Mail className="absolute left-3 top-2.5 text-gray-400" size={18} />
                                </div>
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">E-mail (Recuperação) *</label>
                                <div className="relative">
                                    <input
                                        data-testid="auth-email-input"
                                        type="email"
                                        name="email"
                                        required
                                        value={formData.email}
                                        onChange={handleChange}
                                        placeholder="exemplo@email.com"
                                        className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                                    />
                                    <Mail className="absolute left-3 top-2.5 text-gray-400" size={18} />
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Mode Specific Fields */}
                    {mode === 'reset_password' && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">Código de Recuperação (6 dígitos) *</label>
                            <div className="relative">
                                <input
                                    type="text"
                                    name="reset_code"
                                    required
                                    maxLength={6}
                                    value={formData.reset_code}
                                    onChange={handleChange}
                                    placeholder="000000"
                                    className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                                />
                                <Key className="absolute left-3 top-2.5 text-gray-400" size={18} />
                            </div>
                        </div>
                    )}

                    {(mode === 'login' || mode === 'register' || mode === 'reset_password') && (
                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">
                                    {mode === 'reset_password' ? 'Nova Senha *' : 'Senha *'}
                                </label>
                                <div className="relative">
                                    <input
                                        data-testid="auth-password-input"
                                        type="password"
                                        name="password"
                                        required
                                        value={formData.password}
                                        onChange={handleChange}
                                        className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                                    />
                                    <Key className="absolute left-3 top-2.5 text-gray-400" size={18} />
                                </div>
                            </div>

                            {mode === 'register' && (
                                <div>
                                    <label className="block text-sm font-medium text-gray-700 mb-1">Confirmar Senha *</label>
                                    <div className="relative">
                                        <input
                                            data-testid="auth-password-confirm-input"
                                            type="password"
                                            name="password_confirm"
                                            required
                                            value={formData.password_confirm}
                                            onChange={handleChange}
                                            className="w-full px-3 py-2 pl-10 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all"
                                        />
                                        <ShieldCheck className="absolute left-3 top-2.5 text-gray-400" size={18} />
                                    </div>
                                </div>
                            )}

                            {mode === 'login' && (
                                <div className="text-right">
                                    <button 
                                        data-testid="auth-forgot-button"
                                        type="button"
                                        onClick={() => setMode('forgot_password')}
                                        className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
                                    >
                                        Esqueci minha senha
                                    </button>
                                </div>
                            )}
                        </div>
                    )}

                    {mode === 'register' && (
                        <div className="space-y-4 pt-4 border-t border-gray-100">
                            <h3 className="text-sm font-semibold text-gray-800">Perfil Profissional</h3>
                            
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Ocupação *</label>
                                <select
                                    name="ocupacao"
                                    required
                                    value={formData.ocupacao}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none bg-white"
                                >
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
                                <select
                                    name="nivel_escolaridade"
                                    required
                                    value={formData.nivel_escolaridade}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none bg-white"
                                >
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
                                <input
                                    type="text"
                                    name="universidade"
                                    value={formData.universidade}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Programa de Pós-Graduação (Opcional)</label>
                                <input
                                    type="text"
                                    name="programa_pos_graduacao"
                                    value={formData.programa_pos_graduacao}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Faixa Etária (Opcional)</label>
                                <select
                                    name="faixa_etaria"
                                    value={formData.faixa_etaria}
                                    onChange={handleChange}
                                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none bg-white"
                                >
                                    <option value="">Prefiro não informar</option>
                                    <option value="18-24">18 a 24 anos</option>
                                    <option value="25-34">25 a 34 anos</option>
                                    <option value="35-44">35 a 44 anos</option>
                                    <option value="45-54">45 a 54 anos</option>
                                    <option value="55+">55 anos ou mais</option>
                                </select>
                            </div>
                        </div>
                    )}

                    <div className="pt-4">
                        <Button type="submit" data-testid="auth-submit-button" className="w-full justify-center" loading={loading}>
                            {mode === 'login' ? 'Entrar' : 
                             mode === 'register' ? 'Cadastrar' : 
                             mode === 'forgot_password' ? 'Enviar Código' : 'Redefinir Senha'}
                        </Button>
                    </div>
                </form>

                <div className="p-4 bg-gray-50 border-t border-gray-100 text-center">
                    {mode === 'login' ? (
                        <p className="text-sm text-gray-600">
                            Não tem uma conta?{' '}
                            <button onClick={() => setMode('register')} className="font-semibold text-indigo-600 hover:text-indigo-700">
                                Cadastre-se
                            </button>
                        </p>
                    ) : mode === 'register' ? (
                        <p className="text-sm text-gray-600">
                            Já tem uma conta?{' '}
                            <button onClick={() => setMode('login')} className="font-semibold text-indigo-600 hover:text-indigo-700">
                                Faça Login
                            </button>
                        </p>
                    ) : (
                        <button onClick={() => setMode('login')} className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
                            Voltar para o Login
                        </button>
                    )}
                </div>
            </div>
        </div>
    );
};

export default AuthModal;

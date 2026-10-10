import React, { useState, useContext, useRef, useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AuthContext } from '../contexts/AuthContext'
import AuthModal from './AuthModal'
import { ChevronDown, LogOut, Settings, Library, Cpu } from 'lucide-react'

const NavBar = () => {
    const location = useLocation();
    const navigate = useNavigate();
    const { user, logout } = useContext(AuthContext);
    const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
    const [isDropdownOpen, setIsDropdownOpen] = useState(false);
    const dropdownRef = useRef(null);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
                setIsDropdownOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => {
            document.removeEventListener("mousedown", handleClickOutside);
        };
    }, [dropdownRef]);

    return (
        <nav data-testid="navbar" className="bg-white shadow-sm border-b border-gray-200 relative z-20">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div className="flex justify-between h-16">
                    <div className="flex">
                        <div className="flex-shrink-0 flex flex-col justify-center">
                            <span className="text-lg font-bold text-indigo-700 leading-tight">Academic Analytics</span>
                            <span className="text-[10px] text-gray-500 font-medium uppercase tracking-wider">Gestão e análise de dados acadêmicos</span>
                        </div>
                        <div className="hidden sm:ml-6 sm:flex sm:space-x-8">
                            <Link
                                to="/"
                                data-testid="nav-link-publicacoes"
                                className={`${location.pathname === '/' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Publicações
                            </Link>
                            <Link
                                to="/analises"
                                data-testid="nav-link-analises"
                                className={`${location.pathname === '/analises' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Análises
                            </Link>
                            <Link
                                to="/vetorizacao"
                                data-testid="nav-link-vetorizacao"
                                className={`${location.pathname === '/vetorizacao' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Vetorização
                            </Link>
                            <Link
                                to="/referencias"
                                data-testid="nav-link-referencias"
                                className={`${location.pathname === '/referencias' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Referências
                            </Link>
                        </div>
                    </div>
                    <div className="flex items-center space-x-4">
                        {user ? (
                            <div className="relative" ref={dropdownRef}>
                                <button 
                                    data-testid="user-menu-button"
                                    onClick={() => setIsDropdownOpen(!isDropdownOpen)}
                                    className="flex items-center space-x-2 text-gray-700 hover:text-indigo-600 transition-colors focus:outline-none"
                                >
                                    <div className="h-8 w-8 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-700 font-bold uppercase">
                                        {user.username.charAt(0)}
                                    </div>
                                    <span className="text-sm font-medium">Olá, {user.username}</span>
                                    <ChevronDown size={16} className={`transition-transform duration-200 ${isDropdownOpen ? 'rotate-180' : ''}`} />
                                </button>

                                {isDropdownOpen && (
                                    <div data-testid="user-menu" className="absolute right-0 mt-2 w-48 bg-white rounded-md shadow-lg py-1 z-50 border border-gray-100 animate-in fade-in slide-in-from-top-2">
                                        <Link
                                            to="/biblioteca"
                                            data-testid="user-menu-biblioteca"
                                            onClick={() => setIsDropdownOpen(false)}
                                            className="px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                                        >
                                            <Library size={16} />
                                            Minha Biblioteca
                                        </Link>
                                        {user.role === 'admin' && (
                                            <>
                                                <Link
                                                    to="/acessos"
                                                    data-testid="user-menu-acessos"
                                                    onClick={() => setIsDropdownOpen(false)}
                                                    className="px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                                                >
                                                    <Settings size={16} />
                                                    Gestão de Acessos
                                                </Link>
                                                <Link
                                                    to="/admin"
                                                    data-testid="user-menu-admin"
                                                    onClick={() => setIsDropdownOpen(false)}
                                                    className="px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                                                >
                                                    <Cpu size={16} />
                                                    Painel de Controle
                                                </Link>
                                            </>
                                        )}
                                        <button
                                            data-testid="logout-button"
                                            onClick={() => {
                                                setIsDropdownOpen(false);
                                                logout();
                                                navigate('/');
                                            }}
                                            className="w-full text-left px-4 py-2 text-sm text-red-600 hover:bg-red-50 flex items-center gap-2"
                                        >
                                            <LogOut size={16} />
                                            Sair
                                        </button>
                                    </div>
                                )}
                            </div>
                        ) : (
                            <button data-testid="auth-open-button" onClick={() => setIsAuthModalOpen(true)} className="text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 px-4 py-2 rounded-lg transition-colors">
                                Entrar / Cadastrar
                            </button>
                        )}
                    </div>
                </div>
            </div>
            <AuthModal isOpen={isAuthModalOpen} onClose={() => setIsAuthModalOpen(false)} />
        </nav>
    )
}

export default NavBar

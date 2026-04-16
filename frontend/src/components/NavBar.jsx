import React from 'react'
import { Link, useLocation } from 'react-router-dom'

const NavBar = () => {
    const location = useLocation();

    return (
        <nav className="bg-white shadow-sm border-b border-gray-200">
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
                                className={`${location.pathname === '/' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Publicações
                            </Link>
                            <Link
                                to="/analises"
                                className={`${location.pathname === '/analises' ? 'border-indigo-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}
                            >
                                Análises
                            </Link>
                        </div>
                    </div>
                    <div className="flex items-center">
                        <div className="h-8 w-8 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-700 font-bold">
                            A
                        </div>
                    </div>
                </div>
            </div>
        </nav>
    )
}

export default NavBar

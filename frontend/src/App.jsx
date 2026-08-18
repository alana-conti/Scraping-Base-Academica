import { useState, useEffect } from 'react'
import axios from 'axios'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import { AuthProvider } from './contexts/AuthContext'
import Dashboard from './pages/Dashboard'
import Analises from './pages/Analises'
import Acessos from './pages/Acessos'
import Biblioteca from './pages/Biblioteca'
import Vetorizacao from './pages/Vetorizacao'
import Referencias from './pages/Referencias'
import AdminControl from './pages/AdminControl'

function App() {
    return (
        <AuthProvider>
            <Router>
                <div className="min-h-screen bg-gray-50 text-gray-900 font-sans">
                    <Routes>
                        <Route path="/" element={<Dashboard />} />
                        <Route path="/analises" element={<Analises />} />
                        <Route path="/acessos" element={<Acessos />} />
                        <Route path="/biblioteca" element={<Biblioteca />} />
                        <Route path="/vetorizacao" element={<Vetorizacao />} />
                        <Route path="/referencias" element={<Referencias />} />
                        <Route path="/admin" element={<AdminControl />} />
                    </Routes>
                </div>
            </Router>
        </AuthProvider>
    )
}

export default App

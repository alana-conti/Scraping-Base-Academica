import { useState, useEffect } from 'react'
import axios from 'axios'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import Analises from './pages/Analises'

function App() {
    return (
        <Router>
            <div className="min-h-screen bg-gray-50 text-gray-900 font-sans">
                <Routes>
                    <Route path="/" element={<Dashboard />} />
                    <Route path="/analises" element={<Analises />} />
                </Routes>
            </div>
        </Router>
    )
}

export default App

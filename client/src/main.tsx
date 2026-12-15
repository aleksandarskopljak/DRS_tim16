import { getCurrentUser } from './api/auth'
import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from './context/AuthProvider'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter><AuthProvider verify={getCurrentUser}><App /></AuthProvider></BrowserRouter>
  </StrictMode>,
)

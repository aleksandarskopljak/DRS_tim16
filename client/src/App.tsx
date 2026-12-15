import { Link, Route, Routes } from 'react-router-dom'
import HealthPage from './pages/HealthPage'
import { ProtectedRoute, RoleRoute } from './routes/Guards'

function Placeholder({ title }: { title: string }) {
  return <main className="dashboard">
    <h1>{title}</h1>
    <Link to="/">Status sistema</Link>
  </main>
}

export default function App() {
  return <Routes>
    <Route path="/" element={<HealthPage />} />
    <Route path="/health" element={<HealthPage />} />
    <Route path="/login" element={<Placeholder title="Prijava" />} />
    <Route path="/register" element={<Placeholder title="Registracija" />} />
    <Route path="/forbidden" element={<Placeholder title="Pristup nije dozvoljen" />} />
    <Route element={<ProtectedRoute />}>
      <Route path="/protected" element={<Placeholder title="Zaštićena ruta" />} />
    </Route>
    <Route element={<RoleRoute allowed={['ADMIN']} />}>
      <Route path="/admin" element={<Placeholder title="Administratorska ruta" />} />
    </Route>
    <Route path="*" element={<Placeholder title="Stranica nije pronađena" />} />
  </Routes>
}

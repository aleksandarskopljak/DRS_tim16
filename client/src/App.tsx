import AuthPage from "./pages/AuthPage"
import AdminPage from './pages/AdminPage'
import SessionPage from "./pages/SessionPage"
import ProfilePage from './pages/ProfilePage'
import RoleRequestsPage from './pages/RoleRequestsPage'
import TrailsPage from './pages/TrailsPage'
import TrailDetailPage from './pages/TrailDetailPage'
import TrailFormPage from './pages/TrailFormPage'
import { Route, Routes } from 'react-router-dom'
import HealthPage from './pages/HealthPage'
import { ProtectedRoute, RoleRoute } from './routes/Guards'


export default function App() {
  return <Routes>
    <Route path="/health" element={<HealthPage />} />
    <Route path="/login" element={<AuthPage key="login" />} />
    <Route path="/register" element={<AuthPage key="register" register />} />
    <Route path="/forbidden" element={<SessionPage title="Pristup nije dozvoljen" />} />

    <Route element={<ProtectedRoute />}>
      <Route path="/" element={<SessionPage />} />
      <Route path="/protected" element={<SessionPage title="Zaštićena ruta" />} />
      <Route path="/trails" element={<TrailsPage />} />
      <Route path="/trails/:id" element={<TrailDetailPage />} />
    </Route>

    <Route element={<RoleRoute allowed={['AUTHOR']} />}>
      <Route path="/trails/new" element={<TrailFormPage />} />
      <Route path="/trails/:id/edit" element={<TrailFormPage />} />
    </Route>

    <Route element={<RoleRoute allowed={['HIKER', 'AUTHOR']} />}>
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/role-requests" element={<RoleRequestsPage />} />
      <Route path="/favorites" element={<TrailsPage favorites />} />
    </Route>

    <Route element={<RoleRoute allowed={['ADMIN']} />}>
      <Route path="/admin" element={<AdminPage />} />
    </Route>

    <Route path="*" element={<SessionPage title="Stranica nije pronađena" />} />
  </Routes>
}
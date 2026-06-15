import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './contexts/AuthContext'
import Nav from './components/Nav'
import PrivateRoute from './components/PrivateRoute'
import LoginPage from './pages/LoginPage'
import SignupPage from './pages/SignupPage'
import MatchesPage from './pages/MatchesPage'
import PredictPage from './pages/PredictPage'
import MyPredictionsPage from './pages/MyPredictionsPage'
import PredictionDetailPage from './pages/PredictionDetailPage'
import LeaderboardPage from './pages/LeaderboardPage'
import ModelPerformancePage from './pages/ModelPerformancePage'
import AdminModelPage from './pages/AdminModelPage'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Nav />
        <Routes>
          <Route path="/" element={<Navigate to="/matches" replace />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />
          <Route path="/matches" element={<MatchesPage />} />
          <Route path="/leaderboard" element={<LeaderboardPage />} />
          <Route path="/model" element={<ModelPerformancePage />} />
          <Route
            path="/matches/:id/predict"
            element={<PrivateRoute><PredictPage /></PrivateRoute>}
          />
          <Route
            path="/my-predictions"
            element={<PrivateRoute><MyPredictionsPage /></PrivateRoute>}
          />
          <Route
            path="/predictions/:id"
            element={<PrivateRoute><PredictionDetailPage /></PrivateRoute>}
          />
          <Route
            path="/admin/model"
            element={<PrivateRoute><AdminModelPage /></PrivateRoute>}
          />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

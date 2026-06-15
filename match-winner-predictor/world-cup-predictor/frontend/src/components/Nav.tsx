import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'

const navStyle: React.CSSProperties = {
  padding: '12px 24px',
  borderBottom: '1px solid #ddd',
  display: 'flex',
  gap: '20px',
  alignItems: 'center',
  background: '#f8f8f8',
}

export default function Nav() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <nav style={navStyle}>
      <Link to="/matches" style={{ fontWeight: 'bold', marginRight: 8 }}>
        Match Predictor
      </Link>
      <Link to="/matches">Matches</Link>
      <Link to="/leaderboard">Leaderboard</Link>
      <Link to="/model">AI Model</Link>
      {user && <Link to="/my-predictions">My Predictions</Link>}
      {user?.role === 'ADMIN' && (
        <Link to="/admin/model" style={{ color: '#c00' }}>Admin</Link>
      )}
      <span style={{ marginLeft: 'auto', display: 'flex', gap: '12px', alignItems: 'center' }}>
        {user ? (
          <>
            <span style={{ fontSize: 14, color: '#555' }}>{user.username}</span>
            <button onClick={handleLogout}>Logout</button>
          </>
        ) : (
          <>
            <Link to="/login">Login</Link>
            <Link to="/signup">Sign Up</Link>
          </>
        )}
      </span>
    </nav>
  )
}

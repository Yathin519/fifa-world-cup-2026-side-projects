'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';

export default function Navbar() {
  const [username, setUsername] = useState<string | null>(null);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) return;
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => r.json())
      .then((u) => setUsername(u.username))
      .catch(() => {});
  }, []);

  const logout = () => {
    localStorage.removeItem('token');
    window.location.href = '/';
  };

  return (
    <nav className="bg-gray-900 text-white px-6 py-3 flex items-center justify-between">
      <Link href="/matches" className="text-lg font-bold tracking-tight">
        ⚽ Kimi
      </Link>
      <div className="flex gap-6 text-sm">
        <Link href="/matches" className="hover:text-yellow-400">Matches</Link>
        <Link href="/my-predictions" className="hover:text-yellow-400">My Predictions</Link>
        <Link href="/leaderboard" className="hover:text-yellow-400">Leaderboard</Link>
        {username ? (
          <>
            <Link href="/profile" className="hover:text-yellow-400">{username}</Link>
            <button onClick={logout} className="hover:text-red-400">Logout</button>
          </>
        ) : (
          <Link href="/" className="hover:text-yellow-400">Login</Link>
        )}
      </div>
    </nav>
  );
}

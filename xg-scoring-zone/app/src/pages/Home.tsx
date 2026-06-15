import { useEffect } from 'react';
import { useNavigate } from 'react-router';
import { getSortedNations } from '@/lib/data';

export default function Home() {
  const navigate = useNavigate();

  useEffect(() => {
    const nations = getSortedNations();
    const firstNation = nations[0];
    if (firstNation) {
      navigate(`/dashboard/${firstNation.code}`, { replace: true });
    } else {
      navigate('/dashboard', { replace: true });
    }
  }, [navigate]);

  return (
    <div className="flex items-center justify-center h-[60vh]">
      <div className="text-[#94a3b8]">Loading...</div>
    </div>
  );
}

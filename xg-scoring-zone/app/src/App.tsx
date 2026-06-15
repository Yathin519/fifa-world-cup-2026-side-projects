import { Routes, Route } from 'react-router';
import { SpoilerProvider } from '@/contexts/SpoilerContext';
import Layout from '@/components/Layout';
import Home from '@/pages/Home';
import Dashboard from '@/pages/Dashboard';
import Matches from '@/pages/Matches';
import Compare from '@/pages/Compare';

export default function App() {
  return (
    <SpoilerProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/dashboard/:nationCode" element={<Dashboard />} />
          <Route path="/matches" element={<Matches />} />
          <Route path="/compare" element={<Compare />} />
        </Routes>
      </Layout>
    </SpoilerProvider>
  );
}

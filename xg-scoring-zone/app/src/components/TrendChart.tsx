import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';
import type { FormTrend } from '@/lib/trends';

interface Props {
  trend: FormTrend;
}

const FORM_COLORS = {
  improving: '#22c55e',
  stable: '#6b7280',
  declining: '#ef4444',
};

const FORM_ICONS = {
  improving: TrendingUp,
  stable: Minus,
  declining: TrendingDown,
};

export default function TrendChart({ trend }: Props) {
  const FormIcon = FORM_ICONS[trend.form];
  const color = FORM_COLORS[trend.form];

  return (
    <div className="bg-[#14141f] rounded-lg border border-white/10 p-4 mb-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-[#f1f5f9]">Last 5 Matches Trend</h2>
        <div className="flex items-center gap-2">
          <FormIcon size={18} style={{ color }} />
          <span className="text-sm font-medium" style={{ color }}>
            {trend.formDescription}
          </span>
        </div>
      </div>

      {trend.data.length > 0 ? (
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={trend.data} margin={{ top: 5, right: 30, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2a2a3e" />
            <XAxis
              dataKey="match"
              stroke="#6b7280"
              style={{ fontSize: '12px' }}
              tick={{ fill: '#6b7280' }}
            />
            <YAxis stroke="#6b7280" style={{ fontSize: '12px' }} tick={{ fill: '#6b7280' }} />
            <Tooltip
              contentStyle={{
                backgroundColor: '#1e1e2e',
                border: '1px solid #3b82f6',
                borderRadius: '8px',
              }}
              labelStyle={{ color: '#f1f5f9' }}
              formatter={(value: number) => value.toFixed(2)}
            />
            <Legend wrapperStyle={{ color: '#6b7280' }} />
            <Line
              type="monotone"
              dataKey="goals"
              stroke="#22c55e"
              name="Goals"
              strokeWidth={2}
              dot={{ fill: '#22c55e', r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="xg"
              stroke="#3b82f6"
              name="Expected Goals"
              strokeWidth={2}
              dot={{ fill: '#3b82f6', r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="residual"
              stroke={color}
              name="Finishing Efficiency (G−xG)"
              strokeWidth={2}
              dot={{ fill: color, r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-64 flex items-center justify-center">
          <p className="text-[#6b7280]">Not enough match data</p>
        </div>
      )}
    </div>
  );
}

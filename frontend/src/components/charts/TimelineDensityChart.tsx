import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

interface TimelineDensityChartProps {
  dailyBuckets: Array<{ date: string; count: number }>;
}

export function TimelineDensityChart({ dailyBuckets }: TimelineDensityChartProps) {
  if (dailyBuckets.length === 0) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Temporal Event Density</CardTitle>
        <CardDescription>Dated events grouped by UTC calendar day.</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={dailyBuckets} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#475569' }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#475569' }} />
              <Tooltip />
              <Bar dataKey="count" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

export default TimelineDensityChart;

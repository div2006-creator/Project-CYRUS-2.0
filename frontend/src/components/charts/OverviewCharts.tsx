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

interface OverviewChartsProps {
  entityTypeChartData: Array<{ type: string; count: number }>;
  evidenceStatusChartData: Array<{ status: string; count: number }>;
}

export function OverviewCharts({
  entityTypeChartData,
  evidenceStatusChartData,
}: OverviewChartsProps) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Extracted Entity Distribution</CardTitle>
          <CardDescription>Canonical entities grouped by forensic type.</CardDescription>
        </CardHeader>
        <CardContent>
          {entityTypeChartData.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-500">
              No extracted entities yet. Process uploaded evidence in the Evidence Vault.
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={entityTypeChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="type" tick={{ fontSize: 10, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Evidence Processing Breakdown</CardTitle>
          <CardDescription>Live pipeline status across vaulted evidence files.</CardDescription>
        </CardHeader>
        <CardContent>
          {evidenceStatusChartData.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-500">
              No evidence uploaded yet for this case.
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={evidenceStatusChartData}
                  margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="status" tick={{ fontSize: 10, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0891b2" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default OverviewCharts;

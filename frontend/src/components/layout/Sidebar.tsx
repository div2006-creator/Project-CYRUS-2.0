import {
  AlertTriangle,
  BrainCircuit,
  Clock,
  FileCheck2,
  FileSearch,
  FolderKanban,
  LayoutDashboard,
  Network,
  ScrollText,
  Settings,
  Shield,
  Users,
  X,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { cn } from '@/lib/utils';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/investigations', label: 'Investigations', icon: FolderKanban },
  { to: '/evidence', label: 'Evidence Vault', icon: FileSearch },
  { to: '/entities', label: 'Entity Explorer', icon: Users },
  { to: '/graph', label: 'Relationship Graph', icon: Network },
  { to: '/timeline', label: 'Timeline', icon: Clock },
  { to: '/anomalies', label: 'Anomaly Detection', icon: AlertTriangle },
  { to: '/investigation', label: 'AI Investigation', icon: BrainCircuit },
  { to: '/reports', label: 'Forensic Reports', icon: FileCheck2 },
  { to: '/audit', label: 'Audit Logs', icon: ScrollText },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/30 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 lg:static lg:translate-x-0',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-cyan-400">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900">CYRUS 2.0</div>
              <div className="text-[10px] font-medium text-slate-500">
                Forensic Intelligence
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium transition-colors',
                  isActive
                    ? 'bg-blue-50 text-blue-800 ring-1 ring-inset ring-blue-200'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-200 bg-slate-50/70 px-4 py-3 text-[11px] text-slate-500">
          <div className="font-semibold text-slate-700">Surakshit Bharat</div>
          <div>BPR&amp;D / CDTI Ghaziabad</div>
        </div>
      </aside>
    </>
  );
}

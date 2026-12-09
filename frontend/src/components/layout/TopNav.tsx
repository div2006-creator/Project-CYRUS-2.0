import { useState } from 'react';
import { Bell, Cpu, Database, Menu, Search, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { Input, Select } from '@/components/ui/input';
import { useInvestigation } from '@/hooks/useInvestigationContext';

export function TopNav({ onOpenSidebar }: { onOpenSidebar: () => void }) {
  const navigate = useNavigate();
  const {
    cases,
    selectedCaseId,
    setSelectedCaseId,
    globalSearch,
    setGlobalSearch,
    healthOnline,
    ollama,
    notifications,
    clearNotifications,
  } = useInvestigation();

  const [notifOpen, setNotifOpen] = useState(false);

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6">
      <div className="flex flex-1 items-center gap-3">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-5 w-5" />
        </button>

        {/* Current Case Selector */}
        <div className="min-w-[210px] max-w-xs flex-1 sm:flex-none">
          <Select
            aria-label="Active Investigation Case"
            value={selectedCaseId || ''}
            onChange={(e) => setSelectedCaseId(e.target.value || null)}
            className="h-8 text-xs font-medium"
          >
            {cases.length === 0 ? (
              <option value="">No investigations created</option>
            ) : (
              cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.case_number} — {c.title}
                </option>
              ))
            )}
          </Select>
        </div>

        {/* Global Search */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (globalSearch.trim()) {
              navigate('/entities');
            }
          }}
          className="relative hidden max-w-xs flex-1 md:block"
        >
          <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
          <Input
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            placeholder="Search entities, phones, UTR..."
            className="h-8 pl-8 text-xs"
          />
        </form>
      </div>

      <div className="flex items-center gap-2">
        {/* Backend Status */}
        <Badge variant={healthOnline ? 'emerald' : 'red'} className="hidden sm:inline-flex">
          <Database className="h-3 w-3" />
          <span>{healthOnline ? 'API & DB Online' : 'Backend Offline'}</span>
        </Badge>

        {/* Ollama Status */}
        <Badge
          variant={ollama?.available ? 'cyan' : 'amber'}
          title={ollama?.reason || 'Checking Ollama status'}
          className="hidden md:inline-flex"
        >
          <Cpu className="h-3 w-3" />
          <span>{ollama?.available ? `Ollama: ${ollama.model}` : 'Deterministic Mode'}</span>
        </Badge>

        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setNotifOpen((v) => !v)}
            className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
            aria-label="Notifications"
          >
            <Bell className="h-4 w-4" />
            {notifications.length > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-blue-700 px-1 text-[10px] font-bold text-white">
                {notifications.length}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
              <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-xs font-semibold text-slate-900">Activity Notifications</span>
                {notifications.length > 0 && (
                  <button
                    type="button"
                    onClick={clearNotifications}
                    className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-slate-800"
                  >
                    <Trash2 className="h-3 w-3" />
                    Clear
                  </button>
                )}
              </div>
              {notifications.length === 0 ? (
                <p className="py-4 text-center text-xs text-slate-500">No session notifications yet.</p>
              ) : (
                <div className="max-h-64 space-y-2 overflow-y-auto">
                  {notifications.map((n) => (
                    <div
                      key={n.id}
                      className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">{n.title}</span>
                        <span className="font-mono text-[10px] text-slate-400">{n.timestamp}</span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-600">{n.detail}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

import { Cpu, Database, Info, ShieldCheck } from 'lucide-react';
import { PageHeader } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { API_BASE_URL } from '@/services/api';

export function SettingsPage() {
  const { health, healthOnline, ollama } = useInvestigation();

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Settings & Diagnostics"
        subtitle="Runtime connectivity, optional Ollama status, and documented forensic limitations."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-blue-700" />
              Backend &amp; PostgreSQL Connection
            </CardTitle>
            <CardDescription>Live runtime probe from FastAPI `/health`.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
              <span className="text-slate-600">Configured API Base URL</span>
              <span className="font-mono font-semibold text-slate-900">{API_BASE_URL}</span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
              <span className="text-slate-600">Status</span>
              <Badge variant={healthOnline ? 'emerald' : 'red'}>
                {healthOnline ? 'Connected' : 'Unreachable'}
              </Badge>
            </div>
            {health && (
              <pre className="overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-700">
                {JSON.stringify(health, null, 2)}
              </pre>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-blue-700" />
              Optional Local LLM (Ollama)
            </CardTitle>
            <CardDescription>Hybrid AI enrichment provider status (`/api/v1/ai/ollama-status`).</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
              <span className="text-slate-600">Ollama Availability</span>
              <Badge variant={ollama?.available ? 'cyan' : 'amber'}>
                {ollama?.available ? 'Available' : 'Unavailable (Deterministic Mode)'}
              </Badge>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
              <span className="text-slate-600">Configured Model</span>
              <span className="font-mono text-slate-900">{ollama?.model || 'N/A'}</span>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-600">
              {ollama?.reason || 'Status check pending.'}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-blue-700" />
            Forensic Evidence Standards &amp; Known Limitations
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5 text-xs text-slate-700">
          <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
            <div>
              <strong>Immutable Evidence Vault:</strong> Uploaded files are streamed to disk with SHA-256 hashing and locked read-only. Original files are never altered.
            </div>
          </div>
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/60 p-3">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <div>
              <strong>Documented Technical Limitations:</strong> Tesseract OCR is optional and unavailable on hosts without `tesseract.exe` (image EXIF metadata still extracts cleanly). Scanned image-only PDFs without selectable text do not yield text without OCR. `spaCy` (`en_core_web_sm`) may miss uncommon or transliterated names in unformatted prose.
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

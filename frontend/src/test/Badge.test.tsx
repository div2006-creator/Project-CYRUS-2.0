import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Badge } from '@/components/ui/badge';

describe('Badge', () => {
  it('applies distinct semantic styles for forensic classifications and statuses', () => {
    render(
      <div>
        <Badge variant="emerald">FACT</Badge>
        <Badge variant="amber">INFERENCE</Badge>
        <Badge variant="red">HIGH</Badge>
        <Badge variant="blue">OBSERVED</Badge>
        <Badge>UNCLASSIFIED</Badge>
      </div>
    );

    expect(screen.getByText('FACT')).toHaveClass('bg-emerald-50', 'text-emerald-800');
    expect(screen.getByText('INFERENCE')).toHaveClass('bg-amber-50', 'text-amber-800');
    expect(screen.getByText('HIGH')).toHaveClass('bg-red-50', 'text-red-800');
    expect(screen.getByText('OBSERVED')).toHaveClass('bg-blue-50', 'text-blue-800');
    expect(screen.getByText('UNCLASSIFIED')).toHaveClass('bg-slate-100', 'text-slate-700');
  });
});

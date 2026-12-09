import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  SuccessBanner,
} from '@/components/common/StatusStates';

describe('StatusStates', () => {
  it('renders LoadingState with accessible label', () => {
    render(<LoadingState label="Verifying evidence digests..." />);
    expect(screen.getByText('Verifying evidence digests...')).toBeInTheDocument();
  });

  it('renders ErrorBanner and invokes Retry handler', async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    render(<ErrorBanner message="PostgreSQL query failed" onRetry={onRetry} />);

    expect(screen.getByText('PostgreSQL query failed')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('renders SuccessBanner, EmptyState, and PageHeader', () => {
    render(
      <>
        <PageHeader title="Evidence Vault" subtitle="Immutable storage" />
        <SuccessBanner message="SHA-256 Verified" />
        <EmptyState title="No Files" description="Upload evidence to begin." />
      </>
    );

    expect(screen.getByRole('heading', { name: 'Evidence Vault' })).toBeInTheDocument();
    expect(screen.getByText('SHA-256 Verified')).toBeInTheDocument();
    expect(screen.getByText('No Files')).toBeInTheDocument();
  });
});

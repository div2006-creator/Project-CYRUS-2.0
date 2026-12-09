import { describe, expect, it } from 'vitest';
import { formatBytes, formatDateTime, truncateHash } from '@/utils/formatters';

describe('formatters', () => {
  it('formats byte sizes cleanly across units', () => {
    expect(formatBytes(-5)).toBe('0 B');
    expect(formatBytes(Number.NaN)).toBe('0 B');
    expect(formatBytes(512)).toBe('512 B');
    expect(formatBytes(2048)).toBe('2.0 KB');
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB');
  });

  it('formats timestamps and handles missing or invalid values gracefully', () => {
    expect(formatDateTime(null)).toBe('Undated');
    expect(formatDateTime(undefined)).toBe('Undated');
    expect(formatDateTime('not-a-timestamp')).toBe('not-a-timestamp');
    const formatted = formatDateTime('2026-04-02T01:45:00+05:30');
    expect(formatted).toContain('2026');
  });

  it('truncates long SHA-256 digests without losing prefix/suffix', () => {
    const sha = 'd33cd6df9bef119d3aa623ce077de6cb67d6ad65acfa4d011a5a374e39e9db9b';
    expect(truncateHash('')).toBe('');
    expect(truncateHash('short-hash')).toBe('short-hash');
    expect(truncateHash(sha, 10, 6)).toBe('d33cd6df9b...e9db9b');
  });
});

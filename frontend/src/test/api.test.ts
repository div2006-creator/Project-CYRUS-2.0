import axios, { AxiosError, AxiosHeaders } from 'axios';
import { describe, expect, it } from 'vitest';
import { extractApiErrorMessage } from '@/services/api';

describe('extractApiErrorMessage', () => {
  it('extracts string detail from FastAPI HTTP error responses', () => {
    const err = new AxiosError(
      'Bad Request',
      'ERR_BAD_REQUEST',
      undefined,
      undefined,
      {
        status: 400,
        statusText: 'Bad Request',
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: 'Unsupported file extension' },
      }
    );
    expect(extractApiErrorMessage(err)).toBe('Unsupported file extension');
  });

  it('formats Pydantic validation error arrays cleanly', () => {
    const err = new AxiosError(
      'Unprocessable Entity',
      'ERR_BAD_REQUEST',
      undefined,
      undefined,
      {
        status: 422,
        statusText: 'Unprocessable Entity',
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: [{ loc: ['body', 'title'], msg: 'Field required' }] },
      }
    );
    expect(extractApiErrorMessage(err)).toBe('title: Field required');
  });

  it('handles timeouts, unreachable backend, cancellation, and plain errors', () => {
    const timeoutErr = new AxiosError('timeout', 'ECONNABORTED');
    expect(extractApiErrorMessage(timeoutErr)).toContain('timed out');

    const networkErr = new AxiosError('Network Error', 'ERR_NETWORK');
    expect(extractApiErrorMessage(networkErr)).toContain('Unable to reach CYRUS backend');

    const cancelErr = new axios.Cancel('aborted');
    expect(extractApiErrorMessage(cancelErr)).toBe('Request cancelled.');

    expect(extractApiErrorMessage(new Error('Custom boom'))).toBe('Custom boom');
    expect(extractApiErrorMessage('unknown')).toBe('An unexpected error occurred.');
  });
});

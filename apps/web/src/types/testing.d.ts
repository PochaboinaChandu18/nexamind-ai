declare global {
  var __access_token__: string | null | undefined;

  interface Window {
    ResizeObserver: typeof ResizeObserver;
    __access_token__?: string | null;
  }

  interface Global {
    fetch: typeof fetch;
    ResizeObserver: typeof ResizeObserver;
  }
}

export {};

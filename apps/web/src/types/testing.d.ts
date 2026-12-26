declare global {
  var __access_token__: string | null | undefined;

  interface Window {
    ResizeObserver: any;
  }

  interface Global {
    fetch: typeof fetch;
    ResizeObserver: any;
  }
}

export {};

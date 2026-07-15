// jsdom's localStorage collides with Node 22's own experimental native
// `localStorage` global in this environment (surfaces as "storage.setItem
// is not a function" the moment zustand's persist middleware touches it).
// A minimal in-memory Storage polyfill sidesteps the conflict entirely —
// good enough since tests only need set/get/remove semantics, not
// cross-tab events or the 5MB quota.
class MemoryStorage implements Storage {
  private store = new Map<string, string>();

  get length() {
    return this.store.size;
  }

  clear(): void {
    this.store.clear();
  }

  getItem(key: string): string | null {
    return this.store.has(key) ? this.store.get(key)! : null;
  }

  key(index: number): string | null {
    return Array.from(this.store.keys())[index] ?? null;
  }

  removeItem(key: string): void {
    this.store.delete(key);
  }

  setItem(key: string, value: string): void {
    this.store.set(key, value);
  }
}

const memoryStorage = new MemoryStorage();
Object.defineProperty(globalThis, "localStorage", { value: memoryStorage, configurable: true });
Object.defineProperty(window, "localStorage", { value: memoryStorage, configurable: true });

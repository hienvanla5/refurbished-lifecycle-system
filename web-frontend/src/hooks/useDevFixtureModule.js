import { useEffect, useState } from 'react';

/**
 * Nạp động module *DevFixtures trong nhánh import.meta.env.DEV (IMP-10).
 * Ở bản build Production, Vite/Rollup tree-shake triệt để toàn bộ *DevFixtures.js khỏi dist/.
 */
export function useDevFixtureModule(enabled, loader) {
  const [loadedModule, setLoadedModule] = useState(null);

  useEffect(() => {
    if (!import.meta.env.DEV || !enabled) {
      return undefined;
    }

    let cancelled = false;
    Promise.resolve()
      .then(() => loader())
      .then((mod) => {
        if (!cancelled) {
          setLoadedModule(mod || null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLoadedModule(null);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [enabled, loader]);

  return import.meta.env.DEV && enabled ? loadedModule : null;
}

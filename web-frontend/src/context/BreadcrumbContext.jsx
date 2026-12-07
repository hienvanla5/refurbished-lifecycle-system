import { useMemo, useState } from 'react';

import { BreadcrumbContext } from './breadcrumbContextStore';

export function BreadcrumbProvider({ children }) {
  const [dynamicLabel, setDynamicLabel] = useState(null);

  const value = useMemo(
    () => ({
      dynamicLabel,
      setDynamicLabel,
    }),
    [dynamicLabel],
  );

  return <BreadcrumbContext.Provider value={value}>{children}</BreadcrumbContext.Provider>;
}

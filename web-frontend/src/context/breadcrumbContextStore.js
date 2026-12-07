import { createContext, useContext, useEffect } from 'react';

export const BreadcrumbContext = createContext({
  dynamicLabel: null,
  setDynamicLabel: () => {},
});

export function useBreadcrumbState() {
  return useContext(BreadcrumbContext);
}

/**
 * Cho phép trang con (ví dụ Chi tiết thiết bị) cập nhật nhãn Breadcrumb động ở Header.
 */
export function useBreadcrumbLabel(label) {
  const { setDynamicLabel } = useContext(BreadcrumbContext);

  useEffect(() => {
    setDynamicLabel(label || null);
    return () => {
      setDynamicLabel(null);
    };
  }, [label, setDynamicLabel]);
}

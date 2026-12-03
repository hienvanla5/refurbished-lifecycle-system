import { Button } from 'antd';
import { useHref, useNavigate } from 'react-router-dom';

/**
 * Nút điều hướng nội bộ giữ chuẩn một phần tử <a> (tránh lồng <button> trong <a>).
 */
export function LinkButton({ to, replace = false, onClick, ...buttonProps }) {
  const href = useHref(to);
  const navigate = useNavigate();

  const handleClick = (event) => {
    if (onClick) {
      onClick(event);
    }
    if (
      !event.defaultPrevented &&
      event.button === 0 &&
      !event.metaKey &&
      !event.altKey &&
      !event.ctrlKey &&
      !event.shiftKey
    ) {
      event.preventDefault();
      navigate(to, { replace });
    }
  };

  return <Button {...buttonProps} href={href} onClick={handleClick} />;
}

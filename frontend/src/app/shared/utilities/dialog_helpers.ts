/**
 * Attaches the pointer-outside light-dismiss fallback for browsers lacking native
 * `HTMLDialogElement.prototype.closedBy` support, per modern-web-guidance `dialog`.
 */
export function attachClosedByAnyFallback(dialogElement: HTMLDialogElement): () => void {
  if ("closedBy" in HTMLDialogElement.prototype) {
    return () => {
      return;
    };
  }

  let pointerStartedOutside = false;

  const isPointerOutsideBounds = (pointerEvent: PointerEvent): boolean => {
    const bounds = dialogElement.getBoundingClientRect();
    return (
      pointerEvent.clientX < bounds.left ||
      pointerEvent.clientX > bounds.right ||
      pointerEvent.clientY < bounds.top ||
      pointerEvent.clientY > bounds.bottom
    );
  };

  const handlePointerDown = (pointerEvent: PointerEvent): void => {
    pointerStartedOutside = isPointerOutsideBounds(pointerEvent);
  };

  const handlePointerUp = (pointerEvent: PointerEvent): void => {
    if (pointerStartedOutside && isPointerOutsideBounds(pointerEvent)) {
      dialogElement.close();
    }
    pointerStartedOutside = false;
  };

  dialogElement.addEventListener("pointerdown", handlePointerDown);
  dialogElement.addEventListener("pointerup", handlePointerUp);

  return () => {
    dialogElement.removeEventListener("pointerdown", handlePointerDown);
    dialogElement.removeEventListener("pointerup", handlePointerUp);
  };
}
